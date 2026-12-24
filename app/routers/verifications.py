"""Human verification of a classification. Only an officer can decide."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..db import audit, get_db, now_iso, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["verifications"])

ACTIONS = ("accept", "reject", "modify", "further_examination", "benign", "false_positive")
STATUS = {"accept": "accepted", "reject": "rejected", "modify": "modified",
          "further_examination": "further_examination", "benign": "benign",
          "false_positive": "false_positive"}


class VerificationIn(BaseModel):
    domain: str
    action: str
    classification_id: int | None = None
    final_category: str | None = None
    note: str | None = None


@router.post("/verifications", status_code=201)
def create_verification(body: VerificationIn, user: dict = Depends(officer("verify classification")),
                        conn=Depends(get_db)):
    action = (body.action or "").strip().lower()
    if action not in ACTIONS:
        raise HTTPException(status_code=422,
                            detail="action must be one of: " + ", ".join(ACTIONS))
    domain = conn.execute("SELECT domain FROM domains WHERE domain = ?", (body.domain,)).fetchone()
    if domain is None:
        raise HTTPException(status_code=404, detail="No domain with that name in the demo data.")
    if action == "modify" and not (body.final_category or "").strip():
        raise HTTPException(status_code=422,
                            detail="modify needs the final_category the officer settled on.")

    if body.classification_id is not None:
        classification = conn.execute(
            "SELECT * FROM classifications WHERE id = ? AND domain = ?",
            (body.classification_id, body.domain)).fetchone()
    else:
        classification = conn.execute(
            "SELECT * FROM classifications WHERE domain = ? ORDER BY rank LIMIT 1",
            (body.domain,)).fetchone()
    if classification is None:
        raise HTTPException(status_code=404, detail="No classification on file for that domain.")

    final_category = (body.final_category or "").strip() or (
        classification["category"] if action in ("accept", "reject", "benign", "false_positive") else None)
    stamp = now_iso()
    cur = conn.execute(
        "INSERT INTO verifications (domain, action, classification_id, final_category, verifier,"
        " verified_at, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (body.domain, action, classification["id"], final_category, user["name"], stamp,
         (body.note or "").strip() or None))
    conn.execute("UPDATE classifications SET status = ?, decided_by = ?, decided_at = ? WHERE id = ?",
                 (STATUS[action], user["name"], stamp, classification["id"]))
    audit(conn, user["email"], user["role"], "Verified classification", body.domain,
          f"{action} · {final_category or classification['category']}")
    conn.commit()
    verification = conn.execute("SELECT * FROM verifications WHERE id = ?",
                                (cur.lastrowid,)).fetchone()
    updated = rows(conn, "SELECT id, category, confidence, rank, status, decided_by, decided_at "
                         "FROM classifications WHERE domain = ? ORDER BY rank", (body.domain,))
    return {
        "verification": {
            "id": verification["id"],
            "domain": verification["domain"],
            "action": verification["action"],
            "final_category": nv(verification["final_category"]),
            "verifier": verification["verifier"],
            "verified_at": verification["verified_at"],
            "note": nv(verification["note"]),
        },
        "classification": updated[0] if updated else None,
        "classifications": updated,
    }
