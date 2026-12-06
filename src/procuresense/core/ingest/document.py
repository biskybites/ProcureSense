from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Block(BaseModel):
    id: str                                   # locator, e.g. "p3:b12", "p3:t1r5", "row 14", "line 40-42"
    page: int | None = None
    kind: Literal["text", "heading", "table_row", "row"]
    text: str
    meta: dict = Field(default_factory=dict)


class Document(BaseModel):
    doc_id: str
    kind: Literal["pdf", "sheet", "text"]
    pages: int
    blocks: list[Block]
    warnings: list[str] = Field(default_factory=list)

    def block(self, block_id: str) -> Block | None:
        for b in self.blocks:
            if b.id == block_id:
                return b
        return None

    def blocks_on_page(self, page: int) -> list[Block]:
        return [b for b in self.blocks if b.page == page]