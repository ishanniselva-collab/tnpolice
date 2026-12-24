"""Stage 2: parse an uploaded CSV or XLSX into complaints.

The officer sends the file twice: once with dry_run=1 to see the sheets, the
headers and the first rows, then again with the column mapping to write the
rows. Nothing leaves the machine, and every write is audited.
"""
import csv
import hashlib
import io
import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from ..db import audit, get_db, now_iso, rows
from ..security import officer

router = APIRouter(tags=["upload"])

MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 2000
PREVIEW_ROWS = 8
DEFAULT_CATEGORY = "Online financial fraud"
DEFAULT_DISTRICT = "Chennai"
STATUS = "New"

# Same patterns seed.py uses for the pattern pass, so an uploaded row carries
# the indicators the complaint screen expects.
PHONE_RE = re.compile(r"\+91[\s-]?\d{5}[\s-]?\d{5}")
UPI_RE = re.compile(r"\b[a-z0-9][a-z0-9._-]{2,}@[a-z][a-z0-9]{2,}\b")
TELEGRAM_RE = re.compile(r"(?<![\w.])@[A-Za-z][A-Za-z0-9_]{3,}\b")
# A domain in the text, but not the right-hand side of a UPI id or an email.
DOMAIN_RE = re.compile(r"(?<![\w@.-])((?:[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\.)+[a-z]{2,})(?![\w@-])", re.I)

TEXT_HEADERS = ("crime additional information", "crime_info", "complaint", "complaint text",
                "description", "text", "details", "grievance")
SUSPECT_HEADERS = ("suspect", "suspect details", "suspect_details", "accused")
DISTRICT_HEADERS = ("district", "district name")
DATE_HEADERS = ("received date", "received_date", "date", "complaint date")


def _clean(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _cell(row_values, index):
    if index is None or index >= len(row_values):
        return ""
    return _clean(row_values[index])


def _read_csv(data: bytes):
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise HTTPException(status_code=400, detail="The file is not readable as text.")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    return [list(r) for r in reader]


def _read_xlsx(data: bytes, sheet: str | None):
    try:
        from openpyxl import load_workbook
    except ImportError:  # pragma: no cover - the dependency is in requirements.txt
        raise HTTPException(status_code=500,
                            detail="openpyxl is not installed. Run: pip install -r requirements.txt")
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise HTTPException(status_code=400, detail="That file is not a readable XLSX workbook.")
    names = list(workbook.sheetnames)
    chosen = sheet or names[0]
    if chosen not in names:
        raise HTTPException(status_code=400,
                            detail=f"No sheet named {chosen}. Sheets in this file: {', '.join(names)}")
    table = [[_clean(v) for v in row] for row in workbook[chosen].iter_rows(values_only=True)]
    workbook.close()
    return names, chosen, table


def _table(kind: str, data: bytes, sheet: str | None):
    if kind == "csv":
        return ["csv"], "csv", _read_csv(data)
    return _read_xlsx(data, sheet)


def _split_header(table):
    """First non-empty row is the header; the rest are data rows."""
    header_index = None
    for index, row_values in enumerate(table):
        if any(cell for cell in row_values):
            header_index = index
            break
    if header_index is None:
        raise HTTPException(status_code=400, detail="The file has no rows.")
    headers = [_clean(h) for h in table[header_index]]
    while headers and not headers[-1]:
        headers.pop()
    seen = {}
    unique = []
    for index, name in enumerate(headers):
        label = name or f"column {index + 1}"
        if label in seen:
            seen[label] += 1
            label = f"{label} ({seen[label]})"
        else:
            seen[label] = 1
        unique.append(label)
    body = []
    for row_values in table[header_index + 1:]:
        if any(cell for cell in row_values):
            body.append([_cell(row_values, i) for i in range(len(unique))])
    return unique, body


def _index_of(headers, name):
    if not name:
        return None
    for index, header in enumerate(headers):
        if header == name:
            return index
    lowered = name.strip().lower()
    for index, header in enumerate(headers):
        if header.strip().lower() == lowered:
            return index
    return None


def _suggest(headers):
    def pick(candidates):
        for candidate in candidates:
            for header in headers:
                if header.strip().lower() == candidate:
                    return header
        for candidate in candidates:
            for header in headers:
                if candidate in header.strip().lower():
                    return header
        return ""

    return {
        "text_column": pick(TEXT_HEADERS),
        "suspect_column": pick(SUSPECT_HEADERS),
        "district_column": pick(DISTRICT_HEADERS),
        "date_column": pick(DATE_HEADERS),
    }


def _next_complaint_id(conn, received_date: str) -> str:
    day = received_date.replace("-", "")[4:8]
    prefix = f"NCRP/{received_date[:4]}/{day}/"
    existing = rows(conn, "SELECT id FROM complaints WHERE id LIKE ?", (prefix + "%",))
    highest = 88000
    for record in existing:
        tail = record["id"][len(prefix):]
        if tail.isdigit():
            highest = max(highest, int(tail))
    return f"{prefix}{highest + 1}"


def _indicators(text: str, suspect: str, domain: str):
    found = []

    def add(kind, raw, normalised, method, confidence):
        if any(i["type"] == kind and i["normalised_value"] == normalised for i in found):
            return
        found.append({"type": kind, "raw_value": raw, "normalised_value": normalised,
                      "extraction_method": method, "confidence": confidence})

    if domain:
        add("Domain", domain, domain.lower(), "pattern", 0.98)
    phone = PHONE_RE.search(suspect or "")
    if phone:
        add("Phone", phone.group(0).strip(), "+" + re.sub(r"\D", "", phone.group(0)), "pattern", 0.95)
    for match in UPI_RE.findall(text or ""):
        add("UPI ID", match, match.lower(), "pattern", 0.97)
    for handle in TELEGRAM_RE.findall(text or ""):
        if not handle.lower().endswith((".in", ".com")):
            add("Telegram handle", handle, handle.lower(), "pattern", 0.90)
    return found


@router.post("/upload")
async def upload(file: UploadFile = File(...),
                 sheet: str | None = Form(None),
                 text_column: str | None = Form(None),
                 suspect_column: str | None = Form(None),
                 district_column: str | None = Form(None),
                 date_column: str | None = Form(None),
                 category: str = Form(DEFAULT_CATEGORY),
                 default_district: str = Form(DEFAULT_DISTRICT),
                 dry_run: str = Form("0"),
                 user: dict = Depends(officer("upload complaints")),
                 conn=Depends(get_db)):
    name = (file.filename or "upload").strip()
    suffix = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if suffix not in ("csv", "xlsx"):
        raise HTTPException(status_code=400,
                            detail="Upload a .csv or .xlsx file. Other formats are not parsed.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty.")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=400,
                            detail="The file is larger than 8 MB. Split it and upload the parts.")
    kind = "csv" if suffix == "csv" else "xlsx"
    sheets, chosen, table = _table(kind, data, sheet)
    headers, body = _split_header(table)
    if not headers:
        raise HTTPException(status_code=400, detail="The file has no header row.")
    digest = hashlib.sha256(data).hexdigest()

    if str(dry_run).lower() in ("1", "true", "yes", "on"):
        audit(conn, user["email"], user["role"], "Parsed file", name,
              f"{len(body)} rows · {kind} · sheet {chosen} · preview only")
        conn.commit()
        return {
            "mode": "preview",
            "file": name,
            "kind": kind,
            "sha256": digest,
            "sheets": sheets,
            "sheet": chosen,
            "headers": headers,
            "row_count": len(body),
            "preview": body[:PREVIEW_ROWS],
            "suggested": _suggest(headers),
        }

    text_index = _index_of(headers, text_column)
    if text_index is None:
        raise HTTPException(status_code=400,
                            detail="Pick the column that holds the complaint text.")
    suspect_index = _index_of(headers, suspect_column)
    district_index = _index_of(headers, district_column)
    date_index = _index_of(headers, date_column)

    if len(body) > MAX_ROWS:
        raise HTTPException(status_code=400,
                            detail=f"That file has {len(body)} rows. The limit is {MAX_ROWS} per upload.")

    stamp = now_iso()
    today = datetime.now().date().isoformat()
    created, skipped, indicators_written, warnings = [], [], 0, []
    for line_number, row_values in enumerate(body, start=2):
        text = _cell(row_values, text_index)
        if not text:
            skipped.append({"row": line_number, "reason": "no complaint text"})
            continue
        suspect = _cell(row_values, suspect_index)
        district = _cell(row_values, district_index) or default_district or DEFAULT_DISTRICT
        received = _cell(row_values, date_index) or today
        match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", received)
        if match:
            received = match.group(0)
        elif re.match(r"^\d{1,2}[/-]\d{1,2}[/-]\d{4}$", received):
            parts = re.split(r"[/-]", received)
            received = f"{parts[2]}-{int(parts[1]):02d}-{int(parts[0]):02d}"
        else:
            if received != today:
                warnings.append(f"row {line_number}: date {received!r} not recognised, used today")
            received = today
        found_domain = next((m.group(1).lower().removeprefix("www.") for m in DOMAIN_RE.finditer(text)
                             if not m.group(1).lower().endswith((".png", ".jpg", ".jpeg", ".pdf"))), "")
        complaint_id = _next_complaint_id(conn, received)
        conn.execute(
            "INSERT INTO complaints (id, received_date, district, category, crime_info, suspect,"
            " status, domain, source_file, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (complaint_id, received, district, category or DEFAULT_CATEGORY, text, suspect or None,
             STATUS, found_domain or None, name, stamp))
        for ind in _indicators(text, suspect, found_domain):
            conn.execute(
                "INSERT INTO indicators (complaint_id, type, raw_value, normalised_value,"
                " extraction_method, confidence, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (complaint_id, ind["type"], ind["raw_value"], ind["normalised_value"],
                 ind["extraction_method"], ind["confidence"], stamp))
            indicators_written += 1
        created.append(complaint_id)

    if not created:
        conn.rollback()
        raise HTTPException(status_code=400,
                            detail="No row had complaint text in the mapped column. Nothing was written.")

    audit(conn, user["email"], user["role"], "Imported complaints", name,
          f"{len(created)} rows from {kind} · sheet {chosen} · {indicators_written} indicators")
    conn.commit()
    return {
        "mode": "commit",
        "file": name,
        "kind": kind,
        "sha256": digest,
        "sheet": chosen,
        "inserted": len(created),
        "skipped": len(skipped),
        "skipped_rows": skipped[:20],
        "warnings": warnings[:20],
        "ids": created,
        "indicator_count": indicators_written,
        "source_file": name,
    }
