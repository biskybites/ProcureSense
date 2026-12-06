from __future__ import annotations

from pathlib import Path

from ..errors import DocumentNotFound, ParseError
from ..text_norm import normalize
from .document import Document
from .pdf_reader import read_pdf
from .sheet_reader import read_csv, read_xlsx
from .text_reader import read_text

_TEXT_EXT = {".md", ".txt", ".json", ".yaml", ".yml"}


class DocumentStore:
    """Resolves doc_ids (paths relative to data_dir) to parsed Documents, cached."""

    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir).resolve()
        self._docs: dict[str, Document] = {}
        self._norm: dict[str, str] = {}

    # ----- resolving and loading -----
    def resolve(self, doc_id: str) -> Path:
        p = (self.data_dir / doc_id).resolve()
        if self.data_dir != p and self.data_dir not in p.parents:
            raise DocumentNotFound(doc_id)          # path escapes data_dir
        if not p.is_file():
            raise DocumentNotFound(doc_id)
        return p

    def get(self, doc_id: str) -> Document:
        if doc_id in self._docs:
            return self._docs[doc_id]
        path = self.resolve(doc_id)
        ext = path.suffix.lower()
        if ext == ".pdf":
            doc = read_pdf(path, doc_id)
        elif ext == ".csv":
            doc = read_csv(path, doc_id)
        elif ext in {".xlsx", ".xlsm"}:
            doc = read_xlsx(path, doc_id)
        elif ext in _TEXT_EXT:
            doc = read_text(path, doc_id)
        else:
            raise ParseError(f"unsupported file type {ext!r} for {doc_id}")
        self._docs[doc_id] = doc
        return doc

    def put(self, doc: Document) -> None:
        """Register an in-memory document (tests, or raw text passed by a caller)."""
        self._docs[doc.doc_id] = doc
        self._norm.pop(doc.doc_id, None)

    # ----- text helpers -----
    def normalized_text(self, doc_id: str) -> str:
        if doc_id not in self._norm:
            doc = self.get(doc_id)
            self._norm[doc_id] = " ".join(normalize(b.text) for b in doc.blocks)
        return self._norm[doc_id]

    def render_for_llm(self, doc: Document, max_chars: int = 12000) -> list[str]:
        """Chunks of text where every block is prefixed with its locator, e.g.
        '[p3:b12] Pricing is FOB factory.' Chunks break on page changes when
        they are already half full."""
        header = f"DOCUMENT: {doc.doc_id}\n"
        chunks: list[str] = []
        cur: list[str] = []
        size = len(header)
        last_page: int | None = None

        def close() -> None:
            nonlocal cur, size
            if cur:
                chunks.append(header + "\n".join(cur))
            cur, size = [], len(header)

        for b in doc.blocks:
            line = f"[{b.id}] {b.text}"
            page_change = last_page is not None and b.page != last_page
            if cur and (size + len(line) + 1 > max_chars or (page_change and size > max_chars * 0.5)):
                close()
            cur.append(line)
            size += len(line) + 1
            last_page = b.page
        close()
        return chunks or [header]