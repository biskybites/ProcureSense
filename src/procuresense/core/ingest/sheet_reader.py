from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

from ..errors import ParseError
from .document import Block, Document


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        return v.date().isoformat() if v.time() == dt.time(0, 0) else v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _rows_to_blocks(rows: list[tuple[int, list[str]]], prefix: str) -> list[Block]:
    """rows = [(row_number, cells)]. The first non-empty row is the header."""
    blocks: list[Block] = []
    header: list[str] | None = None
    for rownum, cells in rows:
        if not any(cells):
            continue
        loc = f"{prefix}row {rownum}"
        if header is None:
            header = [c or f"col{i + 1}" for i, c in enumerate(cells)]
            blocks.append(Block(id=loc, page=None, kind="row", text=" | ".join(c for c in cells if c),
                                meta={"header": True, "cells": cells}))
            continue
        pairs = {h: (cells[i] if i < len(cells) else "") for i, h in enumerate(header)}
        text = "; ".join(f"{h}: {v}" for h, v in pairs.items() if v)
        blocks.append(Block(id=loc, page=None, kind="row", text=text, meta={"header": False, "row": pairs}))
    return blocks


def read_csv(path: Path, doc_id: str) -> Document:
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            rows = [(i, [c.strip() for c in r]) for i, r in enumerate(csv.reader(f), 1)]
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise ParseError(f"cannot read csv {doc_id}: {e}") from e
    return Document(doc_id=doc_id, kind="sheet", pages=1, blocks=_rows_to_blocks(rows, ""))


def read_xlsx(path: Path, doc_id: str) -> Document:
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001 - openpyxl raises many types
        raise ParseError(f"cannot read xlsx {doc_id}: {e}") from e
    blocks: list[Block] = []
    warnings: list[str] = []
    for ws in wb.worksheets:
        rows = [(i, [_cell(c) for c in row]) for i, row in enumerate(ws.iter_rows(values_only=True), 1)]
        blocks.extend(_rows_to_blocks(rows, f"{ws.title}!"))
    wb.close()
    if not blocks:
        warnings.append("workbook contains no data rows")
    return Document(doc_id=doc_id, kind="sheet", pages=max(1, len(wb.worksheets)),
                    blocks=blocks, warnings=warnings)