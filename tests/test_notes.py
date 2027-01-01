"""Notes: what someone wrote in a sticky note or a comment in a PDF program comes out as text in both
outputs, after the text it is beside, and the summary counts it."""

import io
import zipfile
from dataclasses import replace
from typing import Literal

import docx
import pymupdf
import pytest
from docx_reader import A4 as A4_PAGE
from docx_reader import block_text, inline_images, read_docx
from fake_ocr import FakeEngine, Sideways, UpsideDown, passage_box
from generate import KAR_AS_KAM, scanned
from markdown_reader import page_texts
from pdf_builder import (
    AUTHOR,
    HIDDEN,
    LEFT,
    LINE_HEIGHT,
    NO_VIEW,
    STICKY_SIZE,
    SUBJECT,
    TOP,
    Cell,
    Drawn,
    DrawnOn,
    Grid,
    Line,
    Pasted,
    Picture,
    Reply,
    Rotated,
    Scan,
    Sticky,
    Stroke,
    Styled,
    TextMark,
    Typed,
    marked,
    passage_boxes,
    pdf,
    remapped,
)
from test_kept_images import A4_EDGE_TO_EDGE
from test_ocr_pages import THAI_LEFT, THAI_RIGHT
from test_ocr_tables import BOXED_HEADER_ROWS, boxed_header_table
from test_text_pages import two_columns_drawn

from pdf_to_doc import ConversionResult, convert
from pdf_to_doc.layout import Box, turned_box

FIRST, SECOND, THIRD = "ผู้รับจ้างต้องส่งงานภายในเจ็ดวัน", "ผู้ว่าจ้างจ่ายเงินทุกเดือน", "สัญญานี้ทำขึ้นสองฉบับ"
PARAGRAPHS = [FIRST, "", SECOND, "", THIRD]
MARGIN = 540.0  # an icon there lies in the page's right margin
A4 = (595.0, 842.0)


def beside(line: int) -> float:
    """The top of an icon level with a line of the page."""
    return TOP + line * LINE_HEIGHT - 16


def noted(text: str) -> str:
    return f"[โน้ต: {text}]"


def markdown_page(source: bytes, engine: FakeEngine | None = None) -> str:
    [page] = page_texts(convert(source, ocr=engine).output.decode("utf-8"))
    return page


def blocks_of(source: bytes, engine: FakeEngine | None = None) -> list[str]:
    return markdown_page(source, engine).split("\n\n")


def word_page(source: bytes) -> list[str]:
    [blocks] = read_docx(convert(source, to="docx").output).pages
    return [block_text(block) for block in blocks]


def notes_counted(result: ConversionResult) -> list[int]:
    return [page.notes for page in result.summary.pages]


# Which notes


def test_a_sticky_note_comes_out_after_the_paragraph_it_is_beside_in_both_outputs() -> None:
    source = marked(pdf(PARAGRAPHS), Sticky("ขอเลื่อนเป็นสิ้นเดือน", MARGIN, beside(2)))

    shown = [FIRST, SECOND, noted("ขอเลื่อนเป็นสิ้นเดือน"), THIRD]
    assert blocks_of(source) == shown
    assert word_page(source) == shown


def test_a_comment_on_anything_drawn_is_a_note_and_the_drawing_is_not_shown() -> None:
    [(x0, y0, x1, y1)] = word_box(pdf(PARAGRAPHS), "ทุกเดือน")

    for drawn in (
        DrawnOn("circle", (x0 - 5, y0 - 5, x1 + 5, y1 + 5), "ขอแก้"),
        DrawnOn("caret", (x0, y0, x0 + 10, y1), "ขอแก้"),
        Stroke(((x0, y1), (x1, y1)), width=1, highlighter=False, comment="ขอแก้"),
    ):
        assert blocks_of(marked(pdf(PARAGRAPHS), drawn)) == [FIRST, SECOND, noted("ขอแก้"), THIRD]


def word_box(source: bytes, passage: str) -> tuple[Box, ...]:
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        return passage_boxes(doc[0], passage)


@pytest.mark.parametrize("text", ["", "  \r\n ", "\u200b"])
def test_an_empty_comment_changes_nothing(text: str) -> None:
    plain = pdf(PARAGRAPHS)

    assert convert(marked(plain, Sticky(text, MARGIN, beside(2)))).output == convert(plain).output


@pytest.mark.parametrize("flags", [HIDDEN, NO_VIEW, HIDDEN | 4])
def test_a_note_the_file_hides_is_left_out_with_the_replies_to_it(flags: int) -> None:
    plain = pdf(PARAGRAPHS)
    reply = Reply("ตกลง", replies=(Reply("ขอบคุณ"),))

    for mark in (
        Sticky("ขอแก้", MARGIN, beside(2), flags=flags, replies=(reply,)),
        TextMark("highlight", "ทุกเดือน", flags=flags, comment="ขอแก้", replies=(reply,)),
    ):
        assert convert(marked(plain, mark)).output == convert(plain).output


def test_a_hidden_reply_is_left_out_and_the_note_stays() -> None:
    source = marked(pdf([FIRST]), Sticky("ขอแก้", MARGIN, beside(0), replies=(Reply("ตกลง", flags=HIDDEN), Reply("ได้"))))

    assert blocks_of(source) == [FIRST, noted("ขอแก้"), noted("ได้")]


def test_a_review_state_is_left_out_and_the_replies_to_it_stay() -> None:
    state = Reply(f"Accepted set by {AUTHOR}", state=True, replies=(Reply("ขอบคุณ"),))
    source = marked(pdf([FIRST]), Sticky("ขอแก้", MARGIN, beside(0), replies=(state,)))

    assert blocks_of(source) == [FIRST, noted("ขอแก้"), noted("ขอบคุณ")]


def test_the_text_of_an_annotation_grouped_with_another_is_left_out() -> None:
    # As a tool that replaces text makes them: a caret with the comment, grouped with a strikeout.
    source = marked(pdf([FIRST]), Sticky("ขอแก้", MARGIN, beside(0), replies=(Reply("ของกลุ่ม", grouped=True),)))

    assert blocks_of(source) == [FIRST, noted("ขอแก้")]


def test_a_comment_that_says_only_what_its_passage_says_is_left_out() -> None:
    two_lines = ["ผู้รับจ้างต้องส่งงานภายในเจ็ดวัน", "นับจากวันที่ลงนาม"]

    for passage, comment in (
        ("ภายในเจ็ดวัน", "ภายในเจ็ดวัน"),
        ("เจ็ดวันนับจาก", "เจ็ดวัน\r\nนับ จาก "),
        ("ลงนาม", "ลงน\u200bาม"),
    ):
        plain = TextMark("highlight", passage)
        assert markdown_page(marked(pdf(two_lines), replace(plain, comment=comment))) == markdown_page(marked(pdf(two_lines), plain))
        assert noted(f"{comment.split()[0]} ครับ".replace("\u200b", "")) in markdown_page(
            marked(pdf(two_lines), replace(plain, comment=f"{comment.split()[0]} ครับ"))
        )


def test_replies_to_a_comment_that_repeats_its_passage_stay() -> None:
    source = marked(pdf([FIRST, "", SECOND]), TextMark("highlight", "ส่งงาน", comment="ส่งงาน", replies=(Reply("ส่งงาน"),)))

    assert blocks_of(source) == ["ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน", noted("ส่งงาน"), SECOND]


def test_a_comment_that_repeats_its_passage_is_left_out_wherever_the_passage_goes() -> None:
    header = Styled("รายงานประจำปี", y=40)
    repeats = TextMark("highlight", "ประจำปี", comment="ประจำปี")
    furniture = marked(pdf([header, FIRST], [header, SECOND]), repeats)
    # On a page whose text layer cannot be trusted, a program copies what the layer says, not what the page shows.
    untrusted = marked(remapped(pdf(["การดำเนินงานตามสัญญา"] * 5), KAR_AS_KAM), TextMark("highlight", "กำรดำเนินงำน", comment="กำรดำเนินงำน"))

    assert notes_counted(convert(furniture)) == [0, 0]
    assert notes_counted(convert(untrusted, ocr=FakeEngine(["การดำเนินงานตามสัญญา"] * 5))) == [0]


def test_typed_text_comes_out_once_without_a_label() -> None:
    typed = Typed("31/12/2568", (300, 200, 400, 220), replies=(Reply("ขอวันที่ใหม่"),))

    page = markdown_page(marked(pdf(PARAGRAPHS), typed))

    assert page.count("31/12/2568") == 1
    assert "โน้ต: 31/12/2568" not in page
    assert page.endswith(f"31/12/2568\n\n{noted('ขอวันที่ใหม่')}")


def test_no_author_date_or_subject_shows_in_either_output() -> None:
    source = marked(
        pdf(PARAGRAPHS),
        Sticky("ขอแก้", MARGIN, beside(0), replies=(Reply("ตกลง"),)),
        TextMark("highlight", "ทุกเดือน", comment="ทุกเดือนหรือ"),
    )

    result = convert(source, to={"markdown", "docx"})

    with zipfile.ZipFile(io.BytesIO(result.outputs["docx"])) as word:
        parts = b"".join(word.read(name) for name in word.namelist()).decode("utf-8", "ignore")
    for output in (result.outputs["markdown"].decode("utf-8"), parts):
        assert "ขอแก้" in output
        for left_out in (AUTHOR, AUTHOR.split()[0], SUBJECT, "20260105", "2026-01-05"):
            assert left_out not in output


# Where they go


def test_a_comment_on_a_mark_follows_the_block_that_holds_the_end_of_the_passage() -> None:
    within = marked(pdf(PARAGRAPHS), TextMark("strikeout", "ทุกเดือน", comment="ทุกสองเดือนได้ไหม"))
    across = marked(pdf(PARAGRAPHS), TextMark("underline", "เจ็ดวันผู้ว่าจ้าง", comment="ขัดกัน"))

    assert blocks_of(within) == [FIRST, "ผู้ว่าจ้างจ่ายเงิน~~ทุกเดือน~~", noted("ทุกสองเดือนได้ไหม"), THIRD]
    assert blocks_of(across)[1:] == ["<u>ผู้ว่าจ้าง</u>จ่ายเงินทุกเดือน", noted("ขัดกัน"), THIRD]


def test_a_comment_on_a_mark_over_no_text_goes_by_where_the_mark_lies() -> None:
    source = marked(pdf(PARAGRAPHS), TextMark("highlight", ((400, beside(2), 480, beside(2) + 20),), comment="ตรงนี้ว่าง"))

    assert blocks_of(source) == [FIRST, SECOND, noted("ตรงนี้ว่าง"), THIRD]


def test_a_note_level_with_no_text_follows_the_nearest_above_or_comes_first() -> None:
    page = pdf([Styled(FIRST, y=200), Styled(SECOND, y=300), Styled(THIRD, y=500)])

    assert blocks_of(marked(page, Sticky("ขอแก้", MARGIN, 380))) == [FIRST, SECOND, noted("ขอแก้"), THIRD]
    assert blocks_of(marked(page, Sticky("ขอแก้", MARGIN, 700))) == [FIRST, SECOND, THIRD, noted("ขอแก้")]
    assert blocks_of(marked(page, Sticky("ขอแก้", 30, 60))) == [noted("ขอแก้"), FIRST, SECOND, THIRD]


def test_a_note_that_only_reaches_into_the_next_paragraph_follows_the_one_it_is_level_with() -> None:
    page = pdf([Styled(FIRST, y=200), Styled(SECOND, y=240)])  # the second paragraph's line starts at 223

    assert blocks_of(marked(page, Sticky("ขอแก้", MARGIN, 208))) == [FIRST, noted("ขอแก้"), SECOND]
    assert blocks_of(marked(page, Sticky("ขอแก้", MARGIN, 216))) == [FIRST, SECOND, noted("ขอแก้")]


def test_a_page_without_text_still_gives_its_notes() -> None:
    result = convert(marked(pdf([], [FIRST]), Sticky("หน้านี้ว่าง", 100, 100)))

    assert page_texts(result.output.decode("utf-8")) == [noted("หน้านี้ว่าง"), FIRST]
    assert notes_counted(result) == [1, 0]


def test_a_note_never_splits_a_paragraph_or_a_heading_nor_changes_how_the_lines_are_joined() -> None:
    lines: list[Line] = [Styled("ขอบเขตของงาน", size=24), "", *[FIRST] * 4, "", "1. ส่งรายงานทุกเดือน", "2. ส่งแผนการดำเนินงาน"]
    source = marked(pdf(lines), Sticky("ข้อความ", MARGIN, TOP + 65), Sticky("หัวข้อ", 40, TOP - 18), Sticky("รายการ", MARGIN, TOP + 150))

    blocks = blocks_of(source)

    assert blocks == [
        "# ขอบเขตของงาน", noted("หัวข้อ"), FIRST * 4, noted("ข้อความ"), "- 1. ส่งรายงานทุกเดือน", noted("รายการ"), "- 2. ส่งแผนการดำเนินงาน"
    ]  # fmt: skip


def test_a_comment_on_a_shape_drawn_round_several_paragraphs_follows_the_last() -> None:
    circle = DrawnOn("circle", (60, beside(0) - 6, 350, beside(2) + 26), "ขัดกัน")

    assert blocks_of(marked(pdf(PARAGRAPHS), circle)) == [FIRST, SECOND, noted("ขัดกัน"), THIRD]


@pytest.mark.parametrize("drawn_across", [True, False])
def test_a_note_in_a_column_follows_its_text_there(drawn_across: bool) -> None:
    page = pdf(two_columns_drawn(THAI_LEFT, THAI_RIGHT, across=drawn_across))
    left, right = "".join(THAI_LEFT), "".join(THAI_RIGHT)
    [(x0, top, x1, _)] = word_box(page, THAI_RIGHT[0])
    left_edge = word_box(page, THAI_LEFT[0])[0][0]

    for x in (x0 + 5, x1 + 5):
        assert blocks_of(marked(page, Sticky("ขอแก้", x, top))) == [left, right, noted("ขอแก้")]
    for x in (left_edge - 30, left_edge + 20):
        assert blocks_of(marked(page, Sticky("ขอแก้", x, top))) == [left, noted("ขอแก้"), right]


def test_a_note_in_a_column_of_a_scan_follows_its_text_there() -> None:
    lines = [Styled(text, size=12, x=x, y=TOP + 20 * row) for x, side in ((60, THAI_LEFT), (330, THAI_RIGHT[:3])) for row, text in enumerate(side)]
    left, right = "".join(THAI_LEFT), "".join(THAI_RIGHT[:3])
    page = pdf(Scan(lines, dpi=100))

    for y in (TOP + 5, TOP + 60):  # level with the right column's text, and under its end, beside the left's
        assert blocks_of(marked(page, Sticky("ขอแก้", 420, y)), FakeEngine(lines)) == [left, right, noted("ขอแก้")]


def test_a_note_off_the_page_still_comes_out() -> None:
    source = marked(pdf([FIRST]), Sticky("ขอแก้", MARGIN, beside(0)))
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        page = doc[0]
        [annotation] = page.annots()
        doc.xref_set_key(annotation.xref, "Rect", f"[{'9' * 45} {'9' * 45} {'9' * 46} {'9' * 46}]")
        far = doc.tobytes()

    assert sorted(blocks_of(far)) == sorted([FIRST, noted("ขอแก้")])


@pytest.mark.parametrize("drawn_across", [True, False])
def test_a_note_under_a_column_that_ends_early_stays_in_that_column(drawn_across: bool) -> None:
    short = THAI_RIGHT[:3]
    page = pdf(two_columns_drawn(THAI_LEFT, short, across=drawn_across))
    [(x0, _, _, bottom)] = word_box(page, short[-1])
    left_bottom = word_box(page, THAI_LEFT[-1])[0][3]
    assert bottom + 5 + STICKY_SIZE < left_bottom

    assert blocks_of(marked(page, Sticky("ขอแก้", x0 + 40, bottom + 5)))[-2:] == ["".join(short), noted("ขอแก้")]


def test_a_note_in_the_margin_follows_a_short_paragraph_though_longer_or_right_set_text_is_near() -> None:
    lines: list[Line] = [Styled("เลขที่ 12/2569", x=400), "", SECOND, "", f"{FIRST}และผู้ว่าจ้างต้องตรวจรับงาน", "", Styled("ลงชื่อผู้รับจ้าง", x=380)]

    assert blocks_of(marked(pdf(lines), Sticky("ขอแก้", MARGIN, beside(2))))[1:3] == [SECOND, noted("ขอแก้")]


def test_a_note_beside_text_with_sideways_text_next_to_it_follows_the_nearer() -> None:
    page = pdf([Styled("ฉบับร่างครั้งที่หนึ่ง", x=40, y=TOP + 110, turn=90), *PARAGRAPHS])
    label = "ฉบับร่างครั้งที่หนึ่ง"

    in_right_margin, in_left_margin = (blocks_of(marked(page, Sticky("ขอแก้", x, beside(2)))) for x in (MARGIN, 10))

    assert in_right_margin[in_right_margin.index(SECOND) + 1] == noted("ขอแก้")
    assert in_left_margin[in_left_margin.index(label) + 1] == noted("ขอแก้")


def test_a_note_beside_a_picture_follows_its_placeholder() -> None:
    page = pdf([FIRST, "", Picture("photo", 200, 120, y=200), Styled(SECOND, y=400)])

    assert blocks_of(marked(page, Sticky("ภาพเก่า", 300, 250))) == [FIRST, "[รูปภาพ]", noted("ภาพเก่า"), SECOND]


def test_a_note_beside_page_furniture_still_comes_out() -> None:
    header, footer = Styled("รายงานประจำปี 2569", y=40), Styled("บริษัทตัวอย่าง จำกัด", y=815)
    page = pdf([header, FIRST, footer], [header, SECOND, footer])
    source = marked(
        page,
        Sticky("หัวผิด", MARGIN, 25),
        TextMark("highlight", "บริษัทตัวอย่าง", comment="เปลี่ยนชื่อแล้ว"),
    )

    result = convert(source)

    assert page_texts(result.output.decode("utf-8")) == [f"{noted('หัวผิด')}\n\n{FIRST}\n\n{noted('เปลี่ยนชื่อแล้ว')}", SECOND]


def test_replies_follow_their_note_the_oldest_first() -> None:
    late, early, undated = "D:20260301080000+07'00'", "D:20260110", ""
    # Written at half past four in Bangkok, before one written at ten in London.
    same_day_first, same_day_then = "D:20260201163000+07'00'", "D:20260201100000Z"
    note = Sticky(
        "ขอแก้",
        MARGIN,
        beside(0),
        replies=(
            Reply("ห้า", undated),
            Reply("สี่", late),
            Reply("สาม", same_day_then),
            Reply("สอง", same_day_first),
            Reply("หนึ่ง", early, replies=(Reply("ตอบหนึ่ง", late),)),
        ),
    )
    source = marked(pdf([FIRST, "", SECOND]), Sticky("อีกโน้ต", MARGIN - 30, beside(0)), note)

    said = ["อีกโน้ต", "ขอแก้", "หนึ่ง", "ตอบหนึ่ง", "สอง", "สาม", "สี่", "ห้า"]
    assert blocks_of(source) == [FIRST, *map(noted, said), SECOND]


def test_notes_that_reply_to_each_other_in_a_ring_come_out_once() -> None:
    source = marked(pdf([FIRST]), Sticky("หนึ่ง", MARGIN, beside(0), replies=(Reply("สอง"),)))
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        page = doc[0]
        first, second = page.annots()
        first.set_irt_xref(second.xref)
        ring = doc.tobytes()

    assert sorted(blocks_of(ring)) == sorted([FIRST, noted("หนึ่ง"), noted("สอง")])


@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_a_note_lies_beside_the_right_text_on_a_page_stored_turned(rotation: Literal[90, 180, 270]) -> None:
    page = pdf(Rotated(PARAGRAPHS, rotation))
    source = marked(page, Sticky("ขอแก้", 400, beside(2)), TextMark("highlight", "ภายใน", comment="กี่วัน"))

    assert blocks_of(source) == ["ผู้รับจ้างต้องส่งงาน==ภายใน==เจ็ดวัน", noted("กี่วัน"), SECOND, noted("ขอแก้"), THIRD]


# In tables


PAYMENTS = Grid((("งวดที่", "จำนวนเงิน"), ("1", "5,000 บาท")), widths=(100, 150), y=200)
# The middle of the last cell's right half.
IN_LAST_CELL = (LEFT + 200, 217)


def test_a_note_in_a_table_goes_at_the_end_of_its_cell_on_a_new_line() -> None:
    page = pdf([PAYMENTS])
    source = marked(page, Sticky("รวมภาษี|หรือไม่", *IN_LAST_CELL), TextMark("strikeout", "งวด", comment="ครั้ง"))

    assert blocks_of(source) == [
        "| ~~งวด~~ที่<br>[โน้ต: ครั้ง] | จำนวนเงิน |\n| --- | --- |\n| 1 | 5,000 บาท<br>[โน้ต: รวมภาษี\\|หรือไม่] |"
    ]
    assert word_page(source) == ["งวดที่\n[โน้ต: ครั้ง]\nจำนวนเงิน\n1\n5,000 บาท\n[โน้ต: รวมภาษี|หรือไม่]"]
    assert notes_counted(convert(source)) == [2]


def test_a_note_in_a_merged_table_goes_in_its_cell_and_is_escaped_as_html() -> None:
    grid = Grid((("ปี", Cell("งบประมาณ", colspan=2)), ("1", "5,000", "7,000")), widths=(60, 100, 100), y=200)

    page = markdown_page(marked(pdf([grid]), Sticky("เกิน <10%>", LEFT + 125, 182)))

    assert '<td colspan="2">งบประมาณ<br>[โน้ต: เกิน &lt;10%&gt;]</td>' in page


def test_a_note_in_a_cell_without_text_or_filled_goes_there() -> None:
    grid = Grid((("งาน", "ปีที่ 1", "ปีที่ 2"), ("ส่งแผน", "", Cell("", fill=128))), widths=(100, 80, 80), y=200)
    source = marked(pdf([grid]), Sticky("เลื่อน", LEFT + 130, 217), Sticky("ทันไหม", LEFT + 210, 217))

    assert markdown_page(source).splitlines()[-1] == "| ส่งแผน | [โน้ต: เลื่อน] | ■<br>[โน้ต: ทันไหม] |"
    assert "ส่งแผน\n[โน้ต: เลื่อน]\n■\n[โน้ต: ทันไหม]" in word_page(source)[0]


def test_a_comment_on_a_mark_across_cells_goes_in_the_last_and_one_beside_the_table_after_it() -> None:
    source = marked(pdf([PAYMENTS, FIRST]), TextMark("highlight", "15,000", comment="ตรวจแล้ว"), Sticky("ทั้งตาราง", MARGIN, 200))

    assert blocks_of(source) == [
        "| งวดที่ | จำนวนเงิน |\n| --- | --- |\n| ==1== | ==5,000== บาท<br>[โน้ต: ตรวจแล้ว] |", noted("ทั้งตาราง"), FIRST
    ]  # fmt: skip


def test_a_comment_on_a_shape_round_rows_of_a_table_follows_it_and_on_one_round_a_cell_goes_there() -> None:
    grid = Grid((("งวดที่", "จำนวนเงิน"), ("1", "5,000 บาท"), ("2", "7,000 บาท")), widths=(100, 150), y=200)
    [x0, y0, x1, y1] = word_box(pdf([grid]), "5,000 บาท")[0]
    rows = ["| งวดที่ | จำนวนเงิน |", "| --- | --- |", "| 1 | 5,000 บาท |", "| 2 | 7,000 บาท |"]

    def page(box: Box) -> list[str]:
        return markdown_page(marked(pdf([grid, FIRST]), DrawnOn("circle", box, "ขอแก้"))).splitlines()

    whole_table = page((LEFT - 8, 176, LEFT + 258, 246))
    assert whole_table == [*rows, "", noted("ขอแก้"), "", FIRST]
    # Drawn by hand, a ring round a cell's text reaches past the cell's edges.
    assert page((x0 - 12, y0 - 6, x1 + 12, y1 + 6))[2] == "| 1 | 5,000 บาท<br>[โน้ต: ขอแก้] |"
    assert page((LEFT - 5, y0 - 4, LEFT + 255, y1 + 4))[2] == "| 1 | 5,000 บาท<br>[โน้ต: ขอแก้] |"


def test_a_note_goes_beside_the_item_it_is_level_with_where_items_become_rows() -> None:
    grid = Grid((("งวดที่", "จำนวนเงิน"), ("1\n2", "5,000 บาท\n7,000 บาท")), widths=(100, 200), y=200)

    for line, rows in enumerate(
        (["| 1 | 5,000 บาท<br>[โน้ต: ขอแก้] |", "| 2 | 7,000 บาท |"], ["| 1 | 5,000 บาท |", "| 2 | 7,000 บาท<br>[โน้ต: ขอแก้] |"])
    ):
        source = marked(pdf([grid]), Sticky("ขอแก้", LEFT + 260, 214 + line * LINE_HEIGHT))
        assert markdown_page(source).splitlines()[2:] == rows


# On OCR pages


@pytest.mark.parametrize("page", [Scan(PARAGRAPHS, dpi=100), Drawn(PARAGRAPHS)], ids=["scan", "drawn as shapes"])
def test_notes_come_out_on_pages_read_with_ocr(page: Scan | Drawn) -> None:
    comment = TextMark("highlight", (passage_box(PARAGRAPHS, "ส่งงาน"),), comment="งานอะไร")
    source = marked(pdf(page), comment, Sticky("ขอแก้", MARGIN, beside(2)))

    engine = FakeEngine(PARAGRAPHS)
    assert blocks_of(source, engine) == [
        "ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน", noted("งานอะไร"), SECOND, noted("ขอแก้"), THIRD
    ]  # fmt: skip


def test_the_engine_reads_a_page_without_the_icons_of_its_notes() -> None:
    page = pdf(Scan([FIRST], dpi=50))
    source = marked(page, Sticky("ขอแก้", 200, 90), DrawnOn("caret", (100, 90, 110, 104), "คำนี้"))
    plain, with_notes = FakeEngine([FIRST]), FakeEngine([FIRST])

    convert(page, ocr=plain)
    convert(source, ocr=with_notes)

    assert [image.samples for image in with_notes.images] == [image.samples for image in plain.images]


def test_a_comment_that_repeats_what_ocr_read_is_left_out() -> None:
    source = marked(pdf(Scan([FIRST], dpi=100)), TextMark("highlight", (passage_box([FIRST], "ส่งงาน"),), comment="ส่งงาน"))

    assert markdown_page(source, FakeEngine([FIRST])) == "ผู้รับจ้างต้อง==ส่งงาน==ภายในเจ็ดวัน"


def test_a_comment_that_repeats_only_the_typed_part_of_a_passage_on_a_scan_stays() -> None:
    page = pdf(Scan([FIRST], overlay=[Styled("ABC 12", y=TOP + 40)], dpi=100))
    typed, scanned_words = word_box(page, "ABC 12"), (passage_box([FIRST], "ส่งงาน"),)

    def shown(boxes: tuple[Box, ...]) -> list[str]:
        return blocks_of(marked(page, TextMark("highlight", boxes, comment="ABC 12")), FakeEngine([FIRST]))

    assert noted("ABC 12") in shown(typed + scanned_words)
    assert noted("ABC 12") not in shown(typed)


@pytest.mark.parametrize("turn", [90, 180, 270])
def test_a_note_lies_beside_the_right_text_of_a_page_scanned_sideways_or_upside_down(turn: Literal[90, 180, 270]) -> None:
    page = Scan(PARAGRAPHS, dpi=50, sideways=0 if turn == 180 else turn, upside_down=turn == 180)
    read = UpsideDown(PARAGRAPHS) if turn == 180 else Sideways(PARAGRAPHS, turn)
    sheet = A4 if turn == 180 else A4[::-1]
    x0, y0, _, _ = turned_box((400, beside(2), 400 + STICKY_SIZE, beside(2) + STICKY_SIZE), 360 - turn, *sheet)

    source = marked(pdf(page), Sticky("ขอแก้", x0, y0))

    assert blocks_of(source, FakeEngine(read)) == [FIRST, SECOND, noted("ขอแก้"), THIRD]


def test_a_note_in_a_scanned_table_goes_in_its_cell_and_in_an_incomplete_one_after_the_table() -> None:
    whole = marked(pdf(scanned([PAYMENTS], seed=1)), Sticky("ขอแก้", *IN_LAST_CELL))
    lines = boxed_header_table(TOP)
    incomplete = marked(
        pdf(scanned(lines, seed=1)), TextMark("highlight", (passage_box(lines, "งบประมาณ"),), comment="ขอแก้"), Sticky("แถวนี้", 100, TOP + 30)
    )

    assert blocks_of(whole, FakeEngine([PAYMENTS])) == [
        "| งวดที่ | จำนวนเงิน |\n| --- | --- |\n| 1 | 5,000 บาท<br>[โน้ต: ขอแก้] |"
    ]
    header, first, second = BOXED_HEADER_ROWS
    assert blocks_of(incomplete, FakeEngine(lines)) == [
        "[ตารางอาจไม่สมบูรณ์]", header.replace("งบประมาณ", "==งบประมาณ=="), first, second, noted("ขอแก้"), noted("แถวนี้")
    ]  # fmt: skip


# Their text


def test_a_notes_text_is_repaired_and_its_line_breaks_become_spaces() -> None:
    sara_aa, nikhahit = "\u0e32", "\u0e4d"
    source = marked(pdf([FIRST]), Sticky(f"การท{nikhahit}{sara_aa}งาน\r\n\r\n  ต้องแก้\rวันนี้\n", MARGIN, beside(0)))

    assert blocks_of(source) == [FIRST, noted("การทำงาน ต้องแก้ วันนี้")]


def test_characters_no_output_can_hold_are_left_out_of_a_note() -> None:
    source = marked(pdf([FIRST]), Sticky("ขอแก้", MARGIN, beside(0)))
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        [annotation] = doc[0].annots()
        # "A", a control character, "B", and half a character outside the basic plane.
        doc.xref_set_key(annotation.xref, "Contents", "<FEFF004100010042D83D>")
        broken = doc.tobytes()

    assert blocks_of(broken) == word_page(broken) == [FIRST, noted("AB")]


# The summary


def test_the_summary_counts_notes_with_their_pages_and_says_how_they_are_marked() -> None:
    source = pdf([FIRST], [PAYMENTS], [SECOND], [THIRD])
    source = marked(source, Sticky("ขอแก้", MARGIN, beside(0), replies=(Reply("ตกลง"),)))
    source = marked(source, Sticky("ขอแก้", *IN_LAST_CELL), page=1)
    source = marked(source, Sticky("ขอแก้", MARGIN, beside(0)), page=3)

    result = convert(source, to={"markdown", "docx"})

    assert notes_counted(result) == [2, 1, 0, 1]
    in_markdown = result.outputs["markdown"].decode("utf-8").split("<!-- page 1 -->")[0]
    assert "โน้ตที่มีผู้เขียนไว้ 4 จุด ในหน้า 1–2, 4 (แสดงเป็น `[โน้ต: …]`)" in in_markdown
    assert "โน้ตที่มีผู้เขียนไว้ 4 จุด ในหน้า 1–2, 4 (แสดงเป็น [โน้ต: …])" in read_docx(result.outputs["docx"]).summary.text
    assert "เครื่องหมาย" not in in_markdown


# Nothing else changes


def test_notes_never_change_the_text_around_them() -> None:
    lines: list[Line] = [Styled("ขอบเขตของงาน", size=22), "", FIRST, FIRST, "", "1. ส่งรายงานทุกเดือน", SECOND, "", replace(PAYMENTS, y=400)]
    plain = pdf(lines)
    icons = [Sticky(f"โน้ต {x} {y}", x, y) for y in range(60, 500, 20) for x in (80, 200, MARGIN)]

    page = markdown_page(marked(plain, *icons))

    for icon in icons:
        assert page.count(noted(icon.text)) == 1
        page = page.replace(noted(icon.text), "")
    table, *text = [block for block in reversed(page.split("\n\n")) if block]
    expected_table, *expected = reversed(markdown_page(plain).replace("- 1.", "\n\n- 1.").split("\n\n"))
    assert table.replace("<br>", "") == expected_table
    assert text == [block for block in expected if block]


# On scans kept as images


KEPT_SCAN = Scan([FIRST] * 20, dpi=50)


def kept(source: bytes) -> ConversionResult:
    return convert(source, to={"markdown", "docx"}, ocr=FakeEngine(), keep_images=True)


def test_a_kept_scans_notes_follow_its_placeholder_in_markdown_and_its_image_in_word_on_a_page_of_their_own() -> None:
    source = marked(pdf(KEPT_SCAN), Sticky("ข้างล่าง", MARGIN, 500), Sticky("ข้างบน", MARGIN, 100, replies=(Reply("ตกลง"),)))

    result = kept(source)

    notes = [noted("ข้างบน"), noted("ตกลง"), noted("ข้างล่าง")]
    assert page_texts(result.outputs["markdown"].decode("utf-8")) == ["\n\n".join(["[หน้าสแกน]", *notes])]
    word = read_docx(result.outputs["docx"])
    assert word.layouts == [A4_EDGE_TO_EDGE, A4_PAGE]
    [[image], shown] = word.pages
    assert len(inline_images(image)) == 1
    assert [block_text(block) for block in shown] == notes
    assert notes_counted(result) == [3]
    assert result.summary.pages[0].kind == "kept"


@pytest.mark.parametrize("noted_page", [0, 1, 2])
def test_a_kept_scan_adds_one_word_page_for_its_notes_and_none_without_and_no_page_is_blank(noted_page: int) -> None:
    # Two kept pages in a row, a text page after one, and a kept page last.
    pages: list[Scan | list[Line]] = [KEPT_SCAN, KEPT_SCAN, [SECOND], KEPT_SCAN]
    kept_pages = [0, 1, 3]
    source = marked(pdf(*pages), Sticky("ขอแก้", MARGIN, 100), page=kept_pages[noted_page])

    data = kept(source).outputs["docx"]

    word = read_docx(data)
    shown = ["text" if page is pages[2] else "image" for page in pages]
    shown.insert(kept_pages[noted_page] + 1, "notes")
    assert word.layouts == [A4_EDGE_TO_EDGE if what == "image" else A4_PAGE for what in shown]
    holds = {"image": "", "notes": noted("ขอแก้"), "text": SECOND}
    assert [[block_text(block) for block in page] for page in word.pages] == [[holds[what]] for what in shown]
    # An empty paragraph could fall onto a page of its own.
    word_file = docx.Document(io.BytesIO(data))
    assert [each for each in word_file.paragraphs if not each.text and not inline_images(each)] == []


def test_a_kept_scans_notes_come_after_all_the_text_it_holds_also_those_on_that_text() -> None:
    typed: list[Line] = [Styled("รับทราบ", y=600), Grid((("งวดที่ 1", "5,000 บาท"),), widths=(100, 150), y=640)]
    scan = Scan([FIRST] * 20, overlay=typed, dpi=50)
    source = marked(
        pdf(scan),
        TextMark("highlight", "รับทราบ", comment="ใครรับ"),
        TextMark("underline", "5,000", comment="5,000"),  # says only what its passage says
        Sticky("ขอแก้", LEFT + 220, 632),
    )

    result = kept(source)

    assert page_texts(result.outputs["markdown"].decode("utf-8")) == [
        "[หน้าสแกน]\n\n==รับทราบ==\n\n| งวดที่ 1 | <u>5,000</u> บาท |\n| --- | --- |"
        f"\n\n{noted('ใครรับ')}\n\n{noted('ขอแก้')}"
    ]
    # The image shows the typed text, so the Word page after it holds the notes alone.
    _, shown = read_docx(result.outputs["docx"]).pages
    assert [block_text(block) for block in shown] == [noted("ใครรับ"), noted("ขอแก้")]


def test_a_kept_page_whose_text_layer_cannot_be_trusted_still_gives_its_notes() -> None:
    source = remapped(pdf(Scan(["การดำเนินงานตามสัญญา"] * 5, dpi=50, searchable="over")), KAR_AS_KAM)

    result = kept(marked(source, Sticky("ขอแก้", MARGIN, 100)))

    assert page_texts(result.outputs["markdown"].decode("utf-8")) == [f"[หน้าสแกน]\n\n{noted('ขอแก้')}"]
    assert [(page.kind, page.untrusted_text_layer) for page in result.summary.pages] == [("kept", True)]


def test_notes_stay_when_kept_images_are_lowered_to_fit_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    source = marked(pdf(Pasted(595, 842, noise_pixels=300)), Sticky("ขอแก้", MARGIN, 100))
    full = kept(source)
    monkeypatch.setattr("pdf_to_doc.conversion.MAX_OUTPUTS", sum(map(len, full.outputs.values())) * 2 // 3)

    lowered = kept(source)

    assert lowered.summary.images_lowered_to is not None
    assert notes_counted(lowered) == [1]
    assert read_docx(lowered.outputs["docx"]).layouts == read_docx(full.outputs["docx"]).layouts == [A4_EDGE_TO_EDGE, A4_PAGE]
    assert page_texts(lowered.outputs["markdown"].decode("utf-8")) == page_texts(full.outputs["markdown"].decode("utf-8"))
