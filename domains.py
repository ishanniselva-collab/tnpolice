"""Domains list and the full domain-detail payload behind the detail screen."""
from fastapi import APIRouter, Depends, HTTPException

from ..db import get_db, rows
from ..security import officer
from ..serializers import nv, yes_no

router = APIRouter(tags=["domains"])

CATEGORY_TITLES = {
    "domain": "Domain & infrastructure",
    "content": "Website content",
    "payment": "Payment",
    "intel": "Intelligence correlation",
}


@router.get("/domains")
def list_domains(user: dict = Depends(officer("read domains")), conn=Depends(get_db)):
    records = rows(conn, """
        SELECT d.domain, d.status, d.registered_on, d.hosting, d.resolved_ip,
               d.nameserver, s.red_flag_count, s.applicable_criteria,
               s.risk_percentage, s.risk_level,
               (SELECT m.case_id FROM case_members m JOIN complaints c
                  ON c.id = m.complaint_id WHERE c.domain = d.domain
                ORDER BY m.added_at LIMIT 1) AS case_id
        FROM domains d LEFT JOIN scores s ON s.domain = d.domain
        ORDER BY d.rowid""")
    for r in records:
        r["hosting"] = nv(r["hosting"])
        r["registered_on"] = nv(r["registered_on"])
        r["resolved_ip"] = nv(r["resolved_ip"])
        r["nameserver"] = nv(r["nameserver"])
        r["case_id"] = nv(r["case_id"])
        r["red_flag_count"] = r["red_flag_count"] or 0
        r["applicable_criteria"] = r["applicable_criteria"] or 0
    return {"count": len(records), "domains": records}


@router.get("/domains/{domain}")
def get_domain(domain: str, user: dict = Depends(officer("read domain detail")),
               conn=Depends(get_db)):
    record = conn.execute("SELECT * FROM domains WHERE domain = ?", (domain,)).fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="No domain with that name in the demo data.")

    intel = conn.execute("SELECT * FROM domain_intel WHERE domain = ?", (domain,)).fetchone()
    score = conn.execute("SELECT * FROM scores WHERE domain = ?", (domain,)).fetchone()
    evidence = conn.execute("SELECT * FROM evidence WHERE domain = ? ORDER BY id DESC LIMIT 1",
                            (domain,)).fetchone()
    monitoring = conn.execute("SELECT * FROM monitoring_runs WHERE domain = ? ORDER BY id DESC LIMIT 1",
                              (domain,)).fetchone()
    classification_rows = rows(conn,
        "SELECT id, category, confidence, rank, status, decided_by, decided_at "
        "FROM classifications WHERE domain = ? ORDER BY rank", (domain,))
    verification = conn.execute(
        "SELECT * FROM verifications WHERE domain = ? ORDER BY verified_at DESC LIMIT 1",
        (domain,)).fetchone()
    notice = conn.execute("SELECT * FROM notices WHERE domain = ? ORDER BY id DESC LIMIT 1",
                          (domain,)).fetchone()
    case = conn.execute("""
        SELECT k.id, k.shared_key, k.key_type FROM cases k
        JOIN case_members m ON m.case_id = k.id
        JOIN complaints c ON c.id = m.complaint_id
        WHERE c.domain = ? ORDER BY k.opened_at LIMIT 1""", (domain,)).fetchone()

    intel_out = None
    if intel:
        intel_out = {
            "registrar": nv(intel["registrar"]),
            "registered_on": nv(intel["registered_on"]),
            "registrant_privacy": nv(intel["registrant_privacy"]),
            "asn": nv(intel["asn"]),
            "hosting": nv(intel["hosting"]),
            "nameserver": nv(intel["nameserver"]),
            "resolved_ip": nv(intel["resolved_ip"]),
            "certificate": nv(intel["certificate"]),
            "country": nv(intel["country"]),
            "analyst_risk": nv(intel["analyst_risk"]),
            "last_checked": nv(intel["last_checked"]),
        }

    blacklist = rows(conn, "SELECT source, listed_on, reason, reference FROM blacklist_entries "
                           "WHERE domain = ? ORDER BY listed_on DESC", (domain,))
    for b in blacklist:
        b["listed_on"] = nv(b["listed_on"])
        b["reason"] = nv(b["reason"])
        b["reference"] = nv(b["reference"])

    payment = rows(conn, """
        SELECT mode, identifier, identifier_type, gateway, beneficiary_visible,
               anonymous_transfer, unauthorised_gateway, action_recommended, source, inspected_at
        FROM payment_findings WHERE domain = ? ORDER BY id""", (domain,))
    modes = []
    for p in payment:
        if p["mode"] not in modes:
            modes.append(p["mode"])
        p["identifier"] = nv(p["identifier"])
        p["identifier_type"] = nv(p["identifier_type"])
        p["gateway"] = nv(p["gateway"])
        p["beneficiary_visible"] = yes_no(p["beneficiary_visible"])
        p["anonymous_transfer"] = yes_no(p["anonymous_transfer"])
        p["unauthorised_gateway"] = nv(p["unauthorised_gateway"])
        p["action_recommended"] = nv(p["action_recommended"])

    flag_rows = rows(conn, """
        SELECT f.label, f.category, f.description, l.weight, l.fired, l.snippet, l.source
        FROM domain_red_flags l JOIN red_flags f ON f.id = l.flag_id
        WHERE l.domain = ? ORDER BY f.category, f.id""", (domain,))
    grouped = {cat: [] for cat in CATEGORY_TITLES}
    fired_count = 0
    for f in flag_rows:
        fired = bool(f["fired"])
        fired_count += 1 if fired else 0
        grouped[f["category"]].append({
            "label": f["label"],
            "category": f["category"],
            "weight": f["weight"],
            "fired": fired,
            "snippet": f["snippet"] if fired else None,
            "source": f["source"] if fired else None,
        })

    score_out = None
    if score:
        score_out = {
            "red_flag_count": score["red_flag_count"],
            "applicable_criteria": score["applicable_criteria"],
            "weighted_score": score["weighted_score"],
            "applicable_weight": score["applicable_weight"],
            "risk_percentage": score["risk_percentage"],
            "risk_level": score["risk_level"],
            "scored_at": score["scored_at"],
        }

    evidence_out = None
    if evidence:
        evidence_out = {
            "requested_url": nv(evidence["requested_url"]),
            "final_url": nv(evidence["final_url"]),
            "redirect_count": evidence["redirect_count"] if evidence["redirect_count"] is not None else "not available",
            "http_status": evidence["http_status"] if evidence["http_status"] is not None else "not available",
            "accessed_at": nv(evidence["accessed_at"]),
            "page_title": nv(evidence["page_title"]),
            "payment_page": yes_no(evidence["payment_page"]),
            "login_page": yes_no(evidence["login_page"]),
            "screenshot_ref": nv(evidence["screenshot_ref"]),
            "screenshot_sha256": nv(evidence["screenshot_sha256"]),
            "html_sha256": nv(evidence["html_sha256"]),
            "files_captured": evidence["files_captured"] if evidence["files_captured"] is not None else "not available",
            "capture_method": nv(evidence["capture_method"]),
            "notes": nv(evidence["notes"]),
        }

    monitoring_out = None
    if monitoring:
        changed = [c.strip() for c in (monitoring["changed_fields"] or "").split(",") if c.strip()]
        monitoring_out = {
            "last_check": nv(monitoring["last_check"]),
            "next_check": nv(monitoring["next_check"]),
            "changed_fields": changed,
            "alert": bool(monitoring["alert"]),
            "checked_by": nv(monitoring["checked_by"]),
        }

    alerts = rows(conn, "SELECT field, was, now, at, acknowledged FROM alerts "
                        "WHERE domain = ? ORDER BY at DESC", (domain,))
    for a in alerts:
        a["was"] = nv(a["was"])
        a["now"] = nv(a["now"])
        a["acknowledged"] = bool(a["acknowledged"])

    return {
        "domain": record["domain"],
        "status": record["status"],
        "registered_on": nv(record["registered_on"]),
        "resolved_ip": nv(record["resolved_ip"]),
        "nameserver": nv(record["nameserver"]),
        "asn": nv(record["asn"]),
        "hosting": nv(record["hosting"]),
        "certificate": nv(record["certificate"]),
        "first_seen": nv(record["first_seen"]),
        "last_seen": nv(record["last_seen"]),
        "domain_intel": intel_out,
        "blacklist_entries": blacklist,
        "payment_findings": {"modes": modes, "entries": payment},
        "red_flags": grouped,
        "red_flag_categories": CATEGORY_TITLES,
        "red_flag_totals": {"fired": fired_count,
                            "applicable": score["applicable_criteria"] if score else len(flag_rows)},
        "score": score_out,
        "classification": {
            "primary": classification_rows[0] if classification_rows else None,
            "alternatives": classification_rows[1:],
            "status": classification_rows[0]["status"] if classification_rows else "not available",
        },
        "verification": {
            "action": verification["action"],
            "final_category": nv(verification["final_category"]),
            "verifier": verification["verifier"],
            "verified_at": verification["verified_at"],
            "note": nv(verification["note"]),
        } if verification else None,
        "notice": {
            "status": notice["status"],
            "category": nv(notice["category"]),
            "created_at": nv(notice["created_at"]),
        } if notice else None,
        "evidence": evidence_out,
        "monitoring": monitoring_out,
        "alerts": alerts,
        "case": {"id": case["id"], "shared_key": case["shared_key"],
                 "key_type": case["key_type"]} if case else None,
    }
