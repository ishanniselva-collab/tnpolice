"""Complaints and their extracted indicators (officer only)."""
from fastapi import APIRouter, Depends, HTTPException, Query

from ..db import get_db, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["complaints"])


def complaint_row(conn, record) -> dict:
    case = conn.execute(
        "SELECT case_id FROM case_members WHERE complaint_id = ? ORDER BY added_at LIMIT 1",
        (record["id"],)).fetchone()
    return {
        "id": record["id"],
        "received_date": record["received_date"],
        "district": record["district"],
        "category": record["category"],
        "crime_info": record["crime_info"],
        "suspect": nv(record["suspect"]),
        "status": record["status"],
        "domain": nv(record["domain"]),
        "indicator_count": record["indicator_count"],
        "case_id": case["case_id"] if case else "not available",
    }


@router.get("/complaints")
def list_complaints(district: str | None = None, category: str | None = None,
                    status: str | None = None, q: str | None = None,
                    limit: int = Query(200, ge=1, le=500),
                    user: dict = Depends(officer("read complaints")),
                    conn=Depends(get_db)):
    sql = ("SELECT c.*, (SELECT COUNT(*) FROM indicators i WHERE i.complaint_id = c.id) "
           "AS indicator_count FROM complaints c")
    clauses, params = [], []
    if district:
        clauses.append("c.district = ?")
        params.append(district)
    if category:
        clauses.append("c.category = ?")
        params.append(category)
    if status:
        clauses.append("c.status = ?")
        params.append(status)
    if q:
        clauses.append("(c.crime_info LIKE ? OR c.id LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY c.received_date DESC, c.id LIMIT ?"
    params.append(limit)
    records = rows(conn, sql, tuple(params))
    return {"count": len(records), "complaints": [complaint_row(conn, r) for r in records]}


@router.get("/complaints/{complaint_id:path}")
def get_complaint(complaint_id: str, user: dict = Depends(officer("read complaints")),
                  conn=Depends(get_db)):
    record = conn.execute(
        "SELECT c.*, (SELECT COUNT(*) FROM indicators i WHERE i.complaint_id = c.id) "
        "AS indicator_count FROM complaints c WHERE c.id = ?", (complaint_id,)).fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="No complaint with that id.")
    indicators = rows(
        conn,
        "SELECT id, type, raw_value, normalised_value, extraction_method, confidence "
        "FROM indicators WHERE complaint_id = ? ORDER BY confidence DESC, id",
        (complaint_id,))
    for ind in indicators:
        ind["raw_value"] = nv(ind["raw_value"])
        ind["normalised_value"] = nv(ind["normalised_value"])
    body = complaint_row(conn, record)
    body["indicators"] = indicators
    body["extraction_methods"] = {
        "pattern": sum(1 for i in indicators if i["extraction_method"] == "pattern"),
        "nlp": sum(1 for i in indicators if i["extraction_method"] == "nlp"),
        "llm": sum(1 for i in indicators if i["extraction_method"] == "llm"),
    }
    return body
