"""Page furniture on OCR pages: headers, footers and page numbers that OCR reads a little differently
on each page, or that sit a little further from the edge than the band, are removed; content that
repeats is kept."""

import time
from collections.abc import Sequence
from typing import Literal

import pytest
from fake_ocr import Boxed, FakeEngine, Line, Sideways, Unsure
from markdown_reader import page_texts
from pdf_builder import FONT_SIZE, Grid, Scan, Styled, laid_out_grid, pdf

from pdf_to_doc import convert
from pdf_to_doc.layout import PageRows, Row, remove_page_furniture
from pdf_to_doc.uncertain import Piece

BODY_TOP = 300  # the baseline of each page's body, well inside the edge bands
BODIES = [
    "ผู้รับทุนตกลงดำเนินงานตามแผน",
    "ผู้ให้ทุนจะจ่ายเงินเป็นงวด",
    "ผู้รับทุนต้องส่งรายงานทุกหกเดือน",
    "ผู้ให้ทุนจะตรวจรับงานภายในสามสิบวัน",
    "ผู้รับทุนต้องแจ้งการเปลี่ยนแปลงเป็นหนังสือ",
]


def body(number: int) -> Styled:
    return Styled(BODIES[number - 1], y=BODY_TOP)


def page_number(number: int, y: float) -> Styled:
    return Styled(str(number), x=500, y=y)


def scans(*pages: Sequence[Line], overlays: Sequence[list[Styled]] = ()) -> list[str]:
    """The Markdown of scans that the engine reads as the given lines, each scan with its text layer's overlay."""
    layers = list(overlays) or [[] for _ in pages]
    source = pdf(*(Scan([BODIES[0]], overlay=overlay, dpi=50) for overlay in layers))
    return page_texts(convert(source, ocr=FakeEngine(*pages)).output.decode("utf-8"))


# Furniture OCR reads differently from page to page


def test_a_header_read_a_little_differently_on_each_page_is_removed() -> None:
    header = "สัญญาเลขที่ T-002 ฉบับแก้ไขครั้งที่หนึ่ง"
    pages = scans(
        [Styled(header, y=50), body(1)],
        # OCR drops a tone mark and reads the zeros as letters.
        [Styled("สัญญาเลขที T-OO2 ฉบับแก้ไขครั้งที่หนึ่ง", y=50), body(2)],
        [Styled(header, y=50), body(3)],
    )

    assert pages == BODIES[:3]


def test_a_header_read_differently_on_only_two_pages_is_kept() -> None:
    # Rows only alike must repeat on three pages, as body lines a word apart can be as alike.
    pages = scans(
        [Styled("สัญญาเลขที่ T-002 ฉบับแก้ไขครั้งที่หนึ่ง", y=50), body(1)],
        [Styled("สัญญาเลขที T-OO2 ฉบับแก้ไขครั้งที่หนึ่ง", y=50), body(2)],
    )

    assert pages == [
        f"สัญญาเลขที่ T-002 ฉบับแก้ไขครั้งที่หนึ่ง\n\n{BODIES[0]}",
        f"สัญญา<mark>เลขที</mark> T-<mark>OO2</mark> ฉบับแก้ไขครั้งที่หนึ่ง\n\n{BODIES[1]}",
    ]


def test_a_footer_read_on_one_line_with_junk_from_initials_beside_it_is_removed() -> None:
    footer = "ฉบับนี้จัดทำขึ้นสองฉบับมีข้อความตรงกัน"
    baseline = 800

    def initials(junk: str) -> Boxed:
        return Boxed(junk, x=430, top=baseline - 1.1 * FONT_SIZE, bottom=baseline + 0.4 * FONT_SIZE, confidence=0.4)

    pages = scans(
        [body(1), Styled(footer, y=baseline), initials("ศnสนรn")],
        [body(2), Styled(footer, y=baseline), initials("Ds ศ0ดนรทm")],
    )

    assert pages == BODIES[:2]


def test_rows_at_the_edge_that_differ_only_in_their_numbers_are_kept() -> None:
    pages = scans(
        [body(1), Styled("ยอดรวมทั้งสิ้นเป็นเงิน 1,200 บาท", y=800)],
        [body(2), Styled("ยอดรวมทั้งสิ้นเป็นเงิน 3,400 บาท", y=800)],
    )

    assert pages == [f"{BODIES[0]}\n\nยอดรวมทั้งสิ้นเป็นเงิน 1,200 บาท", f"{BODIES[1]}\n\nยอดรวมทั้งสิ้นเป็นเงิน 3,400 บาท"]


def test_body_lines_in_the_edge_band_that_differ_in_a_word_are_kept() -> None:
    # Found in testing: at 0.81 alike, these were taken for one header read two ways.
    pages = scans(
        [Styled("เนื้อหาหน้าแรกของสัญญา", y=90), body(1)],
        [Styled("เนื้อหาหน้าที่สองของสัญญา", y=90), body(2)],
    )

    assert pages == [f"เนื้อหาหน้าแรกของสัญญา\n\n{BODIES[0]}", f"เนื้อหาหน้าที่สองของสัญญา\n\n{BODIES[1]}"]


def test_long_body_lines_in_the_edge_band_a_word_apart_are_kept() -> None:
    # Found in review: these are 0.96 alike, more than many a misread letterhead.
    first = "ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวันนับแต่วันลงนาม"
    second = "ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในหกสิบวันนับแต่วันลงนาม"
    pages = scans([body(1), Styled(first, y=800)], [body(2), Styled(second, y=800)])

    assert pages == [f"{BODIES[0]}\n\n{first}", f"{BODIES[1]}\n\n{second}"]


def test_rows_at_the_edge_that_ocr_reads_unsurely_are_matched_whole() -> None:
    # A letterhead's words in a logo's type: OCR is sure of none of them.
    logo = "Northwind Foundation for Applied Research"
    pages = scans(
        [Unsure(Styled(logo, y=50)), body(1)],
        [Unsure(Styled("Northwlnd Foundatlon for Applied Research", y=50)), body(2)],
        [Unsure(Styled(logo, y=50)), body(3)],
    )

    assert pages == BODIES[:3]


# Furniture a little further from the edge than the band

FOOTER = "แบบรายงานผลการดำเนินงานประจำงวดของโครงการ"


def test_a_footer_above_the_bottom_band_with_its_page_number_at_the_end_is_removed_from_every_page() -> None:
    # A form's footer, as on a scan pasted into a larger page, numbered with no word for "page".
    pages = scans(
        [body(1), Styled(f"{FOOTER} 1", y=735)],
        [body(2), Styled(f"{FOOTER} 2", y=735)],
        [body(3), Styled(f"{FOOTER.replace('ดำเนินงาน', 'ดาเนินงาน')} 3", y=735)],
    )

    assert pages == BODIES[:3]


def test_page_numbers_and_a_header_line_just_outside_the_bands_are_removed() -> None:
    pages = scans(
        *(
            [Styled("สัญญาเลขที่ T-002", y=50), Styled("(ฉบับปรับปรุง มีนาคม 2567)", y=105), body(number), Styled(str(number), x=500, y=745)]
            for number in (1, 2, 3)
        )
    )

    assert pages == BODIES[:3]


def test_a_row_outside_the_bands_on_only_two_pages_is_kept() -> None:
    pages = scans([body(1), Styled(FOOTER, y=735)], [body(2), Styled(FOOTER, y=735)])

    assert pages == [f"{BODIES[0]}\n\n{FOOTER}", f"{BODIES[1]}\n\n{FOOTER}"]


def test_a_label_repeated_outside_the_bands_on_every_other_page_is_kept() -> None:
    # A form's label, such as one heading each researcher's résumé of two pages.
    label = "ประวัติและผลงานของผู้ร่วมงาน"
    pages = scans(
        *([Styled(label, y=130), body(number)] if number % 2 else [body(number)] for number in range(1, 6))
    )

    assert pages == [f"{label}\n\n{BODIES[0]}", BODIES[1], f"{label}\n\n{BODIES[2]}", BODIES[3], f"{label}\n\n{BODIES[4]}"]


def test_copies_of_one_page_keep_the_lines_they_repeat_near_the_edge() -> None:
    # Found in testing: the same form filled in for each of three people, or a page scanned twice.
    title, *lines = ["ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ", "ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ"]
    names = ("นายสมชาย ใจดี", "นางสาวสมหญิง รักงาน", "นายประเสริฐ มั่นคง")

    def filled_in(name: str) -> list[Line]:
        return [Styled(title, y=150), *lines, Styled(name, y=400)]

    pages = scans(*(filled_in(name) for name in names))

    assert pages == [f"{title}{''.join(lines)}\n\n{name}" for name in names]


def test_copies_of_one_page_that_ocr_misread_differently_keep_the_lines_they_repeat_near_the_edge() -> None:
    # Seen on the corpus's damaged scans: no line of the body reads the same on any two pages.
    title = "ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ"
    readings = [
        ("ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ"),
        ("ได้รับเงินจากผู้ให้ทุนตามรายการดังนี", "คาตอบแทนการประเมินข้อเสนอโครงการ"),
        ("ได้รับเงินจากผูให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินขอเสนอโครงการ"),
    ]

    pages = scans(*([Styled(title, y=150), Styled(first, y=250), Styled(second, y=350)] for first, second in readings))

    assert [title in page for page in pages] == [True, True, True]


def test_copies_of_a_form_with_answers_of_different_lengths_keep_its_title() -> None:
    # Found in review: the printed lines are most of the first page's body, and a third of the others'.
    title = "ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ"
    printed = ["ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ"]
    answers = [
        ["ประเมินข้อเสนอหนึ่งเรื่อง"],
        ["เดินทางจากเชียงใหม่", "พักค้างคืนสองคืน", "ประชุมที่กรุงเทพฯ", "เดินทางกลับวันศุกร์"],
        ["อ่านรายงานฉบับร่าง", "ให้ความเห็นเป็นหนังสือ", "ตรวจแก้ภาษาอังกฤษ", "ส่งผลทางไปรษณีย์"],
    ]

    forms: list[list[Line]] = [[Styled(title, y=130), Styled(printed[0], y=250), printed[1], *lines] for lines in answers]
    pages = scans(*forms)

    assert [title in page for page in pages] == [True, True, True]


PRINTED = ("ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ", "ขอรับรองว่าได้จ่ายเงินไปจริง")
LONG_ANSWERS = (
    ("เดินทางจากเชียงใหม่", "พักค้างคืนสองคืน", "ประชุมที่กรุงเทพฯ", "เดินทางกลับวันศุกร์"),
    ("อ่านรายงานฉบับร่าง", "ให้ความเห็นเป็นหนังสือ", "ตรวจแก้ภาษาอังกฤษ", "ส่งผลทางไปรษณีย์"),
    ("สัมภาษณ์ผู้รับทุนรายใหม่", "จัดทำแบบประเมินกลาง", "สรุปคะแนนรายโครงการ", "นำเสนอคณะกรรมการ"),
)


def test_a_form_whose_answers_outnumber_its_printed_lines_keeps_its_title() -> None:
    # Found in review: the printed lines, at the same height on every copy, are 3 of its body's 7.
    title = "ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ"
    printed = [Styled(line, y=y) for line, y in zip(PRINTED, (220, 340, 460))]

    def form(answers: Sequence[str]) -> list[Line]:
        return [Styled(title, y=60), *printed, *(Styled(line, y=520 + 25 * index) for index, line in enumerate(answers))]

    pages = scans(*(form(answers) for answers in LONG_ANSWERS))

    assert [title in page for page in pages] == [True, True, True]


def test_a_title_in_the_edge_band_of_a_form_filled_in_for_two_people_is_kept() -> None:
    title = "ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ"
    lines = ["ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ"]
    names = ["นายสมชาย ใจดี", "นางสาวสมหญิง รักงาน"]

    pages = scans(*([Styled(title, y=75), Styled(lines[0], y=250), Styled(lines[1], y=350), Styled(name, y=450)] for name in names))

    assert pages == [f"{title}\n\n{lines[0]}\n\n{lines[1]}\n\n{name}" for name in names]


def test_a_form_set_in_a_table_keeps_its_title_when_junk_is_read_beside_its_cells() -> None:
    # Found in review: the junk, different on each copy, made every cell of one copy differ from the others'.
    title = Styled("ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ", y=60)
    labels = ("ชื่อ", "วันที่", "ที่อยู่", "จำนวนเงิน")

    def form(name: str, junk: str) -> list[Line]:
        rows = (("รายการ", "ข้อมูล"), *((label, f"{name} {label}") for label in labels))
        grid = Grid(rows=rows, widths=(200, 200), y=250)
        beside = [
            Boxed(junk, text.x + 110, text.baseline - 1.1 * FONT_SIZE, text.baseline + 0.4 * FONT_SIZE, confidence=0.3)
            for cell in laid_out_grid(grid, 250).cells[2::2]
            for text in cell.texts
        ]
        return [title, grid, *beside]

    forms = [form("สมชาย", "กขค"), form("สมหญิง", "xyz"), form("ประเสริฐ", "ฟหฟ")]
    source = pdf(*(Scan([line for line in lines if not isinstance(line, (Boxed, Unsure))], dpi=200) for lines in forms))

    pages = page_texts(convert(source, ocr=FakeEngine(*forms)).output.decode("utf-8"))

    assert ["กขค" in pages[0], "xyz" in pages[1], "ฟหฟ" in pages[2]] == [True] * 3  # the junk is read in the cells
    assert [title.text in page for page in pages] == [True, True, True]


def test_short_pages_alike_with_nothing_but_lines_near_the_edge_are_not_emptied() -> None:
    # Such as name cards: no line of a body tells that they are copies of one page.
    card = [Styled("ผู้ทรงคุณวุฒิประจำโครงการ", y=60), Styled("ฝ่ายประเมินผลงานวิจัย", y=130)]

    assert scans(card, card, card) == ["ผู้ทรงคุณวุฒิประจำโครงการ\n\nฝ่ายประเมินผลงานวิจัย"] * 3


def test_short_pages_alike_left_with_only_a_row_of_dashes_keep_their_lines() -> None:
    # Found in review: a rule OCR read as dashes stayed, so the page did not count as emptied.
    lines = ["ผู้ทรงคุณวุฒิประจำโครงการ", "ฝ่ายประเมินผลงานวิจัย"]
    card = [Styled(lines[0], y=60), Styled(lines[1], y=130), Styled("-----", y=400)]

    pages = scans(card, card, card)

    assert [[line in page for line in lines] for page in pages] == [[True, True]] * 3


def test_a_footer_with_a_page_counter_is_removed_from_copies_of_one_page_too() -> None:
    # Found in review: above the band, a row numbered with the pages is furniture on copies as well.
    lines = ["ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ"]

    pages = scans(
        *([Styled(lines[0], y=250), Styled(lines[1], y=350), Styled(f"แบบรายงาน หน้าที่ {number}", y=735)] for number in (1, 2, 3))
    )

    assert pages == ["\n\n".join(lines)] * 3


def test_a_line_that_ends_in_each_persons_number_on_copies_of_one_page_is_kept() -> None:
    # The numbers follow the pages, but with no word for "page" before them they can be content.
    lines = ["ได้รับเงินจากผู้ให้ทุนตามรายการดังนี้", "ค่าตอบแทนการประเมินข้อเสนอโครงการ"]

    pages = scans(
        *([Styled(f"ผู้ประเมินคนที่ {number}", y=130), Styled(lines[0], y=250), Styled(lines[1], y=350)] for number in (1, 2, 3))
    )

    assert pages == ["\n\n".join([f"ผู้ประเมินคนที่ {number}", *lines]) for number in (1, 2, 3)]


def test_many_copies_of_one_page_misread_differently_are_told_apart_quickly() -> None:
    # Found in review: with every pair of pages compared line by line, 80 pages took about 30 seconds.
    title = "ใบรับเงินค่าตอบแทนผู้ประเมินโครงการ"
    printed = [f"ข้อ {number} {BODIES[number % 5]}และ{BODIES[(number + 2) % 5]}" for number in range(1, 21)]

    def misread(line: str, page: int) -> str:
        """The line with one of its letters read as another, a different one on each page."""
        at = 6 + page % (len(line) - 6)
        return f"{line[:at]}{'กขคง'[page % 4]}{line[at + 1:]}"

    copies = [
        PageRows(
            tuple(
                Row(text, 60, y, 400, y + 14, 14, pieces=(Piece(text, 0.99),), box_height=14)
                for text, y in [(title, 40), *((misread(line, page), 180 + 22 * at) for at, line in enumerate(printed))]
            ),
            width=595,
            height=842,
            kind="ocr",
        )
        for page in range(80)
    ]
    started = time.perf_counter()
    pages = remove_page_furniture(copies)

    assert time.perf_counter() - started < 5
    assert all(page.rows[0].text == title for page in pages)


def test_numbers_ending_rows_outside_the_bands_that_do_not_follow_the_pages_are_kept() -> None:
    counts = ("25", "40", "13")
    pages = scans(*([body(number), Styled(f"จำนวนผู้เข้าร่วมทั้งหมด {count}", y=735)] for number, count in zip((1, 2, 3), counts)))

    assert pages == [f"{BODIES[number]}\n\nจำนวนผู้เข้าร่วมทั้งหมด {count}" for number, count in enumerate(counts)]


# Furniture at another height on a page or two

FURTHER_DOWN = 755  # 20 points below the footer's 735: over 2% of the page's height


def test_a_footer_at_another_height_on_one_page_is_removed_when_three_other_pages_have_it() -> None:
    # As a form's footer sits a little lower on a contract's first page than on the rest.
    pages = scans(
        [body(1), Styled(FOOTER, y=FURTHER_DOWN)],
        *([body(number), Styled(FOOTER, y=735)] for number in (2, 3, 4)),
    )

    assert pages == BODIES[:4]


def test_a_footer_at_another_height_on_one_page_is_kept_when_two_other_pages_have_it() -> None:
    # The footer of the other two is in the bottom band, where two pages make it furniture. The
    # first page's is above the band, where only its matching furniture at another height reaches it.
    first = f"{BODIES[0]}\n\n{FOOTER}"
    pages = scans([body(1), Styled(FOOTER, y=700)], *([body(number), Styled(FOOTER, y=800)] for number in (2, 3)))

    assert pages == [first, *BODIES[1:3]]


def test_a_heading_that_says_what_the_footer_of_other_pages_says_is_kept() -> None:
    # A contract's title at the head of its first page, which the other pages carry as their footer.
    pages = scans(
        [Styled(FOOTER, y=60), body(1)],
        *([body(number), Styled(FOOTER, y=735)] for number in (2, 3, 4)),
    )

    assert pages == [f"{FOOTER}\n\n{BODIES[0]}", *BODIES[1:4]]


def test_a_larger_title_that_later_pages_carry_as_their_header_is_kept() -> None:
    # Found in review: a report's title heads its first page in large type, and every later page
    # carries it as a small header. Only the title on page 1 is left to say it.
    title = "สัญญารับทุนวิจัยและพัฒนานวัตกรรม"
    pages = scans(
        [Styled(title, size=24, y=130), body(1)],
        *([Styled(title, y=50), body(number)] for number in (2, 3, 4)),
    )

    assert pages == [f"{title}\n\n{BODIES[0]}", *BODIES[1:4]]


def test_page_numbers_at_different_heights_on_three_pages_in_a_row_are_removed() -> None:
    # As an appendix's own page numbers sit at a different height on each of its scans.
    pages = scans(*([body(number), page_number(number, y)] for number, y in zip((1, 2, 3), (700, 750, 725))))

    assert pages == BODIES[:3]


def test_a_page_number_printed_twice_on_one_of_three_pages_in_a_row_is_removed_twice() -> None:
    # As a scan pasted into a page numbered on its own carries its number above the page's.
    pages = scans(
        [body(1), page_number(1, 700)],
        [body(2), page_number(2, 750), Styled("2", x=60, y=690)],
        [body(3), page_number(3, 725)],
    )

    assert pages == BODIES[:3]


def test_a_page_number_at_another_height_away_from_the_rest_is_removed_when_three_other_pages_have_theirs() -> None:
    # Page 2 has no number, so page 1's is not on pages in a row with the others; at the foot of
    # pages 3 to 5, in the bottom band, theirs are furniture.
    pages = scans(
        [body(1), page_number(1, 700)],
        [body(2)],
        *([body(number), page_number(number, 800)] for number in (3, 4, 5)),
    )

    assert pages == BODIES[:5]


def test_numbers_at_different_heights_on_two_pages_in_a_row_are_kept() -> None:
    pages = scans(*([body(number), page_number(number, y)] for number, y in zip((1, 2), (700, 750))))

    assert pages == [f"{BODIES[0]}\n\n1", f"{BODIES[1]}\n\n2"]


# Text from the text layer is matched exactly, as on a text page


def test_text_laid_over_scans_that_differs_a_little_is_kept() -> None:
    pages = scans(
        [body(1)],
        [body(2)],
        overlays=[[Styled("เอกสารแนบท้ายของฝ่ายผู้ว่าจ้าง", y=50)], [Styled("เอกสารแนบท้ายของฝ่ายผู้รับจ้าง", y=50)]],
    )

    assert pages == [f"เอกสารแนบท้ายของฝ่ายผู้ว่าจ้าง\n\n{BODIES[0]}", f"เอกสารแนบท้ายของฝ่ายผู้รับจ้าง\n\n{BODIES[1]}"]


# Typed text on a printed line near an edge: the print and the typed text are each told on their own

LETTERHEAD = "สัญญาเลขที่ T-002 ฉบับแก้ไขครั้งที่หนึ่ง"
# OCR reads the letterhead a little differently on each page.
LETTERHEADS = [LETTERHEAD, "สัญญาเลขที T-OO2 ฉบับแก้ไขครั้งที่หนึ่ง", "สัญญาเลขที่ T-0O2 ฉบับแก้ไขครังที่หนึ่ง"]
STAMP = "เอกสารปกปิด"


def typed_beside(
    printed: Sequence[str], typed: Sequence[str], y: float = 50, higher: float = 0, size: float = FONT_SIZE, x: float = 420
) -> list[str]:
    """The Markdown of scans, each with a printed line `y` down the page and text typed beside it from `x`."""
    beside = [Styled(text, x=x, y=y - higher, size=size) for text in typed]
    return scans(
        *([Styled(line, y=y), text, body(number)] for number, (line, text) in enumerate(zip(printed, beside), 1)),
        overlays=[[text] for text in beside],
    )


@pytest.mark.parametrize("size", [12, 16])
@pytest.mark.parametrize("higher", [6, 3, 0, -3, -6])
def test_a_header_goes_with_the_stamp_typed_beside_it_however_ocr_reads_it(higher: float, size: float) -> None:
    assert typed_beside(LETTERHEADS, [STAMP] * 3, higher=higher, size=size) == BODIES[:3]


@pytest.mark.parametrize("y", [84, 90, 100, 120])
def test_a_header_below_the_edge_band_goes_with_the_stamp_typed_beside_it(y: float) -> None:
    assert typed_beside(LETTERHEADS, [STAMP] * 3, y=y) == BODIES[:3]


def test_a_header_boxed_as_one_with_the_stamp_typed_beside_it_goes_however_ocr_reads_it() -> None:
    at = Styled(LETTERHEAD).x + FONT_SIZE / 2 * (len(LETTERHEAD) + 1)
    pages = scans(
        *([Styled(f"{line} {STAMP}", y=50), body(number)] for number, line in enumerate(LETTERHEADS, 1)),
        overlays=[[Styled(STAMP, x=at, y=50)]] * 3,
    )

    assert pages == BODIES[:3]


def test_a_repeated_label_stays_with_the_text_typed_beside_it_that_differs() -> None:
    remarks = ["ส่งฝ่ายการเงิน", "รอผู้อำนวยการ", "ตรวจสอบแล้ว"]

    pages = typed_beside(["บันทึกของผู้รับ"] * 3, remarks)

    assert pages == [f"บันทึกของผู้รับ {remark}\n\n{text}" for remark, text in zip(remarks, BODIES)]


@pytest.mark.parametrize("higher", [6, 0, -6])
def test_a_received_number_typed_beside_its_label_is_no_page_number(higher: float) -> None:
    numbers = ["101/2569", "102/2569", "103/2569"]

    pages = typed_beside(["เลขที่รับ"] * 3, numbers, higher=higher)

    assert pages == [f"เลขที่รับ {number}\n\n{text}" for number, text in zip(numbers, BODIES)]


def test_a_year_typed_the_same_beside_a_repeated_label_goes_with_it() -> None:
    assert typed_beside(["ประจำปีงบประมาณ"] * 3, ["2569"] * 3) == BODIES[:3]


def test_a_date_that_differs_stays_without_the_stamp_typed_beside_it() -> None:
    dates = ["วันที่ 5 มกราคม 2570", "วันที่ 17 มีนาคม 2570", "วันที่ 30 มิถุนายน 2570"]

    assert typed_beside(dates, [STAMP] * 3) == [f"{date}\n\n{text}" for date, text in zip(dates, BODIES)]


@pytest.mark.parametrize("higher", [6, 0, -6])
def test_a_page_number_typed_beside_the_word_for_page_is_removed(higher: float) -> None:
    assert typed_beside(["หน้า"] * 3, ["1", "2", "3"], higher=higher, x=110) == BODIES[:3]


def test_a_letterhead_that_ends_in_a_typed_page_number_is_removed() -> None:
    printed = [f"{line} หน้า" for line in LETTERHEADS]

    assert typed_beside(printed, ["1", "2", "3"], x=460) == BODIES[:3]


def test_a_printed_page_number_goes_with_the_stamp_typed_beside_it() -> None:
    assert typed_beside(["1", "2", "3"], [STAMP] * 3, y=800) == BODIES[:3]


def test_an_answer_typed_between_print_near_the_edge_stays_though_it_repeats() -> None:
    # Left out, it would leave a hole in the sentence.
    sentences = [("ข้าพเจ้า", "ตกลงรับทุนตามสัญญา"), ("ผู้รับทุนชื่อ", "ส่งรายงานแล้ว")]
    answer = Styled("สมชาย ใจดี", x=200, y=60)
    read = [[Styled(before, y=60), answer, Styled(after, x=330, y=60), body(n)] for n, (before, after) in enumerate(sentences, 1)]

    pages = scans(*read, overlays=[[answer]] * 2)

    assert pages == [f"{before} {answer.text} {after}\n\n{text}" for (before, after), text in zip(sentences, BODIES)]


def test_a_stamp_goes_though_a_number_that_differs_is_typed_on_its_line() -> None:
    stamp = Styled(STAMP, x=230, y=46, size=10)
    numbers = [Styled(f"{number}/2569", x=420, y=54) for number in (101, 105, 112)]
    read = [[Styled("เลขที่รับ", y=50), stamp, number, body(page)] for page, number in enumerate(numbers, 1)]

    pages = scans(*read, overlays=[[stamp, number] for number in numbers])

    assert pages == [f"เลขที่รับ {number.text}\n\n{text}" for number, text in zip(numbers, BODIES)]


@pytest.mark.parametrize("x", [200, 420])
@pytest.mark.parametrize("higher", [6, 0, -6])
def test_a_form_typed_in_for_several_people_keeps_its_title_and_labels(x: float, higher: float) -> None:
    title = Styled("แบบขอรับทุนวิจัย ประจำปีงบประมาณ 2570", y=50)
    labels = [Styled(text, y=110 + 60 * number) for number, text in enumerate(["ชื่อผู้รับทุน", "หน่วยงานต้นสังกัด", "ชื่อโครงการวิจัย"])]
    clauses = [Styled(text, y=BODY_TOP + 60 * number) for number, text in enumerate(BODIES)]
    people = [
        ("สมชาย ใจดี", "คณะวิทยาศาสตร์", "วัสดุชีวภาพ"),
        ("สมหญิง รักเรียน", "คณะแพทยศาสตร์", "เซรามิก"),
        ("ประเสริฐ มั่นคง", "สถาบันวิจัย", "โลหะผสม"),
    ]
    answers = [[Styled(text, x=x, y=(label.y or 0) - higher) for text, label in zip(person, labels)] for person in people]
    source = pdf(*(Scan([title, *labels, *clauses], overlay=typed, dpi=50) for typed in answers))

    result = convert(source, ocr=FakeEngine(*([title, *labels, *typed, *clauses] for typed in answers)))

    for page, person in zip(page_texts(result.output.decode("utf-8")), people):
        filled_in = [f"{label.text} {answer}" for label, answer in zip(labels, person)]
        assert page.split("\n\n") == [title.text, *filled_in, *BODIES]


def test_a_header_read_in_boxes_of_two_heights_around_typed_text_is_as_tall_as_their_median() -> None:
    # Found in the review of pull request #50: one box of it, taller for the marks stacked in it, does not
    # make the header look set in larger type than on the pages where it lies at another height.
    def header(y: float, number: str, size: float = FONT_SIZE) -> tuple[list[Line], Styled]:
        typed = Styled(number, x=330, y=y)
        return [Styled("สถาบันทุนวิจัยแห่งชาติ", y=y), typed, Styled("กรุงเทพ", x=420, y=y, size=size)], typed

    headers = [header(50, STAMP), header(50, STAMP), header(50, STAMP), header(115, STAMP, size=22)]
    pages = scans(
        *([*read, body(number)] for number, (read, _) in enumerate(headers, 1)), overlays=[[typed] for _, typed in headers]
    )

    assert pages == BODIES[:4]


# Typed text that repeats near an edge is told from a stamp by its place: an answer repeats in other places

NAME = "สมชาย ใจดี"
DATES = ["วันที่ 5 มกราคม 2570", "วันที่ 17 มีนาคม 2570", "วันที่ 30 มิถุนายน 2570", "วันที่ 8 สิงหาคม 2570"]
LABELS = ["ชื่อผู้รับทุน", "ผู้ลงนาม", "ผู้ขอรับทุน", "หัวหน้าโครงการ"]


def typed_at(*lines: tuple[str, str, float, float]) -> list[str]:
    """What the Markdown of scans says beside their bodies. Each scan has one printed line near an edge and
    text typed on it: the print, or nothing for typed text alone on its line, the typed text, how far along
    the line it starts, and how far down the page the line is."""
    typed = [Styled(text, x=x, y=y) for _, text, x, y in lines]
    read = [
        [*([Styled(printed, y=y)] if printed else []), text, body(number)]
        for number, ((printed, _, _, y), text) in enumerate(zip(lines, typed), 1)
    ]
    pages = scans(*read, overlays=[[text] for text in typed])
    return ["\n\n".join(text for text in page.split("\n\n") if text not in BODIES) for page in pages]


@pytest.mark.parametrize("edge", [0, 730])
@pytest.mark.parametrize("pages", [2, 3, 4])
def test_an_answer_repeated_in_other_places_beside_labels_that_differ_stays(pages: int, edge: float) -> None:
    lines = [(label, NAME, 200 + 15 * number, 80 + edge - 14 * number) for number, label in enumerate(LABELS[:pages])]

    assert typed_at(*lines) == [f"{label} {NAME}" for label in LABELS[:pages]]


def test_an_answer_in_one_place_on_two_forms_with_labels_that_differ_stays() -> None:
    assert typed_at(*((label, NAME, 200, 60) for label in LABELS[:2])) == [f"{label} {NAME}" for label in LABELS[:2]]


@pytest.mark.parametrize("y", [50, 800])
@pytest.mark.parametrize("pages", [3, 4])
def test_a_stamp_in_one_place_on_three_pages_goes_from_beside_print_that_differs(pages: int, y: float) -> None:
    # Real stamps move a little: one on 87 scans of a sample moved by up to 6.8 points.
    assert typed_at(*((date, STAMP, 420, y + 3 * number) for number, date in enumerate(DATES[:pages]))) == DATES[:pages]


@pytest.mark.parametrize("edge", [0, 730])
@pytest.mark.parametrize("pages", [2, 3, 4])
def test_an_answer_repeated_in_other_places_beside_one_label_stays_with_it(pages: int, edge: float) -> None:
    lines = [("วันที่", "5 มกราคม 2570", 200, 80 + edge - 14 * number) for number in range(pages)]

    assert typed_at(*lines) == ["วันที่ 5 มกราคม 2570"] * pages


@pytest.mark.parametrize("y", [50, 800])
def test_a_letterhead_goes_from_two_pages_with_the_stamp_in_one_place_beside_it(y: float) -> None:
    assert typed_at(*[(LETTERHEAD, STAMP, 420, y)] * 2) == ["", ""]


@pytest.mark.parametrize("y", [50, 800])
@pytest.mark.parametrize("pages", [3, 4])
def test_a_letterhead_at_one_height_goes_with_the_stamp_placed_by_hand_beside_it(pages: int, y: float) -> None:
    lines = [(LETTERHEADS[number % 3], STAMP, 420 - 25 * number, y) for number in range(pages)]

    assert typed_at(*lines) == [""] * pages


@pytest.mark.parametrize("edge", [0, 730])
@pytest.mark.parametrize("pages", [2, 3, 4])
def test_an_answer_alone_on_its_line_repeated_in_other_places_stays(pages: int, edge: float) -> None:
    lines = [("", f"( {NAME} )", 300 + 15 * number, 80 + edge - 14 * number) for number in range(pages)]

    assert typed_at(*lines) == [f"( {NAME} )"] * pages


@pytest.mark.parametrize("y", [50, 800])
@pytest.mark.parametrize("pages", [2, 3, 4])
def test_a_stamp_alone_on_its_line_in_one_place_goes(pages: int, y: float) -> None:
    assert typed_at(*(("", STAMP, 420, y + 3 * number) for number in range(pages))) == [""] * pages


def test_an_answer_moved_only_across_the_page_stays() -> None:
    assert typed_at(("", NAME, 100, 60), ("", NAME, 300, 60)) == [NAME, NAME]


@pytest.mark.parametrize("y", [50, 800])
def test_page_numbers_typed_in_other_places_are_still_removed(y: float) -> None:
    assert typed_at(*(("", f"หน้า {number}/3", 150 * number, y) for number in (1, 2, 3))) == ["", "", ""]


def test_an_answer_repeated_near_the_edge_of_a_form_filled_in_twice_stays() -> None:
    answers = [Styled(f"( {NAME} )", x=300, y=770), Styled("5 มกราคม 2570", x=200, y=800)]
    clauses = [Styled(text, y=BODY_TOP + 60 * number) for number, text in enumerate(BODIES)]
    page = [*clauses, answers[0], Styled("วันที่", y=800), answers[1]]

    assert scans(page, page, overlays=[answers] * 2) == ["\n\n".join([*BODIES, f"( {NAME} )", "วันที่ 5 มกราคม 2570"])] * 2


@pytest.mark.parametrize("printed", [DATES, [LETTERHEAD] * 2])
def test_page_numbers_typed_beside_print_in_other_places_are_still_removed(printed: list[str]) -> None:
    lines = [(text, f"หน้า {number}/2", 380 + 50 * number, 50) for number, text in enumerate(printed[:2], 1)]

    assert typed_at(*lines) == ([""] * 2 if printed[0] == LETTERHEAD else printed[:2])


# Where a stamp lies on pages of other sizes, in the distances a program keeps when it stamps them all


@pytest.mark.parametrize("y", [30, 560])
@pytest.mark.parametrize("from_the_right", [True, False])
def test_a_stamp_the_same_distance_from_the_edges_goes_from_pages_of_other_sizes(from_the_right: bool, y: float) -> None:
    def stamp(width: float, height: float) -> Styled:
        return Styled(STAMP, x=width - 150 if from_the_right else 60, y=y if y < 300 else height - (595 - y))

    upright, on_its_side = stamp(595, 842), stamp(842, 595)
    source = pdf(
        Scan([BODIES[0]], overlay=[upright], dpi=50), Scan([BODIES[1]], overlay=[on_its_side], dpi=50, landscape=True)
    )

    result = convert(source, ocr=FakeEngine([upright, body(1)], [on_its_side, body(2)]))

    assert page_texts(result.output.decode("utf-8")) == BODIES[:2]


def test_an_answer_in_other_places_on_an_upright_and_a_sideways_page_stays() -> None:
    answers = [Styled(NAME, x=100, y=40), Styled(NAME, x=350, y=40)]
    source = pdf(
        Scan([BODIES[0]], overlay=[answers[0]], dpi=50), Scan(BODIES[1:4], overlay=[answers[1]], dpi=50, sideways=90)
    )
    engine = FakeEngine([answers[0], body(1)], Sideways(BODIES[1:4], 90, shown=[answers[1]]))

    first, second = page_texts(convert(source, ocr=engine).output.decode("utf-8"))

    assert NAME in first and NAME in second


@pytest.mark.parametrize("typed", [[STAMP] * 2, ["หน้า 1/3", "หน้า 3/3"]])
def test_a_stamp_beside_a_letterhead_goes_when_another_page_has_it_alone_on_its_line(typed: list[str]) -> None:
    first, last = (Styled(text, x=420, y=50) for text in typed)
    letterhead = Styled(LETTERHEAD, y=50)

    pages = scans([letterhead, first, body(1)], [letterhead, body(2)], [last, body(3)], overlays=[[first], [], [last]])

    assert pages == BODIES[:3]


def test_a_page_left_with_only_a_repeated_answer_keeps_the_lines_it_would_have_without_it() -> None:
    # The pages say nothing but lines near their edges, so they keep them; the answer makes them no fuller.
    answers = [Styled(NAME, x=200, y=60), Styled(NAME, x=320, y=75)]
    certified = Styled("รับรองสำเนาถูกต้อง", y=800)

    pages = scans(*([answer, certified] for answer in answers), overlays=[[answer] for answer in answers])

    assert pages == [f"{NAME}\n\n{certified.text}"] * 2


# Found in the review of ticket 65


@pytest.mark.parametrize("turn", [90, 270])
def test_a_stamp_the_same_distance_from_the_corner_goes_from_a_landscape_and_a_sideways_page(turn: Literal[90, 270]) -> None:
    stamp = Styled(STAMP, x=60, y=30)
    table = BODIES[1:4]
    source = pdf(
        Scan([BODIES[0]], overlay=[stamp], dpi=50, landscape=True), Scan(table, overlay=[stamp], dpi=50, sideways=turn)
    )

    first, second = page_texts(
        convert(source, ocr=FakeEngine([stamp, body(1)], Sideways(table, turn, shown=[stamp]))).output.decode("utf-8")
    )

    assert first == BODIES[0]
    assert STAMP not in second


def stamped_over(*stamped: list[tuple[str, Styled]]) -> list[str]:
    """What the Markdown of scans says beside their bodies, each scan with lines of print and the text typed on each."""
    pages = scans(
        *(
            [*(each for printed, typed in lines for each in (Styled(printed, y=typed.y), typed)), body(number)]
            for number, lines in enumerate(stamped, 1)
        ),
        overlays=[[typed for _, typed in lines] for lines in stamped],
    )
    return ["\n\n".join(text for text in page.split("\n\n") if text not in BODIES) for page in pages]


def test_a_letterhead_goes_with_its_stamp_though_a_footer_has_the_same_one() -> None:
    footer = "สำนักงานใหญ่ กรุงเทพมหานคร"

    def page(number: int) -> list[tuple[str, Styled]]:
        return [(LETTERHEAD, Styled(STAMP, x=420 - 25 * number, y=50)), (footer, Styled(STAMP, x=300 + 25 * number, y=800))]

    # The footer is on two pages only, its stamp in another place on each.
    assert stamped_over(page(0)[:1], page(1), page(2)) == ["", f"{footer} {STAMP}", f"{footer} {STAMP}"]


def test_an_answer_stays_beside_its_label_though_a_footer_has_the_same_text_stamped() -> None:
    footer = "สำนักงานใหญ่ กรุงเทพมหานคร"
    answers = [("ผู้ลงนาม", Styled(NAME, x=170 + 40 * number, y=82 - 20 * number)) for number in range(3)]

    pages = stamped_over(*([answer, (footer, Styled(NAME, x=300 + 25 * number, y=800))] for number, answer in enumerate(answers)))

    assert pages == [f"ผู้ลงนาม {NAME}"] * 3


# Found in the reviews of pull request #53


def typed_along_the_print(turn: Literal[90, 270], *lines: tuple[str, float]) -> list[str]:
    """What the Markdown of sideways scans says beside their bodies, each with a line of print, or none, and
    an answer typed on it to read with the print: always as far along its line, and as far down the turned
    page as given."""
    pages: list[Scan] = []
    read: list[Sideways] = []
    for number, (printed, down) in enumerate(lines, 1):
        shown = Styled(NAME, x=down if turn == 90 else 595 - down, y=842 - 740 if turn == 90 else 740, turn=turn)
        line = [Styled(printed, x=600, y=down)] if printed else []
        on_the_page = [Styled(BODIES[number - 1], y=150), *line]
        pages.append(Scan(on_the_page, overlay=[shown], dpi=50, sideways=turn))
        read.append(Sideways([*on_the_page, Styled(NAME, x=740, y=down)], turn))
    texts = page_texts(convert(pdf(*pages), ocr=FakeEngine(*read)).output.decode("utf-8"))
    return [" ".join(text for text in page.split("\n\n") if text not in BODIES) for page in texts]


@pytest.mark.parametrize("turn", [90, 270])
def test_an_answer_typed_along_the_print_of_sideways_scans_stays_on_other_lines(turn: Literal[90, 270]) -> None:
    lines = list(zip(LABELS[:3], (250.0, 350.0, 450.0)))

    assert typed_along_the_print(turn, *lines) == [f"{label} {NAME}" for label in LABELS[:3]]


@pytest.mark.parametrize("turn", [90, 270])
def test_a_stamp_typed_along_the_print_of_sideways_scans_goes_from_one_place(turn: Literal[90, 270]) -> None:
    assert typed_along_the_print(turn, *((label, 250) for label in LABELS[:3])) == LABELS[:3]


def test_a_value_typed_many_times_on_every_page_is_looked_at_quickly() -> None:
    def printed(text: str, y: float) -> Row:
        return Row(text, 72, y, 300, y + 16, 12, pieces=(Piece(text, 1.0),), box_height=16)

    def page(number: int) -> PageRows:
        lines = [(printed(f"ข้อที่ {at} ของหน้า {number}", 30 + 38 * at), Row("ใช่", 400, 38 + 38 * at, 420, 50 + 38 * at, 12)) for at in range(20)]
        return PageRows(rows=tuple(row for line in lines for row in line), width=595, height=842, kind="ocr")

    pages = [page(number) for number in range(150)]
    start = time.perf_counter()
    remove_page_furniture(pages)

    # About half a second here. Each of the values compared with every other took 13 seconds.
    assert time.perf_counter() - start < 5
