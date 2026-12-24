"""The audit log. Append-only: the API only ever reads it, and SQLite triggers
refuse UPDATE and DELETE."""
import csv
import io

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse

from ..db import audit, get_db, rows
from ..security import admin, require_role

router = APIRouter(tags=["audit"])

both_roles = require_role("officer", "admin", action="read audit log")


@router.get("/audit")
def list_audit(limit: int = Query(200, ge=1, le=2000), action: str | None = None,
               actor: str | None = None, user: dict = Depends(both_roles),
               conn=Depends(get_db)):
    sql = "SELECT id, ts, actor, role, action, entity, detail, outcome FROM audit_log"
    clauses, params = [], []
    if action:
        clauses.append("action = ?")
        params.append(action)
    if actor:
        clauses.append("actor = ?")
        params.append(actor)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    records = rows(conn, sql, tuple(params))
    return {"count": len(records), "audit": records, "append_only": True}


@router.get("/audit/export")
def export_audit(user: dict = Depends(admin("export audit log")), conn=Depends(get_db)):
    records = rows(conn, "SELECT id, ts, actor, role, action, entity, detail, outcome "
                         "FROM audit_log ORDER BY id")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "ts", "actor", "role", "action", "entity", "detail", "outcome"])
    for r in records:
        writer.writerow([r["id"], r["ts"], r["actor"], r["role"], r["action"], r["entity"],
                         r["detail"], r["outcome"]])
    audit(conn, user["email"], user["role"], "Exported audit log", "audit_log",
          f"{len(records)} rows")
    conn.commit()
    return PlainTextResponse(
        buffer.getvalue(), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_log.csv"})
