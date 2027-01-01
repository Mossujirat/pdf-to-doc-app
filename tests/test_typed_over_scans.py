"""Text typed over a scan: outputs take it from the file, and keep the print beside it (ticket 61)."""

from collections.abc import Sequence

import pymupdf
import pytest
from fake_ocr import Askew, FakeEngine, FakePictures, Sideways, UpsideDown, passage_box, scanned_askew
from fake_ocr import Line as ReadLine
from generate import SYNTHETIC, scanned
from markdown_reader import page_texts
from pdf_builder import FONT_SIZE, LEFT, LINE_HEIGHT, TOP, Grid, Line, Picture, Scan, Styled, TextMark, laid_out_grid, marked, pdf

from pdf_to_doc import convert
from pdf_to_doc.quality import reference_file_name, score_page

CLAUSES = ["ผู้รับทุนตกลงดำเนินงานตามแผนที่กำหนดไว้ในสัญญาฉบับนี้", "และส่งรายงานทุกหกเดือนจนกว่าจะสิ้นสุดโครงการ"]


def page_read(printed: Sequence[Line], typed: Sequence[Line], read: Sequence[ReadLine]) -> str:
    """The Markdown of a scan of the printed lines with text typed over it, which the engine reads as `read`."""
    [page] = page_texts(convert(pdf(Scan(printed, overlay=typed, dpi=50)), ocr=FakeEngine(read)).output.decode("utf-8"))
    return page


def test_a_scanned_line_that_typed_text_only_touches_stays_whole() -> None:
    # The remark is typed a little low, so that it reaches into the box of the line under it.
    typed = Styled("ตรวจสอบแล้ว", y=TOP + 47)
    printed = [CLAUSES[0], "", "", CLAUSES[1]]

    page = page_read(printed, [typed], [CLAUSES[0], "", "", CLAUSES[1]])

    assert page.count(typed.text) == 1
    assert CLAUSES[0] in page
    assert CLAUSES[1] in page


def test_an_amount_under_a_cell_someone_typed_in_stays_in_its_cell() -> None:
    grid = Grid(rows=(("งวดที่", "จำนวนเงิน"), ("๑", ""), ("๒", "50,000")), widths=(80, 200))
    # Where pdf_builder sets a cell's text, but typed low: into the top of the box of the amount under it.
    above = laid_out_grid(grid, TOP).cells[3].rect
    typed = Styled("แก้ไขแล้ว", x=above.x0 + 4, y=above.y0 + 27)

    [page] = page_texts(
        convert(pdf(scanned([grid], overlay=[typed], seed=1)), ocr=FakeEngine([grid, typed])).output.decode("utf-8")
    )

    assert page == "| งวดที่ | จำนวนเงิน |\n| --- | --- |\n| ๑ | แก้ไขแล้ว |\n| ๒ | 50,000 |"


# A form filled in by typing over its scan: the engine boxes a label and the answer beside it as one.
# The fake engine takes each character to be half a font size wide, so an answer lies where the
# engine reads it when it is typed from where its first character comes in the line.

# A name the word list does not hold, as it holds few.
NAME = "ธนพัฒน์ เจริญศิริวัฒนกุล"
FORM_LINE = "ชื่อผู้รับทุน สมชาย ใจดี ตำแหน่ง นักวิจัย"


def typed_in(line: str, answer: str, y: float = TOP, text: str | None = None) -> Styled:
    """The answer typed over the line's scan where the engine reads it, as `text` if it reads it wrong."""
    return Styled(text or answer, x=LEFT + FONT_SIZE / 2 * line.index(answer), y=y)


def test_a_label_boxed_with_the_answer_typed_beside_it_is_kept_on_its_line() -> None:
    printed = [Styled("ชื่อผู้รับทุน", y=TOP), Styled("ตำแหน่ง", x=300, y=TOP)]
    answers = [typed_in(FORM_LINE, "สมชาย ใจดี"), typed_in(FORM_LINE, "นักวิจัย")]

    assert page_read(printed, answers, [FORM_LINE]) == FORM_LINE


def test_an_answer_read_as_one_word_with_its_label_is_cut_from_it() -> None:
    # Thai puts no space between words, and the engine lost a mark of the answer's.
    line, misread = "ชื่อผู้รับทุนนายสมชาย มั่นคง", "ชื่อผู้รับทุนนายสมชาย มันคง"

    page = page_read([Styled("ชื่อผู้รับทุน", y=TOP)], [typed_in(line, "นายสมชาย มั่นคง")], [misread])

    assert page == "ชื่อผู้รับทุน นายสมชาย มั่นคง"


def test_print_that_typed_text_covers_gives_way_to_it_without_a_warning() -> None:
    line = "งบประมาณ 1,250,000 บาท ต่อปี"
    typed = typed_in(line, "1,250,000", text="เป็นสองล้าน")

    assert page_read([line], [typed], [line]) == "งบประมาณ เป็นสองล้าน บาท ต่อปี"


def test_print_that_typed_text_half_covers_is_kept_and_marked_as_uncertain() -> None:
    line = "งบประมาณ 1,250,000,000,000 บาท"
    typed = typed_in(line, "000,000 บาท", text="แก้ไขแล้วตามนี้")

    page = page_read([line], [typed], [line])

    assert page == "<mark>งบประมาณ 1,250,000,000,000</mark> แก้ไขแล้วตามนี้"


def test_a_typed_name_is_kept_beside_a_line_whose_words_are_all_in_the_word_list() -> None:
    # The line that the name only touches is no better reading of it.
    typed = Styled(NAME, y=TOP + 47)

    page = page_read([CLAUSES[0], "", "", CLAUSES[1]], [typed], [CLAUSES[0], "", "", CLAUSES[1]])

    assert typed.text in page
    assert CLAUSES[1] in page


def test_an_answer_typed_in_a_cell_beside_its_label_comes_after_it() -> None:
    label, answer = "ผู้รับทุน", "สมชาย ใจดี"
    grid = Grid(rows=(("รายการ", "ยอด"), (label, "50,000")), widths=(260, 100))
    read = Grid(rows=(("รายการ", "ยอด"), (f"{label} {answer}", "50,000")), widths=(260, 100))
    cell = laid_out_grid(read, TOP).cells[2].texts[0]
    typed = Styled(answer, x=cell.x + cell.width * (len(label) + 1) / len(f"{label} {answer}"), y=cell.baseline)

    [page] = page_texts(convert(pdf(scanned([grid], overlay=[typed], seed=1)), ocr=FakeEngine([read])).output.decode("utf-8"))

    assert page == f"| รายการ | ยอด |\n| --- | --- |\n| {label} {answer} | 50,000 |"


def test_print_between_typed_words_that_wide_spaces_set_apart_stays() -> None:
    # One typed line answers two blanks, with spaces typed across the label between them, and after it.
    printed = [Styled("ตำแหน่ง", x=200, y=TOP), Styled("สังกัด", x=420, y=TOP)]
    typed = Styled("สมชาย ใจดี" + " " * 30 + "นักวิจัย" + " " * 30, y=TOP)

    page = page_read(printed, [typed], [Styled("ตำแหน่ง", x=200, y=TOP), Styled("สังกัด", x=420, y=TOP)])

    for text in ("ตำแหน่ง", "สังกัด", "สมชาย ใจดี", "นักวิจัย"):
        assert page.count(text) == 1


@pytest.mark.parametrize("tells_places", [True, False])
def test_an_answer_is_cut_from_its_label_whether_or_not_the_engine_tells_places(tells_places: bool) -> None:
    line = "ผู้รับทุน สมชาย ใจดี สถาบัน"
    source = pdf(Scan([line], overlay=[typed_in(line, "สมชาย ใจดี")], dpi=50))

    result = convert(source, ocr=FakeEngine([line], tells_places=tells_places))

    assert page_texts(result.output.decode("utf-8")) == [line]


@pytest.mark.parametrize("angle", [-3.0, 3.0])
def test_answers_are_cut_out_of_a_form_scanned_askew(angle: float) -> None:
    # The engine straightens its boxes, so an answer is found by where the line lies on the image.
    lines = [FORM_LINE, "", *CLAUSES * 11, "", FORM_LINE]
    size = (595.0, 842.0)
    answers = []
    for baseline in (TOP, TOP + 25 * LINE_HEIGHT):
        for answer in ("สมชาย ใจดี", "นักวิจัย"):
            upright = typed_in(FORM_LINE, answer, y=baseline)
            x, y = scanned_askew((upright.x, baseline), angle, size)
            answers.append(Styled(answer, x=x, y=y))

    result = convert(pdf(Scan(lines, overlay=answers, dpi=50, angle=angle)), ocr=FakeEngine(Askew(lines, angle)))

    [page] = page_texts(result.output.decode("utf-8"))
    for text in ("ชื่อผู้รับทุน", "สมชาย ใจดี", "ตำแหน่ง", "นักวิจัย"):
        assert page.count(text) == 2


def test_a_mark_on_print_beside_an_answer_stays_on_its_words() -> None:
    mark = TextMark("highlight", (passage_box([FORM_LINE], "ตำแหน่ง"),))
    answers = [typed_in(FORM_LINE, "สมชาย ใจดี"), typed_in(FORM_LINE, "นักวิจัย")]
    source = marked(pdf(Scan([FORM_LINE], overlay=answers, dpi=50)), mark)

    result = convert(source, ocr=FakeEngine([FORM_LINE]))

    assert page_texts(result.output.decode("utf-8")) == [FORM_LINE.replace("ตำแหน่ง", "==ตำแหน่ง==")]
    assert result.summary.pages[0].marks_over_no_text == 0


@pytest.mark.ocr
def test_paddleocr_loses_no_label_of_a_form_filled_in_by_typing() -> None:
    # PaddleOCR boxes each label with the answer typed beside it.
    page = page_texts(convert((SYNTHETIC / "filled-form-scans.pdf").read_bytes()).output.decode("utf-8"))[0]

    reference = (SYNTHETIC / "filled-form-scans" / reference_file_name(1)).read_text(encoding="utf-8-sig")
    for line in reference.split("\n\n")[1:4]:
        assert line in page
    assert "| 50,000 |" in page
    assert score_page(page, reference).cer < 0.05


@pytest.mark.ocr
def test_paddleocr_finds_each_answer_boxed_apart_at_the_end_of_its_line() -> None:
    pages = page_texts(convert((SYNTHETIC / "answers-apart-scans.pdf").read_bytes()).output.decode("utf-8"))

    lines = pages[0].split("\n\n")
    answers = ["101/2569", "สมชาย ใจดี", "คณะวิทยาศาสตร์", "250,000 บาท", "แก้แล้ว"]
    assert [line for line in lines if any(answer in line for answer in answers)] == [
        next(line for line in lines if line.endswith(f" {answer}")) for answer in answers
    ]
    for number, page in enumerate(pages, start=1):
        reference = (SYNTHETIC / "answers-apart-scans" / reference_file_name(number)).read_text(encoding="utf-8-sig")
        assert score_page(page, reference).cer < 0.05, f"page {number}"


def test_a_row_whose_spaces_are_taller_than_its_words_is_read() -> None:
    # As in a file of a Thai program, which sets the spaces between words in another size.
    page = pymupdf.open()
    sheet = page.new_page()
    at = 72.0
    for text, size in (("Agreement", 12), (" ", 20), ("number", 12), (" ", 20), ("one", 12)):
        sheet.insert_text((at, 100), text, fontsize=size, fontname="helv")
        at += pymupdf.get_text_length(text, "helv", size)

    assert page_texts(convert(page.tobytes()).output.decode("utf-8")) == ["Agreement number one"]


def test_an_amount_typed_over_a_longer_one_takes_all_of_it() -> None:
    # The print reads as the typed amount does but for its first digit, which must not stay before it.
    line = "งบประมาณ 150,000 บาท"

    assert page_read([line], [typed_in(line, "150,000", text="50,000")], [line]) == "งบประมาณ 50,000 บาท"


def test_a_header_typed_with_wide_spaces_is_removed_from_text_pages_and_scans_alike() -> None:
    header = Styled("เอกสารปกปิด" + " " * 30 + "ห้ามเผยแพร่", y=40)
    source = pdf([header, Styled(CLAUSES[0], y=200)], Scan([Styled(CLAUSES[1], y=200)], overlay=[header], dpi=50))

    result = convert(source, ocr=FakeEngine([Styled(CLAUSES[1], y=200)]))

    assert page_texts(result.output.decode("utf-8")) == CLAUSES


@pytest.mark.parametrize("blank", ["." * 30, "โปรดระบุชื่อ-นามสกุล"])
def test_a_typed_name_is_kept_over_print_whose_words_are_all_in_the_word_list(blank: str) -> None:
    # What is printed under the name is no better reading of it, though the word list lacks only the name's words.
    line = f"ข้าพเจ้า {blank} ตกลง"

    page = page_read([line], [typed_in(line, blank, text=NAME)], [line])

    assert page.index("ข้าพเจ้า") < page.index(NAME) < page.index("ตกลง")
    assert "<mark>" not in page


def test_print_in_a_picture_that_typed_text_half_covers_stays() -> None:
    line = Styled("งบประมาณ 1,250,000,000,000 บาท", y=TOP)
    picture = Picture("photo", 400, 120, x=60, y=50)
    typed = typed_in(line.text, "000,000 บาท", text="แก้ไขแล้วตามนี้")
    read: list[Styled | Picture] = [picture, line, Styled(CLAUSES[0], y=300)]
    source = pdf(Scan(read, overlay=[typed], dpi=50, colour=True))

    [page] = page_texts(convert(source, ocr=FakeEngine(read), pictures=FakePictures(read)).output.decode("utf-8"))

    assert "1,250,000,000,000" in page
    assert typed.text in page
    assert "[รูปภาพ]" in page


def test_digits_left_of_a_number_set_apart_by_spaces_are_uncertain() -> None:
    # Either "1" is a number of its own, or the typed text covers the end of "1 250 000".
    line = "รวม 1 250 000 บาท"

    page = page_read([line], [typed_in(line, "250 000", text="999 999")], [line])

    assert page == "<mark>รวม 1</mark> 999 999 บาท"


def test_text_typed_over_the_start_of_a_longer_number_comes_before_what_is_left_of_it() -> None:
    line = "รวม 1,250,000,000.50 บาท"

    page = page_read([line], [typed_in(line, "1,250,000", text="2,000,000")], [line])

    assert page == "รวม 2,000,000 <mark>1,250,000,000.50 บาท</mark>"


def typed_in_two_fonts(source: bytes, y: float, *texts: tuple[str, float], between: str = " " * 30, apart: bool = False) -> bytes:
    """The PDF with the texts typed on one line, each in its own font size: as one line with wide spaces
    between, or set `apart`, each as a line of its own, the last first. A larger font's box starts higher up."""
    doc = pymupdf.open(stream=source, filetype="pdf")
    font, x = pymupdf.Font("helv"), LEFT
    writers = [pymupdf.TextWriter(doc[0].rect)]
    for text, size in texts:
        _, (x, _) = writers[-1].append((x, y), text, font=font, fontsize=size)
        if apart:
            x += 120
            writers.append(pymupdf.TextWriter(doc[0].rect))
        else:
            _, (x, _) = writers[-1].append((x, y), between, font=font, fontsize=size)
    for writer in reversed(writers):
        if writer.text_rect.is_valid and not writer.text_rect.is_empty:
            writer.write_text(doc[0])
    filled: bytes = doc.tobytes()
    return filled


@pytest.mark.parametrize("apart", [False, True])
def test_text_typed_on_one_line_in_two_font_sizes_keeps_its_order(apart: bool) -> None:
    printed = [CLAUSES[0], "", "", "", CLAUSES[1]]
    source = typed_in_two_fonts(pdf(Scan(printed, dpi=50)), TOP + 2 * LINE_HEIGHT, ("Ref No.", 12), ("12345", 16), apart=apart)

    page = page_texts(convert(source, ocr=FakeEngine(printed)).output.decode("utf-8"))[0]

    assert page.split() == [CLAUSES[0], "Ref", "No.", "12345", CLAUSES[1]]


def test_print_that_one_typed_line_lies_either_side_of_stays_between_its_words() -> None:
    printed = [Styled("ตำแหน่ง", x=250, y=TOP), *(Styled(clause, y=300 + 60 * number) for number, clause in enumerate(CLAUSES))]
    source = typed_in_two_fonts(pdf(Scan(printed, dpi=50)), TOP, ("Somchai", 12), ("Researcher", 16), between=" " * 75)

    [page] = page_texts(convert(source, ocr=FakeEngine(printed)).output.decode("utf-8"))

    assert page.split("\n\n")[0] == "Somchai ตำแหน่ง Researcher"


@pytest.mark.parametrize("line", ["จัดทำสัญญาจำนวน 2 ฉบับ", "จัดทำสัญญาจำนวน ก ฉบับ", "จัดทำสัญญาจำนวน 2"])
def test_an_answer_of_one_character_stays_on_its_line(line: str) -> None:
    label, answer, *_ = line.split()

    assert page_read([label], [typed_in(line, answer)], [line]) == line


# Typed text that the engine boxed apart from the print on its line, or did not read at all: it joins the
# line all the same, whatever its size and however far along the line it lies (ticket 62).

LABEL = "ชื่อผู้รับทุน"
# Print on the lines under a form's first, so that the page shows more print than typed text.
UNDER = [Styled(clause, y=300 + 60 * number) for number, clause in enumerate(CLAUSES)]


@pytest.mark.parametrize("size", [10, 12, 14, 16, 18, 20])
@pytest.mark.parametrize("higher", [6, 3, 0, -3, -6])
def test_an_answer_boxed_apart_from_its_label_comes_after_it(size: float, higher: float) -> None:
    label = Styled(LABEL, y=TOP)
    answer = Styled("สมชาย ใจดี", x=220, y=TOP - higher, size=size)

    page = page_read([label, *UNDER], [answer], [label, answer, *UNDER])

    assert page.split("\n\n") == [f"{LABEL} {answer.text}", *CLAUSES]


def test_a_remark_typed_in_the_margin_comes_at_the_end_of_its_line() -> None:
    first, second, third = "ผู้รับทุนตกลงดำเนินงานตามแผนที่กำหนด", "ไว้ในสัญญาฉบับนี้และส่งรายงานทุกหกเดือน", "จนกว่าจะสิ้นสุดโครงการ"
    lines = [Styled(first, y=300), Styled(second), Styled(third)]
    remark = Styled("แก้แล้ว", x=LEFT + FONT_SIZE / 2 * len(second) + 10, y=300 + LINE_HEIGHT - 5)

    page = page_read(lines, [remark], [*lines, remark])

    assert page == f"{first}{second} {remark.text}{third}"


def test_an_answer_typed_between_two_printed_lines_joins_the_nearer() -> None:
    lines = [Styled("ชื่อผู้รับทุน", y=300), Styled("หน่วยงานต้นสังกัด", y=318), *(Styled(clause, y=400 + 60 * n) for n, clause in enumerate(CLAUSES))]
    answer = Styled("สมชาย ใจดี", x=260, y=311)

    page = page_read(lines, [answer], lines)

    assert f"{lines[1].text} {answer.text}" in page


def test_a_row_to_sign_on_is_known_by_its_whole_line() -> None:
    # The signer's name is typed on the line, and the signature lies over the name, clear of the label.
    label, name = Styled("ลงชื่อ", y=500), Styled("สมชาย ใจดี ผู้รับทุน", x=160, y=497)
    printed: list[ReadLine] = [*UNDER, label]
    signature = Picture("signature", 100, 30, x=200, y=455)
    source = pdf(Scan([*UNDER, label, signature], overlay=[name], dpi=100, colour=True))

    [page] = page_texts(convert(source, ocr=FakeEngine(printed)).output.decode("utf-8"))

    assert page.split("\n\n") == [*CLAUSES, "[ลายเซ็น]", f"{label.text} {name.text}"]


def test_a_dash_after_an_answer_is_no_list_marker() -> None:
    line = "สมชาย ใจดี -ผู้จัดการ"

    assert page_read([Styled("-ผู้จัดการ", x=LEFT + FONT_SIZE / 2 * 11, y=TOP), *UNDER], [typed_in(line, "สมชาย ใจดี")], [line, *UNDER]).startswith(line)


def test_text_typed_upright_on_an_upside_down_page_joins_no_line() -> None:
    # It reads the other way round from the last line, whose end it lies beside, and is at the page's top.
    lines = [Styled(CLAUSES[0], y=300), Styled(CLAUSES[1], y=642)]
    received = Styled("รับแล้ว", x=30, y=210)
    source = pdf(Scan(lines, overlay=[received], dpi=50, upside_down=True))

    [page] = page_texts(convert(source, ocr=FakeEngine(UpsideDown(lines))).output.decode("utf-8"))

    assert page.split("\n\n") == [received.text, *CLAUSES]


def test_an_answer_typed_to_read_with_an_upside_down_page_stays_on_its_line() -> None:
    label = Styled(LABEL, y=200)
    doc = pymupdf.open(stream=pdf(Scan([label, *UNDER], dpi=50, upside_down=True)), filetype="pdf")
    width, height = doc[0].rect.br
    doc[0].insert_text((width - 250, height - 200), "Somchai Jaidee", fontsize=16, fontname="helv", rotate=180)

    [page] = page_texts(convert(doc.tobytes(), ocr=FakeEngine(UpsideDown([label, *UNDER]))).output.decode("utf-8"))

    assert page.split("\n\n") == [f"{LABEL} Somchai Jaidee", *CLAUSES]


def test_a_numbered_item_with_text_typed_far_along_its_line_stays_a_list_item() -> None:
    item = Styled("1. ขอบเขตของการดำเนินงาน", y=TOP)
    remark = Styled("แก้แล้ว", x=430, y=TOP)
    source = pdf(Scan([item, *UNDER], overlay=[remark], dpi=50))

    markdown = convert(source, ocr=FakeEngine([item, remark, *UNDER])).output.decode("utf-8")

    assert f"- {item.text} {remark.text}\n" in markdown


# Found in the review of pull request #50


@pytest.mark.parametrize("lower_starts", [229, 230, 231])
def test_an_answer_typed_in_two_lines_beside_one_label_is_read_from_the_top_line_down(lower_starts: float) -> None:
    label = Styled("ที่อยู่ผู้รับทุน", y=200)
    answer = [Styled("อาคารวิจัย ชั้น 5", x=230, y=192, size=10), Styled("ถนนพหลโยธิน ปทุมธานี", x=lower_starts, y=204, size=10)]

    page = page_read([label, *UNDER], answer, [label, *UNDER])

    assert page.split("\n\n")[0] == f"{label.text} {answer[0].text} {answer[1].text}"


def test_typed_text_joins_no_print_that_runs_up_the_page_beside_it() -> None:
    # A label up the margin, as tall as several lines, its middle level with one of them.
    margin = Styled("ฉบับสำเนาสำหรับผู้รับทุน", x=40, y=296, turn=90)
    label = Styled(LABEL, y=205)
    typed = [Styled("แก้แล้ว", x=250, y=150), Styled("สมชาย ใจดี", x=250, y=205), Styled("ตรวจแล้ว", x=250, y=255)]
    clauses = [Styled(clause, y=400 + 60 * number) for number, clause in enumerate(CLAUSES)]

    page = page_read([margin, label, *clauses], typed, [margin, label, *clauses])

    blocks = page.split("\n\n")
    assert "แก้แล้ว" in blocks
    assert "ตรวจแล้ว" in blocks
    assert any(f"{LABEL} สมชาย ใจดี" in block for block in blocks)


@pytest.mark.parametrize(("printed", "read"), [("-ขอบเขตของงาน", "- ขอบเขตของงาน"), ("(1)ขอบเขตของงาน", "(1) ขอบเขตของงาน")])
def test_a_list_marker_is_spaced_from_its_word_though_text_is_typed_before_it(printed: str, read: str) -> None:
    item = Styled(printed, x=120, y=TOP)
    typed = Styled("ตรวจแล้ว", x=36, y=TOP, size=12)

    assert page_read([item, *UNDER], [typed], [item, *UNDER]).split("\n\n")[0] == f"{typed.text} {read}"


@pytest.mark.parametrize(("rotate", "joins"), [(90, True), (270, False)])
def test_text_typed_on_a_sideways_page_joins_a_line_only_when_it_reads_the_same_way(rotate: int, joins: bool) -> None:
    lines = [Styled(LABEL, y=200), *UNDER]
    doc = pymupdf.open(stream=pdf(Scan(lines, dpi=50, sideways=90)), filetype="pdf")
    # Up the page as shown from 250 points along the label's line, or down it to there.
    along = doc[0].rect.height - 250
    at = (200, along) if rotate == 90 else (190, along - 110)
    doc[0].insert_text(at, "Somchai Jaidee", fontsize=16, fontname="helv", rotate=rotate)

    [page] = page_texts(convert(doc.tobytes(), ocr=FakeEngine(Sideways(lines, 90))).output.decode("utf-8"))

    assert "Somchai Jaidee" in page
    assert (f"{LABEL} Somchai Jaidee" in page) == joins
