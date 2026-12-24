"""Correlated cases: complaints that share a payment identifier or infrastructure."""
from fastapi import APIRouter, Depends, HTTPException

from ..db import get_db, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["cases"])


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
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if case is None:
        raise HTTPException(status_code=404, detail="No case with that id.")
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
