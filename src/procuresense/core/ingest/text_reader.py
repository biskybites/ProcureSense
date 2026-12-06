from __future__ import annotations

from pathlib import Path

from ..errors import ParseError
from .document import Block, Document


def _locator(a: int, b: int) -> str:
    return f"line {a}" if a == b else f"line {a}-{b}"


def read_text(path: Path, doc_id: str) -> Document:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise ParseError(f"cannot read text file {doc_id}: {e}") from e

    blocks: list[Block] = []
    buf: list[str] = []
    start = 0
    last = 0

    def flush() -> None:
        nonlocal buf
        if buf:
            text = "\n".join(buf).strip()
            if text:
                blocks.append(Block(id=_locator(start, last), page=None, kind="text", text=text))
        buf = []

    lines = raw.splitlines()
    for i, line in enumerate(lines, 1):
        if not line.strip():
            flush()
            continue
        if line.lstrip().startswith("#"):          # markdown heading is its own block
            flush()
            blocks.append(Block(id=_locator(i, i), page=None, kind="heading", text=line.strip()))
            continue
        if not buf:
            start = i
        buf.append(line)
        last = i
    flush()
    return Document(doc_id=doc_id, kind="text", pages=1, blocks=blocks)