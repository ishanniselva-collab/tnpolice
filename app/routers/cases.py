"""Correlated cases: complaints that share a payment identifier or infrastructure.

Reads are officer-only. Creating, merging and splitting a case is officer-only
too, and every write appends an audit_log row.
"""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..db import audit, get_db, now_iso, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["cases"])

RISK_LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")


class CaseIn(BaseModel):
    shared_key: str
    key_type: str
    risk_level: str = "MEDIUM"
    note: str | None = None
    complaint_ids: list[str] | None = None


class MergeIn(BaseModel):
    case_id: str


class SplitIn(BaseModel):
    complaint_id: str
    shared_key: str | None = None
    key_type: str | None = None
    risk_level: str | None = None


def next_case_id(conn) -> str:
    """CASE-YYYY-NNNN, one above the highest number already used for the year."""
    year = now_iso()[:4]
    taken = [r["id"] for r in rows(conn, "SELECT id FROM cases")]
    numbers = []
    for case_id in taken:
        match = re.search(r"(\d+)$", case_id or "")
        if match:
            numbers.append(int(match.group(1)))
    return f"CASE-{year}-{max(numbers, default=0) + 1:04d}"


def case_detail(conn, case_id: str):
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if case is None:
        return None
    members = rows(conn, """
        SELECT c.*, (SELECT COUNT(*) FROM indicators i WHERE i.complaint_id = c.id)
               AS indicator_count
        FROM case_members m JOIN complaints c ON c.id = m.complaint_id
        WHERE m.case_id = ? ORDER BY c.received_date, c.id""", (case_id,))
    domains = sorted({m["domain"] for m in members if m["domain"]})
    indicators = rows(conn, """
        SELECT i.type, i.normalised_value, i.extraction_method,
               COUNT(*) AS occurrences, ROUND(MAX(i.confidence), 2) AS confidence
        FROM case_members m JOIN indicators i ON i.complaint_id = m.complaint_id
        WHERE m.case_id = ?
        GROUP BY i.type, i.normalised_value
        ORDER BY occurrences DESC, i.type""", (case_id,))
    for m in members:
        m["suspect"] = nv(m["suspect"])
        m["domain"] = nv(m["domain"])
    return {
        "id": case["id"],
        "shared_key": case["shared_key"],
        "key_type": case["key_type"],
        "risk_level": case["risk_level"],
        "note": nv(case["note"]),
        "opened_at": case["opened_at"],
        "opened_by": nv(case["opened_by"]),
        "complaint_count": len(members),
        "indicator_count": sum(i["occurrences"] for i in indicators),
        "distinct_indicator_count": len(indicators),
        "domains": domains,
        "members": members,
        "combined_indicators": indicators,
    }


def require_case(conn, case_id: str) -> dict:
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if case is None:
        raise HTTPException(status_code=404, detail="No case with that id.")
    return dict(case)


def clean_risk(risk_level: str | None, default: str = "MEDIUM") -> str:
    value = (risk_level or default or "").strip().upper()
    if value not in RISK_LEVELS:
        raise HTTPException(status_code=422,
                            detail="risk_level must be one of: " + ", ".join(RISK_LEVELS))
    return value


@router.get("/cases")
def list_cases(user: dict = Depends(officer("read cases")), conn=Depends(get_db)):
    records = rows(conn, """
        SELECT k.*,
          (SELECT COUNT(*) FROM case_members m WHERE m.case_id = k.id) AS complaint_count,
          (SELECT COUNT(*)
             FROM case_members m JOIN indicators i ON i.complaint_id = m.complaint_id
            WHERE m.case_id = k.id) AS indicator_count,
          (SELECT COUNT(DISTINCT i.type || '|' || i.normalised_value)
             FROM case_members m JOIN indicators i ON i.complaint_id = m.complaint_id
            WHERE m.case_id = k.id) AS distinct_indicator_count,
          (SELECT MAX(c.received_date)
             FROM case_members m JOIN complaints c ON c.id = m.complaint_id
            WHERE m.case_id = k.id) AS last_complaint
        FROM cases k ORDER BY k.opened_at DESC, k.id""")
    for r in records:
        r["note"] = nv(r["note"])
        r["opened_by"] = nv(r["opened_by"])
    return {"count": len(records), "cases": records}


@router.get("/cases/{case_id}")
def get_case(case_id: str, user: dict = Depends(officer("read cases")), conn=Depends(get_db)):
    detail = case_detail(conn, case_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="No case with that id.")
    return detail


@router.post("/cases", status_code=201)
def create_case(body: CaseIn, user: dict = Depends(officer("create case")),
                conn=Depends(get_db)):
    shared_key = (body.shared_key or "").strip()
    key_type = (body.key_type or "").strip()
    if not shared_key:
        raise HTTPException(status_code=422, detail="A case needs the shared key it groups on.")
    if not key_type:
        raise HTTPException(status_code=422, detail="A case needs a key type.")
    risk_level = clean_risk(body.risk_level)

    wanted = []
    for complaint_id in body.complaint_ids or []:
        complaint_id = (complaint_id or "").strip()
        if complaint_id and complaint_id not in wanted:
            wanted.append(complaint_id)
    for complaint_id in wanted:
        exists = conn.execute("SELECT 1 FROM complaints WHERE id = ?", (complaint_id,)).fetchone()
        if exists is None:
            raise HTTPException(status_code=404,
                                detail=f"No complaint with the id {complaint_id}.")

    case_id = next_case_id(conn)
    stamp = now_iso()
    conn.execute(
        "INSERT INTO cases (id, shared_key, key_type, risk_level, note, opened_at, opened_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (case_id, shared_key, key_type, risk_level, (body.note or "").strip() or None, stamp,
         user["name"]))
    for complaint_id in wanted:
        conn.execute("INSERT OR IGNORE INTO case_members (case_id, complaint_id, added_at) "
                     "VALUES (?, ?, ?)", (case_id, complaint_id, stamp))
    audit(conn, user["email"], user["role"], "Opened case", case_id,
          f"{shared_key} · {key_type} · {len(wanted)} complaints")
    conn.commit()
    return case_detail(conn, case_id)


@router.post("/cases/{case_id}/merge")
def merge_case(case_id: str, body: MergeIn, user: dict = Depends(officer("merge case")),
               conn=Depends(get_db)):
    target = require_case(conn, case_id)
    source_id = (body.case_id or "").strip()
    if not source_id:
        raise HTTPException(status_code=422, detail="merge needs the case_id to merge in.")
    if source_id == case_id:
        raise HTTPException(status_code=422, detail="A case cannot be merged into itself.")
    require_case(conn, source_id)
    stamp = now_iso()
    moved = conn.execute("SELECT COUNT(*) FROM case_members WHERE case_id = ?",
                         (source_id,)).fetchone()[0]
    conn.execute(
        "INSERT OR IGNORE INTO case_members (case_id, complaint_id, added_at) "
        "SELECT ?, complaint_id, ? FROM case_members WHERE case_id = ?",
        (case_id, stamp, source_id))
    conn.execute("DELETE FROM case_members WHERE case_id = ?", (source_id,))
    conn.execute("DELETE FROM cases WHERE id = ?", (source_id,))
    audit(conn, user["email"], user["role"], "Merged case", case_id,
          f"{source_id} merged in · {moved} complaints moved")
    conn.commit()
    return {"case": case_detail(conn, case_id), "merged_case_id": source_id, "moved": moved,
            "target_shared_key": target["shared_key"]}


@router.post("/cases/{case_id}/split")
def split_case(case_id: str, body: SplitIn, user: dict = Depends(officer("split case")),
               conn=Depends(get_db)):
    source = require_case(conn, case_id)
    complaint_id = (body.complaint_id or "").strip()
    if not complaint_id:
        raise HTTPException(status_code=422, detail="split needs the complaint_id to move out.")
    member = conn.execute("SELECT 1 FROM case_members WHERE case_id = ? AND complaint_id = ?",
                          (case_id, complaint_id)).fetchone()
    if member is None:
        raise HTTPException(status_code=404,
                            detail=f"{complaint_id} is not a member of {case_id}.")
    remaining = conn.execute("SELECT COUNT(*) FROM case_members WHERE case_id = ?",
                             (case_id,)).fetchone()[0]
    if remaining < 2:
        raise HTTPException(
            status_code=409,
            detail="That is the only complaint in the case. Merging it elsewhere or leaving it "
                   "in this case is the only option.")

    complaint = conn.execute("SELECT domain FROM complaints WHERE id = ?",
                             (complaint_id,)).fetchone()
    domain = complaint["domain"] if complaint else None
    shared_key = (body.shared_key or "").strip() or (domain or complaint_id)
    key_type = (body.key_type or "").strip() or ("Domain" if domain else "Complaint")
    risk_level = clean_risk(body.risk_level, source["risk_level"])

    new_id = next_case_id(conn)
    stamp = now_iso()
    conn.execute(
        "INSERT INTO cases (id, shared_key, key_type, risk_level, note, opened_at, opened_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (new_id, shared_key, key_type, risk_level,
         f"Split out of {case_id}", stamp, user["name"]))
    conn.execute("DELETE FROM case_members WHERE case_id = ? AND complaint_id = ?",
                 (case_id, complaint_id))
    conn.execute("INSERT OR IGNORE INTO case_members (case_id, complaint_id, added_at) "
                 "VALUES (?, ?, ?)", (new_id, complaint_id, stamp))
    audit(conn, user["email"], user["role"], "Split case", case_id,
          f"{complaint_id} moved to {new_id}")
    conn.commit()
    return {"case": case_detail(conn, new_id), "source": case_detail(conn, case_id)}
