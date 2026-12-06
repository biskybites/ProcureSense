from __future__ import annotations

import re
from pathlib import Path

from ..errors import ParseError
from .document import Block, Document

# a new block starts at lines that look like clause starts: "2.1 ", "A. ", "(a) ", "1) "
_CLAUSE = re.compile(r"^(\d+(\.\d+)*\.?|[A-Z]\.|\([a-zA-Z0-9]\)|\d+\))\s+\S")
_MAX_BLOCK = 900


def _clean(c) -> str:
    return re.sub(r"\s+", " ", str(c)).strip() if c is not None else ""


def _split_text(text: str) -> list[str]:
    blocks: list[list[str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        start_new = (not blocks) or bool(_CLAUSE.match(line))
        if not start_new and sum(len(x) for x in blocks[-1]) > _MAX_BLOCK and blocks[-1][-1].endswith("."):
            start_new = True
        if start_new:
            blocks.append([line])
        else:
            blocks[-1].append(line)
    return [" ".join(b) for b in blocks]


def read_pdf(path: Path, doc_id: str) -> Document:
    try:
        import pdfplumber
        pdf = pdfplumber.open(path)
    except Exception as e:  # noqa: BLE001
        raise ParseError(f"cannot open pdf {doc_id}: {e}") from e

    blocks: list[Block] = []
    warnings: list[str] = []
    try:
        for pno, page in enumerate(pdf.pages, 1):
            chars_found = 0
            try:
                tables = page.find_tables()
            except Exception:  # noqa: BLE001
                tables = []
            bboxes = [t.bbox for t in tables]

            def outside(obj, bboxes=bboxes):
                if obj.get("object_type") != "char":
                    return True
                cx = (obj["x0"] + obj["x1"]) / 2
                cy = (obj["top"] + obj["bottom"]) / 2
                return not any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in bboxes)

            try:
                text = (page.filter(outside) if bboxes else page).extract_text() or ""
            except Exception as e:  # noqa: BLE001
                warnings.append(f"page {pno}: text extraction failed ({e})")
                text = ""
            for n, chunk in enumerate(_split_text(text), 1):
                kind = "heading" if (chunk.isupper() and len(chunk) < 90) else "text"
                blocks.append(Block(id=f"p{pno}:b{n}", page=pno, kind=kind, text=chunk))
                chars_found += len(chunk)

            for ti, table in enumerate(tables, 1):
                try:
                    rows = table.extract()
                except Exception:  # noqa: BLE001
                    continue
                header = [_clean(c) for c in rows[0]] if rows else []
                for ri, row in enumerate(rows, 1):
                    cells = [_clean(c) for c in row]
                    if not any(cells):
                        continue
                    blocks.append(Block(id=f"p{pno}:t{ti}r{ri}", page=pno, kind="table_row",
                                        text=" | ".join(c for c in cells if c),
                                        meta={"cells": cells, "header": header, "is_header_row": ri == 1}))
                    chars_found += sum(len(c) for c in cells)
            if chars_found < 20:
                warnings.append(f"page {pno} has almost no extractable text (scanned or image-only?); "
                                "content may be missing")
        pages = len(pdf.pages)
    finally:
        pdf.close()
    return Document(doc_id=doc_id, kind="pdf", pages=pages, blocks=blocks, warnings=warnings)