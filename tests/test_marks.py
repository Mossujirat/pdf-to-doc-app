"""Marked passages: what someone highlighted, underlined or struck out in a PDF program shows on the
same text in both outputs, and the summary counts it."""

from dataclasses import replace
from typing import Literal

import pymupdf
import pytest
from docx_reader import paragraphs, read_docx, runs
from markdown_reader import page_texts
from pdf_builder import (
    HIDDEN,
    LEFT,
    LINE_HEIGHT,
    NO_VIEW,
    TOP,
    Cell,
    Grid,
    Line,
    Picture,
    Rotated,
    Scan,
    Spaced,
    Stroke,
    Styled,
    TextMark,
    Turn,
    highlighted,
    marked,
    passage_boxes,
    pdf,
)
from test_ocr_pages import THAI_LEFT, THAI_RIGHT
from test_row_labels import ABOVE, BELOW, COSTS, COSTS_TABLE, budget
from test_text_pages import two_columns_drawn

from pdf_to_doc import ConversionResult, convert

CLAUSE = "ผู้รับจ้างต้องส่งงานภายในเจ็ดวัน"
SARA_AA, SARA_AM, NIKHAHIT, MAI_EK, SARA_II = "\u0e32", "\u0e33", "\u0e4d", "\u0e48", "\u0e35"


def markdown_pages(source: bytes) -> list[str]:
    return page_texts(convert(source).output.decode("utf-8"))


def summary_of(result: ConversionResult) -> str:
    return result.output.decode("utf-8").split("<!-- page 1 -->")[0]


def word_box(source: bytes, passage: str) -> tuple[tuple[float, float, float, float], ...]:
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        return passage_boxes(doc[0], passage)


def word_runs(source: bytes) -> list[tuple[str, str | None, bool, bool]]:
    """Each run on the first page of the DOCX: its text, its highlight, and whether it is underlined and struck out."""
    [blocks, *_] = read_docx(convert(source, to="docx").output).pages
    return [
        (run.text, run.highlight, run.underline, run.strikethrough)
        for block in blocks
        for paragraph in paragraphs(block)
        for run in runs(paragraph)
    ]


def marked_runs(source: bytes) -> list[tuple[str, str | None, bool, bool]]:
    """The runs of `word_runs` that show some mark."""
    return [run for run in word_runs(source) if run[1:] != (None, False, False)]


# What counts as a mark


@pytest.mark.parametrize(
    ("kind", "in_markdown", "in_word"),
    [
        ("highlight", "==ภายในเจ็ดวัน==", ("ภายในเจ็ดวัน", "green", False, False)),
        ("underline", "<u>ภายในเจ็ดวัน</u>", ("ภายในเจ็ดวัน", None, True, False)),
        ("squiggly", "<u>ภายในเจ็ดวัน</u>", ("ภายในเจ็ดวัน", None, True, False)),
        ("strikeout", "~~ภายในเจ็ดวัน~~", ("ภายในเจ็ดวัน", None, False, True)),
    ],
)
def test_each_kind_of_mark_shows_on_its_text_in_both_outputs(
    kind: str, in_markdown: str, in_word: tuple[str, str | None, bool, bool]
) -> None:
    source = marked(pdf([CLAUSE]), TextMark(kind, "ภายในเจ็ดวัน"))  # type: ignore[arg-type]

    assert markdown_pages(source) == [f"ผู้รับจ้างต้องส่งงาน{in_markdown}"]
    assert word_runs(source) == [("ผู้รับจ้างต้องส่งงาน", None, False, False), in_word]


def strokes_over(source: bytes, line: int, x0: float, x1: float, *, slant: float = 0, off: float = 0, **pen: object) -> bytes:
    """The PDF with a stroke along one of its lines, `slant` points lower at its end, `off` its letters' middle."""
    y = TOP + line * LINE_HEIGHT - 5 + off
    points = tuple((x0 + (x1 - x0) * share / 20, y + slant * share / 20) for share in range(21))
    return marked(source, Stroke(points, **{"width": 14, **pen}))  # type: ignore[arg-type]


def test_a_highlighter_stroke_drawn_by_hand_is_a_highlight() -> None:
    source = strokes_over(pdf([CLAUSE]), 0, LEFT - 3, 400)

    assert markdown_pages(source) == [f"=={CLAUSE}=="]


def test_a_highlighter_dot_marks_the_letter_under_it() -> None:
    [(x0, _, x1, _)] = word_box(pdf([CLAUSE]), "ภ")
    dot = ((x0 + x1) / 2, TOP - 5)

    for points in ((dot,), (dot, dot)):
        assert markdown_pages(marked(pdf([CLAUSE]), Stroke(points, width=10))) == ["ผู้รับจ้างต้องส่งงาน==ภ==ายในเจ็ดวัน"]


@pytest.mark.parametrize("turn", [0, 90])
def test_the_corners_of_a_mark_can_come_in_either_order(turn: Turn) -> None:
    # Row by row, as most programs write them, or in order round the box, as the PDF standard has them.
    page = pdf([*[CLAUSE] * 3, Styled("รายงานประจำปี", x=300, y=500, turn=turn)])
    source = marked(page, TextMark("highlight", "ประจำปี"))
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        [annotation] = doc[0].annots()
        points = [float(number) for number in doc.xref_get_key(annotation.xref, "QuadPoints")[1].strip("[]").split()]
        round_the_box = [*points[0:4], *points[6:8], *points[4:6]]
        doc.xref_set_key(annotation.xref, "QuadPoints", f"[{' '.join(map(str, round_the_box))}]")
        in_order = doc.tobytes()

    for each in (source, in_order):
        assert markdown_pages(each)[0].endswith("รายงาน==ประจำปี==")


def test_a_mark_the_page_holds_itself_shows_as_one_it_refers_to() -> None:
    # A page's list of annotations can hold one written out in full, not only references to them.
    source = marked(pdf([CLAUSE]), TextMark("highlight", "ภายในเจ็ดวัน"))
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        [annotation] = doc[0].annots()
        doc.xref_set_key(doc[0].xref, "Annots", f"[{doc.xref_object(annotation.xref, compressed=True)}]")
        source = doc.tobytes()

    assert markdown_pages(source) == ["ผู้รับจ้างต้องส่งงาน==ภายในเจ็ดวัน=="]


def test_pen_strokes_shapes_and_hidden_marks_change_nothing() -> None:
    plain = pdf([CLAUSE] * 12)
    box = (LEFT, TOP - 20, 400, TOP + 8)

    for source in (
        strokes_over(plain, 0, LEFT, 400, highlighter=False),
        highlighted(plain, box),  # a filled rectangle, in a highlighter's yellow
        marked(plain, TextMark("highlight", CLAUSE, flags=HIDDEN)),
        marked(plain, TextMark("strikeout", CLAUSE, flags=NO_VIEW)),
        strokes_over(plain, 0, LEFT, 400, flags=HIDDEN),
    ):
        assert convert(source).output == convert(plain).output


# Which characters it covers


def test_a_vowel_or_tone_mark_goes_with_its_consonant() -> None:
    # The box ends at the consonant's right edge, where the marks written on it have no width of their own.
    for word, part, shown in (
        ("วันที่ลงนาม", "ท", "วัน==ที่==ลงนาม"),
        ("ผู้อื่นใด", "อ", "ผู้==อื่==นใด"),
        ("การทำงาน", "ท", "การ==ทำ==งาน"),
    ):
        assert markdown_pages(marked(pdf([word]), TextMark("highlight", part))) == [shown]


def test_a_mark_stays_on_its_words_where_the_text_before_it_is_repaired() -> None:
    # A tone mark stored before its vowel, sara am in two characters, and a space before a tone mark.
    broken = f"ท{MAI_EK}{SARA_II}ท{NIKHAHIT}{SARA_AA}การท {MAI_EK}อ"
    source = marked(pdf([f"{broken}ส่งงานตามแผน"]), TextMark("highlight", "ส่งงาน"))

    assert markdown_pages(source) == [f"ท{SARA_II}{MAI_EK}ท{SARA_AM}การท{MAI_EK}อ==ส่งงาน==ตามแผน"]


def test_a_letter_repaired_from_several_characters_is_marked_whole() -> None:
    # Sara am stored as two characters, the second highlighted; and a tone mark stored after a space.
    for stored, part, shown in (
        (f"งานท{NIKHAHIT}{SARA_AA}ได้", f"{SARA_AA}ได้", f"งาน==ท{SARA_AM}ได้=="),
        (f"การท {MAI_EK}อ", "การท", f"==การท{MAI_EK}==อ"),
    ):
        assert markdown_pages(marked(pdf([stored]), TextMark("highlight", part))) == [shown]


def test_spaces_at_the_ends_of_a_mark_are_left_out() -> None:
    page = pdf(["The parties sign the contract in Bangkok"])
    [(x0, y0, x1, y1)] = word_box(page, "sign the contract")

    source = marked(page, TextMark("strikeout", ((x0 - 4, y0, x1 + 4, y1),)))

    assert markdown_pages(source) == ["The parties ~~sign the contract~~ in Bangkok"]


def test_a_mark_over_several_lines_shows_on_all_of_them() -> None:
    lines = ["ผู้รับจ้างต้องส่งงานภายในเจ็ดวัน", "นับจากวันที่ลงนามในสัญญา and must ", "report every month"]
    source = marked(pdf(lines), TextMark("highlight", "ภายในเจ็ดวันนับจากวันที่ลงนามในสัญญา and must report"))

    assert markdown_pages(source) == [
        "ผู้รับจ้างต้องส่งงาน==ภายในเจ็ดวันนับจากวันที่ลงนามในสัญญา and must report== every month"
    ]


def test_a_mark_across_two_paragraphs_shows_on_both_and_counts_as_one() -> None:
    source = marked(pdf(["ย่อหน้าแรกของเอกสาร", "", "ย่อหน้าที่สองของเอกสาร"]), TextMark("underline", "ของเอกสารย่อหน้าที่สอง"))

    result = convert(source)

    assert page_texts(result.output.decode("utf-8")) == ["ย่อหน้าแรก<u>ของเอกสาร</u>\n\n<u>ย่อหน้าที่สอง</u>ของเอกสาร"]
    assert [page.underlines for page in result.summary.pages] == [1]


def test_marks_show_in_headings_and_list_items() -> None:
    lines: list[Line] = [
        Styled("ขอบเขตของงาน", size=24),
        "",
        "1. ส่งรายงานทุกเดือน",
        "• ส่งแผนการดำเนินงาน",
        "",
        Styled("เงื่อนไขการจ่ายเงิน", bold=True),
        "",
        *[CLAUSE] * 3,
    ]
    source = marked(
        pdf(lines),
        TextMark("highlight", "ของงาน"),
        TextMark("strikeout", "1. ส่งรายงาน"),
        TextMark("underline", "• ส่งแผน"),
        TextMark("highlight", "การจ่ายเงิน"),
    )

    [page] = markdown_pages(source)

    assert page.split("\n\n")[:3] == [
        "# ขอบเขต==ของงาน==",
        "- ~~1. ส่งรายงาน~~ทุกเดือน\n- <u>ส่งแผน</u>การดำเนินงาน",
        "## เงื่อนไข==การจ่ายเงิน==",
    ]
    assert marked_runs(source) == [
        ("ของงาน", "green", False, False),
        ("1. ส่งรายงาน", None, False, True),
        ("ส่งแผน", None, True, False),
        ("การจ่ายเงิน", "green", False, False),
    ]


def test_a_mark_stays_on_its_words_after_a_tab_stop() -> None:
    source = marked(pdf([Spaced(("วันที่เริ่มงาน", "1 มกราคม 2569"), gap=60)]), TextMark("highlight", "มกราคม"))

    assert markdown_pages(source) == ["วันที่เริ่มงาน 1 ==มกราคม== 2569"]


# In tables


PAYMENTS = Grid((("งวดที่", "จำนวนเงิน"), ("1", "5,000 บาท")), widths=(100, 150))


def test_marks_show_in_the_cells_of_a_plain_table() -> None:
    source = marked(pdf([PAYMENTS]), TextMark("highlight", "จำนวน"), TextMark("strikeout", "5,000"))

    assert markdown_pages(source) == ["| งวดที่ | ==จำนวน==เงิน |\n| --- | --- |\n| 1 | ~~5,000~~ บาท |"]
    assert marked_runs(source) == [("จำนวน", "green", False, False), ("5,000", None, False, True)]


def test_a_mark_shows_on_a_cells_wrapped_lines_and_on_each_line_that_keeps_its_break() -> None:
    wrapped = Cell("ส่งรายงานฉบับแรกและ\nฉบับที่สองพร้อมกัน")
    grid = Grid((("งาน", "ผู้รับผิดชอบ"), (wrapped, "ฝ่ายวิจัย\nฝ่ายแผน")), widths=(150, 200))
    source = marked(pdf([grid]), TextMark("highlight", "ฉบับแรกและฉบับที่สอง"), TextMark("underline", "ฝ่ายวิจัยฝ่าย"))

    result = convert(source)

    assert page_texts(result.output.decode("utf-8")) == [
        "| งาน | ผู้รับผิดชอบ |\n| --- | --- |\n"
        "| ส่งรายงาน==ฉบับแรกและฉบับที่สอง==พร้อมกัน | <u>ฝ่ายวิจัย</u><br><u>ฝ่าย</u>แผน |"
    ]
    assert [(page.highlights, page.underlines) for page in result.summary.pages] == [(1, 1)]


def test_a_mark_stays_on_its_words_after_a_tab_stop_in_a_cell() -> None:
    grid = Grid((("ตำแหน่ง", "ผู้รับทุน"), ("ผู้วิจัย", "นาย\tสมชาย\tใจดี")), widths=(100, 250))
    source = marked(pdf([grid]), TextMark("highlight", "ใจดี"))

    assert markdown_pages(source) == ["| ตำแหน่ง | ผู้รับทุน |\n| --- | --- |\n| ผู้วิจัย | นาย สมชาย ==ใจดี== |"]


def test_a_mark_on_a_name_set_beside_a_table_shows_in_the_cell_it_becomes() -> None:
    source = marked(pdf([ABOVE, budget(*COSTS), BELOW]), TextMark("highlight", "ค่าเดินทาง"))

    table = COSTS_TABLE.replace("ค่าเดินทาง", "==ค่าเดินทาง==")
    assert markdown_pages(source) == [f"{ABOVE}\n\n{table}\n\n{BELOW}"]


def test_marks_stay_on_items_stacked_in_cells_that_become_rows() -> None:
    grid = Grid((("งวดที่", "จำนวนเงิน"), ("1\n2", "5,000 บาท\n7,000 บาท")), widths=(100, 200))
    source = marked(pdf([grid]), TextMark("highlight", "7,000"))

    assert markdown_pages(source) == [
        "| งวดที่ | จำนวนเงิน |\n| --- | --- |\n| 1 | 5,000 บาท |\n| 2 | ==7,000== บาท |"
    ]


def test_marks_show_in_the_cells_of_a_table_with_merged_cells() -> None:
    grid = Grid(
        ((Cell("รายการ", rowspan=2), Cell("งบประมาณ <บาท>", colspan=2)), ("ปีแรก", "ปีที่สอง"), ("ค่าเดินทาง", "5,000", "7,000")),
        widths=(100, 100, 100),
    )
    source = marked(
        pdf([grid]), TextMark("highlight", "รายการ"), TextMark("strikeout", "งบประมาณ <บาท>"), TextMark("underline", "7,000")
    )

    assert markdown_pages(source) == [
        '<table>\n<tr><td rowspan="2">==รายการ==</td><td colspan="2">~~งบประมาณ &lt;บาท&gt;~~</td></tr>\n'
        "<tr><td>ปีแรก</td><td>ปีที่สอง</td></tr>\n"
        "<tr><td>ค่าเดินทาง</td><td>5,000</td><td><u>7,000</u></td></tr>\n</table>"
    ]
    assert "".join(run[0] for run in marked_runs(source)) == "รายการงบประมาณ <บาท>7,000"


def test_a_mark_across_several_cells_shows_in_each_and_counts_as_one() -> None:
    page = pdf([replace(PAYMENTS, y=200)])
    second_row = (LEFT + 2, 214.0, LEFT + 248, 238.0)

    for source in (
        marked(page, TextMark("highlight", "15,000 บาท")),  # a box for each cell's text
        marked(page, TextMark("highlight", (second_row,))),  # or one box for the whole row
    ):
        result = convert(source)
        assert page_texts(result.output.decode("utf-8")) == ["| งวดที่ | จำนวนเงิน |\n| --- | --- |\n| ==1== | ==5,000 บาท== |"]
        assert [(each.highlights, each.marks_over_no_text) for each in result.summary.pages] == [(1, 0)]


def test_a_mark_over_a_cell_without_text_is_over_no_text_and_does_not_fill_the_cell() -> None:
    # A schedule, where a cell filled on the page itself shows as one: its shade is no text either.
    grid = Grid((("งาน", "ปีที่ 1", "ปีที่ 2", "ปีที่ 3"), ("ส่งแผน", "", "", Cell("", fill=128))), widths=(100, 80, 80, 80), y=200)
    source = pdf([grid])
    for column in (100, 260):  # the first year's cell and the third's
        source = strokes_over(source, 0, LEFT + column, LEFT + column + 80, off=227 - TOP + 5, width=28)

    result = convert(source)

    assert page_texts(result.output.decode("utf-8")) == [
        "| งาน | ปีที่ 1 | ปีที่ 2 | ปีที่ 3 |\n| --- | --- | --- | --- |\n| ส่งแผน |  |  | ■ |"
    ]
    assert [(each.highlights, each.marks_over_no_text) for each in result.summary.pages] == [(0, 2)]


def test_a_vertical_bar_in_a_marked_cell_is_still_escaped() -> None:
    grid = Grid((("รหัส", "ชื่อ"), ("A|B", "ทดสอบ")), widths=(100, 100))

    for passage, shown in (("A|B", r"==A\|B=="), ("|", r"A==\|==B"), ("A", r"==A==\|B")):
        source = marked(pdf([grid]), TextMark("highlight", passage))
        assert markdown_pages(source) == [f"| รหัส | ชื่อ |\n| --- | --- |\n| {shown} | ทดสอบ |"]


# Sideways text


@pytest.mark.parametrize("turn", [90, 270])
def test_marks_show_in_a_tables_sideways_headers(turn: Turn) -> None:
    header = (Cell("งบบุคลากร\nและค่าตอบแทน", turn=turn), Cell("ค่าใช้สอย", turn=turn))
    page = pdf([Grid((("ปี", *header), ("๑", "120", "35")), widths=(60, 60, 60))])

    source = marked(page, TextMark("highlight", "บุคลากร"), TextMark("strikeout", "ตอบแทน"), TextMark("underline", "ใช้สอย"))

    assert markdown_pages(source) == [
        "| ปี | งบ==บุคลากร==<br>และค่า~~ตอบแทน~~ | ค่า<u>ใช้สอย</u> |\n| --- | --- | --- |\n| ๑ | 120 | 35 |"
    ]


@pytest.mark.parametrize("turn", [90, 270])
def test_marks_show_on_sideways_text_outside_tables(turn: Turn) -> None:
    page = pdf([*[CLAUSE] * 3, Styled("รายงานประจำปี 2569", x=300, y=400, turn=turn)])
    [(x0, y0, x1, y1)] = word_box(page, "ประจำปี")
    along = tuple(((x0 + x1) / 2, y0 + (y1 - y0) * share / 10) for share in range(11))  # a stroke down the page

    for mark in (TextMark("highlight", "ประจำปี"), Stroke(along, width=14)):
        assert markdown_pages(marked(page, mark))[0].endswith("รายงาน==ประจำปี== 2569")


# On pages the PDF stores turned


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_marks_land_on_the_right_words_on_a_page_stored_turned(rotation: Literal[90, 180, 270]) -> None:
    grid = Grid((("งวดที่", Cell("จำนวนเงิน", turn=90)), ("1", "5,000 บาท")), widths=(100, 150), y=250)
    page = pdf(Rotated([CLAUSE, "", "ผู้ว่าจ้างจ่ายเงินทุกเดือน", grid], rotation))
    [(x0, _, x1, _)] = word_box(page, "ทุกเดือน")
    source = marked(
        strokes_over(page, 2, x0, x1),
        TextMark("highlight", "ส่งงาน"),
        TextMark("underline", "ภายในเจ็ด"),
        TextMark("strikeout", "5,000"),
        TextMark("underline", "จำนวน"),
    )

    assert markdown_pages(source) == [
        "ผู้รับจ้างต้อง==ส่งงาน==<u>ภายในเจ็ด</u>วัน\n\nผู้ว่าจ้างจ่ายเงิน==ทุกเดือน==\n\n"
        "| งวดที่ | <u>จำนวน</u>เงิน |\n| --- | --- |\n| 1 | ~~5,000~~ บาท |"
    ]


# In columns


@pytest.mark.parametrize("drawn_across", [True, False])
def test_a_mark_in_one_column_does_not_touch_the_other(drawn_across: bool) -> None:
    page = pdf(two_columns_drawn(THAI_LEFT, THAI_RIGHT, across=drawn_across))
    # Each over the second line's end and the third's start, on the same height of the page.
    in_left = word_box(page, "ที่ได้รับอนุมัติจากผู้ให้ทุน") + word_box(page, "และจะรายงานผล")
    in_right = word_box(page, "ของงานที่ผู้รับทุนส่ง") + word_box(page, "โดยแต่ละงวด")

    result = convert(marked(page, TextMark("highlight", in_left), TextMark("strikeout", in_right)))

    left, right = (
        "".join(lines).replace(passage, f"{around}{passage}{around}")
        for lines, passage, around in (
            (THAI_LEFT, "ที่ได้รับอนุมัติจากผู้ให้ทุนและจะรายงานผล", "=="),
            (THAI_RIGHT, "ของงานที่ผู้รับทุนส่งโดยแต่ละงวด", "~~"),
        )
    )
    assert page_texts(result.output.decode("utf-8")) == [f"{left}\n\n{right}"]
    assert "==" in left and "~~" in right
    assert [(each.highlights, each.strikeouts, each.marks_over_no_text) for each in result.summary.pages] == [(1, 1, 0)]


# Several marks


def test_two_kinds_of_mark_on_the_same_text_both_show() -> None:
    source = marked(pdf([CLAUSE]), TextMark("strikeout", "เจ็ดวัน"), TextMark("highlight", "เจ็ดวัน"), TextMark("underline", "เจ็ดวัน"))

    assert markdown_pages(source) == ["ผู้รับจ้างต้องส่งงานภายใน<u>==~~เจ็ดวัน~~==</u>"]
    assert word_runs(source)[1:] == [("เจ็ดวัน", "green", True, True)]


def test_marks_that_overlap_in_part_still_nest_and_never_open_or_close_at_a_space() -> None:
    page = pdf(["one two three four five"])

    for first, second, shown in (
        ("one two three", "two three four", "==one ~~two three~~== ~~four~~ five"),
        ("two three four", "one two three", "~~one~~ ==~~two three~~ four== five"),
        ("one two three four", "two", "==one ~~two~~ three four== five"),
    ):
        source = marked(page, TextMark("highlight", first), TextMark("strikeout", second))
        assert markdown_pages(source) == [shown]


def test_two_highlights_that_touch_are_marked_as_one_stretch() -> None:
    source = marked(pdf([CLAUSE]), TextMark("highlight", "ส่งงาน"), TextMark("highlight", "ภายในเจ็ดวัน"))

    result = convert(source)

    assert page_texts(result.output.decode("utf-8")) == ["ผู้รับจ้างต้อง==ส่งงานภายในเจ็ดวัน=="]
    assert [page.highlights for page in result.summary.pages] == [2]


def test_an_underline_goes_round_a_strikeout_so_that_markdown_reads_both() -> None:
    # Between a letter and the "<" of a tag, "~~" opens no strikethrough by CommonMark's rules.
    source = marked(pdf([CLAUSE]), TextMark("strikeout", "ภายในเจ็ดวัน"), TextMark("underline", "เจ็ดวัน"))

    assert markdown_pages(source) == ["ผู้รับจ้างต้องส่งงาน~~ภายใน~~<u>~~เจ็ดวัน~~</u>"]


# Strokes that wander


@pytest.mark.parametrize("slant", [-8, 8])
def test_a_slanting_stroke_marks_the_line_it_was_drawn_over(slant: float) -> None:
    source = strokes_over(pdf([CLAUSE] * 3), 1, LEFT - 2, LEFT + 230, slant=slant, off=-slant / 2)

    assert markdown_pages(source) == [f"{CLAUSE}=={CLAUSE}=={CLAUSE}"]


@pytest.mark.parametrize("off", [-7, 7])
def test_a_stroke_that_grazes_the_next_line_does_not_mark_it(off: float) -> None:
    # As wide as the lines are apart, and off the middle of the line it was drawn over.
    source = strokes_over(pdf([CLAUSE] * 3), 1, LEFT - 2, LEFT + 230, off=off, width=22)

    assert markdown_pages(source) == [f"{CLAUSE}=={CLAUSE}=={CLAUSE}"]


# The summary


def test_the_summary_counts_each_kind_with_its_pages_and_says_how_it_is_marked() -> None:
    source = pdf([CLAUSE], [CLAUSE], [CLAUSE])
    for page in (0, 1):
        source = marked(source, TextMark("highlight", "ผู้รับจ้าง"), page=page)
    source = marked(source, TextMark("highlight", "เจ็ดวัน"), TextMark("strikeout", "ภายใน"), page=1)
    source = marked(source, TextMark("squiggly", "ส่งงาน"), page=2)

    in_markdown = summary_of(convert(source))
    in_word = read_docx(convert(source, to="docx").output).summary.text

    assert (
        "ข้อความที่มีผู้ทำเครื่องหมายไว้: ไฮไลต์ 3 จุด ในหน้า 1–2 (ครอบไว้ด้วย `==`), "
        "ขีดเส้นใต้ 1 จุด ในหน้า 3 (ครอบไว้ด้วย `<u>`), ขีดฆ่า 1 จุด ในหน้า 2 (ครอบไว้ด้วย `~~`)" in in_markdown
    )
    assert (
        "ข้อความที่มีผู้ทำเครื่องหมายไว้: ไฮไลต์ 3 จุด ในหน้า 1–2 (ไฮไลต์สีเขียว), "
        "ขีดเส้นใต้ 1 จุด ในหน้า 3 (แสดงด้วยเส้นใต้), ขีดฆ่า 1 จุด ในหน้า 2 (แสดงด้วยเส้นขีดฆ่า)" in in_word
    )
    assert "ไม่ได้อยู่บนข้อความ" not in in_markdown


def test_marks_over_no_text_are_reported_with_their_pages() -> None:
    header, picture = Styled("รายงานประจำปี 2569", y=40), Picture("photo", 200, 120, y=300)
    source = pdf([header, CLAUSE], [header, *[CLAUSE] * 9, picture], [header, "หน้าที่สามของเอกสารนี้"])
    source = marked(source, TextMark("highlight", ((80, 320, 200, 340),)), page=1)
    source = marked(source, TextMark("strikeout", "รายงานประจำปี"), page=2)  # page furniture, left out of the outputs

    result = convert(source)

    assert [(page.highlights, page.strikeouts, page.marks_over_no_text) for page in result.summary.pages] == [(0, 0, 0), (0, 0, 1), (0, 0, 1)]
    assert "เครื่องหมายที่ไม่ได้อยู่บนข้อความใดในผลลัพธ์ 2 จุด ในหน้า 2–3 ควรตรวจกับต้นฉบับ" in summary_of(result)
    assert "ข้อความที่มีผู้ทำเครื่องหมายไว้" not in summary_of(result)


def test_a_mark_whose_file_does_not_say_what_it_covers_is_reported() -> None:
    # Viewers may show it by its picture alone. It lies over text, but the file does not say which.
    source = pymupdf.open(stream=marked(pdf(["เงื่อนไขการจ่ายเงิน"]), TextMark("highlight", "การจ่ายเงิน")), filetype="pdf")
    [mark] = source[0].annots()
    source.xref_set_key(mark.xref, "QuadPoints", "null")

    result = convert(source.tobytes())

    assert [(page.highlights, page.marks_over_no_text) for page in result.summary.pages] == [(0, 1)]


def test_a_mark_over_no_text_is_reported_though_it_touches_a_table() -> None:
    grid = Grid((("งวดที่", "จำนวนเงิน"), ("1", "5,000 บาท")), widths=(100, 150), y=300)
    source = pdf([*[CLAUSE] * 5, grid])  # the table ends 322 points across the page

    result = convert(marked(source, TextMark("highlight", ((310, 290, 500, 310),))))

    assert [page.marks_over_no_text for page in result.summary.pages] == [1]


# Nothing else changes


def without_markings(source: bytes) -> list[str]:
    pages = markdown_pages(source)
    for marking in ("==", "~~", "<u>", "</u>"):
        pages = [page.replace(marking, "") for page in pages]
    return pages


def test_marks_never_change_the_text_or_how_the_page_is_read() -> None:
    lines: list[Line] = [Styled("ขอบเขตของงาน", size=22), "", CLAUSE, CLAUSE, "", "1. ส่งรายงานทุกเดือน", CLAUSE, "", Spaced(("ผู้รับจ้าง", "บริษัท"), gap=90)]
    page = pdf([*lines, replace(PAYMENTS, y=400)])
    over_the_lines = [(LEFT, TOP - 17 + line * LINE_HEIGHT, 430.0, TOP + 4 + line * LINE_HEIGHT) for line in range(len(lines))]
    over_the_table = (LEFT - 5, 380.0, LEFT + 255, 445.0)  # its rules too
    everywhere = (*over_the_lines, over_the_table)

    for kind in ("highlight", "underline", "strikeout"):
        source = marked(page, TextMark(kind, everywhere), TextMark(kind, "ส่งงาน"))
        assert markdown_pages(source) != markdown_pages(page)
        assert without_markings(source) == markdown_pages(page)


def test_a_mark_drawn_as_ruled_boxes_makes_no_table_of_the_text_under_it() -> None:
    # Some programs draw a mark as plain boxes, side by side, as a table's cells lie.
    page = pdf([CLAUSE] * 4)
    boxes = tuple((x, TOP - 17 + line * LINE_HEIGHT, x + 110, TOP + 5 + line * LINE_HEIGHT) for line in range(4) for x in (LEFT, LEFT + 110))

    source = drawn_as_boxes(marked(page, TextMark("highlight", boxes)), boxes)

    assert without_markings(source) == markdown_pages(page)
    assert markdown_pages(source)[0].startswith("==")


def drawn_as_boxes(source: bytes, boxes: tuple[tuple[float, float, float, float], ...]) -> bytes:
    """The PDF, whose first page's one mark is drawn as outlined boxes."""
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        [annotation] = doc[0].annots()
        height = doc[0].rect.height
        paths = " ".join(f"{x0} {height - y1} {x1 - x0} {y1 - y0} re" for x0, y0, x1, y1 in boxes)
        kind, appearance = doc.xref_get_key(annotation.xref, "AP/N")
        assert kind == "xref"
        doc.update_stream(int(appearance.split()[0]), f"0 0 0 RG {paths} S".encode("ascii"))
        data: bytes = doc.tobytes()
        return data


def test_marks_on_a_kept_page_show_on_the_text_typed_over_it_and_all_are_counted() -> None:
    # Words and a table typed over the scan, too little beside what it shows to make it a text page.
    typed: list[Line] = [Styled("รับทราบ", y=600), Grid((("งวดที่ 1", "5,000 บาท"),), widths=(100, 150), y=640)]
    over_the_scan = TextMark("highlight", ((LEFT, TOP - 20, 300, TOP + 5),))
    source = marked(
        pdf(Scan([CLAUSE] * 20, dpi=50, overlay=typed), [CLAUSE]),
        over_the_scan, TextMark("strikeout", "รับทราบ"), TextMark("underline", "5,000"),
    )  # fmt: skip

    result = convert(source, to={"markdown", "docx"}, keep_images=True)

    markdown = result.outputs["markdown"].decode("utf-8")
    assert page_texts(markdown)[0] == "[หน้าสแกน]\n\n~~รับทราบ~~\n\n| งวดที่ 1 | <u>5,000</u> บาท |\n| --- | --- |"
    [page, text_page] = result.summary.pages
    assert (page.kind, page.highlights, page.underlines, page.strikeouts, page.marks_over_no_text) == ("kept", 1, 1, 1, 0)
    assert "ไม่ได้อยู่บนข้อความ" not in result.summary.headline()
    # The mark over the scan itself carries none of the outputs' markings, and the summary says so.
    said = " เครื่องหมายบนภาพของหน้า 1 ที่เก็บเป็นภาพ ไม่ได้แสดงเป็นข้อความ"
    assert said in markdown.splitlines()[0]
    assert said in read_docx(result.outputs["docx"]).summary.text


def test_the_summary_says_nothing_of_marks_in_kept_pages_images_when_only_other_pages_have_marks() -> None:
    source = marked(pdf([CLAUSE], Scan([CLAUSE] * 20, dpi=50)), TextMark("highlight", CLAUSE[:8]))

    assert "เครื่องหมายบนภาพ" not in convert(source, keep_images=True).output.decode("utf-8")
