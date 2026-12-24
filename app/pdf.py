"""Write a PDF file with nothing but the standard library.

A PDF is a small text format: a header, a handful of numbered objects, a table
of byte offsets and a trailer. This module writes that structure directly for
the one thing the workbench needs, a text document on A4 with Helvetica, so the
backend has no compiled dependency for its notices. Only the base-14 Helvetica
faces are used, so no font file is embedded and no font program is needed.

The document is built as a list of blocks (heading, meta line, key/value table,
paragraph, signature lines). save() lays them out, breaks the page when the
flow reaches the bottom margin and writes one content stream per page.
"""
from pathlib import Path

A4 = (595.276, 841.890)
# top, right, bottom, left, in points (20 mm sides, 18 mm top and bottom)
DEFAULT_MARGIN = (51.02, 56.69, 51.02, 56.69)

# Helvetica and Helvetica-Bold advance widths, in 1/1000 em, for the printable
# ASCII range. These are the standard Adobe values for the base-14 faces.
_WIDTHS = {
    "F1": (278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
           556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
           1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
           667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
           333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
           556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584),
    "F2": (278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
           556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
           975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
           667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
           333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
           611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584),
}

# Characters Helvetica has no glyph for in WinAnsiEncoding, and the plain ASCII
# they are written as. Everything else outside Latin-1 is dropped.
_REPLACE = {
    "\u2014": "-", "\u2013": "-", "\u2012": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201a": ",", "\u201b": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"',
    "\u2026": "...", "\u00b7": "-", "\u2022": "-", "\u00a0": " ",
    "\u20b9": "Rs ", "\u2192": "->", "\u2190": "<-", "\u2264": "<=", "\u2265": ">=",
    "\u00ad": "", "\u200b": "", "\u200c": "", "\u200d": "", "\ufeff": "",
}


def _sanitize(text) -> str:
    """Return text as characters the built-in fonts can draw."""
    out = []
    for char in str(text):
        if char in _REPLACE:
            out.append(_REPLACE[char])
            continue
        try:
            char.encode("cp1252")
        except UnicodeEncodeError:
            continue
        out.append(char)
    return "".join(out)


def _escape(text: str) -> bytes:
    """Escape a string for a PDF literal and encode it as WinAnsi bytes."""
    body = text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    return body.encode("cp1252", "replace")


def width_of(text: str, font: str, size: float) -> float:
    """Advance width of text in points."""
    table = _WIDTHS[font]
    total = 0
    for char in text:
        code = ord(char)
        total += table[code - 32] if 32 <= code <= 126 else 556
    return total * size / 1000.0


def _chop(word: str, font: str, size: float, limit: float) -> list:
    """Split a word that is wider than one line into pieces that fit."""
    pieces = []
    current = ""
    for char in word:
        if current and width_of(current + char, font, size) > limit:
            pieces.append(current)
            current = char
        else:
            current += char
    if current:
        pieces.append(current)
    return pieces


def wrap(text: str, font: str, size: float, limit: float) -> list:
    """Break text into lines no wider than limit points."""
    lines = []
    for block in str(text).split("\n"):
        words = []
        for word in block.split(" "):
            # A URL or a file path with no spaces still has to stay inside the
            # margin, so it is broken across lines like any other text.
            words.extend(_chop(word, font, size, limit) if width_of(word, font, size) > limit
                         else [word])
        current = ""
        for word in words:
            candidate = word if not current else current + " " + word
            if width_of(candidate, font, size) <= limit or not current:
                current = candidate
                continue
            lines.append(current)
            current = word
        lines.append(current)
    return lines or [""]


class _Page:
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height
        self.parts = []

    def text(self, x: float, top: float, text: str, font: str, size: float,
             gray: float = 0.0) -> None:
        y = self.height - top
        self.parts.append(b"BT /%s %.3f Tf %.3f %.3f %.3f rg 1 0 0 1 %.2f %.2f Tm (%s) Tj ET"
                          % (font.encode("ascii"), size, gray, gray, gray, x, y, _escape(text)))

    def rule(self, x1: float, top1: float, x2: float, top2: float,
             gray: float = 0.6, weight: float = 0.4) -> None:
        self.parts.append(b"%.3f %.3f %.3f RG %.2f w %.2f %.2f m %.2f %.2f l S"
                          % (gray, gray, gray, weight, x1, self.height - top1,
                             x2, self.height - top2))

    def box(self, x: float, top: float, width: float, height: float,
            gray: float = 0.96) -> None:
        self.parts.append(b"%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f"
                          % (gray, gray, gray, x, self.height - top - height, width, height))

    def stream(self) -> bytes:
        return b"\n".join(self.parts) + b"\n"


class PdfDocument:
    """A4 text document: heading, meta line, key/value table, paragraphs."""

    def __init__(self, title: str = "", author: str = "", subject: str = "",
                 footer: str = "", page_size=A4, margin=DEFAULT_MARGIN):
        self.title = _sanitize(title)
        self.author = _sanitize(author)
        self.subject = _sanitize(subject)
        self.footer = _sanitize(footer)
        self.page_width, self.page_height = page_size
        self.margin_top, self.margin_right, self.margin_bottom, self.margin_left = margin
        self.blocks = []

    # -- blocks ---------------------------------------------------------
    def heading(self, text: str) -> None:
        self.blocks.append(("heading", text))

    def meta(self, text: str) -> None:
        self.blocks.append(("meta", text))

    def gap(self, points: float) -> None:
        self.blocks.append(("gap", points))

    def table(self, rows) -> None:
        self.blocks.append(("table", list(rows)))

    def paragraph(self, text: str) -> None:
        self.blocks.append(("paragraph", text))

    def block(self, lines) -> None:
        """A run of lines drawn one under the other: [(text, size, leading, gray)]."""
        self.blocks.append(("lines", list(lines)))

    # -- layout ---------------------------------------------------------
    def _body_width(self) -> float:
        return self.page_width - self.margin_left - self.margin_right

    def _new_page(self):
        page = _Page(self.page_width, self.page_height)
        self.pages.append(page)
        return page, self.margin_top

    def _ensure(self, needed: float):
        """Start a new page when needed points would not fit on this one."""
        if self.page is None or self.top + needed > self.page_height - self.margin_bottom:
            self.page, self.top = self._new_page()
        return self.page

    def _layout(self) -> None:
        self.pages = []
        self.page = None
        self.top = 0.0
        body = self._body_width()

        for kind, value in self.blocks:
            if kind == "gap":
                self.top += value
                continue

            if kind == "heading":
                lines = wrap(_sanitize(value), "F2", 13, body)
                self._ensure(len(lines) * 17 + 10)
                for line in lines:
                    self.page.text(self.margin_left, self.top + 12, line, "F2", 13)
                    self.top += 17
                self.top += 6
                self.page.rule(self.margin_left, self.top, self.page_width - self.margin_right,
                               self.top, gray=0.35, weight=0.8)
                self.top += 4
                continue

            if kind == "meta":
                lines = wrap(_sanitize(value), "F1", 9.5, body)
                self._ensure(len(lines) * 12 + 2)
                for line in lines:
                    self.page.text(self.margin_left, self.top + 9.5, line, "F1", 9.5, gray=0.27)
                    self.top += 12
                self.top += 2
                continue

            if kind == "paragraph":
                lines = wrap(_sanitize(value), "F1", 10.5, body)
                self._ensure(len(lines) * 15 + 8)
                for line in lines:
                    self.page.text(self.margin_left, self.top + 10.5, line, "F1", 10.5)
                    self.top += 15
                self.top += 8
                continue

            if kind == "lines":
                for text, size, leading, gray in value:
                    lines = wrap(_sanitize(text), "F1", size, body)
                    self._ensure(len(lines) * leading + 2)
                    for line in lines:
                        self.page.text(self.margin_left, self.top + size, line, "F1", size,
                                       gray=gray)
                        self.top += leading
                self.top += 4
                continue

            if kind == "table":
                self._table(value, body)

        if not self.pages:
            self._new_page()

    def _table(self, rows, body: float) -> None:
        """Key/value rows: bold label on a shaded left column, wrapped value."""
        label_width = 128.0
        pad = 5.0
        value_width = body - label_width - 2 * pad
        leading = 12.0
        size = 9.5

        for label, value in rows:
            label_lines = wrap(_sanitize(label), "F2", size, label_width - 2 * pad)
            value_lines = wrap(_sanitize(value), "F1", size, value_width)
            height = max(len(label_lines), len(value_lines)) * leading + 2 * pad
            self._ensure(height)
            page = self.page
            top = self.top
            x = self.margin_left

            page.box(x, top, label_width, height)
            for index, line in enumerate(label_lines):
                page.text(x + pad, top + pad + 9 + index * leading, line, "F2", size)
            for index, line in enumerate(value_lines):
                page.text(x + label_width + pad, top + pad + 9 + index * leading, line, "F1", size)

            page.rule(x, top, x + body, top, gray=0.55)
            page.rule(x, top + height, x + body, top + height, gray=0.55)
            page.rule(x, top, x, top + height, gray=0.55)
            page.rule(x + label_width, top, x + label_width, top + height, gray=0.55)
            page.rule(x + body, top, x + body, top + height, gray=0.55)
            self.top += height

    def _footers(self) -> None:
        total = len(self.pages)
        footer_top = self.page_height - self.margin_bottom + 22
        for number, page in enumerate(self.pages, start=1):
            if self.footer:
                page.text(self.margin_left, footer_top, self.footer, "F1", 8.5, gray=0.4)
            label = "Page %d of %d" % (number, total)
            x = self.page_width - self.margin_right - width_of(label, "F1", 8.5)
            page.text(x, footer_top, label, "F1", 8.5, gray=0.4)
            page.rule(self.margin_left, footer_top - 10, self.page_width - self.margin_right,
                      footer_top - 10, gray=0.8)

    # -- output ---------------------------------------------------------
    def save(self, path) -> None:
        self._layout()
        self._footers()

        objects = []           # object number -> body bytes
        pages_id = 2
        font_regular, font_bold, info_id = 3, 4, 5
        first_page_id = 6

        kids = []
        page_objects = []
        number = first_page_id
        for page in self.pages:
            content_id = number + 1
            kids.append(b"%d 0 R" % number)
            stream = page.stream()
            page_objects.append(
                (number,
                 b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %.3f %.3f] "
                 b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> /Contents %d 0 R >>"
                 % (pages_id, self.page_width, self.page_height, font_regular, font_bold,
                    content_id)))
            page_objects.append(
                (content_id, b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream)))
            number += 2

        objects.append((1, b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id))
        objects.append((pages_id,
                        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids),
                                                                      len(kids))))
        objects.append((font_regular,
                        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                        b"/Encoding /WinAnsiEncoding >>"))
        objects.append((font_bold,
                        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
                        b"/Encoding /WinAnsiEncoding >>"))
        info = b"<< /Producer (Cyber Patrolling Workbench) /Creator (%s)" % _escape(
            "Cyber Patrolling Workbench")
        if self.title:
            info += b" /Title (%s)" % _escape(self.title)
        if self.author:
            info += b" /Author (%s)" % _escape(self.author)
        if self.subject:
            info += b" /Subject (%s)" % _escape(self.subject)
        info += b" >>"
        objects.append((info_id, info))
        objects.extend(page_objects)
        objects.sort(key=lambda item: item[0])

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = {}
        for object_number, body in objects:
            offsets[object_number] = len(out)
            out += b"%d 0 obj\n" % object_number + body + b"\nendobj\n"

        xref_at = len(out)
        highest = max(offsets)
        out += b"xref\n0 %d\n" % (highest + 1)
        out += b"0000000000 65535 f \n"
        for object_number in range(1, highest + 1):
            out += b"%010d 00000 n \n" % offsets[object_number]
        out += (b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                % (highest + 1, info_id, xref_at))

        Path(path).write_bytes(bytes(out))
