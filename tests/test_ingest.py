import pytest
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

from procuresense.core.errors import DocumentNotFound, ParseError
from procuresense.core.ingest.document import Block, Document
from procuresense.core.ingest.store import DocumentStore


def make_pdf(path):
    ss = getSampleStyleSheet()
    story = [
        Paragraph("PRICING SUMMARY", ss["Heading2"]),
        Paragraph("7. Pricing is FOB factory. Freight and offloading by others.", ss["BodyText"]),
        Paragraph("8. Start-up services available on request at current rates.", ss["BodyText"]),
        Spacer(1, 12),
    ]
    t = Table([["Item", "Description", "Price"],
               ["1", "Switchgear lineup A", "100000"],
               ["2", "Freight to site", "5000"]])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    story.append(t)
    SimpleDocTemplate(str(path), pagesize=A4).build(story)


def test_text_reader_blocks_and_locators(tmp_path):
    (tmp_path / "rfq.md").write_text("# Scope\n\nFirst para line one\nline two\n\nSecond para\n", encoding="utf-8")
    doc = DocumentStore(tmp_path).get("rfq.md")
    assert doc.kind == "text"
    ids = [b.id for b in doc.blocks]
    assert ids == ["line 1", "line 3-4", "line 6"]
    assert doc.blocks[0].kind == "heading"
    assert "line two" in doc.blocks[1].text


def test_csv_rows_and_header(tmp_path):
    (tmp_path / "po.csv").write_text("po_id,item,promised\nPO-1,Switchgear,2027-08-20\nPO-2,UPS,\n", encoding="utf-8")
    doc = DocumentStore(tmp_path).get("po.csv")
    assert [b.id for b in doc.blocks] == ["row 1", "row 2", "row 3"]
    assert doc.blocks[0].meta["header"] is True
    assert doc.blocks[1].text == "po_id: PO-1; item: Switchgear; promised: 2027-08-20"
    assert doc.blocks[1].meta["row"]["item"] == "Switchgear"
    assert "promised" not in doc.blocks[2].text          # empty values are skipped in text


def test_xlsx_has_sheet_prefixed_locators(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Prices"
    ws.append(["item", "price"])
    ws.append(["Switchgear", 100000])
    ws.append([None, None])
    ws.append(["Freight", 5000.0])
    wb.save(tmp_path / "bid.xlsx")
    doc = DocumentStore(tmp_path).get("bid.xlsx")
    assert [b.id for b in doc.blocks] == ["Prices!row 1", "Prices!row 2", "Prices!row 4"]
    assert doc.blocks[2].text == "item: Freight; price: 5000"


def test_pdf_text_and_table_rows(tmp_path):
    make_pdf(tmp_path / "bid.pdf")
    doc = DocumentStore(tmp_path).get("bid.pdf")
    assert doc.kind == "pdf" and doc.pages == 1
    text_blocks = [b for b in doc.blocks if b.kind in ("text", "heading")]
    table_rows = [b for b in doc.blocks if b.kind == "table_row"]
    assert any("FOB factory" in b.text for b in text_blocks)
    assert any("Freight to site" in b.text for b in table_rows)
    assert not any("Freight to site" in b.text for b in text_blocks)   # no duplication
    assert all(b.id.startswith("p1:") for b in doc.blocks)
    assert any(b.id.startswith("p1:t1r") for b in table_rows)
    # separate clause lines became separate blocks
    assert sum("by others" in b.text or "Start-up" in b.text for b in text_blocks) == 2


def test_locators_are_stable_between_parses(tmp_path):
    make_pdf(tmp_path / "bid.pdf")
    a = [b.id for b in DocumentStore(tmp_path).get("bid.pdf").blocks]
    b = [b.id for b in DocumentStore(tmp_path).get("bid.pdf").blocks]
    assert a == b


def test_missing_file_and_path_escape(tmp_path):
    store = DocumentStore(tmp_path / "data")
    (tmp_path / "data").mkdir()
    (tmp_path / "secret.txt").write_text("x", encoding="utf-8")
    with pytest.raises(DocumentNotFound):
        store.get("nope.pdf")
    with pytest.raises(DocumentNotFound):
        store.get("../secret.txt")


def test_unsupported_type(tmp_path):
    (tmp_path / "a.exe").write_text("x")
    with pytest.raises(ParseError):
        DocumentStore(tmp_path).get("a.exe")


def test_render_for_llm_prefixes_locators_and_chunks():
    store = DocumentStore(".")
    doc = Document(doc_id="d.md", kind="text", pages=1,
                   blocks=[Block(id=f"line {i}", kind="text", text="word " * 50) for i in range(1, 21)])
    chunks = store.render_for_llm(doc, max_chars=1000)
    assert len(chunks) > 1
    assert all(c.startswith("DOCUMENT: d.md") for c in chunks)
    assert "[line 1] word" in chunks[0]
    assert sum(c.count("[line ") for c in chunks) == 20      # nothing lost or duplicated