"""CSV and XLSX exports of the tables an officer takes out of the workbench.

Every export is written from the same queries the screens read, so the file and
the screen agree. Each download is appended to the audit log.
"""
import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from ..db import audit, get_db, now_iso, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["export"])

officer_only = officer("export data")

CASES_SQL = """
    SELECT k.id, k.shared_key, k.key_type, k.risk_level, k.opened_at, k.opened_by, k.note,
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
    FROM cases k ORDER BY k.opened_at DESC, k.id"""

DOMAINS_SQL = """
    SELECT d.domain, d.status, d.registered_on, d.resolved_ip, d.nameserver, d.asn, d.hosting,
           d.certificate, d.first_seen, d.last_seen,
           s.red_flag_count, s.applicable_criteria, s.risk_percentage, s.risk_level,
           (SELECT m.case_id FROM case_members m JOIN complaints c
              ON c.id = m.complaint_id WHERE c.domain = d.domain
            ORDER BY m.added_at LIMIT 1) AS case_id
    FROM domains d LEFT JOIN scores s ON s.domain = d.domain
    ORDER BY d.rowid"""

ALERTS_SQL = """
    SELECT id, domain, field, was, now, at, acknowledged
    FROM alerts ORDER BY at DESC, id DESC"""

SHEETS = {
    "cases": (CASES_SQL, [
        ("Case", "id"), ("Shared key", "shared_key"), ("Key type", "key_type"),
        ("Risk level", "risk_level"), ("Complaints", "complaint_count"),
        ("Combined indicators", "indicator_count"), ("Distinct indicators", "distinct_indicator_count"),
        ("Last complaint", "last_complaint"), ("Opened at", "opened_at"), ("Opened by", "opened_by"),
        ("Note", "note"),
    ]),
    "domains": (DOMAINS_SQL, [
        ("Domain", "domain"), ("Status", "status"), ("Registered on", "registered_on"),
        ("Resolved IP", "resolved_ip"), ("Nameserver", "nameserver"), ("ASN", "asn"),
        ("Hosting", "hosting"), ("Certificate", "certificate"), ("First seen", "first_seen"),
        ("Last seen", "last_seen"), ("Red flags fired", "red_flag_count"),
        ("Applicable criteria", "applicable_criteria"), ("Risk percentage", "risk_percentage"),
        ("Risk level", "risk_level"), ("Case", "case_id"),
    ]),
    "alerts": (ALERTS_SQL, [
        ("ID", "id"), ("Domain", "domain"), ("Field", "field"), ("Was", "was"), ("Now", "now"),
        ("At", "at"), ("Acknowledged", "acknowledged"),
    ]),
}


def _table(conn, kind: str):
    sql, columns = SHEETS[kind]
    records = rows(conn, sql)
    headers = [title for title, _ in columns]
    body = []
    for record in records:
        line = []
        for _, key in columns:
            value = record.get(key)
            if isinstance(value, bool):
                value = "yes" if value else "no"
            elif key in ("opened_by", "note", "case_id", "hosting", "registered_on",
                         "resolved_ip", "nameserver", "was", "now"):
                value = nv(value)
            line.append("" if value is None else value)
        body.append(line)
    return headers, body


def _csv(headers, body) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(body)
    return buffer.getvalue().encode("utf-8")


def _xlsx(kind: str, headers, body) -> bytes:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:  # pragma: no cover - the dependency is in requirements.txt
        raise HTTPException(
            status_code=500,
            detail="openpyxl is not installed. Run: pip install -r requirements.txt")
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = kind
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for line in body:
        sheet.append(line)
    for index, title in enumerate(headers, start=1):
        width = max([len(str(title))] + [len(str(line[index - 1])) for line in body] or [10])
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = min(width + 2, 60)
    stream = io.BytesIO()
    workbook.save(stream)
    return stream.getvalue()


@router.get("/export/{kind}")
def export_table(kind: str, format: str = Query("csv", pattern="^(csv|xlsx)$"),
                 user: dict = Depends(officer_only), conn=Depends(get_db)):
    if kind not in SHEETS:
        raise HTTPException(status_code=404,
                            detail="Export one of: " + ", ".join(sorted(SHEETS)))
    headers, body = _table(conn, kind)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    if format == "xlsx":
        content = _xlsx(kind, headers, body)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = _csv(headers, body)
        media = "text/csv; charset=utf-8"
    filename = f"{kind}-{stamp}.{format}"
    audit(conn, user["email"], user["role"], "Exported data", kind,
          f"{len(body)} rows · {format}")
    conn.commit()
    return Response(content=content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
