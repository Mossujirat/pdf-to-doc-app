"""Text set beside a ruled table, level with its rows: a budget sheet that rules only its numbers
keeps each item's name with its amounts. The same on scans, on pages whose text layer cannot be
trusted and on text pages."""

from collections.abc import Sequence
from dataclasses import replace

import pytest
from docx.table import Table
from docx_reader import cells, read_docx, runs
from fake_ocr import Boxed, FakeEngine
from generate import KAR_AS_KAM, scanned
from markdown_reader import page_texts
from pdf_builder import TOP, Cell, Grid, Styled, pdf, remapped

from pdf_to_doc import convert

BudgetLine = str | Styled | Grid
# Enough words with "การ" for the text layer that reports it as "กำร" to be told as wrong.
ABOVE = "งบประมาณของโครงการและการบริหารโครงการ"
BELOW = "ผู้รับทุนต้องรายงานการใช้จ่ายตามรายการนี้"


@pytest.fixture(params=["scan", "text layer that cannot be trusted", "text page"])
def page_kind(request: pytest.FixtureRequest) -> str:
    kind: str = request.param
    return kind


def markdown(kind: str, lines: Sequence[BudgetLine]) -> str:
    """The Markdown of a page of the lines, a page of this kind."""
    if kind == "text page":
        result = convert(pdf(lines))
    else:
        source = pdf(scanned(lines, seed=1)) if kind == "scan" else remapped(pdf(lines), KAR_AS_KAM)
        result = convert(source, ocr=FakeEngine(lines))
    assert [page.kind for page in result.summary.pages] == ["text" if kind == "text page" else "ocr"]
    [page] = page_texts(result.output.decode("utf-8"))
    return page


def beside(text: str) -> Cell:
    """Text level with a row of the table's rules, outside them."""
    return Cell(text, boxed=False)


def budget(*rows: tuple[str, str, str], heading: str = "รายการ") -> Grid:
    """A budget sheet that rules only its numbers: each row an item's name and two amounts."""
    return Grid(
        rows=(
            (beside(heading), "ปีที่ 1", "รวม"),
            *((beside(name), Cell(year, align="right"), Cell(total, align="right")) for name, year, total in rows),
        ),
        widths=(200, 90, 90),
    )


COSTS = (("ค่าวัสดุสำนักงาน", "10,000", "30,000"), ("ค่าเดินทาง", "5,000", "11,000"), ("รวมทั้งสิ้น", "15,000", "41,000"))
COSTS_TABLE = (
    "| รายการ | ปีที่ 1 | รวม |\n"
    "| --- | --- | --- |\n"
    "| ค่าวัสดุสำนักงาน | 10,000 | 30,000 |\n"
    "| ค่าเดินทาง | 5,000 | 11,000 |\n"
    "| รวมทั้งสิ้น | 15,000 | 41,000 |"
)


def test_the_names_beside_a_table_of_ruled_amounts_are_its_first_column(page_kind: str) -> None:
    page = markdown(page_kind, [ABOVE, budget(*COSTS), BELOW])

    assert page == f"{ABOVE}\n\n{COSTS_TABLE}\n\n{BELOW}"


def test_a_table_whose_names_have_no_heading_keeps_an_empty_one(page_kind: str) -> None:
    page = markdown(page_kind, [ABOVE, budget(*COSTS, heading=""), BELOW])

    assert page == f"{ABOVE}\n\n{COSTS_TABLE.replace('รายการ', '', 1)}\n\n{BELOW}"


def test_a_row_with_no_name_beside_it_keeps_its_place(page_kind: str) -> None:
    page = markdown(page_kind, [ABOVE, budget(COSTS[0], ("", "0.00", "0.00"), COSTS[2]), BELOW])

    assert page == f"{ABOVE}\n\n{COSTS_TABLE.replace('ค่าเดินทาง | 5,000 | 11,000', ' | 0.00 | 0.00')}\n\n{BELOW}"


def test_a_name_beside_a_row_with_no_amounts_keeps_its_place(page_kind: str) -> None:
    # A heading within the sheet: its cells are ruled, and hold nothing to be level with.
    page = markdown(page_kind, [ABOVE, budget(("ค่าใช้จ่ายทางตรง", "", ""), *COSTS), BELOW])

    assert page == f"{ABOVE}\n\n{COSTS_TABLE.replace('| ค่าวัสดุ', '| ค่าใช้จ่ายทางตรง |  |  |\n| ค่าวัสดุ')}\n\n{BELOW}"


def test_a_name_that_wraps_is_one_name(page_kind: str) -> None:
    long_name = ("ค่าจ้างเหมาวิเคราะห์ตัวอย่างใน\nห้องปฏิบัติการ", "5,000", "11,000")

    page = markdown(page_kind, [ABOVE, budget(COSTS[0], long_name, COSTS[2]), BELOW])

    assert page == f"{ABOVE}\n\n{COSTS_TABLE.replace('ค่าเดินทาง', 'ค่าจ้างเหมาวิเคราะห์ตัวอย่างในห้องปฏิบัติการ')}\n\n{BELOW}"


def with_shares(grid: Grid, *shares: str) -> Grid:
    """The sheet with text to the right of its rules, one to a row."""
    return replace(
        grid, rows=tuple((*row, beside(share)) for row, share in zip(grid.rows, shares)), widths=(*grid.widths, 60)
    )


def test_shares_to_the_right_of_the_rules_are_the_last_column(page_kind: str) -> None:
    page = markdown(page_kind, [ABOVE, with_shares(budget(*COSTS), "%", "", "", "12.50"), BELOW])

    assert page == (
        f"{ABOVE}\n\n"
        "| รายการ | ปีที่ 1 | รวม | % |\n"
        "| --- | --- | --- | --- |\n"
        "| ค่าวัสดุสำนักงาน | 10,000 | 30,000 |  |\n"
        "| ค่าเดินทาง | 5,000 | 11,000 |  |\n"
        "| รวมทั้งสิ้น | 15,000 | 41,000 | 12.50 |\n\n"
        f"{BELOW}"
    )


def ruled(*rows: tuple[str, ...], width: float, x: float, y: float) -> Grid:
    """A table of ruled cells, each `width` points wide, its first line of text just under `y`."""
    return Grid(rows=tuple(rows), widths=(width,) * len(rows[0]), x=x, y=y)


# How far below a grid's `y` its first line of text sits, and how far apart its rows are.
FIRST_LINE, ROW = 3, 28


def level_with(y: float, *texts: tuple[int, float, str]) -> list[Styled]:
    """Lines level with the rows of a grid at `y`, each by its row, where it starts and what it says."""
    return [Styled(text, x=x, y=y + FIRST_LINE + row * ROW) for row, x, text in texts if text]


def test_tables_side_by_side_on_the_same_rows_are_one_table_with_its_names(page_kind: str) -> None:
    # The table of heads and rates has its headings above its rules, and no rules beside the total.
    y = TOP + 40
    rates = ruled(("1", "3,000"), ("2", "2,000"), width=80, x=215, y=y + ROW)
    amounts = ruled(("งวดที่ 1", "รวม"), ("18,000", "36,000"), ("24,000", "48,000"), ("42,000", "84,000"), width=70, x=390, y=y)
    names = level_with(
        y, (0, 72, "ค่าตอบแทน"), (0, 219, "จำนวนคน"), (0, 299, "ต่อเดือน"), (1, 72, "หัวหน้าโครงการ"), (2, 72, "นักวิจัยร่วม"), (3, 72, "รวมค่าตอบแทน")
    )

    page = markdown(page_kind, [ABOVE, *names, rates, amounts, Styled(BELOW, y=y + 6 * ROW)])

    assert page == (
        f"{ABOVE}\n\n"
        "| ค่าตอบแทน | จำนวนคน | ต่อเดือน | งวดที่ 1 | รวม |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| หัวหน้าโครงการ | 1 | 3,000 | 18,000 | 36,000 |\n"
        "| นักวิจัยร่วม | 2 | 2,000 | 24,000 | 48,000 |\n"
        "| รวมค่าตอบแทน |  |  | 42,000 | 84,000 |\n\n"
        f"{BELOW}"
    )


# The introduction to a sheet: lines across the page, over the names and the table both. A text
# page holds them word by word, so some of their words lie over the names alone.
INTRODUCTION = (
    "The funder pays for the items below for this project",
    "according to the plan, and any change to an amount or",
    "description is agreed in writing before the money is",
    "transferred to the grantee, who keeps every receipt",
)


def test_names_under_a_paragraph_that_runs_across_the_page_are_the_tables(page_kind: str) -> None:
    page = markdown(page_kind, [*INTRODUCTION, budget(COSTS[0], heading="รายการ"), BELOW])

    assert page == f"{' '.join(INTRODUCTION)}\n\n{COSTS_TABLE.rsplit(chr(10), 2)[0]}\n\n{BELOW}"


# Text beside a table that stays outside it


def test_tables_whose_rows_meet_across_another_table_stay_apart(page_kind: str) -> None:
    y = TOP + 40
    left = ruled(("ปี", "คน"), ("2568", "12"), width=60, x=72, y=y)
    between = ruled(("งวด", "จ่าย"), ("แรก", "50"), width=60, x=222, y=y + ROW / 2)
    right = ruled(("ไตรมาส", "คืน"), ("สอง", "70"), width=60, x=372, y=y)

    page = markdown(page_kind, [ABOVE, left, between, right, Styled(BELOW, y=TOP + 200)])

    for table in ("| ปี | คน |\n| --- | --- |\n| 2568 | 12 |", "| งวด | จ่าย |\n| --- | --- |\n| แรก | 50 |", "| ไตรมาส | คืน |\n| --- | --- |\n| สอง | 70 |"):
        assert f"\n\n{table}\n\n" in page


def test_tables_side_by_side_whose_rows_do_not_meet_stay_apart(page_kind: str) -> None:
    left = ruled(("ปี", "คน"), ("2568", "12"), width=70, x=72, y=TOP + 40)
    right = ruled(("งวด", "จ่าย"), ("แรก", "50"), width=70, x=320, y=TOP + 40 + ROW / 2)

    page = markdown(page_kind, [ABOVE, left, right, Styled(BELOW, y=TOP + 200)])

    assert page == (
        f"{ABOVE}\n\n| ปี | คน |\n| --- | --- |\n| 2568 | 12 |\n\n| งวด | จ่าย |\n| --- | --- |\n| แรก | 50 |\n\n{BELOW}"
    )


PARAGRAPH = (
    "ผู้รับทุนต้องดำเนินการวิจัยตามแผน",
    "งานที่กำหนดไว้ในสัญญาและรายงานผล",
    "การใช้จ่ายเงินทุนทุกงวดให้ผู้ให้ทุน",
    "ทราบภายในเวลาที่กำหนดในสัญญานี้",
    "หากไม่รายงานผลการดำเนินการวิจัย",
    "ผู้ให้ทุนมีสิทธิเรียกเงินทุนคืนได้",
)


def paragraph(x: float, y: float) -> Grid:
    """The paragraph's lines from `x`, its second line level with the first row of a grid at `y`, and
    each as far below the last as the grid's rows are apart."""
    return Grid(rows=tuple((beside(text),) for text in PARAGRAPH), widths=(250,), x=x, y=y - ROW)


@pytest.mark.parametrize("rows", [2, 3], ids=["two rows", "three rows"])
@pytest.mark.parametrize("side", ["left", "right"])
def test_a_paragraph_that_runs_beside_a_table_is_no_part_of_it(page_kind: str, side: str, rows: int) -> None:
    # Its lines are as far apart as the table's rows, and level with them.
    y = TOP + ROW
    table = ruled(*(("ปี", "งบ"), ("2568", "50"), ("2569", "70"))[:rows], width=60, x=380 if side == "left" else 72, y=y)

    page = markdown(page_kind, [paragraph(72 if side == "left" else 250, y), table])

    assert "".join(PARAGRAPH) in page
    assert "| ปี | งบ |\n| --- | --- |\n| 2568 | 50 |" in page


def test_a_paragraph_that_runs_beside_a_table_with_names_is_no_column_of_it(page_kind: str) -> None:
    y = TOP + ROW
    sheet = Grid(
        rows=((beside("รายการ"), "ปี", "รวม"), (beside("ค่าวัสดุ"), "100", "300"), (beside("ค่าเดินทาง"), "50", "110")),
        widths=(80, 45, 45),
        y=y,
    )

    page = markdown(page_kind, [paragraph(270, y), sheet])

    assert "".join(PARAGRAPH) in page
    assert "| รายการ | ปี | รวม |\n| --- | --- | --- |\n| ค่าวัสดุ | 100 | 300 |\n| ค่าเดินทาง | 50 | 110 |" in page


def test_text_beside_one_row_only_stays_outside_the_table(page_kind: str) -> None:
    # Half of the table's two rows, but one line can be level with a row by chance.
    page = markdown(page_kind, [ABOVE, budget(("รวมทั้งสิ้น", "15,000", "41,000"), heading=""), BELOW])

    assert "| ปีที่ 1 | รวม |\n| --- | --- |\n| 15,000 | 41,000 |" in page
    assert "รวมทั้งสิ้น" in page


def test_text_beside_fewer_than_half_the_rows_stays_outside_the_table(page_kind: str) -> None:
    names = ("ค่าวัสดุ", "", "", "", "รวมทั้งสิ้น")

    page = markdown(page_kind, [ABOVE, budget(*((name, "10", "30") for name in names), heading=""), BELOW])

    assert "| ปีที่ 1 | รวม |\n| --- | --- |\n| 10 | 30 |" in page


def test_text_beside_the_only_filled_rows_of_a_mostly_empty_table_stays_outside_it(page_kind: str) -> None:
    rows = (("ค่าวัสดุ", "10", "30"), ("ค่าเดินทาง", "5", "11"), *[("", "", "")] * 3)

    page = markdown(page_kind, [ABOVE, budget(*rows, heading=""), BELOW])

    assert "| ปีที่ 1 | รวม |\n| --- | --- |\n| 10 | 30 |\n| 5 | 11 |" in page


def test_text_beside_a_table_that_is_not_level_with_its_rows_stays_outside_it(page_kind: str) -> None:
    y = TOP + 40
    notes = [Styled(text, x=72, y=y + FIRST_LINE + 11 + row * ROW) for row, text in enumerate(("หมายเหตุ", "ดูภาคผนวก"))]

    page = markdown(page_kind, [ABOVE, *notes, ruled(("ปี", "งบ"), ("2568", "50"), width=70, x=320, y=y), Styled(BELOW, y=y + 5 * ROW)])

    assert "| ปี | งบ |\n| --- | --- |\n| 2568 | 50 |" in page


def test_shares_beside_a_table_with_no_names_stay_outside_it(page_kind: str) -> None:
    y = TOP + 40
    shares = level_with(y, (0, 350, "%"), (1, 350, "12.50"))

    page = markdown(page_kind, [ABOVE, ruled(("ปี", "งบ"), ("2568", "50"), width=70, x=72, y=y), *shares, Styled(BELOW, y=y + 5 * ROW)])

    assert "| ปี | งบ |\n| --- | --- |\n| 2568 | 50 |" in page


def test_a_header_printed_down_the_page_beside_the_shares_is_no_share() -> None:
    # Level with a row, as its middle is, and taller than any: only OCR boxes text so.
    grid = with_shares(budget(*COSTS), "%", "", "", "12.50")
    down_the_side = Boxed("เอกสารปกปิด", x=525, top=TOP - 28, bottom=TOP + 78, confidence=0.99)

    [page] = page_texts(
        convert(pdf(scanned([grid], seed=1)), ocr=FakeEngine([grid, down_the_side])).output.decode("utf-8")
    )

    assert COSTS_TABLE in page


def test_a_name_boxed_together_with_its_amount_leaves_every_name_outside() -> None:
    # The engine read the first item and its amount in one box: taken for a label, it would move the
    # amount out of its column.
    grid = budget(("", "", "30,000"), *COSTS[1:])
    y = TOP + FIRST_LINE + ROW
    read: list[Grid | Boxed] = [grid, Boxed("ค่าวัสดุสำนักงานของโครงการ 10,000", x=76, top=y - 18, bottom=y + 6, confidence=0.99)]

    [page] = page_texts(convert(pdf(scanned([grid], seed=1)), ocr=FakeEngine(read)).output.decode("utf-8"))

    assert "| ปีที่ 1 | รวม |\n| --- | --- |\n|  | 30,000 |" in page
    assert "ค่าวัสดุสำนักงานของโครงการ 10,000" in page


def test_an_incomplete_table_takes_no_text_from_beside_it() -> None:
    # A box that runs through the rule between two amounts makes the table incomplete.
    grid = budget(COSTS[0], ("ค่าเดินทาง", "", ""), COSTS[2])
    y = TOP + FIRST_LINE + 2 * ROW
    read: list[Grid | Boxed] = [grid, Boxed("5,000 บาทถ้วน 11,000 บาท", x=290, top=y - 18, bottom=y + 6, confidence=0.99)]

    [page] = page_texts(convert(pdf(scanned([grid], seed=1)), ocr=FakeEngine(read)).output.decode("utf-8"))

    assert "[ตารางอาจไม่สมบูรณ์]\n\nปีที่ 1 รวม\n\n10,000 30,000\n\n5,000 บาทถ้วน 11,000 บาท\n\n15,000 41,000" in page


def test_the_names_are_a_column_of_the_word_table_and_a_misread_one_is_marked_and_counted() -> None:
    lines = [budget(("ค่าจ้างรายเคือน", "10,000", "30,000"), *COSTS[1:])]

    result = convert(pdf(scanned(lines, seed=1)), to="docx", ocr=FakeEngine(lines))

    [[table]] = read_docx(result.output).pages
    assert isinstance(table, Table)
    assert [[cell.text for cell in row] for row in cells(table)] == [
        ["รายการ", "ปีที่ 1", "รวม"],
        ["ค่าจ้างรายเคือน", "10,000", "30,000"],
        ["ค่าเดินทาง", "5,000", "11,000"],
        ["รวมทั้งสิ้น", "15,000", "41,000"],
    ]
    assert [run.text for run in runs(table.cell(1, 0).paragraphs[0]) if run.highlight] == ["เคือน"]
    assert result.summary.pages[0].uncertain == 1
