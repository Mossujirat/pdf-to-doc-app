"""Sideways text on upright OCR pages, such as column headers set sideways to keep a table's columns
narrow: a page that shows some is read again, turned, and what reads better so lands where it is printed."""

from collections.abc import Sequence
from dataclasses import replace

import pytest
from fake_ocr import FakeEngine, Unsure
from generate import SIDEWAYS_HEADERS_REFERENCE, scanned, sideways_headers_page
from markdown_reader import page_texts
from pdf_builder import TOP, Grid, Line, Styled, Turn, pdf
from test_ocr_pages import THAI_LEFT, THAI_RIGHT, page_turns, two_columns

from pdf_to_doc import convert
from pdf_to_doc.layout import Box, turned_box
from pdf_to_doc.ocr import Language, PageImage, TextBox


def headers_page(turn: Turn) -> list[str | Styled | Grid]:
    """The corpus's page of sideways headers, whose lines are all of kinds that `FakeEngine` reads."""
    return [line for line in sideways_headers_page(turn) if isinstance(line, str | Styled | Grid)]


def markdown_page(lines: Sequence[Line], engine: FakeEngine) -> str:
    [page] = page_texts(convert(pdf(scanned(lines, seed=1)), ocr=engine).output.decode("utf-8"))
    return page


@pytest.mark.parametrize("turn", [90, 270])
def test_sideways_headers_and_a_label_read_right_each_in_its_cell(turn: Turn) -> None:
    lines = headers_page(turn)
    engine = FakeEngine(lines)

    assert markdown_page(lines, engine) == SIDEWAYS_HEADERS_REFERENCE
    assert page_turns(engine) == [0, turn]


@pytest.mark.parametrize("turn", [90, 270])
def test_a_label_and_a_line_of_a_header_the_first_reading_missed_are_not_lost(turn: Turn) -> None:
    lines = headers_page(turn)
    engine = FakeEngine(lines, misses=["งานวิจัย", "และผู้ช่วยวิจัย"])

    assert markdown_page(lines, engine) == SIDEWAYS_HEADERS_REFERENCE


BODY = [
    "ผู้รับทุนต้องส่งรายงานความก้าวหน้าทุกหกเดือน",
    "พร้อมเอกสารการเงินที่ผู้มีอำนาจรับรองแล้ว",
    "",
    "ผู้ให้ทุนจะพิจารณารายงานภายในสามสิบวัน",
    "และแจ้งผลเป็นหนังสือให้ผู้รับทุนทราบ",
]
# Up the left margin, beside the body, its middle level with the blank line.
MARGIN_NOTE = Styled("ฉบับร่างเพื่อพิจารณา", size=12, x=50, y=TOP + 44 + 60, turn=90)


def test_sideways_text_outside_a_table_is_read_right() -> None:
    lines: list[str | Styled] = [*BODY, MARGIN_NOTE]

    page = markdown_page(lines, FakeEngine(lines))

    assert "ฉบับร่างเพื่อพิจารณา" in page
    assert "<mark>" not in page


def test_sideways_text_outside_a_table_that_the_first_reading_missed_leaves_the_lines_beside_it_whole() -> None:
    # Another note, further down the page, shows that it holds sideways text.
    lines: list[str | Styled] = [*BODY, MARGIN_NOTE, Styled("สำเนาคู่ฉบับ", size=12, x=50, y=500, turn=90)]

    page = markdown_page(lines, FakeEngine(lines, misses=["ฉบับร่างเพื่อพิจารณา"]))

    assert page == "\n\n".join(["".join(BODY[:2]), "ฉบับร่างเพื่อพิจารณา", "".join(BODY[3:]), "สำเนาคู่ฉบับ"])


PARAGRAPH = [
    "ผู้รับทุนต้องส่งรายงานความก้าวหน้าทุกหกเดือนต่อผู้ให้ทุน",
    "พร้อมเอกสารการเงินที่ผู้มีอำนาจรับรองแล้วทุกครั้งที่ส่งงาน",
    "และต้องเก็บหลักฐานไว้ให้ตรวจสอบได้ไม่น้อยกว่าห้าปีนับแต่",
    "วันสิ้นสุดโครงการ",
]


def test_sideways_text_the_first_reading_missed_beside_a_paragraph_comes_after_it() -> None:
    # Its middle lies level with the middle of the paragraph.
    note = Styled("ฉบับร่างเพื่อพิจารณา", size=12, x=50, y=TOP + 80, turn=90)
    lines: list[str | Styled] = [*PARAGRAPH, "", BODY[0], note, Styled("สำเนาคู่ฉบับ", size=12, x=50, y=500, turn=90)]

    page = markdown_page(lines, FakeEngine(lines, misses=[note.text]))

    assert page == "\n\n".join(["".join(PARAGRAPH), note.text, BODY[0], "สำเนาคู่ฉบับ"])


def test_sideways_text_the_first_reading_missed_over_a_column_does_not_join_it_to_the_one_before() -> None:
    top = TOP + 100
    left = [f"1. {THAI_LEFT[0]}", *THAI_LEFT[1:]]  # an item's later lines may start further right
    # Beside the head of the right column, its middle over the column's first line.
    note = Styled("ฉบับร่างเพื่อพิจารณา", size=12, x=530, y=top + 40, turn=90)
    engine = FakeEngine(
        [*two_columns(left, THAI_RIGHT, y=top), note, Styled("สำเนาคู่ฉบับ", size=12, x=50, y=700, turn=90)], misses=[note.text]
    )

    page = markdown_page(BODY, engine)

    assert page.split("\n\n")[:3] == [f"- {''.join(left)}", note.text, "".join(THAI_RIGHT)]


def test_sideways_text_that_reads_no_better_turned_stays_as_first_read() -> None:
    # A note the engine cannot make out either way, such as a smudged one.
    drawn: list[str | Styled] = [*BODY, MARGIN_NOTE]
    engine = FakeEngine([Unsure(line) if line is MARGIN_NOTE else line for line in drawn])

    page = markdown_page(drawn, engine)

    assert page_turns(engine) == [0, 90]
    assert page.count("<mark>") == 1
    assert page.count("ฉบับร่างเพื่อพิจารณา") == 1


def test_a_page_without_sideways_text_is_read_once() -> None:
    lines: list[str | Grid] = [*BODY, Grid(rows=(("ที่", "รายการ", "บาท"), ("1", "ค่าเดินทาง", "5")), widths=(40, 200, 60))]
    engine = FakeEngine(lines)

    assert "| 1 | ค่าเดินทาง | 5 |" in markdown_page(lines, engine)
    assert page_turns(engine) == [0]


class Rereading(FakeEngine):
    """Reads the lines as `FakeEngine` does, and besides them the boxes given for each way the page is
    turned: 0 as shown, or 90 or 270. Each box is given where it lies on the page as shown, in points."""

    def __init__(self, lines: Sequence[str | Styled | Grid], boxes: dict[int, list[TextBox]]) -> None:
        super().__init__(lines)
        self.boxes = boxes

    def read(self, image: PageImage, languages: tuple[Language, ...]) -> tuple[TextBox, ...]:
        scale = image.dpi / 72
        shown = (image.height, image.width) if image.turn % 180 else (image.width, image.height)

        def on_image(box: Box) -> Box:
            x0, y0, x1, y1 = box
            return turned_box((x0 * scale, y0 * scale, x1 * scale, y1 * scale), image.turn, *shown)

        added = [replace(box, box=on_image(box.box)) for box in self.boxes.get(image.turn, [])]
        return super().read(image, languages) + tuple(added)


# Junk read in a sideways note, which has the page read again.
JUNK = TextBox("RLKQ", (40, 400, 60, 500), 0.4)


@pytest.mark.parametrize(
    ("first", "turned"),
    [
        ([TextBox("15", (300, 400, 316, 422), 0.6)], TextBox("SI", (300, 400, 316, 422), 0.9)),
        # The numbers up a chart's axis, read as one line across the turned page.
        (
            [TextBox("80", (300, 400, 316, 420), 0.6), TextBox("70", (300, 430, 316, 450), 0.6), TextBox("60", (300, 460, 316, 480), 0.6)],
            TextBox("8 8 9", (300, 400, 318, 480), 0.9),
        ),
    ],
    ids=["a number of two digits", "numbers one over another"],
)
def test_upright_numbers_are_never_taken_for_sideways_text(first: list[TextBox], turned: TextBox) -> None:
    page = markdown_page(BODY, Rereading(BODY, {0: [JUNK, *first], 90: [turned]}))

    assert turned.text not in page
    assert page == markdown_page(BODY, Rereading(BODY, {0: [JUNK, *first]}))


def test_upright_numbers_read_surely_in_tall_boxes_keep_their_lines() -> None:
    lines = [Grid(rows=(("ที่", "รายการ", "บาท"), ("", "ค่าเดินทาง", "5")), widths=(60, 200, 60))]
    # One over another in the empty cell, in a narrow type.
    numbers = [TextBox(text, (95, top, 100, top + 8), 0.99) for text, top in (("11", 116), ("12", 125), ("13", 134))]
    engine = Rereading(lines, {0: numbers})

    assert "| 11<br>12<br>13 | ค่าเดินทาง | 5 |" in markdown_page(lines, engine)


def test_a_box_over_two_lines_stays_marked_when_only_one_of_them_reads_surely_turned() -> None:
    both = TextBox("RLKQ", (40, 400, 80, 500), 0.4)
    lines = [TextBox("ค่าใช้สอยทั่วไป", (40, 400, 62, 500), 0.95), TextBox("และค่าวัสดุ", (62, 400, 80, 500), 0.6)]

    page = markdown_page(BODY, Rereading(BODY, {0: [both], 90: lines}))

    assert "ค่าใช้สอยทั่วไป" in page
    assert "<mark>RLKQ</mark>" in page


def test_a_tone_mark_boxed_apart_from_a_line_read_turned_does_not_keep_the_junk_under_it() -> None:
    lines = [TextBox("ค่าใช้สอยทั่วไป", JUNK.box, 0.95), TextBox("ซ", (50, 440, 54, 443), 0.2)]

    page = markdown_page(BODY, Rereading(BODY, {0: [JUNK], 90: lines}))

    assert "ค่าใช้สอยทั่วไป" in page
    assert "<mark>" not in page


def test_text_the_first_reading_marks_as_uncertain_is_read_again_as_if_it_ran_up_the_page() -> None:
    # Read upside down, yet nearly surely.
    junk = replace(JUNK, confidence=0.82)

    page = markdown_page(BODY, Rereading(BODY, {0: [junk], 90: [TextBox("ค่าใช้สอยทั่วไป", JUNK.box, 0.99)]}))

    assert "ค่าใช้สอยทั่วไป" in page
    assert "RLKQ" not in page


def test_a_sideways_header_too_short_to_tell_still_leads_to_one_the_first_reading_missed() -> None:
    short = TextBox("ปี", (300, 400, 316, 430), 0.99)
    missed = TextBox("จำนวนเงินรวม", (340, 380, 356, 450), 0.99)

    page = markdown_page(BODY, Rereading(BODY, {0: [short], 270: [short, missed]}))

    assert "ปี" in page
    assert "จำนวนเงินรวม" in page


def test_a_short_sideways_header_has_the_page_read_again() -> None:
    # Not twice as tall as wide, but tall enough for PaddleOCR to turn it, the wrong way.
    box = (300, 400, 320, 434)

    page = markdown_page(BODY, Rereading(BODY, {0: [TextBox("RLK", box, 0.4)], 90: [TextBox("รวมปี", box, 0.99)]}))

    assert "รวมปี" in page
    assert "RLK" not in page
