"""Scheduled re-checks and the alerts they raised."""
from fastapi import APIRouter, Depends

from ..db import get_db, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["monitoring"])


@router.get("/monitoring")
def monitoring(user: dict = Depends(officer("read monitoring")), conn=Depends(get_db)):
    runs = rows(conn, """
        SELECT domain, last_check, next_check, changed_fields, alert, checked_by
        FROM monitoring_runs ORDER BY last_check DESC, domain""")
    for r in runs:
        r["last_check"] = nv(r["last_check"])
        r["next_check"] = nv(r["next_check"])
        r["changed_fields"] = [c.strip() for c in (r["changed_fields"] or "").split(",") if c.strip()]
        r["alert"] = bool(r["alert"])
        r["checked_by"] = nv(r["checked_by"])
    return {"count": len(runs), "runs": runs}


@router.get("/alerts")
def alerts(user: dict = Depends(officer("read alerts")), conn=Depends(get_db)):
    records = rows(conn, "SELECT id, domain, field, was, now, at, acknowledged FROM alerts "
                         "ORDER BY at DESC, id DESC")
    for a in records:
        a["was"] = nv(a["was"])
        a["now"] = nv(a["now"])
        a["acknowledged"] = bool(a["acknowledged"])
    return {"count": len(records), "alerts": records}
