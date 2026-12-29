"""Pictures inside a scan: a signature, a stamp or a picture that is part of a scanned page's
image comes out as a placeholder, as a picture on a text page does, and the junk OCR read in
it goes with it."""

from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import pytest
from fake_ocr import Boxed, FakeEngine, FakePictures, Sideways, Unsure, UpsideDown
from generate import CLAUSES, SIGNATURE, SIGNATURE_LINE
from markdown_reader import page_texts
from pdf_builder import FONT_SIZE, TOP, Drawn, Grid, Picture, Scan, Styled, pdf

from pdf_to_doc import ModelsMissing, convert
from pdf_to_doc.ocr_models import DETECTOR, THAI_RECOGNISER
from pdf_to_doc.paddle import default_picture_finder
from pdf_to_doc.pictures import NoPictures

# Lines that both the PDF builder and the fake engine lay out.
Line = str | Styled | Picture | Grid
# Enough body text around a picture for a page of its own.
BEFORE, AFTER = CLAUSES[:3], CLAUSES[3:]
# A signing page, and its Markdown once its signature is found.
SIGNING_PAGE: list[Line] = [*CLAUSES, "", SIGNATURE, SIGNATURE_LINE]
SIGNED_PAGE = "".join(CLAUSES) + "\n\n[ลายเซ็น]\n\n" + SIGNATURE_LINE


def scan_markdown(*pages: Sequence[Line | Boxed], pictures: FakePictures | None = None) -> list[str]:
    """The Markdown of scans of the pages, read by an engine that reads their text, boxes it draws
    on its own too, with a finder that finds their pictures."""
    drawn = ([line for line in page if not isinstance(line, Boxed)] for page in pages)
    source = pdf(*(Scan(lines, dpi=100, colour=True) for lines in drawn))
    finder = pictures or FakePictures(*pages)
    return page_texts(convert(source, ocr=FakeEngine(*pages), pictures=finder).output.decode("utf-8"))


def between_the_clauses(placeholder: str) -> list[str]:
    """The Markdown of a page holding the placeholder between BEFORE and AFTER."""
    return ["".join(BEFORE) + f"\n\n{placeholder}\n\n" + "".join(AFTER)]


def test_a_signature_beside_a_row_to_sign_on_becomes_a_signature_placeholder() -> None:
    assert scan_markdown(SIGNING_PAGE) == [SIGNED_PAGE]


def test_a_red_ring_becomes_a_stamp_placeholder() -> None:
    assert scan_markdown([*BEFORE, Picture("stamp", 70, 70), *AFTER]) == between_the_clauses("[ตราประทับ]")


def test_a_photo_becomes_an_image_placeholder_between_the_paragraphs_around_it() -> None:
    assert scan_markdown([*BEFORE, Picture("photo", 120, 80), *AFTER]) == between_the_clauses("[รูปภาพ]")


def test_a_round_pie_chart_is_only_an_image() -> None:
    page: list[Line] = [*BEFORE, Picture("chart", 70, 70), *AFTER]

    pages = scan_markdown(page, pictures=FakePictures(page, labels={"chart": "chart"}))

    assert pages == between_the_clauses("[รูปภาพ]")


def test_a_thin_rule_found_as_a_picture_gets_no_placeholder() -> None:
    # As on a text page: an image whose shorter side is under 8 points is a rule or an ornament.
    pages = scan_markdown([*BEFORE, Picture("photo", 400, 6), *AFTER])

    assert pages == ["".join(BEFORE) + "\n\n" + "".join(AFTER)]


# How far a signature lies from its row to sign on

SIGN_ON_AT = 420.0  # the baseline of the row to sign on
# The top of that row on a scan, from the engine's box: a row 1.2 font sizes tall, about the middle
# of a box drawn from 1.1 font sizes over the baseline to 0.4 under it. The font size is a row's height.
SIGN_ON_TOP = SIGN_ON_AT - 0.95 * FONT_SIZE


def signed_rows_apart(rows: float) -> list[Line]:
    """A signing page whose signature ends this many rows' height above its row to sign on."""
    height = 45
    top = SIGN_ON_TOP - rows * FONT_SIZE - height
    return [*CLAUSES, Picture("signature", 140, height, x=130, y=top), Styled(SIGNATURE_LINE, y=SIGN_ON_AT)]


def test_a_signature_found_in_a_scan_a_row_and_a_bit_above_its_row_is_a_signature() -> None:
    # A box found in a scan hugs the ink: on ticket 02's synthetic scan, a signature a blank line
    # above its row lay 16.4 points from it, against a row of 14.7.
    assert scan_markdown(signed_rows_apart(1.2)) == [SIGNED_PAGE]


def test_the_same_signature_drawn_in_a_pdf_is_only_an_image() -> None:
    # A picture drawn in a PDF has a margin of its own, so one row's height is its reach. A text row
    # is a little taller than a scan's, so this one lies 1.08 rows from it: still past that reach.
    result = convert(pdf(signed_rows_apart(1.2)), ocr=FakeEngine(), pictures=FakePictures())

    assert page_texts(result.output.decode("utf-8")) == ["".join(CLAUSES) + "\n\n[รูปภาพ]\n\n" + SIGNATURE_LINE]


def test_a_picture_found_in_a_scan_two_rows_above_a_row_to_sign_on_is_only_an_image() -> None:
    assert scan_markdown(signed_rows_apart(2)) == ["".join(CLAUSES) + "\n\n[รูปภาพ]\n\n" + SIGNATURE_LINE]


# Text OCR read inside a picture

SIGNED_AT = 300.0
SIGNED = Picture("signature", 140, 45, x=130, y=SIGNED_AT, overlap=14)
JUNK = Boxed("ฟฦ๏", 160, SIGNED_AT + 10, SIGNED_AT + 30, confidence=0.4)


def test_junk_read_in_a_signature_is_dropped() -> None:
    assert scan_markdown([*CLAUSES, SIGNED, JUNK, SIGNATURE_LINE]) == [SIGNED_PAGE]


def test_the_signers_name_under_the_row_to_sign_on_reads_as_printed() -> None:
    name = "(นายสมชาย ใจดี)"

    [page] = scan_markdown([*CLAUSES, SIGNED, JUNK, SIGNATURE_LINE, name])

    # The name runs on from the row to sign on just above it, as close rows make one paragraph.
    assert page == SIGNED_PAGE + " " + name


def test_text_read_surely_in_a_signature_stays() -> None:
    name = Boxed("สมชาย", 160, SIGNED_AT + 10, SIGNED_AT + 30, confidence=0.99)

    [page] = scan_markdown([*CLAUSES, SIGNED, name, SIGNATURE_LINE])

    # The name runs on into the row to sign on just under it, as close rows make one paragraph.
    assert page == "".join(CLAUSES) + "\n\n[ลายเซ็น]\n\nสมชาย" + SIGNATURE_LINE


def test_text_unsure_in_a_picture_found_behind_the_text_stays() -> None:
    # The layout model found a whole damaged scan of the corpus as one image: the page behind its
    # text, which gets no placeholder (see `layout._placeholder`). Junk is dropped only for one.
    behind = Picture("photo", 450, 80, y=TOP - 20)
    unsure = Boxed("ฟฦ๏", 300, TOP + 50, TOP + 58, confidence=0.4)

    [page] = scan_markdown([*BEFORE, unsure, behind, *AFTER])

    assert "[รูปภาพ]" not in page
    assert "ฟฦ๏" in page


def test_text_unsure_in_a_picture_with_text_layer_rows_typed_over_it_stays() -> None:
    # Found in review: page layout counts the text layer's rows over a picture too, so a picture under
    # three typed rows gets no placeholder, and the junk dropped from it was lost with nothing in its place.
    behind = Picture("photo", 450, 90, y=SIGNED_AT)
    typed = [Styled(f"บันทึกแนบท้ายข้อ {number}", x=100, y=SIGNED_AT + 25 * number) for number in (1, 2, 3)]
    unsure = Boxed("ฟฦ๏", 420, SIGNED_AT + 70, SIGNED_AT + 78, confidence=0.4)
    lines: list[Line] = [*BEFORE, behind, *AFTER]
    source = pdf(Scan(lines, overlay=typed, dpi=100, colour=True))

    result = convert(source, ocr=FakeEngine([*lines, unsure]), pictures=FakePictures(lines))

    markdown = result.output.decode("utf-8")
    assert "[รูปภาพ]" not in markdown
    assert "ฟฦ๏" in markdown


def test_a_note_typed_over_a_picture_stays_even_where_junk_read_there_holds_fewer_unknown_words() -> None:
    # Found in review: the engine's reading of a text-layer row's place takes the row's place when
    # it holds fewer words outside the word list, but junk read in a picture is then dropped, and
    # neither was left. The note's last word is no word, as a font that reports letters wrongly leaves.
    note = Styled("หมายเหตุ ขฃฅ", x=150, y=SIGNED_AT + 25)
    junk = Boxed("การ", 150, SIGNED_AT + 12, SIGNED_AT + 30, confidence=0.4)
    lines: list[Line] = [*CLAUSES, SIGNED, SIGNATURE_LINE]
    source = pdf(Scan(lines, overlay=[note], dpi=100, colour=True))

    result = convert(source, ocr=FakeEngine([*lines, junk]), pictures=FakePictures(lines))

    assert "หมายเหตุ ขฃฅ" in result.output.decode("utf-8")


# The image as read


@pytest.mark.parametrize("turn", [90, 270])
def test_a_signature_on_a_sideways_scan_is_found_where_the_page_reads_upright(turn: Literal[90, 270]) -> None:
    source = pdf(Scan(SIGNING_PAGE, dpi=100, sideways=turn, colour=True))
    page = Sideways(SIGNING_PAGE, turn)

    result = convert(source, ocr=FakeEngine(page), pictures=FakePictures(page))

    assert page_texts(result.output.decode("utf-8")) == [SIGNED_PAGE]


def test_a_signature_on_an_upside_down_scan_is_found_where_the_page_reads_upright() -> None:
    source = pdf(Scan(SIGNING_PAGE, dpi=100, upside_down=True, colour=True))
    page = UpsideDown(SIGNING_PAGE)

    result = convert(source, ocr=FakeEngine(page), pictures=FakePictures(page))

    assert page_texts(result.output.decode("utf-8")) == [SIGNED_PAGE]


# Scans only


def test_the_finder_is_not_asked_about_a_text_page_or_a_page_drawn_as_shapes() -> None:
    finder = FakePictures()

    result = convert(
        pdf([*BEFORE, Picture("photo", 120, 80), *AFTER], Drawn(SIGNING_PAGE)), ocr=FakeEngine(SIGNING_PAGE), pictures=finder
    )

    assert finder.images == []
    assert page_texts(result.output.decode("utf-8")) == [*between_the_clauses("[รูปภาพ]"), SIGNED_PAGE]


def test_with_images_kept_the_finder_is_never_asked() -> None:
    finder = FakePictures(SIGNING_PAGE)

    convert(pdf(Scan(SIGNING_PAGE, dpi=100, colour=True)), ocr=FakeEngine(SIGNING_PAGE), pictures=finder, keep_images=True)

    assert finder.images == []


def test_a_missing_layout_model_is_reported_as_missing_ocr_models_are(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The OCR models are there, the layout model is not: `pdf-to-doc-models` fetches it.
    for model in (DETECTOR, THAI_RECOGNISER):
        (tmp_path / model.name).mkdir()
        for file in model.files:
            (tmp_path / model.name / file).touch()
    monkeypatch.setenv("PDF_TO_DOC_MODELS", str(tmp_path))

    with pytest.raises(ModelsMissing):
        default_picture_finder()


# Coloured ink beside a row to sign on, which the finder missed


def ink_markdown(*pages: Sequence[Line | Boxed]) -> list[str]:
    """The Markdown of colour scans of the pages, read by an engine that reads their text, with a
    finder that finds no picture, as the layout model misses a signature that touches its row."""
    drawn = ([line for line in page if not isinstance(line, Boxed)] for page in pages)
    source = pdf(*(Scan(lines, dpi=100, colour=True) for lines in drawn))
    return page_texts(convert(source, ocr=FakeEngine(*pages), pictures=NoPictures()).output.decode("utf-8"))


def test_a_blue_signature_beside_a_row_to_sign_on_the_finder_missed_is_a_signature() -> None:
    assert ink_markdown(SIGNING_PAGE) == [SIGNED_PAGE]


def test_a_black_signature_the_finder_missed_is_a_signature_and_the_junk_read_in_it_stays() -> None:
    # Black ink looks the same as print, and most ink OCR leaves unread is print: none of its text goes.
    signed = Picture("black signature", 140, 45, x=130, y=SIGNED_AT, overlap=14)

    [page] = ink_markdown([*CLAUSES, signed, JUNK, SIGNATURE_LINE])

    assert page.count("[ลายเซ็น]") == 1
    assert "ฟฦ๏" in page


def test_a_small_blue_signature_the_finder_missed_is_a_signature_and_the_junk_read_in_it_goes() -> None:
    # About 1,100 ink pixels at 150 dpi: ticket 03's floor of 1,500 missed two such on the samples.
    small = Picture("signature", 60, 20, x=130, y=SIGNED_AT, overlap=8)
    junk = Boxed("ฟฦ๏", 140, SIGNED_AT + 3, SIGNED_AT + 17, confidence=0.4)

    assert ink_markdown([*CLAUSES, small, junk, SIGNATURE_LINE]) == [SIGNED_PAGE]


def test_a_blue_signature_and_a_red_stamp_a_little_apart_stay_two_marks() -> None:
    # Coloured strokes join only across a pen's lift, as in ticket 03: the stamp lies about 12 points
    # from the signature's ink, closer than the font size that joins black ink cut apart by print.
    signed = Picture("signature", 140, 45, x=130, y=SIGNED_AT)
    stamp = Picture("stamp", 70, 70, x=280, y=SIGNED_AT - 10)

    [page] = ink_markdown([*CLAUSES, signed, stamp, Styled(SIGNATURE_LINE, y=SIGNED_AT + 53)])

    assert page.count("[ลายเซ็น]") == 1
    assert page.count("[ตราประทับ]") == 1


def test_a_name_printed_below_a_row_to_sign_on_and_read_unsurely_is_no_signature() -> None:
    # Its ink, unread surely, lies beside the row, but begins below the row's foot. A short name: a
    # longer one is over 8 times as long as it is tall, and goes as a rule would.
    name = "(นายสมชาย)"
    lines: list[Line] = [*CLAUSES, "", SIGNATURE_LINE, name]
    source = pdf(Scan(lines, dpi=100, colour=True))

    result = convert(source, ocr=FakeEngine([*CLAUSES, "", SIGNATURE_LINE, Unsure(name, 0.4)]), pictures=NoPictures())

    [page] = page_texts(result.output.decode("utf-8"))
    assert "[ลายเซ็น]" not in page
    assert "[รูปภาพ]" not in page
    assert "สมชาย" in page


def test_a_table_rule_beside_a_row_to_sign_on_is_no_signature() -> None:
    # The rules of a row of empty cells, 400 points long and 12 tall: far longer than wide.
    rule = Grid(rows=(("", ""),), widths=(200, 200), heights=((0, 12.0),))

    assert ink_markdown([*CLAUSES, "", rule, SIGNATURE_LINE]) == ["".join(CLAUSES) + "\n\n" + SIGNATURE_LINE]


def test_a_dark_block_beside_a_row_to_sign_on_is_no_signature() -> None:
    # A dark photo's wall covers most of its box, as a QR code's blocks do.
    block = Picture("dark photo", 60, 40, x=130, y=SIGNED_AT)

    assert ink_markdown([*CLAUSES, block, SIGNATURE_LINE]) == ["".join(CLAUSES) + "\n\n" + SIGNATURE_LINE]


def test_a_row_to_sign_on_with_nothing_signed_gets_no_placeholder() -> None:
    assert ink_markdown([*CLAUSES, "", SIGNATURE_LINE]) == ["".join(CLAUSES) + "\n\n" + SIGNATURE_LINE]


def test_ink_is_judged_beside_the_rows_page_layout_gets_not_its_junk() -> None:
    # Seven short boxes of junk read in the signature: counted with the lines' boxes, as the ink search
    # once did, they made the page's font size a quarter of its own, and the signature too far away.
    junk = [Boxed("ฯ", 140 + 15 * index, 365, 371, confidence=0.3) for index in range(7)]

    assert ink_markdown([*signed_rows_apart(0.63), *junk]) == [SIGNED_PAGE]


def test_blue_ink_the_finder_missed_a_row_and_a_bit_above_its_row_is_a_signature() -> None:
    # Ink is looked for as far out as page layout counts a picture found in a scan beside a row to sign
    # on. The scribble's ink ends 0.57 rows above its picture's foot, so 1.2 rows above the row here.
    assert ink_markdown(signed_rows_apart(0.63)) == [SIGNED_PAGE]


def test_a_blue_signature_over_long_rules_beside_its_row_is_a_signature() -> None:
    # Joined with black rules it crosses, a signature would be one mark over 8 times as long as it is
    # tall, and go as a rule does (code review of PR #35). Ticket 03 looked for coloured ink alone.
    # The scribble's ink runs from 51 to 24 points above the row; the rules cross it at 46 and 34.
    rules = Grid(rows=(("", ""),), widths=(200, 200), y=SIGN_ON_AT - 30, heights=((0, 12.0),))
    signed = Picture("signature", 140, 45, x=130, y=SIGN_ON_AT - 60)

    assert ink_markdown([*CLAUSES, "", signed, rules, Styled(SIGNATURE_LINE, y=SIGN_ON_AT)]) == [SIGNED_PAGE]


def test_a_signature_over_a_row_to_sign_on_in_a_ruled_table_is_a_signature() -> None:
    # Contracts often set their signature blocks in ruled tables (code review of PR #35). The rows to sign
    # on are then in cells, which page layout's rows outside tables leave out. Here the scan's rules make
    # a table of the right-hand column, and the signature lies in its cell, over the row to sign on.
    gap = " " * 12
    rows = (("ผู้ให้ทุน", "พยาน"), (f"\n\nลงชื่อ{gap}ผู้ให้ทุน", f"\n\nลงชื่อ{gap}พยาน"))
    table = Grid(rows=rows, widths=(250, 210), y=SIGN_ON_AT - 80, heights=((1, 80.0),))
    signed = Picture("signature", 140, 36, x=352, y=358)  # the cell runs from 322 across and 352 down

    [page] = ink_markdown([*CLAUSES, "", signed, table])

    assert "| ลงชื่อ" in page  # the row to sign on is in a table
    assert page.count("[ลายเซ็น]") == 1


def test_blue_ink_whose_row_shrinks_once_its_junk_goes_is_still_a_signature() -> None:
    # Seen on the samples (ticket 04): junk read in the ink joined the label of its row, so the row
    # reached under the ink. Once the junk goes, the label alone lies left of the ink, but the ink
    # was found beside the row, and page layout keeps to that.
    signed = Picture("signature", 140, 45, x=130, y=SIGN_ON_AT - 30)
    junk = Boxed("ฟฦ๏", 140, SIGN_ON_AT - 1.1 * FONT_SIZE, SIGN_ON_AT + 0.4 * FONT_SIZE, confidence=0.4)

    [page] = ink_markdown([*CLAUSES, signed, Styled("ลงชื่อ", y=SIGN_ON_AT), junk])

    assert page == "".join(CLAUSES) + "\n\n[ลายเซ็น]\n\nลงชื่อ"


def test_the_label_of_a_row_to_sign_on_read_unsurely_in_blue_ink_stays() -> None:
    # Seen on the samples (ticket 04): a signature over the label, which the engine read unsurely, so
    # that it went as junk with the row it made. It is print, not junk, and stays, marked uncertain.
    signed = Picture("signature", 140, 45, x=60, y=SIGN_ON_AT - 30)
    label = Styled("ลงชื่อ", y=SIGN_ON_AT)
    source = pdf(Scan([*CLAUSES, signed, label], dpi=100, colour=True))

    result = convert(source, ocr=FakeEngine([*CLAUSES, signed, Unsure(label, 0.4)]), pictures=NoPictures())

    [page] = page_texts(result.output.decode("utf-8"))
    assert page == "".join(CLAUSES) + "\n\n[ลายเซ็น]\n\n<mark>ลงชื่อ</mark>"


def test_a_blue_signature_under_three_rows_of_print_is_a_signature_and_their_text_stays() -> None:
    # Seen on a signing scan of the 110-page sample. Ink beside a row to sign on is pen strokes, not the
    # page behind the text, so it stands in however many rows lie over it; and those rows are print, so
    # none of their text goes as junk, though one is read unsurely. The scribble's ink lies from about a
    # fifth to four fifths of its picture's height, so the middles of the three rows lie in it.
    printed = [f"ข้อความพิมพ์ทับลายมือชื่อ {number}" for number in (1, 2, 3)]
    rows = [Styled(text, x=140, y=SIGNED_AT + 41 + 22 * index) for index, text in enumerate(printed)]
    lines: list[Line] = [*CLAUSES, Picture("signature", 160, 120, x=130, y=SIGNED_AT), *rows, Styled(SIGNATURE_LINE, y=420)]
    read: list[Line | Unsure] = [*CLAUSES, lines[len(CLAUSES)], rows[0], Unsure(rows[1], 0.4), rows[2], lines[-1]]
    source = pdf(Scan(lines, dpi=100, colour=True))

    [page] = page_texts(convert(source, ocr=FakeEngine(read), pictures=NoPictures()).output.decode("utf-8"))

    assert page.count("[ลายเซ็น]") == 1
    assert all(text in page for text in printed)


def test_a_region_found_round_a_whole_signing_scan_still_gets_no_placeholder() -> None:
    # The page behind the text, as a layout model takes a whole scan for one image; the blue signature
    # inside it is still found by its ink.
    whole = Picture("photo", 595, 842, x=0, y=0)
    source = pdf(Scan(SIGNING_PAGE, dpi=100, colour=True))

    result = convert(source, ocr=FakeEngine(SIGNING_PAGE), pictures=FakePictures([whole]))

    assert page_texts(result.output.decode("utf-8")) == [SIGNED_PAGE]


def test_a_red_stamp_beside_a_row_to_sign_on_the_finder_missed_is_a_stamp() -> None:
    page: list[Line] = [*CLAUSES, "", SIGNATURE_LINE, Picture("stamp", 70, 70, x=330)]

    assert ink_markdown(page) == ["".join(CLAUSES) + "\n\n" + SIGNATURE_LINE + "\n\n[ตราประทับ]"]


def test_a_highlighted_row_to_sign_on_gets_no_placeholder() -> None:
    # A highlighter's colour fills the row's box, and passes for ink but for the highlight test.
    page: list[Line] = [*CLAUSES, "", Styled(SIGNATURE_LINE, highlight=(1.0, 0.95, 0.3))]

    assert ink_markdown(page) == ["".join(CLAUSES) + "\n\n" + SIGNATURE_LINE]


def test_a_heading_printed_in_colour_away_from_any_row_to_sign_on_gets_no_placeholder() -> None:
    heading = "สัญญาให้ทุนโครงการ"
    page: list[Line] = [Styled(heading, size=22, colour=(0.1, 0.2, 0.7)), "", *CLAUSES, "", SIGNATURE_LINE]

    assert ink_markdown(page) == [f"{heading}\n\n" + "".join(CLAUSES) + "\n\n" + SIGNATURE_LINE]


def test_a_signature_the_finder_found_gets_one_placeholder_not_two() -> None:
    assert scan_markdown(SIGNING_PAGE) == [SIGNED_PAGE]


def test_a_signature_inside_a_region_found_behind_the_text_is_still_a_signature() -> None:
    # Seen on a sample's signing page: the layout model took the whole signature block, its rows of
    # print and all, for one image. That is the page behind the text, which gets no placeholder, so the
    # blue ink inside it is still a signature.
    block: list[Line] = [*CLAUSES, "", SIGNATURE, SIGNATURE_LINE, "(นายสมชาย ใจดี)", "ตำแหน่ง ผู้อำนวยการ"]
    behind = Picture("photo", 460, 130, y=TOP + 22 * len(CLAUSES) + 2)
    finder = FakePictures([behind])
    source = pdf(Scan(block, dpi=100, colour=True))

    [page] = page_texts(convert(source, ocr=FakeEngine(block), pictures=finder).output.decode("utf-8"))

    assert page.count("[ลายเซ็น]") == 1
    assert "[รูปภาพ]" not in page


# Initials at the foot of scans


def initials(x: float, y: float, width: float, height: float) -> Picture:
    """Initials at the foot of a scan."""
    return Picture("signature", width, height, x=x, y=y)


def with_junk(picture: Picture, letters: str) -> list[Picture | Boxed]:
    """The initials, and what OCR reads in and under them: letters read surely in the ink, differently
    on each page, and a row of dots, read unsurely, just under it."""
    x, y = picture.x, picture.y or 0
    return [
        picture,
        Boxed(letters, x + 20, y + 8, y + 24, confidence=0.95),
        Boxed("....", x + 10, y + picture.height + 2, y + picture.height + 12, confidence=0.3),
    ]


# Each set a little different in size and place, as a hand initials page after page: on a sample
# contract they differed by up to 4% in width, 10% in height and 6 points in place.
FEET = [initials(420, 770, 120, 35), initials(424, 772, 116, 38), initials(417, 767, 124, 33)]
INITIALLED = [with_junk(foot, letters) for foot, letters in zip(FEET, ["ลค", "กข", "ฉช"])]
# The same body on every page, its first line clear of the top edge, where it would be page furniture.
BODY: list[Line] = [Styled(CLAUSES[0], y=160), *CLAUSES[1:]]
CLAUSES_READ = "".join(CLAUSES)


def test_initials_at_the_foot_of_three_scans_leave_no_placeholder_and_no_junk() -> None:
    pages = scan_markdown(*([*BODY, *foot] for foot in INITIALLED))

    assert pages == [CLAUSES_READ] * 3


def test_scans_where_only_a_header_and_initials_are_read_keep_the_header_alone() -> None:
    # Found in review: no page is emptied of its text, but what OCR read in initials, however surely, is
    # none. The body of each scan shows something that OCR reads nothing in, such as handwriting.
    header = Styled("เอกสารแนบท้ายสัญญาให้ทุน", y=50)
    read: list[list[Line | Boxed]] = [
        [header, foot, Boxed(letters, foot.x + 30, 780, 796, confidence=0.99)] for foot, letters in zip(FEET, ["ลค", "กข", "ฉช"])
    ]
    source = pdf(*(Scan([header, *BODY, foot], dpi=100, colour=True) for foot in FEET))

    result = convert(source, ocr=FakeEngine(*read), pictures=FakePictures(*read))

    assert page_texts(result.output.decode("utf-8")) == [header.text] * 3


def test_junk_left_where_the_finder_missed_one_pages_initials_goes_too() -> None:
    # Seen on a sample contract: the layout model found the initials on seven pages, and not on one,
    # where a letter OCR was unsure of was left at the foot.
    lines = [[*BODY, *foot] for foot in INITIALLED]
    missed: list[Line | Boxed] = [*BODY, Boxed("ค", 470, 780, 796, confidence=0.4)]
    finder = FakePictures(*lines, BODY)

    pages = scan_markdown(*lines, missed, pictures=finder)

    assert pages == [CLAUSES_READ] * 4


def test_a_note_typed_over_initials_on_scans_stays() -> None:
    # Found in review: a text layer's row is exact text, not what OCR read in the ink, though it lies
    # in the initials as a date stamped over them would.
    words = ["ต้นฉบับ", "คู่ฉบับ", "สำเนา"]
    lines = [[*BODY, *foot] for foot in INITIALLED]
    scans = [
        Scan([line for line in page if not isinstance(line, Boxed)], overlay=[Styled(word, x=foot.x + 30, y=(foot.y or 0) + 22)], dpi=100, colour=True)
        for page, foot, word in zip(lines, FEET, words)
    ]

    result = convert(pdf(*scans), ocr=FakeEngine(*lines), pictures=FakePictures(*lines))

    assert page_texts(result.output.decode("utf-8")) == [f"{CLAUSES_READ}\n\n{word}" for word in words]


def test_a_signature_at_the_foot_of_one_scan_stays_a_signature() -> None:
    signed: list[Line] = [*BODY, Picture("signature", 140, 45, x=130, y=740), Styled(SIGNATURE_LINE, y=792)]

    pages = scan_markdown(signed, BODY, BODY)

    assert pages == [CLAUSES_READ + "\n\n[ลายเซ็น]\n\n" + SIGNATURE_LINE, CLAUSES_READ, CLAUSES_READ]


def test_damaged_scans_each_taken_whole_for_a_picture_keep_their_text() -> None:
    # Seen on the corpus: the layout model takes a whole grainy scan for one image. Two in a file repeat
    # at the edge, however different their texts, as initials do, and all their text went with them.
    payments: list[Line] = [
        Styled("ผู้ให้ทุนจะจ่ายเงินเป็นงวด", y=160),
        "ผู้ให้ทุนจะตรวจรับงานภายในสามสิบวัน",
        "ผู้รับทุนต้องเก็บหลักฐานการจ่ายเงินไว้",
    ]
    whole_page = Picture("photo", 590, 835, x=2, y=3)

    pages = scan_markdown(BODY, payments, pictures=FakePictures([whole_page], [whole_page]))

    assert pages == [CLAUSES_READ, "ผู้ให้ทุนจะจ่ายเงินเป็นงวดผู้ให้ทุนจะตรวจรับงานภายในสามสิบวันผู้รับทุนต้องเก็บหลักฐานการจ่ายเงินไว้"]


def test_photos_that_fill_scan_after_scan_each_get_a_placeholder() -> None:
    photo = Picture("photo", 590, 835, x=2, y=3)

    assert scan_markdown([photo], [photo]) == ["[รูปภาพ]", "[รูปภาพ]"]


def test_text_pages_initialled_at_the_foot_give_what_they_gave_before() -> None:
    # Each page's own word is typed over its initials: a text layer's text is exact, never junk.
    words = ["ต้นฉบับ", "คู่ฉบับ", "สำเนา"]
    pages = [[*BODY, foot, Styled(word, x=foot.x + 10, y=(foot.y or 0) + 25)] for foot, word in zip(FEET, words)]

    result = convert(pdf(*pages), ocr=FakeEngine(), pictures=FakePictures())

    assert page_texts(result.output.decode("utf-8")) == [f"{CLAUSES_READ}\n\n{word}" for word in words]


def test_the_finder_is_asked_once_a_scan() -> None:
    finder = FakePictures(SIGNING_PAGE, SIGNING_PAGE)
    source = pdf(Scan(SIGNING_PAGE, dpi=100), ["หน้าที่มีข้อความ"], Scan(SIGNING_PAGE, dpi=100))

    convert(source, ocr=FakeEngine(SIGNING_PAGE, SIGNING_PAGE), pictures=finder)

    assert len(finder.images) == 2


# Pages left with nothing but pictures once page furniture is removed

CARD = ("ผู้ทรงคุณวุฒิประจำโครงการ", "ฝ่ายประเมินผลงานวิจัย")
PHOTO_LABEL = "[รูปภาพ]"  # no row to sign on is near, so a signature is only a picture


def card(*above: Line, signed_at: float = 400) -> list[Line]:
    """A card whose lines all lie near the top edge, with a signature further down."""
    return [*above, Styled(CARD[0], y=80), Styled(CARD[1], y=130), Picture("signature", 140, 45, y=signed_at)]


def test_signed_cards_keep_the_lines_they_repeat_near_the_edge() -> None:
    # Found in review: the signature counted as something to show, so each card came out as its placeholder alone.
    pages = scan_markdown(card(), card(signed_at=420), card(signed_at=390))

    assert pages == [f"{CARD[0]}\n\n{CARD[1]}\n\n{PHOTO_LABEL}"] * 3


CONTRACT_HEADER = Styled("สัญญาเลขที่ T-001 ฉบับลงนาม", y=50)
CONTRACT: list[list[Line]] = [[CONTRACT_HEADER, Styled(clause, y=300)] for clause in CLAUSES[:3]]


def test_a_contracts_header_goes_from_its_pages_with_only_a_photo() -> None:
    photos: list[list[Line]] = [[CONTRACT_HEADER, Picture("photo", 300, height, y=200)] for height in (200, 260)]

    pages = scan_markdown(*CONTRACT, *photos)

    assert pages == [*CLAUSES[:3], PHOTO_LABEL, PHOTO_LABEL]


@pytest.mark.parametrize(
    ("y", "readings"),
    [
        (130, ["สัญญาเลขที่ T-001 ฉบับลงนาม"] * 3),
        (50, ["สัญญาเลขที่ T-001 ฉบับลงนาม", "สัญญาเลขที T-001 ฉบับลงนาม", "สัญญาเลขที่ T-001 ฉบบลงนาม"]),
    ],
    ids=["further from the edge", "read differently on each page"],
)
def test_a_contracts_header_goes_from_its_photo_pages_when_it_takes_several_pages_to_tell(y: float, readings: list[str]) -> None:
    # Found in review: the photo pages did not count for each other, and the pages of text are too few alone.
    headers = [Styled(reading, y=y) for reading in readings]
    contract: list[list[Line]] = [[headers[at % 3], Styled(clause, y=300)] for at, clause in enumerate(CLAUSES[:2])]
    photos: list[list[Line]] = [[headers[at % 3], Picture("photo", 300, 200 + 30 * at, y=200)] for at in range(4)]

    pages = scan_markdown(*contract, *photos)

    assert pages == [*CLAUSES[:2], *[PHOTO_LABEL] * 4]


def test_a_form_keeps_its_title_when_only_a_page_between_shows_two_pages_are_copies() -> None:
    # The scan read well shares its lines with the page that has a text layer, and OCR misread each of
    # them on the last scan: those two are copies only through the one between.
    title = "แบบคำขอรับทุนสนับสนุนการวิจัย"
    printed = ["ข้าพเจ้าขอรับทุนตามรายการนี้", "หน่วยงานที่สังกัดในปัจจุบัน", "ระยะเวลาที่ขอรับการสนับสนุน", "งบประมาณรวมตลอดโครงการ"]
    misread = ["ข้าพเจ้าขอรับทุบตามรายการนี้", "หน่วยงานที่สังกัดในปัจจุบน", "ระยะเวลาที่ขอรับการสนับสบุน", "งบประมาณรวมตลอดโครงกาว"]

    def form(lines: list[str]) -> list[Line]:
        return [Styled(title, y=50), *(Styled(line, y=240 + 60 * at) for at, line in enumerate(lines))]

    scans = [form(printed), form(misread)]
    source = pdf(form(printed), *(Scan(lines, dpi=100, colour=True) for lines in scans))

    result = convert(source, ocr=FakeEngine(*scans), pictures=FakePictures(*scans))

    assert [title in text for text in page_texts(result.output.decode("utf-8"))] == [True] * 3


def test_a_header_misread_on_photo_scans_goes_when_the_other_pages_have_it_in_their_text_layer() -> None:
    # Found in review: what OCR misread was looked for on the text pages as it stood.
    contract: list[list[Line]] = [[CONTRACT_HEADER, Styled(clause, y=300)] for clause in CLAUSES[:2]]
    readings = ["สัญญาเลขที T-001 ฉบับลงนาม", CONTRACT_HEADER.text, "สัญญาเลขที่ T-001 ฉบบลงนาม"]
    photos: list[list[Line]] = [[Styled(reading, y=50), Picture("photo", 300, 200 + 30 * at, y=200)] for at, reading in enumerate(readings)]
    source = pdf(*contract, *(Scan(lines, dpi=100, colour=True) for lines in photos))

    result = convert(source, ocr=FakeEngine(*photos), pictures=FakePictures(*photos))

    assert page_texts(result.output.decode("utf-8")) == [*CLAUSES[:2], *[PHOTO_LABEL] * 3]


def test_signed_cards_in_a_contract_keep_their_lines_and_lose_its_header() -> None:
    pages = scan_markdown(*CONTRACT, card(CONTRACT_HEADER), card(CONTRACT_HEADER, signed_at=420), card(CONTRACT_HEADER, signed_at=390))

    assert pages == [*CLAUSES[:3], *[f"{CARD[0]}\n\n{CARD[1]}\n\n{PHOTO_LABEL}"] * 3]


def test_a_signed_card_keeps_the_lines_it_shares_with_cards_whose_signature_was_missed() -> None:
    cards = [card(), card(signed_at=420), card(signed_at=390)]
    missed = [[line for line in lines if not isinstance(line, Picture)] for lines in cards[1:]]

    pages = scan_markdown(*cards, pictures=FakePictures(cards[0], *missed))

    assert [[line in page for line in CARD] for page in pages] == [[True, True]] * 3
