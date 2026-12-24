"""Section 79(3)(b) notices, generated only from a verified category.

Generating writes two real files into evidence/notices/: a .docx made with
python-docx and a .pdf written by app/pdf.py, which needs nothing but the
standard library (Helvetica is one of the fonts every PDF reader already has).
The paths are stored on the notices row and the download endpoint serves them
back. Nothing is fetched: the notice is built from the verified category and the
evidence already on file.
"""
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from .. import pdf
from ..config import BASE_DIR
from ..db import IST, audit, get_db, now_iso, rows
from ..security import officer
from ..serializers import nv

router = APIRouter(tags=["notices"])

NOTICE_DIR = BASE_DIR / "evidence" / "notices"

DOCX_MEDIA = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_MEDIA = "application/pdf"

TEMPLATE = ("Draft notice under Section 79(3)(b), Information Technology Act\n\n"
            "To the Designated Officer, {domain}.\n\n"
            "This office has verified that the URL {url} is being used to impersonate a government "
            "utility payment portal and to collect payments to a personal UPI identifier. A capture "
            "of the page, its final URL, the access timestamp and the SHA-256 of the stored evidence "
            "accompany this notice.\n\n"
            "You are requested to disable access to the said URL. Category: {category}. Verified by "
            "the investigating officer on {date}.")

HEADING = "NOTICE UNDER SECTION 79(3)(b), INFORMATION TECHNOLOGY ACT"


def notice_row(conn, n) -> dict:
    evidence = conn.execute("SELECT files_captured, screenshot_sha256, html_sha256 FROM evidence "
                            "WHERE domain = ? ORDER BY id DESC LIMIT 1", (n["domain"],)).fetchone()
    hashes = [h for h in (evidence["screenshot_sha256"], evidence["html_sha256"])] if evidence else []
    hashes = [h for h in hashes if h]
    verification = conn.execute(
        "SELECT action, final_category, verifier, verified_at FROM verifications "
        "WHERE domain = ? AND action IN ('accept','modify') AND final_category IS NOT NULL "
        "ORDER BY verified_at DESC LIMIT 1", (n["domain"],)).fetchone()
    docx_path = n["docx_path"] if "docx_path" in n.keys() else None
    pdf_path = n["pdf_path"] if "pdf_path" in n.keys() else None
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
        "files": {
            "docx": bool(docx_path) and (BASE_DIR / docx_path).exists(),
            "pdf": bool(pdf_path) and (BASE_DIR / pdf_path).exists(),
        },
        "verified": verification is not None,
        "verified_category": nv(verification["final_category"]) if verification else "not available",
        "verified_by": nv(verification["verifier"]) if verification else "not available",
        "verified_at": nv(verification["verified_at"]) if verification else "not available",
    }


def _particulars(domain, url, final_url, category, evidence_ref, stamp):
    return [
        ("Domain", domain),
        ("URL in the notice", url),
        ("Final URL after redirects", final_url),
        ("Category", category),
        ("Evidence reference", evidence_ref),
        ("Date", stamp),
    ]


def _write_docx(path: Path, particulars, body: str, officer_name: str, generated_at: str,
                reference: str) -> None:
    from docx import Document
    from docx.shared import Pt

    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    title = document.add_paragraph()
    run = title.add_run(HEADING)
    run.bold = True
    run.font.size = Pt(13)
    document.add_paragraph(f"Reference {reference}")
    document.add_paragraph()

    table = document.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label, value in particulars:
        cells = table.add_row().cells
        cells[0].text = label
        cells[1].text = str(value)
        for paragraph in cells[0].paragraphs:
            for line in paragraph.runs:
                line.bold = True
    document.add_paragraph()

    for paragraph in body.split("\n\n"):
        if paragraph.strip():
            document.add_paragraph(paragraph.strip())

    document.add_paragraph()
    document.add_paragraph("Issued by")
    document.add_paragraph(officer_name)
    document.add_paragraph("Cyber Crime Wing · Cyber Patrolling Workbench")
    document.add_paragraph(f"Generated {generated_at} · decision-support draft, pending officer sign-off")
    document.save(str(path))


def _write_pdf(path: Path, particulars, body: str, officer_name: str, generated_at: str,
               reference: str) -> None:
    """Write the same document as the .docx, with the standard library only."""
    document = pdf.PdfDocument(title=HEADING, author="Cyber Crime Wing",
                               subject=f"Section 79(3)(b) notice for {particulars[0][1]}",
                               footer=reference)
    document.heading(HEADING)
    document.meta(f"Reference {reference}")
    document.gap(22)
    document.table(particulars)
    document.gap(22)
    for paragraph in body.split("\n\n"):
        if paragraph.strip():
            document.paragraph(paragraph.strip())
    document.gap(17)
    document.block([
        ("Issued by", 9.5, 12, 0.27),
        (officer_name, 10.5, 15, 0.0),
        ("Cyber Crime Wing - Cyber Patrolling Workbench", 9.5, 12, 0.27),
        (f"Generated {generated_at} - decision-support draft, pending officer sign-off", 9.5, 12, 0.27),
    ])
    document.save(path)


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
    evidence = conn.execute("SELECT requested_url, final_url, screenshot_ref FROM evidence "
                            "WHERE domain = ? ORDER BY id DESC LIMIT 1", (domain,)).fetchone()
    url = (evidence["final_url"] if evidence and evidence["final_url"] else f"https://{domain}/")
    final_url = (evidence["final_url"] if evidence and evidence["final_url"] else f"https://{domain}/")
    body = TEMPLATE.format(domain=domain, url=url,
                           category=verification["final_category"].lower(),
                           date=verification["verified_at"][:10])
    stamp = now_iso()
    generated_at = datetime.now(IST).strftime("%d %B %Y, %H:%M IST")

    existing = conn.execute("SELECT * FROM notices WHERE domain = ? ORDER BY id DESC LIMIT 1",
                            (domain,)).fetchone()
    refs = [r for r in ((existing["evidence_refs"] if existing else "") or "").split("|") if r]
    if not refs and evidence and evidence["screenshot_ref"]:
        refs = [evidence["screenshot_ref"]]
    evidence_ref = "; ".join(refs) if refs else "evidence capture on file (no reference recorded)"
    reference = "CPW/NOTICE/" + domain + "/" + datetime.now(IST).strftime("%Y-%m-%d")

    NOTICE_DIR.mkdir(parents=True, exist_ok=True)
    file_stamp = datetime.now(IST).strftime("%Y%m%d-%H%M%S")
    docx_path = NOTICE_DIR / f"notice-{domain}-{file_stamp}.docx"
    pdf_path = NOTICE_DIR / f"notice-{domain}-{file_stamp}.pdf"
    particulars = _particulars(domain, url, final_url, verification["final_category"],
                               evidence_ref, generated_at)
    try:
        _write_docx(docx_path, particulars, body, user["name"], generated_at, reference)
        _write_pdf(pdf_path, particulars, body, user["name"], generated_at, reference)
    except ImportError as error:  # pragma: no cover - both are in requirements.txt
        raise HTTPException(status_code=500,
                            detail=f"{error.name} is not installed. Run: pip install -r requirements.txt")
    docx_rel = str(docx_path.relative_to(BASE_DIR))
    pdf_rel = str(pdf_path.relative_to(BASE_DIR))

    # A regeneration replaces the pair this domain had before, so the folder
    # holds one .docx and one .pdf per domain rather than one per click.
    for stale in (existing["docx_path"] if existing else None,
                  existing["pdf_path"] if existing else None):
        if stale and stale not in (docx_rel, pdf_rel):
            old_file = BASE_DIR / stale
            if old_file.exists() and NOTICE_DIR in old_file.parents:
                old_file.unlink()

    if existing:
        conn.execute("UPDATE notices SET status = 'ready', category = ?, body = ?, created_at = ?, "
                     "generated_by = ?, evidence_refs = ?, docx_path = ?, pdf_path = ? WHERE id = ?",
                     (verification["final_category"], body, stamp, user["name"], "|".join(refs),
                      docx_rel, pdf_rel, existing["id"]))
        notice_id = existing["id"]
    else:
        cur = conn.execute(
            "INSERT INTO notices (domain, template, category, status, body, evidence_refs, created_at,"
            " generated_by, docx_path, pdf_path) VALUES (?, 'Section 79(3)(b)', ?, 'ready', ?, ?, ?, ?, ?, ?)",
            (domain, verification["final_category"], body, "|".join(refs), stamp, user["name"],
             docx_rel, pdf_rel))
        notice_id = cur.lastrowid
    audit(conn, user["email"], user["role"], "Generated notice", domain,
          f"{verification['final_category']} · Section 79(3)(b) · docx + pdf written")
    conn.commit()
    record = conn.execute("SELECT * FROM notices WHERE id = ?", (notice_id,)).fetchone()
    return notice_row(conn, record)


@router.get("/notices/{domain}/download")
def download_notice(domain: str, format: str = Query("pdf", pattern="^(docx|pdf)$"),
                    user: dict = Depends(officer("download notice")), conn=Depends(get_db)):
    record = conn.execute("SELECT * FROM notices WHERE domain = ? ORDER BY id DESC LIMIT 1",
                          (domain,)).fetchone()
    if record is None:
        raise HTTPException(status_code=404,
                            detail="No notice has been generated for that domain yet.")
    stored = record["docx_path" if format == "docx" else "pdf_path"]
    if not stored:
        raise HTTPException(status_code=404,
                            detail=f"The {format.upper()} has not been written yet. Generate the notice first.")
    path = BASE_DIR / stored
    if not path.exists():
        raise HTTPException(status_code=404,
                            detail=f"The {format.upper()} file is missing on disk. Generate the notice again.")
    audit(conn, user["email"], user["role"], "Downloaded notice", domain,
          f"{format} · {path.name}")
    conn.commit()
    media = DOCX_MEDIA if format == "docx" else PDF_MEDIA
    return FileResponse(str(path), media_type=media, filename=path.name)
