"""Scheduled re-checks and the alerts they raised.

A re-check takes a fresh observation of the eight watched fields from the local
record (domains, domain intel, evidence capture and payment findings), diffs it
against the snapshot stored on the previous run, raises one alert row per
changed field and stores the new snapshot. Nothing is fetched from the network:
the workbench keeps no live connection to the site.
"""
import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException

from ..db import IST, audit, get_db, now_iso, row, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["monitoring"])

# field key -> label the officer sees
WATCHED = (
    ("resolved_ip", "Resolved IP"),
    ("dns_provider", "DNS provider"),
    ("nameservers", "Nameservers"),
    ("registrar", "Registrar"),
    ("certificate", "Certificate"),
    ("content_hash", "Content hash"),
    ("gateway", "Payment gateway"),
    ("payment_identifiers", "Payment identifiers"),
)


def _dns_provider(nameserver):
    """The provider serving the NS records, e.g. ns1.hostbase.co -> hostbase.co."""
    if not nameserver:
        return "not available"
    labels = str(nameserver).lower().split(".")
    return ".".join(labels[1:]) if len(labels) > 2 else str(nameserver).lower()


def observe(conn, domain: str) -> dict:
    """The current local observation of one watched domain."""
    site = row(conn, "SELECT * FROM domains WHERE domain = ?", (domain,))
    intel = row(conn, "SELECT * FROM domain_intel WHERE domain = ?", (domain,))
    evidence = row(conn, "SELECT * FROM evidence WHERE domain = ? ORDER BY id DESC LIMIT 1",
                   (domain,))
    payments = rows(conn, "SELECT identifier, gateway FROM payment_findings WHERE domain = ? "
                          "ORDER BY id", (domain,))
    nameservers = sorted({ns for ns in ((site or {}).get("nameserver"),
                                        (intel or {}).get("nameserver")) if ns})
    return {
        "resolved_ip": nv((site or {}).get("resolved_ip") or (intel or {}).get("resolved_ip")),
        "dns_provider": _dns_provider(nameservers[0] if nameservers else None),
        "nameservers": nameservers,
        "registrar": nv((intel or {}).get("registrar")),
        "certificate": nv((site or {}).get("certificate") or (intel or {}).get("certificate")),
        "content_hash": nv((evidence or {}).get("html_sha256") or (evidence or {}).get("screenshot_sha256")),
        "gateway": nv(payments[0]["gateway"]) if payments else "not available",
        "payment_identifiers": sorted({p["identifier"] for p in payments if p["identifier"]}),
    }


def _as_text(value):
    if isinstance(value, list):
        return ", ".join(value) if value else "none"
    return nv(value)


def _diff(previous: dict, current: dict) -> list:
    changes = []
    for key, label in WATCHED:
        was, now = previous.get(key), current.get(key)
        if isinstance(was, list) or isinstance(now, list):
            same = sorted(was or []) == sorted(now or [])
        else:
            same = nv(was) == nv(now)
        if not same:
            changes.append({"field": label, "key": key,
                            "was": _as_text(was), "now": _as_text(now)})
    return changes


def _previous_run(conn, domain: str):
    return row(conn, "SELECT * FROM monitoring_runs WHERE domain = ? ORDER BY id DESC LIMIT 1",
               (domain,))


def _check(conn, domain: str, actor: dict) -> dict:
    if row(conn, "SELECT 1 FROM domains WHERE domain = ?", (domain,)) is None:
        raise HTTPException(status_code=404, detail="No domain with that name in the demo data.")
    previous = _previous_run(conn, domain)
    current = observe(conn, domain)
    try:
        previous_snapshot = json.loads(previous["snapshot"]) if previous and previous["snapshot"] else None
    except (TypeError, ValueError):
        previous_snapshot = None
    changes = _diff(previous_snapshot, current) if previous_snapshot else []
    baseline = previous_snapshot is None

    stamp = now_iso()
    at = datetime.now(IST)
    last_check = at.strftime("%Y-%m-%d %H:%M")
    next_check = (at + timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
    changed_fields = ", ".join(c["field"] for c in changes)
    cur = conn.execute(
        "INSERT INTO monitoring_runs (domain, last_check, next_check, changed_fields, alert,"
        " checked_by, snapshot) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (domain, last_check, next_check, changed_fields, 1 if changes else 0, actor["name"],
         json.dumps(current, sort_keys=True)))
    run_id = cur.lastrowid
    alert_ids = []
    for change in changes:
        alert = conn.execute(
            "INSERT INTO alerts (domain, field, was, now, at, acknowledged) VALUES (?, ?, ?, ?, ?, 0)",
            (domain, change["field"], change["was"], change["now"], stamp))
        alert_ids.append(alert.lastrowid)
    audit(conn, actor["email"], actor["role"], "Re-checked domain", domain,
          f"{len(changes)} changed fields" + (f" · {changed_fields}" if changed_fields else "")
          + (" · baseline snapshot" if baseline else ""))
    return {
        "domain": domain,
        "run_id": run_id,
        "checked_at": last_check,
        "next_check": next_check,
        "baseline": baseline,
        "changed_fields": [c["field"] for c in changes],
        "changes": changes,
        "alerts_created": len(alert_ids),
        "alert_ids": alert_ids,
        "snapshot": current,
    }


@router.get("/monitoring")
def monitoring(user: dict = Depends(officer("read monitoring")), conn=Depends(get_db)):
    # One row per watched domain: the newest run is the domain's current state.
    # The older runs stay in the table and the alerts carry the change history.
    runs = rows(conn, """
        SELECT m.domain, m.last_check, m.next_check, m.changed_fields, m.alert, m.checked_by,
               m.snapshot
        FROM monitoring_runs m
        JOIN (SELECT domain, MAX(id) AS id FROM monitoring_runs GROUP BY domain) latest
          ON latest.id = m.id
        ORDER BY m.domain""")
    out = []
    for r in runs:
        changes = [c.strip() for c in (r["changed_fields"] or "").split(",") if c.strip()]
        item = {
            "domain": r["domain"],
            "last_check": nv(r["last_check"]),
            "next_check": nv(r["next_check"]),
            "changed_fields": changes,
            "alert": bool(r["alert"]),
            "checked_by": nv(r["checked_by"]),
            "snapshot": None,
        }
        try:
            item["snapshot"] = json.loads(r["snapshot"]) if r["snapshot"] else None
        except (TypeError, ValueError):
            item["snapshot"] = None
        out.append(item)
    return {"count": len(out), "runs": out,
            "watched_fields": [label for _, label in WATCHED]}


@router.get("/alerts")
def alerts(user: dict = Depends(officer("read alerts")), conn=Depends(get_db)):
    records = rows(conn, "SELECT id, domain, field, was, now, at, acknowledged FROM alerts "
                         "ORDER BY at DESC, id DESC")
    for a in records:
        a["was"] = nv(a["was"])
        a["now"] = nv(a["now"])
        a["acknowledged"] = bool(a["acknowledged"])
    return {"count": len(records), "alerts": records}


@router.post("/monitoring/recheck")
def recheck_all(user: dict = Depends(officer("re-check watchlist")), conn=Depends(get_db)):
    """Re-check every watched domain and return one result per domain."""
    domains = [r["domain"] for r in rows(
        conn, "SELECT DISTINCT domain FROM monitoring_runs ORDER BY domain")]
    results = [_check(conn, domain, user) for domain in domains]
    conn.commit()
    changed = [r for r in results if r["changed_fields"]]
    return {
        "domains": len(results),
        "changed_domains": len(changed),
        "alerts_created": sum(r["alerts_created"] for r in results),
        "results": results,
    }


@router.post("/monitoring/{domain}/recheck")
def recheck(domain: str, user: dict = Depends(officer("re-check domain")),
            conn=Depends(get_db)):
    result = _check(conn, domain, user)
    conn.commit()
    return result
