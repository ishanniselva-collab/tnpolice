"""Section 79(3)(b) notices, generated only from a verified category."""
from fastapi import APIRouter, Depends, HTTPException

from ..db import audit, get_db, now_iso, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["notices"])

TEMPLATE = ("Draft notice under Section 79(3)(b), Information Technology Act\n\n"
            "To the Designated Officer, {domain}.\n\n"
            "This office has verified that the URL {url} is being used to impersonate a government "
            "utility payment portal and to collect payments to a personal UPI identifier. A capture "
            "of the page, its final URL, the access timestamp and the SHA-256 of the stored evidence "
            "accompany this notice.\n\n"
            "You are requested to disable access to the said URL. Category: {category}. Verified by "
            "the investigating officer on {date}.")


def notice_row(conn, n) -> dict:
    evidence = conn.execute("SELECT files_captured, screenshot_sha256, html_sha256 FROM evidence "
                            "WHERE domain = ? ORDER BY id DESC LIMIT 1", (n["domain"],)).fetchone()
    hashes = [h for h in (evidence["screenshot_sha256"], evidence["html_sha256"])] if evidence else []
    hashes = [h for h in hashes if h]
    verification = conn.execute(
        "SELECT action, final_category, verifier, verified_at FROM verifications "
        "WHERE domain = ? AND action IN ('accept','modify') AND final_category IS NOT NULL "
        "ORDER BY verified_at DESC LIMIT 1", (n["domain"],)).fetchone()
    return {
        "id": n["id"],
        "domain": n["domain"],
        "template": n["template"],
        "category": nv(n["category"]),
        "status": n["status"],
        "evidence": {
            "files": evidence["files_captured"] if evidence and evidence["files_captured"] is not None else "not available",
            "hashes": len(hashes) if evidence else "not available",
            "references": [r for r in (n["evidence_refs"] or "").split("|") if r],
        },
        "created_at": nv(n["created_at"]),
        "generated_by": nv(n["generated_by"]),
        "body": nv(n["body"]),
        "verified": verification is not None,
        "verified_category": nv(verification["final_category"]) if verification else "not available",
        "verified_by": nv(verification["verifier"]) if verification else "not available",
        "verified_at": nv(verification["verified_at"]) if verification else "not available",
    }


@router.get("/notices")
def list_notices(user: dict = Depends(officer("read notices")), conn=Depends(get_db)):
    records = rows(conn, """
        SELECT n.* FROM notices n JOIN domains d ON d.domain = n.domain
        ORDER BY CASE n.status WHEN 'ready' THEN 0 ELSE 1 END, n.domain""")
    return {"count": len(records), "notices": [notice_row(conn, n) for n in records]}


@router.post("/notices/{domain}/generate")
def generate_notice(domain: str, user: dict = Depends(officer("generate notice")),
                    conn=Depends(get_db)):
    exists = conn.execute("SELECT 1 FROM domains WHERE domain = ?", (domain,)).fetchone()
    if exists is None:
        raise HTTPException(status_code=404, detail="No domain with that name in the demo data.")
    verification = conn.execute(
        "SELECT * FROM verifications WHERE domain = ? AND action IN ('accept','modify') "
        "AND final_category IS NOT NULL ORDER BY verified_at DESC LIMIT 1", (domain,)).fetchone()
    if verification is None:
        raise HTTPException(
            status_code=409,
            detail="A notice cannot be generated before an officer verifies the category.")
    evidence = conn.execute("SELECT requested_url, final_url FROM evidence WHERE domain = ? "
                            "ORDER BY id DESC LIMIT 1", (domain,)).fetchone()
    url = (evidence["final_url"] if evidence and evidence["final_url"] else f"https://{domain}/")
    body = TEMPLATE.format(domain=domain, url=url,
                           category=verification["final_category"].lower(),
                           date=verification["verified_at"][:10])
    stamp = now_iso()
    existing = conn.execute("SELECT id FROM notices WHERE domain = ? ORDER BY id DESC LIMIT 1",
                            (domain,)).fetchone()
    if existing:
        conn.execute("UPDATE notices SET status = 'ready', category = ?, body = ?, created_at = ?, "
                     "generated_by = ? WHERE id = ?",
                     (verification["final_category"], body, stamp, user["name"], existing["id"]))
        notice_id = existing["id"]
    else:
        cur = conn.execute(
            "INSERT INTO notices (domain, template, category, status, body, evidence_refs, created_at,"
            " generated_by) VALUES (?, 'Section 79(3)(b)', ?, 'ready', ?, '', ?, ?)",
            (domain, verification["final_category"], body, stamp, user["name"]))
        notice_id = cur.lastrowid
    audit(conn, user["email"], user["role"], "Generated notice", domain,
          f"{verification['final_category']} · Section 79(3)(b)")
    conn.commit()
    record = conn.execute("SELECT * FROM notices WHERE id = ?", (notice_id,)).fetchone()
    return notice_row(conn, record)
