"""The committed synthetic corpus: reproducible, up to date, and free of broken text."""

import itertools
import re
from pathlib import Path
from typing import get_args

import pytest
from docx_reader import page_texts
from fake_ocr import BlankEngine
from generate import DEGRADED, NOTE_ABOVE, NOTE_BELOW, PRINT_OVER_SIGNATURE, SYNTHETIC, generate, generate_degraded
from markdown_reader import page_texts as markdown_page_texts

from pdf_to_doc import convert
from pdf_to_doc.model import Placeholder, PlaceholderKind
from pdf_to_doc.quality import evaluate, reference_file_name, score_page

# OCR pages are read with real PaddleOCR. Their gate comes with the OCR baseline
# (ticket 17); until then, a page this far off means OCR has stopped working.
OCR_PAGE_MAX_CER = 0.05
# A damaged scan is read worse, but a page this far off has lost a line or more of its ten or twelve.
DAMAGED_PAGE_MAX_CER = 0.08
# The share of the cells of tables on OCR pages that must be in place: 152 of 181 were (ticket 05).
OCR_CELLS_IN_PLACE = 0.8


def files(folder: Path) -> dict[str, bytes]:
    return {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def test_generating_twice_gives_identical_files(tmp_path: Path) -> None:
    generate(tmp_path / "first")
    generate(tmp_path / "second")

    assert files(tmp_path / "first") == files(tmp_path / "second")


def test_the_committed_corpus_is_what_the_generator_makes(tmp_path: Path) -> None:
    generate(tmp_path)

    assert files(tmp_path) == files(SYNTHETIC), "run: uv run python corpus/generate.py"


def test_the_committed_damaged_scans_are_what_the_generator_makes(tmp_path: Path) -> None:
    generate_degraded(tmp_path)

    assert files(tmp_path) == files(DEGRADED), "run: uv run python corpus/generate.py"


def test_the_text_pages_of_the_committed_corpus_have_no_broken_text() -> None:
    report = evaluate(SYNTHETIC, ocr=BlankEngine()).of_kind("text")

    assert len(report.pages) >= 4
    assert report.broken.total == 0
    assert report.cer == 0


def test_the_docx_of_each_text_page_of_the_committed_corpus_reads_as_its_reference_text() -> None:
    scored = []
    for source in sorted(SYNTHETIC.glob("*.pdf")):
        result = convert(source.read_bytes(), to="docx", ocr=BlankEngine())
        for text, page in zip(page_texts(result.output), result.summary.pages, strict=True):
            reference = SYNTHETIC / source.stem / reference_file_name(page.number)
            if page.kind == "text" and reference.exists():
                score = score_page(text, reference.read_text(encoding="utf-8-sig"))
                assert (score.cer, score.broken.total) == (0, 0), f"{source.name} page {page.number}"
                scored.append(page)

    assert len(scored) >= 4


def test_a_contracts_list_items_stay_apart_and_a_wrapped_reference_joins_its_sentence() -> None:
    # The harness drops list markup, so a false list item would score no worse: the page is compared whole.
    markdown = convert((SYNTHETIC / "clause-references.pdf").read_bytes()).output.decode("utf-8")

    [page] = markdown_page_texts(markdown)
    assert page == (SYNTHETIC / "clause-references" / reference_file_name(1)).read_text(encoding="utf-8-sig").strip()


def test_the_marks_and_notes_of_a_text_page_come_out_where_its_reference_text_has_them() -> None:
    # The harness looks past marks and note places, so the page is compared whole.
    markdown = convert((SYNTHETIC / "marks-and-notes.pdf").read_bytes(), ocr=BlankEngine()).output.decode("utf-8")

    page = markdown_page_texts(markdown)[0]
    assert page == (SYNTHETIC / "marks-and-notes" / reference_file_name(1)).read_text(encoding="utf-8-sig").strip()


@pytest.mark.ocr
def test_the_marks_and_notes_of_a_scan_come_out_where_its_reference_text_has_them() -> None:
    result = convert((SYNTHETIC / "marks-and-notes.pdf").read_bytes())

    page = markdown_page_texts(result.output.decode("utf-8"))[1]
    reference = (SYNTHETIC / "marks-and-notes" / reference_file_name(2)).read_text(encoding="utf-8-sig")
    marked = re.compile(r"==.+?==|~~.+?~~|<u>.+?</u>|\[โน้ต: .+?\]")
    assert marked.findall(page) == marked.findall(reference)
    assert score_page(page, reference).cer < OCR_PAGE_MAX_CER
    assert result.summary.pages[1].marks_over_no_text == 0


@pytest.mark.ocr
def test_paddleocr_reads_the_scanned_pages_of_the_committed_corpus() -> None:
    report = evaluate(SYNTHETIC).of_kind("ocr")

    for page in report.pages:
        print(f"{page.source} page {page.number}: CER {page.score.cer:.4f}, Thai CER {page.score.thai_cer:.4f}")
    assert len(report.pages) >= 4
    assert {page.engine for page in report.pages} == {"PaddleOCR"}
    assert all(page.score.cer <= OCR_PAGE_MAX_CER for page in report.pages)
    assert report.broken.total == 0
    # Ruled tables come out as tables; the cells out of place are misread, as a word that lost its tone mark.
    assert report.cells_right >= OCR_CELLS_IN_PLACE * report.cells


@pytest.mark.ocr
def test_a_page_whose_text_layer_reads_kar_as_kam_comes_out_right() -> None:
    # Its font's ToUnicode map turns sara aa into sara am; OCR reads what the page shows.
    markdown = convert((SYNTHETIC / "wrong-unicode-map.pdf").read_bytes()).output.decode("utf-8")

    assert "การ" in markdown
    assert "กำร" not in markdown


@pytest.mark.ocr
def test_a_note_typed_over_a_rotated_scan_comes_out_once_and_no_line_is_lost() -> None:
    # Page 1 is turned upright by 270 degrees and page 2 by 90, each with a note in its text layer.
    markdown = convert((SYNTHETIC / "rotated-scans.pdf").read_bytes()).output.decode("utf-8")

    pages = markdown_page_texts(markdown)
    for number, (page, note) in enumerate(zip(pages, [NOTE_BELOW, NOTE_ABOVE], strict=True), start=1):
        reference = (SYNTHETIC / "rotated-scans" / reference_file_name(number)).read_text(encoding="utf-8-sig")
        assert page.count(note) == 1, f"page {number}"
        assert score_page(page, reference).cer < OCR_PAGE_MAX_CER, f"page {number}"


@pytest.mark.ocr
@pytest.mark.parametrize(("name", "labelled"), [("boxed-header-table-scans", True), ("unruled-table-scans", False)])
def test_a_table_whose_header_alone_is_boxed_is_labelled_and_one_with_no_rules_is_not(name: str, labelled: bool) -> None:
    markdown = convert((SYNTHETIC / f"{name}.pdf").read_bytes()).output.decode("utf-8")

    for number, page in enumerate(markdown_page_texts(markdown), start=1):
        reference = (SYNTHETIC / name / reference_file_name(number)).read_text(encoding="utf-8-sig")
        assert page.count("[ตารางอาจไม่สมบูรณ์]") == labelled, f"page {number}"
        assert score_page(page, reference).cer < OCR_PAGE_MAX_CER, f"page {number}"


@pytest.mark.ocr
def test_two_columns_are_read_one_after_the_other_and_a_cover_sheet_row_by_row() -> None:
    # Pages 1 and 2 are set in two columns; page 3 sets labels apart from their values.
    # Read across the columns, or labels apart from their values, such a page is off by a third or more.
    markdown = convert((SYNTHETIC / "two-column-scans.pdf").read_bytes()).output.decode("utf-8")

    for number, page in enumerate(markdown_page_texts(markdown), start=1):
        reference = (SYNTHETIC / "two-column-scans" / reference_file_name(number)).read_text(encoding="utf-8-sig")
        assert score_page(page, reference).cer < OCR_PAGE_MAX_CER, f"page {number}"


@pytest.mark.ocr
def test_sideways_headers_and_a_label_on_scans_come_out_each_in_its_cell() -> None:
    # Pages 3 and 4 are scans, their sideways text set each way. Read once, as the page stands, page 3
    # gave junk in the label and every header, and page 4 the lines of two headers in the wrong order.
    markdown = convert((SYNTHETIC / "sideways-headers.pdf").read_bytes()).output.decode("utf-8")

    for number, page in enumerate(markdown_page_texts(markdown)[2:], start=3):
        reference = (SYNTHETIC / "sideways-headers" / reference_file_name(number)).read_text(encoding="utf-8-sig")
        score = score_page(page, reference)
        assert score.cer < OCR_PAGE_MAX_CER, f"page {number}"
        assert score.broken.missing_text == 0, f"page {number}"
        for text in ("ค่าตอบแทนนักวิจัยและผู้ช่วยวิจัย", "ค่าใช้สอยทั่วไป", "Equipment", '<td rowspan="3">งานวิจัย</td>'):
            assert text in page, f"page {number}: {text}"


PLACEHOLDERS = {f"[{Placeholder(kind).name}]" for kind in get_args(PlaceholderKind)}


def placeholders(page: str) -> list[str]:
    """The placeholders of a page in Markdown, in order: a placeholder is a block of its own."""
    return [line for line in page.splitlines() if line in PLACEHOLDERS]


@pytest.mark.ocr
@pytest.mark.parametrize("corpus", [SYNTHETIC, DEGRADED], ids=["synthetic", "degraded"])
def test_no_scan_in_the_corpus_gets_a_placeholder_its_reference_does_not_have(corpus: Path) -> None:
    # Tables, check boxes, headers and dense text are not pictures, though a layout model could take them for some.
    for source in sorted(corpus.glob("*.pdf")):
        result = convert(source.read_bytes())
        for page, summary in zip(markdown_page_texts(result.output.decode("utf-8")), result.summary.pages, strict=True):
            reference = corpus / source.stem / reference_file_name(summary.number)
            expected = placeholders(reference.read_text(encoding="utf-8-sig")) if reference.exists() else []
            if summary.kind == "ocr":
                assert placeholders(page) == expected, f"{source.name} page {summary.number}"


@pytest.mark.ocr
@pytest.mark.parametrize("name", ["damaged-scans", "damaged-english-scans"])
def test_no_line_of_a_damaged_scan_is_lost(name: str) -> None:
    # Ticket 55: the layout model takes pages 4 and 5 whole for pictures, and both came out empty.
    markdown = convert((DEGRADED / f"{name}.pdf").read_bytes()).output.decode("utf-8")

    for number, page in enumerate(markdown_page_texts(markdown), start=1):
        reference = (DEGRADED / name / reference_file_name(number)).read_text(encoding="utf-8-sig")
        assert len(page.split("\n\n")) == len(reference.split("\n\n")), f"page {number}"
        assert score_page(page, reference).cer < DAMAGED_PAGE_MAX_CER, f"page {number}"


SIGNERS = ("ผู้ให้ทุน", "ผู้รับทุน", "พยาน")


def signing_order(page: str) -> list[str]:
    """The placeholders of a page in Markdown and its rows to sign on, each named by its signer, in order.
    A row to sign on ends with its signer: OCR can lose a mark of the word before it."""
    order = []
    for line in page.splitlines():
        text = line.replace("<mark>", "").replace("</mark>", "").strip()
        if text in PLACEHOLDERS:
            order.append(text)
        elif text.endswith(SIGNERS):
            order.append(next(signer for signer in SIGNERS if text.endswith(signer)))
    return order


@pytest.mark.ocr
def test_signatures_on_a_signing_scan_stand_at_their_rows_and_the_blank_row_keeps_its_name() -> None:
    # Ticket 47: a black signature a blank line above its row, a blue one under three rows of print,
    # and a row left blank with the witness's name in brackets on the row below it.
    markdown = convert((SYNTHETIC / "signing-scans.pdf").read_bytes()).output.decode("utf-8")

    [page] = markdown_page_texts(markdown)
    reference = (SYNTHETIC / "signing-scans" / reference_file_name(1)).read_text(encoding="utf-8-sig")
    assert signing_order(reference) == ["[ลายเซ็น]", "ผู้ให้ทุน", "[ลายเซ็น]", "ผู้รับทุน", "พยาน"]
    assert signing_order(page) == signing_order(reference)
    # The print over the blue signature stays, read as well as the rest of the page: without it, a third
    # or more of what lies between the signature and its row would be off.
    after_the_blue_signature = page.split("[ลายเซ็น]")[2].splitlines()
    over_the_blue_signature = " ".join(itertools.takewhile(lambda line: not line.endswith("ผู้รับทุน"), after_the_blue_signature))
    assert score_page(over_the_blue_signature, "".join(PRINT_OVER_SIGNATURE)).cer < 0.1
    # The witness's name is kept whole, though OCR may lose a tone mark of it, as it did in a trial.
    after_the_blank_row = page.split("พยาน")[-1]
    assert score_page(after_the_blank_row, "(นายสมศักดิ์ มั่นคง)").cer < 0.2
    assert score_page(page, reference).cer < OCR_PAGE_MAX_CER


def list_item_flags(page: str) -> list[bool]:
    """Whether each block of a page in Markdown is a list item, in order."""
    return [line.startswith("- ") for line in page.splitlines() if line]


@pytest.mark.ocr
def test_list_markers_that_paddleocr_reads_joined_to_their_word_still_start_list_items() -> None:
    # Set a point from their word, PaddleOCR reads them joined to it (ticket 43). The harness drops
    # list markup, so items run together would score little worse: each block is checked.
    markdown = convert((SYNTHETIC / "list-markers-scans.pdf").read_bytes()).output.decode("utf-8")

    [page] = markdown_page_texts(markdown)
    reference = (SYNTHETIC / "list-markers-scans" / reference_file_name(1)).read_text(encoding="utf-8-sig")
    assert list_item_flags(page) == list_item_flags(reference)
    assert score_page(page, reference).cer < OCR_PAGE_MAX_CER


@pytest.mark.ocr
def test_list_markers_that_paddleocr_does_not_read_still_start_list_items() -> None:
    # PaddleOCR boxes them with their line but reads no text for them (ticket 45): without their ink
    # on the scan, the whole bullet list ran on from the line before it, as one paragraph.
    markdown = convert((SYNTHETIC / "list-markers-lost-scans.pdf").read_bytes()).output.decode("utf-8")

    [page] = markdown_page_texts(markdown)
    reference = (SYNTHETIC / "list-markers-lost-scans" / reference_file_name(1)).read_text(encoding="utf-8-sig")
    assert list_item_flags(page) == list_item_flags(reference)
    assert score_page(page, reference).cer < OCR_PAGE_MAX_CER
