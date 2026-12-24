#!/usr/bin/env python3
"""Build the SQLite database and load the synthetic demo data.

Run it once before starting the API:  python seed.py

Re-running rebuilds the database from scratch. The audit log is append-only at
runtime, so the file is replaced rather than emptied. All content is synthetic:
six test domains, forty complaints, six cases, and no real person or site.
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.config import DB_PATH, DEMO_DIR  # noqa: E402
from app.db import connect, init_db, now_iso  # noqa: E402
from app.routers.monitoring import observe  # noqa: E402
from app.scoring import recompute_scores  # noqa: E402
from app.security import hash_password  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
DEMO_PASSWORD = "demo1234"
CAPTURE_DATE = datetime(2026, 12, 24, 18, 42, tzinfo=IST)
USERS = [
    ("officer@demo.in", "R. Priya", "officer"),
    ("admin@demo.in", "K. Anand", "admin"),
]

PHONE_RE = re.compile(r"\+91[\s-]?\d{5}[\s-]?\d{5}")
UPI_RE = re.compile(r"\b[a-z0-9][a-z0-9._-]{2,}@[a-z][a-z0-9]{2,}\b")
TELEGRAM_RE = re.compile(r"(?<![\w.])@[A-Za-z][A-Za-z0-9_]{3,}\b")


def load(name):
    return json.loads((DEMO_DIR / name).read_text())


def flag_snippet(label, domain, ctx):
    table = {
        "Domain recently registered": f"Registered {domain['registered_on']}, {ctx['days']} days before the capture",
        "Registration information privacy protected": "Registrant contact hidden behind a privacy service",
        "Changing infrastructure": "Resolved IP changed inside the monitoring window",
        "Hosting or IP linked to malicious infrastructure": f"{domain['resolved_ip']} also appears in earlier reported infrastructure",
        "Shared suspicious infrastructure": f"Shares {domain['resolved_ip']} with other reported domains",
        "Look-alike domain": "Domain string copies an official utility name",
        "Blacklist match": "Listed on the Cyber Crime Wing blocklist",
        "Suspicious SSL certificate": f"Free {domain['certificate']} certificate with no organisation validation",
        "Frequent DNS or IP changes": "Nameserver changed twice in the last 30 days",
        "False claims": "Page claims to be the official bill payment service",
        "Fake government or financial identity": "Uses a government utility name and emblem without authorisation",
        "Unrealistic offers or returns": "Promises a subsidy credit within 24 hours",
        "Urgent payment demand": "Countdown timer demands payment before disconnection",
        "Requests for sensitive information": "Aadhaar and bank fields collected on the payment page",
        "Fake support contact": "Support number routes to a personal mobile",
        "Fake login or credential page": "Login box collects credentials on the payment page",
        "Inconsistent branding": "Logo and colours differ from the official portal",
        "Suspicious redirect": "http to https and /pay to /pay/step2 in one hop",
        "Newly registered high-risk site": f"First reported {ctx['days']} days after registration",
        "Matches a previously reported site": "Page template matches an earlier complaint",
        "Anonymous transfer": "UPI collect request with no merchant name shown",
        "Personal account for a business claim": "Beneficiary is a personal UPI ID, not the utility",
        "Unrelated beneficiary": "Beneficiary name does not match the claimed service",
        "Suspicious gateway": "No recognised payment gateway in the page source",
        "Unauthorised gateway": "Gateway mark used without a merchant agreement",
        "Payment page on another domain": "Checkout is hosted outside the domain",
        "Crypto only": "Only a wallet address is offered for payment",
        "Gift card": "Gift card codes requested as payment",
        "Suspicious QR": "QR image resolves to a personal VPA",
        "Multiple payment identifiers": "Two different UPI IDs on the same page",
        "Previous NCRP complaints": f"{ctx['complaints']} complaints reference this domain",
        "Internal reports": "Referenced in internal reports for the same cluster",
        "Prior takedown action": "Takedown requested earlier; the site returned on a new host",
        "Blacklisted association": "Nameserver also serves a blacklisted domain",
        "Shared malicious infrastructure": f"Same IP {domain['resolved_ip']} as a blacklisted domain",
        "Similar previously classified site": "Classified as a fake government website earlier",
        "Repeated payment identifiers": "Same UPI ID appears in more than one complaint",
    }
    return table.get(label, "Observed on the captured page")


def build_indicators(complaint, payments_by_domain, case_keys):
    out = []

    def add(kind, raw, normalised, method, confidence):
        if any(i["type"] == kind and i["normalised_value"] == normalised for i in out):
            return
        out.append({"type": kind, "raw_value": raw, "normalised_value": normalised,
                    "extraction_method": method, "confidence": confidence})

    text = complaint.get("crime_info") or complaint.get("text") or ""
    if complaint["domain"]:
        add("Domain", complaint["domain"], complaint["domain"].lower(), "pattern", 0.98)

    phone = PHONE_RE.search(complaint.get("suspect") or "")
    if phone:
        digits = re.sub(r"\D", "", phone.group(0))
        add("Phone", phone.group(0).strip(), "+" + digits, "pattern", 0.95)

    for match in UPI_RE.findall(text):
        add("UPI ID", match, match.lower(), "pattern", 0.97)

    for handle in TELEGRAM_RE.findall(text):
        if not handle.lower().endswith((".in", ".com")):
            add("Telegram handle", handle, handle.lower(), "pattern", 0.90)

    identifier = payments_by_domain.get(complaint["domain"])
    if identifier:
        add("UPI ID", identifier, identifier.lower(), "nlp", 0.72)

    for case in case_keys:
        key_type = case.get("key_type") or case.get("type")
        key = case.get("shared_key") or case.get("key")
        if key_type in ("Telegram", "Phone", "UPI ID") and key not in text:
            kind = "Telegram handle" if key_type == "Telegram" else key_type
            add(kind, key, key.lower(), "llm", 0.66)

    return out


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()
    init_db()
    conn = connect()

    complaints = load("complaints.json")
    cases = load("cases.json")
    domains = load("domains.json")
    catalogue = load("red_flag_catalog.json")
    intel = load("domain_intel.json")
    evidence = load("evidence.json")
    payments = load("payment_findings.json")
    blacklist = load("blacklist.json")
    classifications = load("classifications.json")
    verifications = load("verifications.json")
    notices = load("notices.json")
    monitoring = load("monitoring.json")
    alerts = load("alerts.json")
    settings = load("settings.json")
    audit_seed = load("audit_seed.json")

    stamp = now_iso()

    for email, name, role in USERS:
        conn.execute("INSERT INTO users (email, name, role, password_hash, created_at) "
                     "VALUES (?, ?, ?, ?, ?)",
                     (email, name, role, hash_password(DEMO_PASSWORD), stamp))

    # membership is decided in memory first: complaints need it for their indicators
    membership = {}
    for case in cases:
        candidates = [c for c in complaints if c["domain"] in case["domains"]]
        membership[case["id"]] = candidates[: case.get("complaint_count", 0)]

    cases_by_complaint = {}
    for case in cases:
        for complaint in membership[case["id"]]:
            cases_by_complaint.setdefault(complaint["id"], []).append(case)

    payments_by_domain = {}
    for row in payments:
        if row["identifier"]:
            payments_by_domain.setdefault(row["domain"], row["identifier"])

    for complaint in complaints:
        conn.execute(
            "INSERT INTO complaints (id, received_date, district, category, crime_info, suspect,"
            " status, domain, source_file, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (complaint["id"], complaint["received_date"], complaint["district"], complaint["category"],
             complaint["crime_info"], complaint["suspect"], complaint["status"],
             complaint["domain"], "ncrp_daily_2026-12-24.xlsx", stamp))
        for ind in build_indicators(complaint, payments_by_domain,
                                    cases_by_complaint.get(complaint["id"], [])):
            conn.execute(
                "INSERT INTO indicators (complaint_id, type, raw_value, normalised_value,"
                " extraction_method, confidence, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (complaint["id"], ind["type"], ind["raw_value"], ind["normalised_value"],
                 ind["extraction_method"], ind["confidence"], stamp))

    for i, case in enumerate(cases):
        opened = (CAPTURE_DATE - timedelta(days=i)).isoformat(timespec="seconds")
        conn.execute("INSERT INTO cases (id, shared_key, key_type, risk_level, note, opened_at, opened_by) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (case["id"], case["shared_key"], case["key_type"], case["risk_level"], case["note"], opened,
                      "R. Priya"))
        for complaint in membership[case["id"]]:
            conn.execute("INSERT OR IGNORE INTO case_members (case_id, complaint_id, added_at) "
                         "VALUES (?, ?, ?)",
                         (case["id"], complaint["id"],
                          CAPTURE_DATE.isoformat(timespec="seconds")))

    complaint_counts = {}
    for complaint in complaints:
        complaint_counts[complaint["domain"]] = complaint_counts.get(complaint["domain"], 0) + 1

    for domain in domains:
        registered = datetime.fromisoformat(domain["registered_on"] + "T00:00:00+05:30")
        conn.execute(
            "INSERT INTO domains (domain, status, registered_on, resolved_ip, nameserver, asn,"
            " hosting, certificate, first_seen, last_seen, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (domain["domain"], domain["status"], domain["registered_on"], domain["resolved_ip"],
             domain["nameserver"], domain["asn"], domain["hosting"], domain["certificate"],
             (registered + timedelta(days=1)).date().isoformat(), "2026-12-24", stamp))

    for row in intel:
        conn.execute(
            "INSERT INTO domain_intel (domain, registrar, registered_on, registrant_privacy, asn,"
            " hosting, nameserver, resolved_ip, certificate, country, analyst_risk, last_checked)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (row["domain"], row["registrar"], row["registered_on"], row["registrant_privacy"],
             row["asn"], row["hosting"], row["nameserver"], row["resolved_ip"], row["certificate"],
             row["country"], row["analyst_risk"], row["last_checked"]))

    for row in evidence:
        conn.execute(
            "INSERT INTO evidence (domain, requested_url, final_url, redirect_count, http_status,"
            " accessed_at, page_title, payment_page, login_page, screenshot_ref, screenshot_sha256,"
            " html_sha256, files_captured, capture_method, notes)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (row["domain"], row["requested_url"], row["final_url"], row["redirect_count"],
             row["http_status"], row["accessed_at"], row["page_title"], row["payment_page"],
             row["login_page"], row["screenshot_ref"], row["screenshot_sha256"],
             row["html_sha256"], row["files_captured"], row["capture_method"], row["notes"]))

    for row in payments:
        conn.execute(
            "INSERT INTO payment_findings (domain, mode, identifier, identifier_type, gateway,"
            " beneficiary_visible, anonymous_transfer, unauthorised_gateway, action_recommended,"
            " source, inspected_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (row["domain"], row["mode"], row["identifier"], row["identifier_type"], row["gateway"],
             row["beneficiary_visible"], row["anonymous_transfer"], row["unauthorised_gateway"],
             row["action_recommended"], row["source"], row["inspected_at"]))

    for row in blacklist:
        conn.execute("INSERT INTO blacklist_entries (domain, source, listed_on, reason, reference)"
                     " VALUES (?, ?, ?, ?, ?)",
                     (row["domain"], row["source"], row["listed_on"], row["reason"],
                      row["reference"]))

    flag_ids = {}
    for row in catalogue:
        cur = conn.execute("INSERT INTO red_flags (label, category, default_weight, description) "
                           "VALUES (?, ?, ?, ?)",
                           (row["label"], row["category"], row["weight"],
                            row["label"] + " (" + row["category"] + ")"))
        flag_ids[row["label"]] = cur.lastrowid

    for domain in domains:
        ctx = {
            "days": (CAPTURE_DATE.date() - datetime.fromisoformat(domain["registered_on"]).date()).days,
            "complaints": complaint_counts.get(domain["domain"], 0),
        }
        for flag in domain["flags"]:
            flag_id = flag_ids.get(flag["label"])
            if flag_id is None:
                continue
            fired = 1 if flag["fired"] else 0
            conn.execute(
                "INSERT INTO domain_red_flags (domain, flag_id, fired, weight, snippet, source,"
                " confirmed, confirmed_by, confirmed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (domain["domain"], flag_id, fired, flag["weight"],
                 flag_snippet(flag["label"], domain, ctx) if fired else None,
                 "captured page + domain intel" if fired else None, 1,
                 "R. Priya" if fired else None,
                 CAPTURE_DATE.isoformat(timespec="seconds") if fired else None))

    class_ids = {}
    for row in classifications:
        cur = conn.execute(
            "INSERT INTO classifications (domain, category, confidence, rank, status, created_at)"
            " VALUES (?, ?, ?, ?, 'pending', ?)",
            (row["domain"], row["category"], row["confidence"], row["rank"],
             CAPTURE_DATE.isoformat(timespec="seconds")))
        class_ids[(row["domain"], row["category"])] = cur.lastrowid
    for row in verifications:
        class_id = class_ids.get((row["domain"], row["final_category"]))
        conn.execute(
            "INSERT INTO verifications (domain, action, classification_id, final_category, verifier,"
            " verified_at, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (row["domain"], row["action"], class_id, row["final_category"], row["verifier"],
             row["verified_at"], row["note"]))
        status = "accepted" if row["action"] == "accept" else row["action"]
        conn.execute("UPDATE classifications SET status = ?, decided_by = ?, decided_at = ? "
                     "WHERE id = ?", (status, row["verifier"], row["verified_at"], class_id))

    for row in notices:
        conn.execute(
            "INSERT INTO notices (domain, template, category, status, body, evidence_refs,"
            " created_at, generated_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (row["domain"], row["template"], row["category"], row["status"], row["body"],
             "|".join(row["evidence_refs"]), row["created_at"], row["generated_by"]))

    for row in monitoring:
        # The snapshot is what the last check saw. monitoring.json can override
        # fields to show drift that a re-check will pick up and alert on.
        snapshot = observe(conn, row["domain"])
        snapshot.update(row.get("snapshot") or {})
        conn.execute("INSERT INTO monitoring_runs (domain, last_check, next_check, changed_fields,"
                     " alert, checked_by, snapshot) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (row["domain"], row["last_check"], row["next_check"],
                      ",".join(row["changed_fields"]), row["alert"], row["checked_by"],
                      json.dumps(snapshot, sort_keys=True)))

    for row in alerts:
        conn.execute("INSERT INTO alerts (domain, field, was, now, at, acknowledged) "
                     "VALUES (?, ?, ?, ?, ?, 0)",
                     (row["domain"], row["field"], row["was"], row["now"], row["at"]))

    for key, value in settings.items():
        conn.execute("INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?)",
                     (key, json.dumps(value), stamp, "seed"))

    for row in audit_seed:
        ts, actor, role, action, entity = row[:5]
        detail = row[5] if len(row) > 5 else None
        outcome = row[6] if len(row) > 6 else "ok"
        conn.execute("INSERT INTO audit_log (ts, actor, role, action, entity, detail, outcome) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (ts, actor, role, action, entity, detail, outcome))

    summary = recompute_scores(conn)
    conn.commit()

    print("Seeded database at", DB_PATH)
    for table in ("users", "complaints", "indicators", "cases", "case_members", "domains",
                  "domain_red_flags", "scores", "classifications", "verifications", "notices",
                  "monitoring_runs", "alerts", "audit_log", "settings"):
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<20} {count}")
    print("  scores:", summary)
    print("Logins: officer@demo.in / demo1234 (officer), admin@demo.in / demo1234 (admin)")
    conn.close()


if __name__ == "__main__":
    main()
