"""Marked passages on OCR pages: a mark laid over a scan in a PDF program shows on the words that OCR read
there, whole words at a time, in both outputs."""

from collections.abc import Sequence
from typing import Literal

import pymupdf
import pytest
from docx_reader import paragraphs, read_docx, runs
from fake_ocr import Askew, FakeEngine, Line, Sideways, Unsure, UpsideDown, passage_box, scanned_askew
from generate import KAR_AS_KAM, scanned
from markdown_reader import page_texts
from pdf_builder import (
    LEFT,
    TOP,
    Cell,
    CheckBox,
    Drawn,
    Grid,
    Rotated,
    Scan,
    Stroke,
    Styled,
    TextMark,
    TextMarkKind,
    Turn,
    marked,
    passage_boxes,
    pdf,
    remapped,
)
from pdf_builder import Line as DrawnLine
from test_ocr_tables import BOXED_HEADER_ROWS, boxed_header_table

from pdf_to_doc import ConversionResult, convert
from pdf_to_doc.layout import Box, turned_box

CLAUSE = "ผู้รับจ้างต้องส่งงานภายในเจ็ดวัน"
# The engine dropped a tone mark from "ผู้อื่น".
MISREAD = "ผู้รับทุนต้องไม่โอนสิทธิให้ผู้อืนทำแทน"
A4 = (595.0, 842.0)


def scan(*lines: DrawnLine) -> bytes:
    return pdf(Scan(lines or [CLAUSE], dpi=100))


def over(kind: TextMarkKind, lines: Sequence[Line], *passages: str) -> TextMark:
    """A mark over passages of the lines, a box for each, where the engine takes them to lie."""
    return TextMark(kind, tuple(passage_box(lines, passage) for passage in passages))


def markdown_page(source: bytes, engine: FakeEngine) -> str:
    [page] = page_texts(convert(source, ocr=engine).output.decode("utf-8"))
    return page


def word_runs(source: bytes, engine: FakeEngine) -> list[tuple[str, str | None, bool, bool]]:
    """Each run on the page in the DOCX: its text, its highlight, and whether it is underlined and struck out."""
    [blocks] = read_docx(convert(source, to="docx", ocr=engine).output).pages
    return [
        (run.text, run.highlight, run.underline, run.strikethrough)
        for block in blocks
        for paragraph in paragraphs(block)
        for run in runs(paragraph)
    ]


def counts(result: ConversionResult) -> list[tuple[int, int]]:
    """How many marks show on each page's text, and how many lie over none."""
    return [(page.highlights + page.underlines + page.strikeouts, page.marks_over_no_text) for page in result.summary.pages]


# Which words it covers


@pytest.mark.parametrize(
    ("kind", "in_markdown", "in_word"),
    [
        ("highlight", "==ส่งงาน==", ("ส่งงาน", "green", False, False)),
        ("underline", "<u>ส่งงาน</u>", ("ส่งงาน", None, True, False)),
        ("strikeout", "~~ส่งงาน~~", ("ส่งงาน", None, False, True)),
    ],
)
def test_a_mark_over_part_of_a_scanned_line_shows_on_its_words(
    kind: TextMarkKind, in_markdown: str, in_word: tuple[str, str | None, bool, bool]
) -> None:
    source = marked(scan(), over(kind, [CLAUSE], "ส่งงาน"))

    assert markdown_page(source, FakeEngine([CLAUSE])) == f"ผู้รับจ้างต้อง{in_markdown}ภายในเจ็ดวัน"
    assert [run for run in word_runs(source, FakeEngine([CLAUSE])) if run[1:] != (None, False, False)] == [in_word]


def test_a_mark_is_rounded_outwards_to_whole_words_but_not_to_one_it_only_reaches_into() -> None:
    # "ภายใน" is five letters wide: two or three of them mark it, and one does not.
    for passage, shown in (
        ("ในเจ็ดวัน", "ผู้รับจ้างต้องส่งงาน==ภายในเจ็ดวัน=="),
        ("งานภาย", "ผู้รับจ้างต้องส่ง==งานภายใน==เจ็ดวัน"),
        ("งานภ", "ผู้รับจ้างต้องส่ง==งาน==ภายในเจ็ดวัน"),
        ("ยในเจ็ดวัน", "ผู้รับจ้างต้องส่งงาน==ภายในเจ็ดวัน=="),
    ):
        source = marked(scan(), over("highlight", [CLAUSE], passage))
        assert markdown_page(source, FakeEngine([CLAUSE])) == shown


def test_a_mark_over_several_scanned_lines_shows_on_all_of_them_and_counts_as_one() -> None:
    lines = [CLAUSE, "นับจากวันที่ลงนามในสัญญา and must ", "report every month"]
    source = marked(scan(*lines), over("highlight", lines, "ภายในเจ็ดวัน", "นับจากวันที่ลงนามในสัญญา and must", "report"))

    result = convert(source, ocr=FakeEngine(lines))

    assert page_texts(result.output.decode("utf-8")) == [
        "ผู้รับจ้างต้องส่งงาน==ภายในเจ็ดวันนับจากวันที่ลงนามในสัญญา and must report== every month"
    ]
    assert counts(result) == [(1, 0)]


def test_a_highlighter_stroke_over_a_scanned_line_marks_that_line_alone() -> None:
    lines = [CLAUSE] * 3
    y = TOP + 22 - 5
    source = marked(scan(*lines), Stroke(((70, y - 4), (340, y + 4)), width=18))

    assert markdown_page(source, FakeEngine(lines)) == f"{CLAUSE}=={CLAUSE}=={CLAUSE}"


def test_an_engine_that_does_not_tell_where_characters_lie_still_gets_its_words_marked() -> None:
    # Told by how wide the characters usually are, so the marks go where the passages are printed.
    for line, passage in (
        ("MMMM WWWW fill in all: till it is filled", "WWWW"),
        ("ผู้ที่อยู่นี้ ส่งงาน ฌญฒณ", "ส่งงาน"),
        ("ผู้รับจ้างต้องส่งงานภายในเจ็ดวัน", "ภายใน"),
    ):
        # The fake engine's box starts where the line does, and is as long as its text is, by its own measure.
        with pymupdf.open(stream=pdf([line]), filetype="pdf") as printed:
            [(x0, _, x1, _)], [(_, _, end, _)] = (passage_boxes(printed[0], each) for each in (passage, line))
        first, last = (LEFT + (x - LEFT) / (end - LEFT) * 8 * len(line) for x in (x0, x1))
        source = marked(scan(), TextMark("highlight", ((first, TOP - 17, last, TOP + 5),)))

        page = markdown_page(source, FakeEngine([line], tells_places=False)).replace("<mark>", "").replace("</mark>", "")

        assert page == line.replace(passage, f"=={passage}==")


# Uncertain text


def test_a_word_both_highlighted_and_uncertain_keeps_its_warning_in_both_outputs() -> None:
    source = marked(scan(), over("highlight", [MISREAD], "ให้ผู้อืนทำแทน"))

    assert markdown_page(source, FakeEngine([MISREAD])) == (
        "ผู้รับทุนต้องไม่โอนสิทธิ==ให้ผู้==<mark>==อืน==</mark>==ทำแทน=="
    )
    assert word_runs(source, FakeEngine([MISREAD])) == [
        ("ผู้รับทุนต้องไม่โอนสิทธิ", None, False, False),
        ("ให้ผู้", "green", False, False),
        ("อืน", "yellow", False, False),
        ("ทำแทน", "green", False, False),
    ]


def test_the_warning_goes_round_a_strikeout_so_that_markdown_reads_both() -> None:
    # Between a letter and the "<" of a tag, "~~" and "==" open nothing by CommonMark's rules.
    source = marked(scan(), over("strikeout", [MISREAD], "อืน"), over("underline", [MISREAD], "อืน"))

    assert markdown_page(source, FakeEngine([MISREAD])) == "ผู้รับทุนต้องไม่โอนสิทธิให้ผู้<u><mark>~~อืน~~</mark></u>ทำแทน"


def test_uncertain_text_is_counted_the_same_with_and_without_marks() -> None:
    lines: list[Line] = [MISREAD, CLAUSE, Unsure("ลายมือที่อ่านยาก")]
    source = scan()
    highlighted = marked(source, over("highlight", lines, "สิทธิให้ผู้อืน", "ส่งงาน", "ลายมือ"), over("underline", lines, "อ่านยาก"))

    plain, with_marks = (convert(each, ocr=FakeEngine(lines)) for each in (source, highlighted))

    assert plain.summary.uncertain == with_marks.summary.uncertain == 2
    assert counts(with_marks) == [(2, 0)]
    text = with_marks.output.decode("utf-8").split("<!-- page 1 -->")[1]
    for marking in ("==", "<u>", "</u>", "</mark><mark>"):
        text = text.replace(marking, "")
    assert text == plain.output.decode("utf-8").split("<!-- page 1 -->")[1]


# In tables


def test_marks_show_in_the_cells_of_a_scanned_table() -> None:
    wrapped = Cell("ส่งรายงานฉบับแรกและ\nฉบับที่สองพร้อมกัน")
    grid = Grid((("งาน", "จำนวนเงิน"), (wrapped, "5,000 บาท")), widths=(160, 150))
    source = marked(
        pdf(scanned([grid], seed=1)), over("highlight", [grid], "แรกและ", "ฉบับที่สอง"), over("strikeout", [grid], "5,000")
    )

    result = convert(source, ocr=FakeEngine([grid]))

    assert page_texts(result.output.decode("utf-8")) == [
        "| งาน | จำนวนเงิน |\n| --- | --- |\n| ส่งรายงานฉบับ==แรกและฉบับที่สอง==พร้อมกัน | ~~5,000~~ บาท |"
    ]
    assert counts(result) == [(2, 0)]


@pytest.mark.parametrize("turn", [90, 270])
def test_marks_show_in_the_sideways_headers_of_a_scanned_table(turn: Turn) -> None:
    header = (Cell("งบบุคลากรของโครงการ", turn=turn), Cell("ค่าใช้สอยรวม", turn=turn))
    grid = Grid((("ปี", *header), ("2568", "120", "35")), widths=(60, 60, 60))
    lines: list[str | Grid] = ["ผู้รับทุนต้องส่งรายงานความก้าวหน้าของโครงการ", grid]
    source = marked(pdf(scanned(lines, seed=1)), over("highlight", lines, "บุคลากร"), over("underline", lines, "รวม"))

    for tells_places in (True, False):
        page = markdown_page(source, FakeEngine(lines, tells_places=tells_places))
        assert "งบ==บุคลากร==ของโครงการ" in page
        assert "ค่าใช้สอย<u>รวม</u>" in page


def test_marks_show_in_the_printed_rows_of_an_incomplete_table() -> None:
    lines = boxed_header_table(TOP)
    source = marked(pdf(scanned(lines, seed=1)), over("highlight", lines, "งบประมาณ", "1,200,000"), over("strikeout", lines, "800,000"))

    result = convert(source, ocr=FakeEngine(lines))

    [page] = page_texts(result.output.decode("utf-8"))
    header, first, second = BOXED_HEADER_ROWS
    assert page.split("\n\n") == [
        "[ตารางอาจไม่สมบูรณ์]",
        header.replace("งบประมาณ", "==งบประมาณ=="),
        first.replace("1,200,000", "==1,200,000=="),
        second.replace("800,000", "~~800,000~~"),
    ]
    assert counts(result) == [(2, 0)]
    assert [run[0] for run in word_runs(source, FakeEngine(lines)) if run[1] == "green"] == ["งบประมาณ", "1,200,000"]


def test_text_typed_into_a_cell_of_a_scanned_table_is_marked_by_character() -> None:
    grid = Grid((("งาน", "ผู้รับผิดชอบ"), ("งวดที่หนึ่ง", "")), widths=(160, 150))
    note = Styled("รับทราบแล้ว", x=250, y=TOP + 32)
    source = marked(pdf(scanned([grid], overlay=[note], seed=1)), TextMark("highlight", "ทราบแ"))

    assert "| งวดที่หนึ่ง | รับ==ทราบแ==ล้ว |" in markdown_page(source, FakeEngine([grid]))


# Where the converter changes what the engine read


def test_a_mark_stays_on_its_words_when_the_engine_reads_spaces_before_them() -> None:
    read = f"  {CLAUSE}"
    source = marked(scan(), over("highlight", [read], "ส่งงาน"))

    assert markdown_page(source, FakeEngine([read])) == "ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน"


def test_a_mark_on_the_word_after_a_list_marker_leaves_out_the_space_put_in_before_it() -> None:
    read = "(1)ส่งรายงานความก้าวหน้า"
    source = marked(scan(), over("highlight", [read], "ส่งรายงาน"))

    assert [run[0] for run in word_runs(source, FakeEngine([read])) if run[1] == "green"] == ["ส่งรายงาน"]


@pytest.mark.parametrize(
    ("read", "passage", "shown"),
    [
        ("(1)ส่งรายงานความก้าวหน้า", "รายงาน", "- (1) ส่ง==รายงาน==ความก้าวหน้า"),
        ("(1)ส่งรายงานความก้าวหน้า", "(1)", "- ==(1)== ส่งรายงานความก้าวหน้า"),
        ("(1)ส่งรายงานความก้าวหน้า", "(1)ส่ง", "- ==(1) ส่ง==รายงานความก้าวหน้า"),
        ("-ส่งรายงานความก้าวหน้า", "รายงาน", "- ส่ง==รายงาน==ความก้าวหน้า"),
    ],
)
def test_a_mark_stays_on_its_words_after_a_list_marker_read_joined_to_the_first(read: str, passage: str, shown: str) -> None:
    source = marked(scan(), over("highlight", [read], passage))

    assert markdown_page(source, FakeEngine([read])) == shown


def test_a_mark_stays_on_its_words_after_a_bullet_ocr_did_not_read() -> None:
    read = "ส่งรายงานความก้าวหน้า"
    source = marked(pdf(Scan([f"• {read}"])), over("highlight", [read], "รายงาน"))

    assert markdown_page(source, FakeEngine([read])) == "- ส่ง==รายงาน==ความก้าวหน้า"


@pytest.mark.parametrize("tells_places", [True, False])
def test_marks_stay_on_their_words_beside_a_check_box_taken_out_of_the_line(tells_places: bool) -> None:
    printed: list[DrawnLine] = [
        Styled("ระยะเวลาโครงการไม่เกิน", size=12, y=TOP),
        CheckBox(208, TOP, "tick"),
        Styled("12 เดือน", size=12, x=223, y=TOP),
    ]
    read = Styled("ระยะเวลาโครงการไม่เกิน12 เดือน", size=12, y=TOP)
    page = pdf(Scan(printed, dpi=150))
    for boxes, shown in (
        (((120, 86, 162, 104),), "ระยะเวลา==โครงการ==ไม่เกิน ☒ 12 เดือน"),
        (((230, 86, 254, 104),), "ระยะเวลาโครงการไม่เกิน ☒ 12 ==เดือน=="),
    ):
        source = marked(page, TextMark("highlight", boxes))
        assert markdown_page(source, FakeEngine([read], tells_places=tells_places)) == shown


def test_words_beside_a_check_box_are_found_where_the_engine_read_them() -> None:
    # The fake engine takes all letters to be as wide, so telling by their usual widths would find "fill" further on.
    printed: list[DrawnLine] = [Styled("MMMMMM fill till", size=12, y=TOP), CheckBox(172, TOP, "tick"), Styled("12", size=12, x=187, y=TOP)]
    read = Styled("MMMMMM fill till12", size=12, y=TOP)
    source = marked(pdf(Scan(printed, dpi=150)), TextMark("highlight", ((114, 86, 138, 104),)))

    page = markdown_page(source, FakeEngine([read])).replace("<mark>", "").replace("</mark>", "")

    assert page == "MMMMMM ==fill== till ☒ 12"


def test_a_mark_on_a_check_box_alone_shows_on_it() -> None:
    lines: list[str | Styled | CheckBox] = [Styled("สถานะ", size=12, y=TOP), CheckBox(120, TOP, "tick"), Styled("วิสาหกิจ", size=12, x=135, y=TOP)]
    source = marked(pdf(Scan(lines, dpi=150)), TextMark("highlight", ((119, 86, 133, 104),)))

    assert markdown_page(source, FakeEngine(lines)) == "สถานะ ==☒== วิสาหกิจ"


# Every kind of OCR page, however it lies


def test_marks_show_on_an_ocr_page_that_is_not_a_scan() -> None:
    lines = [CLAUSE] * 5
    for page in (pdf(Drawn(lines)), remapped(pdf(["การดำเนินงานตามสัญญา"] * 5), KAR_AS_KAM)):
        source = marked(page, TextMark("highlight", (passage_box([CLAUSE], "ส่งงาน"),)))

        result = convert(source, ocr=FakeEngine(lines))

        assert [each.kind for each in result.summary.pages] == ["ocr"]
        assert page_texts(result.output.decode("utf-8")) == [f"ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน{CLAUSE * 4}"]


PRICES = ["ตารางราคางานพัฒนาระบบ", "ค่าตอบแทนผู้วิจัย 100,000 บาท", "ค่าวัสดุและอุปกรณ์ 30,000 บาท", "รวมทั้งสิ้น 142,500 บาท"]
MARKED_PRICES = "".join(PRICES).replace("30,000", "==30,000==")


@pytest.mark.parametrize("turn", [90, 180, 270])
@pytest.mark.parametrize("tells_places", [True, False])
def test_marks_land_on_the_right_words_of_a_page_scanned_sideways_or_upside_down(
    turn: Literal[90, 180, 270], tells_places: bool
) -> None:
    upside_down = turn == 180
    page = Scan(PRICES, dpi=50, sideways=0 if turn == 180 else turn, upside_down=upside_down)
    read = UpsideDown(PRICES) if turn == 180 else Sideways(PRICES, turn)
    sheet = A4 if upside_down else A4[::-1]
    on_the_page: Box = turned_box(passage_box(PRICES, "30,000"), 360 - turn, *sheet)

    source = marked(pdf(page), TextMark("highlight", (on_the_page,)))

    assert markdown_page(source, FakeEngine(read, tells_places=tells_places)) == MARKED_PRICES


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_a_mark_over_the_upper_half_of_a_line_only_grazes_its_letters_however_the_page_lies(turn: Literal[0, 90, 180, 270]) -> None:
    # A box leaves more room over its letters than under them, for the marks above Thai letters.
    page = Scan(PRICES, dpi=50, sideways=turn if turn in (90, 270) else 0, upside_down=turn == 180)
    read = UpsideDown(PRICES) if turn == 180 else Sideways(PRICES, turn) if turn else PRICES
    sheet = A4[::-1] if turn in (90, 270) else A4
    x0, y0, x1, y1 = passage_box(PRICES, "30,000")
    middle = (y0 + y1) / 2 + 0.02 * (y1 - y0)

    for half, shown in (((x0, y0, x1, middle), "".join(PRICES)), ((x0, middle, x1, y1), MARKED_PRICES)):
        source = marked(pdf(page), TextMark("highlight", (turned_box(half, (360 - turn) % 360, *sheet),)))
        assert markdown_page(source, FakeEngine(read)).split("\n")[-1] == shown


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_marks_land_on_the_right_words_of_a_scan_the_pdf_stores_turned(rotation: Literal[90, 180, 270]) -> None:
    source = marked(pdf(Rotated(Scan([CLAUSE], dpi=50), rotation)), over("highlight", [CLAUSE], "ส่งงาน"))

    assert markdown_page(source, FakeEngine([CLAUSE])) == "ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน"


@pytest.mark.parametrize("angle", [-3.0, 3.0])
def test_marks_land_on_the_right_words_of_a_page_scanned_askew(angle: float) -> None:
    # The engine straightens its boxes, which by the page's sides lie a line away from what is printed there.
    lines = [f"ข้อ {number} ผู้รับจ้างต้องส่งงาน" for number in range(1, 31)]
    x0, y0, x1, y1 = passage_box(lines[:20], "20 ผู้รับจ้าง")
    middle = (y0 + y1) / 2
    stroke = tuple(scanned_askew((x, middle), angle, A4) for x in (x0, x1))

    page = markdown_page(marked(pdf(Scan(lines, dpi=50, angle=angle)), Stroke(stroke, width=12)), FakeEngine(Askew(lines, angle)))

    assert page.count("==") == 2
    assert "ข้อ ==20 ผู้รับจ้าง==ต้องส่งงาน" in page


# Text from the text layer, and marks over no text


def test_text_typed_over_a_scan_is_marked_by_character() -> None:
    typed = Styled("รับทราบแล้ว", y=600)
    page = pdf(Scan([CLAUSE] * 20, dpi=50, overlay=[typed]))
    source = marked(page, TextMark("strikeout", "ทราบแ"), over("highlight", [CLAUSE], "ส่งงาน"))

    result = markdown_page(source, FakeEngine([CLAUSE] * 20))

    assert "รับ~~ทราบแ~~ล้ว" in result
    assert result.startswith("ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน")


def test_a_mark_where_ocr_read_nothing_is_reported_with_its_page() -> None:
    source = pdf(*[Scan([CLAUSE], dpi=50)] * 2)
    source = marked(source, TextMark("highlight", ((72, 500, 300, 520),)), over("underline", [CLAUSE], "ส่งงาน"), page=1)

    result = convert(source, ocr=FakeEngine([CLAUSE], [CLAUSE]))

    assert counts(result) == [(0, 0), (1, 1)]
    assert "เครื่องหมายที่ไม่ได้อยู่บนข้อความใดในผลลัพธ์ 1 จุด ในหน้า 2 ควรตรวจกับต้นฉบับ" in result.output.decode("utf-8")


# What the engine sees


def test_the_engine_reads_the_page_without_its_marks() -> None:
    # A strikeout runs through the letters, and a highlight changes their ground: read with them, the text could change.
    drawn = [f"{CLAUSE} {number}" for number in range(5)]
    for page in (scan(), pdf(Drawn(drawn))):
        source = marked(page, over("strikeout", [CLAUSE], CLAUSE), Stroke(((72, 300), (300, 300)), width=14))
        plain, with_marks = FakeEngine([CLAUSE]), FakeEngine([CLAUSE])

        convert(page, ocr=plain)
        convert(source, ocr=with_marks)

        assert [image.samples for image in with_marks.images] == [image.samples for image in plain.images]
