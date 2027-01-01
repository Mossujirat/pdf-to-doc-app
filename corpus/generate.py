"""Generates the synthetic corpus: small PDFs whose reference text is known exactly.

Each page is described twice: the lines to draw, which may carry damage such as
sara am stored as two characters, and the reference text a reader sees. A scanned
page draws its lines as an image at 200 dpi, slightly askew and with mild grain.
Run `uv run python corpus/generate.py` after changing a document below, and commit the result.
"""

import shutil
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

import word_builder as word
from pdf_builder import (
    LINE_HEIGHT,
    NIRAMIT,
    NO_VIEW,
    SARABUN,
    TOP,
    Cell,
    CheckBox,
    Drawn,
    Grid,
    Line,
    Markup,
    Picture,
    Reply,
    Rotated,
    Scan,
    Spaced,
    Sticky,
    Stroke,
    Styled,
    TextMark,
    Turn,
    drawn_over,
    laid_out_grid,
    marked,
    pdf,
    remapped,
)

from pdf_to_doc.check_boxes import EMPTY, TICKED
from pdf_to_doc.quality import reference_file_name

SYNTHETIC = Path(__file__).parent / "synthetic"
# Scans damaged on purpose, for measuring how much of what OCR misreads is marked as
# uncertain text. They are kept apart because OCR is expected to get them wrong.
DEGRADED = Path(__file__).parent / "degraded"


@dataclass(frozen=True)
class SyntheticPage:
    lines: Sequence[Line] | Scan | Rotated | Drawn
    reference: str
    markup: tuple[Markup, ...] = ()  # what someone put on it in a PDF program


@dataclass(frozen=True)
class SyntheticDocument:
    name: str
    font_file: Path
    pages: tuple[SyntheticPage, ...]
    # Characters the fonts' text layer reports as something else, as broken or legacy fonts do.
    remap: dict[str, str] | None = None


# A coarse ruled table, as some budgets are drawn: several printed lines share one cell.
# Items stacked beside their amounts are sub-rows; items beside one total keep their
# line breaks; a wrapped description is one sentence.
COARSE_TABLE = Grid(
    rows=(
        ("หมวดรายจ่าย", "รายการ", "จำนวนเงิน"),
        ("ค่าดำเนินงาน", "ค่าวัสดุสำนักงาน\nค่าถ่ายเอกสาร\nค่าไปรษณีย์", "12,000\n3,500\n1,200"),
        ("ค่าครุภัณฑ์", "เครื่องคอมพิวเตอร์\nเครื่องพิมพ์", "53,900"),
        ("ค่าเดินทาง", "ค่าเช่ารถและค่าน้ำมันเชื้อเพลิง\nสำหรับการลงพื้นที่", "15,000"),
    ),
    widths=(110, 210, 100),
)
COARSE_TABLE_REFERENCE = (
    "<table>\n"
    "<tr><td>หมวดรายจ่าย</td><td>รายการ</td><td>จำนวนเงิน</td></tr>\n"
    '<tr><td rowspan="3">ค่าดำเนินงาน</td><td>ค่าวัสดุสำนักงาน</td><td>12,000</td></tr>\n'
    "<tr><td>ค่าถ่ายเอกสาร</td><td>3,500</td></tr>\n"
    "<tr><td>ค่าไปรษณีย์</td><td>1,200</td></tr>\n"
    "<tr><td>ค่าครุภัณฑ์</td><td>เครื่องคอมพิวเตอร์<br>เครื่องพิมพ์</td><td>53,900</td></tr>\n"
    "<tr><td>ค่าเดินทาง</td><td>ค่าเช่ารถและค่าน้ำมันเชื้อเพลิงสำหรับการลงพื้นที่</td><td>15,000</td></tr>\n"
    "</table>"
)


DOCUMENTS = (
    SyntheticDocument(
        name="thai-justified",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    # Justified text: character clusters set apart with extra room.
                    Spaced(("ผู้", "รั", "บ", "ทุ", "น", "ต", "ก", "ล", "ง", "ดำ", "เ", "นิ", "น"), gap=4),
                    Spaced(("ง", "า", "น", "ต", "า", "ม", "แ", "ผ", "น"), gap=6),
                    "",
                    "สัญญาให้ทุนโครงการพัฒนา",
                    "กาวชีวภาพจากกากถั่วเหลือง ",
                    "และลิกนินสำหรับอุตสาหกรรมไม้",
                ],
                reference=(
                    "ผู้รับทุนตกลงดำเนินงานตามแผน\n\n"
                    "สัญญาให้ทุนโครงการพัฒนากาวชีวภาพจากกากถั่วเหลือง และลิกนินสำหรับอุตสาหกรรมไม้"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="thai-english-wrap",
        font_file=NIRAMIT,
        pages=(
            SyntheticPage(
                lines=[
                    "พัฒนาระบบเศรษฐกิจชีวภาพ",
                    "Bio-Circular-Green Economy",
                    "ในด้านพลังงานสะอาด",
                    "",
                    "แผนระยะ long-",
                    "term สำหรับปี 2567-",
                    "2568",
                    "",
                    # Words set apart without space characters.
                    Spaced(("โครงการ", "BCG", "ระยะที่", "2"), gap=6),
                ],
                reference=(
                    "พัฒนาระบบเศรษฐกิจชีวภาพ Bio-Circular-Green Economy ในด้านพลังงานสะอาด\n\n"
                    "แผนระยะ long-term สำหรับปี 2567-2568\n\n"
                    "โครงการ BCG ระยะที่ 2"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="thai-character-repair",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    # Sara am stored as nikhahit + sara aa, and as sara aa + nikhahit.
                    "การท\u0e4d\u0e32งานร่วมกัน ท\u0e32\u0e4dให้ดี",
                    "",
                    # Mai ek stored before mai han-akat.
                    "ท\u0e48\u0e31วไป",
                    "",
                    # Stray spaces before a tone mark and before sara am.
                    "เพิ \u0e48มความร่วมมือ ท \u0e33งาน",
                ],
                reference=(
                    "การท\u0e33งานร่วมกัน ท\u0e33ให้ดี\n\n"
                    "ท\u0e31\u0e48วไป\n\n"
                    "เพิ\u0e48มความร่วมมือ ท\u0e33งาน"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="page-structure",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    Styled("เอกสารปกปิด ห้ามเผยแพร่ก่อนได้รับอนุญาต", size=14, y=40),
                    Styled("สัญญาให้ทุนโครงการ", size=22, y=100),
                    Styled("ข้อกำหนดทั่วไป", size=18),
                    "ผู้ให้ทุนตกลงให้ทุนแก่ผู้รับทุน",
                    "เพื่อดำเนินโครงการตามแผน",
                    "",
                    "เอกสารแนบท้ายสัญญามีดังนี้",
                    "1. เงื่อนไขของสัญญา",
                    "2. ขอบเขตของการดำเนินงาน",
                    "๓. ข้อตกลงด้านการเงิน",
                    Styled("สัญญาเลขที่ T-001 หน้าที่ 1/2", size=14, y=800),
                ],
                reference=(
                    "# สัญญาให้ทุนโครงการ\n\n"
                    "## ข้อกำหนดทั่วไป\n\n"
                    "ผู้ให้ทุนตกลงให้ทุนแก่ผู้รับทุนเพื่อดำเนินโครงการตามแผน\n\n"
                    "เอกสารแนบท้ายสัญญามีดังนี้\n\n"
                    "- 1. เงื่อนไขของสัญญา\n"
                    "- 2. ขอบเขตของการดำเนินงาน\n"
                    "- ๓. ข้อตกลงด้านการเงิน"
                ),
            ),
            SyntheticPage(
                lines=[
                    Styled("เอกสารปกปิด ห้ามเผยแพร่ก่อนได้รับอนุญาต", size=14, y=40),
                    Styled("การจ่ายเงิน", size=18, y=100),
                    "ผู้ให้ทุนจะจ่ายเงินเป็นงวด",
                    Styled("ย่อหน้าใหม่เริ่มด้วยการย่อเข้า", x=108),
                    "และต่อในบรรทัดถัดไป",
                    "",
                    # Rows set out with tab stops, like a list of appendices.
                    Spaced(("ภาคผนวก 1", "เงื่อนไขของสัญญา", "จำนวน 7 หน้า"), gap=40),
                    Spaced(("ภาคผนวก 2", "ขอบเขตของงาน", "จำนวน 54 หน้า"), gap=40),
                    Styled("สัญญาเลขที่ T-001 หน้าที่ 2/2", size=14, y=800),
                ],
                reference=(
                    "## การจ่ายเงิน\n\n"
                    "ผู้ให้ทุนจะจ่ายเงินเป็นงวด\n\n"
                    "ย่อหน้าใหม่เริ่มด้วยการย่อเข้าและต่อในบรรทัดถัดไป\n\n"
                    "ภาคผนวก 1 เงื่อนไขของสัญญา จำนวน 7 หน้า\n\n"
                    "ภาคผนวก 2 ขอบเขตของงาน จำนวน 54 หน้า"
                ),
            ),
            SyntheticPage(
                lines=[
                    Styled("เอกสารปกปิด ห้ามเผยแพร่ก่อนได้รับอนุญาต", size=14, y=40),
                    Styled("ภาคผนวก ๑", size=22, y=100),
                    Styled("รายงานที่ต้องส่ง", bold=True),
                    "",
                    "• รายงานความก้าวหน้า",
                    "• รายงานฉบับสมบูรณ์",
                    # Page numbering restarts in the appendix.
                    Styled("หน้าที่ ๑/๒", size=14, y=800),
                ],
                reference=(
                    "# ภาคผนวก ๑\n\n"
                    "### รายงานที่ต้องส่ง\n\n"
                    "- รายงานความก้าวหน้า\n"
                    "- รายงานฉบับสมบูรณ์"
                ),
            ),
            SyntheticPage(
                lines=[
                    Styled("เอกสารปกปิด ห้ามเผยแพร่ก่อนได้รับอนุญาต", size=14, y=40),
                    Styled("ผู้รับทุนต้องส่งรายงานตามกำหนดเวลา", y=100),
                    Styled("หน้าที่ ๒/๒", size=14, y=800),
                ],
                reference="ผู้รับทุนต้องส่งรายงานตามกำหนดเวลา",
            ),
        ),
    ),
    SyntheticDocument(
        name="clause-references",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    "ข้อกำหนดการจ่ายเงิน",
                    # A cross-reference whose number wraps onto the next line is no clause; a
                    # clause after one that ends on a full line is.
                    "1. ผู้รับทุนต้องชำระค่าปรับเป็นรายวันในอัตราที่ได้กำหนดไว้แล้วตามข้อ",
                    "4.2 ของสัญญานี้",
                    "2. ผู้ให้ทุนตกลงจ่ายเงินสนับสนุนโครงการวิจัยนี้รวมทั้งสิ้นเป็นเงินจำนวน",
                    # "ล่วงหน้า" ends in "หน้า", page, but refers to nothing.
                    "3. ผู้รับทุนต้องแจ้งการเปลี่ยนแปลงให้ทราบล่วงหน้า",
                    "4. ผู้ให้ทุนจะตรวจรับงานภายในสามสิบวัน",
                ],
                reference=(
                    "ข้อกำหนดการจ่ายเงิน\n\n"
                    "- 1. ผู้รับทุนต้องชำระค่าปรับเป็นรายวันในอัตราที่ได้กำหนดไว้แล้วตามข้อ 4.2 ของสัญญานี้\n"
                    "- 2. ผู้ให้ทุนตกลงจ่ายเงินสนับสนุนโครงการวิจัยนี้รวมทั้งสิ้นเป็นเงินจำนวน\n"
                    "- 3. ผู้รับทุนต้องแจ้งการเปลี่ยนแปลงให้ทราบล่วงหน้า\n"
                    "- 4. ผู้ให้ทุนจะตรวจรับงานภายในสามสิบวัน"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="tables",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    "ผู้ให้ทุนจะจ่ายเงินเป็นงวดตามตารางนี้",
                    Grid(
                        rows=(
                            ("งวดที่", "กำหนดส่งงาน", "จำนวนเงิน"),
                            # Wrapped as Word wraps it: the next word would not fit on the first line.
                            ("๑", "ส่งรายงานความก้าวหน้าฉบับ\nที่หนึ่ง", "50,000"),
                            ("๒", "ส่งรายงานฉบับสมบูรณ์", "75,000"),
                        ),
                        widths=(70, 200, 100),
                    ),
                    "งบประมาณแยกตามปีมีดังนี้",
                    Grid(
                        rows=(
                            (Cell("รายการ", rowspan=2), Cell("งบประมาณ", colspan=2)),
                            ("ปีที่ ๑", "ปีที่ ๒"),
                            ("ค่าตอบแทนผู้วิจัย", "100,000", "120,000"),
                            ("ค่าวัสดุ", "-", "30,000"),
                        ),
                        widths=(150, 100, 100),
                    ),
                    "ทั้งนี้ไม่รวมภาษีมูลค่าเพิ่ม",
                ],
                reference=(
                    "ผู้ให้ทุนจะจ่ายเงินเป็นงวดตามตารางนี้\n\n"
                    "| งวดที่ | กำหนดส่งงาน | จำนวนเงิน |\n"
                    "| --- | --- | --- |\n"
                    "| ๑ | ส่งรายงานความก้าวหน้าฉบับที่หนึ่ง | 50,000 |\n"
                    "| ๒ | ส่งรายงานฉบับสมบูรณ์ | 75,000 |\n\n"
                    "งบประมาณแยกตามปีมีดังนี้\n\n"
                    "<table>\n"
                    '<tr><td rowspan="2">รายการ</td><td colspan="2">งบประมาณ</td></tr>\n'
                    "<tr><td>ปีที่ ๑</td><td>ปีที่ ๒</td></tr>\n"
                    "<tr><td>ค่าตอบแทนผู้วิจัย</td><td>100,000</td><td>120,000</td></tr>\n"
                    "<tr><td>ค่าวัสดุ</td><td>-</td><td>30,000</td></tr>\n"
                    "</table>\n\n"
                    "ทั้งนี้ไม่รวมภาษีมูลค่าเพิ่ม"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="coarse-table",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=["งบประมาณโครงการแยกตามหมวดรายจ่าย", COARSE_TABLE],
                reference=f"งบประมาณโครงการแยกตามหมวดรายจ่าย\n\n{COARSE_TABLE_REFERENCE}",
            ),
        ),
    ),
    SyntheticDocument(
        name="multi-page",
        font_file=NIRAMIT,
        pages=(
            SyntheticPage(lines=["หน้าแรกของเอกสารทดสอบ"], reference="หน้าแรกของเอกสารทดสอบ"),
            SyntheticPage(lines=["หน้าที่สองของเอกสารทดสอบ"], reference="หน้าที่สองของเอกสารทดสอบ"),
        ),
    ),
)

STAMP = Styled("เอกสารปกปิด ห้ามเผยแพร่ก่อนได้รับอนุญาต", size=14, y=40)


def scanned(
    lines: Sequence[Line],
    overlay: list[Line] | None = None,
    seed: int = 0,
    sideways: Literal[0, 90, 270] = 0,
    upside_down: bool = False,
    colour: bool = False,
) -> Scan:
    return Scan(
        lines,
        overlay=overlay or [],
        dpi=200,
        angle=0.4,
        noise=6,
        seed=seed,
        sideways=sideways,
        upside_down=upside_down,
        colour=colour,
    )


SCANNED_DOCUMENTS = (
    SyntheticDocument(
        name="scanned-page",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        "ผู้รับทุนตกลงดำเนินงานตามแผนที่กำหนดไว้",
                        "ในสัญญาฉบับนี้ และส่งรายงานทุกหกเดือน",
                        "",
                        "โครงการ BCG Economy ระยะที่ 2 ปี 2567",
                        "",
                        "ค่าตอบแทนผู้วิจัย 100,000 บาท",
                    ],
                    seed=1,
                ),
                reference=(
                    "ผู้รับทุนตกลงดำเนินงานตามแผนที่กำหนดไว้ในสัญญาฉบับนี้ และส่งรายงานทุกหกเดือน\n\n"
                    "โครงการ BCG Economy ระยะที่ 2 ปี 2567\n\n"
                    "ค่าตอบแทนผู้วิจัย 100,000 บาท"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="stamped-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    ["ผู้ให้ทุนจะจ่ายเงินเป็นงวด", "ตามความก้าวหน้าของงาน"],
                    overlay=[STAMP, Styled("หน้าที่ 1/2", size=14, y=800)],
                    seed=2,
                ),
                reference="ผู้ให้ทุนจะจ่ายเงินเป็นงวดตามความก้าวหน้าของงาน",
            ),
            SyntheticPage(
                lines=scanned(
                    ["ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์", "ภายในสามสิบวันหลังสิ้นสุดโครงการ"],
                    overlay=[STAMP, Styled("หน้าที่ 2/2", size=14, y=800)],
                    seed=3,
                ),
                reference="ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวันหลังสิ้นสุดโครงการ",
            ),
        ),
    ),
    SyntheticDocument(
        name="mixed-text-and-scan",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=["หน้านี้มีข้อความในไฟล์", "อ่านได้โดยไม่ต้องใช้ OCR"],
                reference="หน้านี้มีข้อความในไฟล์อ่านได้โดยไม่ต้องใช้ OCR",
            ),
            SyntheticPage(
                lines=scanned(["หน้านี้เป็นภาพสแกน", "ต้องอ่านด้วย OCR"], seed=4),
                reference="หน้านี้เป็นภาพสแกนต้องอ่านด้วย OCR",
            ),
        ),
    ),
)

FURNITURE_FORM = "แบบรายงานผลการดำเนินงานประจำงวดของโครงการ"
FURNITURE_LABEL = "ประวัติและผลงานของผู้ร่วมงาน"
FURNITURE_BODIES = [
    ["ผู้รับทุนตกลงจะดำเนินการวิจัยตามแผนงาน", "ที่ได้รับอนุมัติจากผู้ให้ทุน"],
    ["ผู้ให้ทุนจะจ่ายเงินเป็นงวดตามความก้าวหน้า", "ของงานที่ผู้รับทุนรายงาน"],
    ["ผู้รับทุนต้องส่งรายงานความก้าวหน้า", "ให้ผู้ให้ทุนทุกหกเดือน"],
    ["ผู้ให้ทุนจะตรวจรับงานภายในสามสิบวัน", "นับแต่วันที่ได้รับรายงาน"],
    ["ผู้รับทุนต้องแจ้งการเปลี่ยนแปลงโครงการ", "ให้ผู้ให้ทุนทราบเป็นหนังสือ"],
]


def furnished(number: int) -> SyntheticPage:
    """A page of a scanned form with page furniture: a header that reads differently on page 3, as
    OCR reads a header differently from page to page; a second header line just below the top
    band; and a footer just above the bottom band, numbered at its end with no word for "page", as
    on a scan pasted into a larger page. A label heads the body of every other page, as each
    researcher's résumé is headed: it is content, not furniture."""
    header = "สัญญาเลขที่ T-002 ฉบับแก้ไขครั้งที่หนึ่ง" if number != 3 else "สัญญาเลขที T-002 ฉบับแก้ไขครั้งทีหนึ่ง"
    label = [Styled(FURNITURE_LABEL, y=135)] if number % 2 else []
    first, *rest = FURNITURE_BODIES[number - 1]
    lines: list[Line] = [
        Styled(header, size=14, y=50),
        Styled("(ฉบับปรับปรุง มีนาคม 2567)", size=14, y=105),
        *label,
        Styled(first, y=200),
        *rest,
        Styled(f"{FURNITURE_FORM} {number}", size=14, y=735),
    ]
    reference = "".join(FURNITURE_BODIES[number - 1])
    return SyntheticPage(
        lines=scanned(lines, seed=30 + number), reference=f"{FURNITURE_LABEL}\n\n{reference}" if label else reference
    )


FURNITURE_DOCUMENTS = (SyntheticDocument(name="furniture-on-scans", font_file=SARABUN, pages=tuple(furnished(number) for number in range(1, 6))),)


def tight(marker: str, text: str) -> Spaced:
    """A list item whose marker is set a point from its word, which PaddleOCR reads joined to it."""
    return Spaced((marker, text), gap=1)


# Lists on a scan, as on a scanned contract (ticket 43): in each, some markers are set a full space
# from their word and some a point from it, and the third numbered item wraps under a hanging indent,
# in line with its text.
LIST_MARKER_DOCUMENTS = (
    SyntheticDocument(
        name="list-markers-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        "ผู้รับทุนต้องปฏิบัติตามข้อกำหนดดังนี้",
                        tight("(1)", "ส่งรายงานความก้าวหน้าให้ผู้ให้ทุนทุกหกเดือน"),
                        "(2) ส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน",
                        tight("(3)", "เก็บเอกสารการเงินของโครงการไว้ให้ตรวจสอบได้"),
                        Styled("เป็นเวลาห้าปีนับแต่วันสิ้นสุดโครงการ", x=92),
                        "",
                        "เอกสารประกอบรายงานมีดังนี้",
                        tight("-", "สำเนาใบเสร็จรับเงิน"),
                        "- หนังสือรับรองการใช้เงิน",
                        tight("-", "รายงานการเงินประจำงวด"),
                    ],
                    seed=50,
                ),
                reference=(
                    "ผู้รับทุนต้องปฏิบัติตามข้อกำหนดดังนี้\n\n"
                    "- (1) ส่งรายงานความก้าวหน้าให้ผู้ให้ทุนทุกหกเดือน\n"
                    "- (2) ส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน\n"
                    "- (3) เก็บเอกสารการเงินของโครงการไว้ให้ตรวจสอบได้เป็นเวลาห้าปีนับแต่วันสิ้นสุดโครงการ\n\n"
                    "เอกสารประกอบรายงานมีดังนี้\n\n"
                    "- สำเนาใบเสร็จรับเงิน\n"
                    "- หนังสือรับรองการใช้เงิน\n"
                    "- รายงานการเงินประจำงวด"
                ),
            ),
        ),
    ),
    # A dash list and a bullet list on a scan, every marker a full space from its word, as on a
    # scanned contract (ticket 45). PaddleOCR boxes some of the markers with their line, short items'
    # bullets most often, but reads no text for them. The long items wrap under a hanging indent.
    SyntheticDocument(
        name="list-markers-lost-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        "เอกสารที่ต้องส่งมีดังนี้",
                        "– แผนงาน",
                        "– รายงานผลการดำเนินงานประจำปีพร้อมสรุปค่าใช้จ่าย",
                        Styled("และเอกสารประกอบทุกฉบับ", x=85),
                        "– บันทึกการประชุม",
                        "",
                        "สิ่งที่ต้องเก็บไว้มีดังนี้",
                        "• ผลงานวิจัย",
                        "• ข้อมูลดิบ",
                        "• รายงานการเงินของโครงการพร้อมใบเสร็จรับเงิน",
                        Styled("ทุกฉบับตามที่ผู้ให้ทุนกำหนด", x=82),
                        "• สัญญาฉบับนี้",
                    ],
                    seed=51,
                ),
                reference=(
                    "เอกสารที่ต้องส่งมีดังนี้\n\n"
                    "- แผนงาน\n"
                    "- รายงานผลการดำเนินงานประจำปีพร้อมสรุปค่าใช้จ่ายและเอกสารประกอบทุกฉบับ\n"
                    "- บันทึกการประชุม\n\n"
                    "สิ่งที่ต้องเก็บไว้มีดังนี้\n\n"
                    "- ผลงานวิจัย\n"
                    "- ข้อมูลดิบ\n"
                    "- รายงานการเงินของโครงการพร้อมใบเสร็จรับเงินทุกฉบับตามที่ผู้ให้ทุนกำหนด\n"
                    "- สัญญาฉบับนี้"
                ),
            ),
        ),
    ),
)

CLAUSES = [
    "ผู้รับทุนตกลงจะดำเนินการวิจัยตามแผนงานที่ได้รับอนุมัติ",
    "และจะรายงานผลการดำเนินงานให้ผู้ให้ทุนทราบทุกหกเดือน",
    "โดยผู้ให้ทุนจะจ่ายเงินตามงวดที่กำหนดไว้ในสัญญา",
    "หากผู้รับทุนไม่สามารถดำเนินการได้ตามกำหนดเวลา",
    "ให้แจ้งผู้ให้ทุนเป็นหนังสือก่อนครบกำหนดอย่างน้อยสามสิบวัน",
]
# The clauses and a line with marks over its first and last words. An OCR page that is
# not a scan is rendered from the PDF, crisp; read crisp, this page lost its fifth line.
CRISP_PAGE = [*CLAUSES, "ผู้รับทุนต้องส่งงานตามกำหนดเวลาในตารางนี้", *CLAUSES[:2]]
# A font whose ToUnicode map reports sara aa as sara am, so that "การ" reads "กำร": the
# page looks right, but its text layer cannot be trusted, so it is read with OCR.
KAR_AS_KAM = {chr(0x0E32): chr(0x0E33)}

TEXT_LAYER_DOCUMENTS = (
    # A legacy Windows Thai font: marks over tall consonants and below the line
    # are shifted glyphs, reported as Private Use Area characters.
    SyntheticDocument(
        name="legacy-font",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=["ปิ่นโตของผู้ใหญ่บ้าน", "ทั้งปีนี้ไม่ได้ใช้เลย"],
                reference="ปิ่นโตของผู้ใหญ่บ้านทั้งปีนี้ไม่ได้ใช้เลย",
            ),
        ),
        remap={
            chr(0x0E34): chr(0xF701),  # sara i, shifted left
            chr(0x0E35): chr(0xF702),  # sara ii, shifted left
            chr(0x0E48): chr(0xF713),  # mai ek, shifted left
            chr(0x0E49): chr(0xF70B),  # mai tho, shifted down
            chr(0x0E31): chr(0xF710),  # mai han-akat, shifted left
            chr(0x0E0D): chr(0xF70F),  # yo ying without its lower part
        },
    ),
    SyntheticDocument(
        name="wrong-unicode-map",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=CLAUSES, reference="".join(CLAUSES)),
            SyntheticPage(lines=CRISP_PAGE, reference="".join(CRISP_PAGE)),
        ),
        remap=KAR_AS_KAM,
    ),
    # Text drawn as shapes, with no text layer, as some PDF printers write it: read with OCR.
    SyntheticDocument(
        name="text-drawn-as-shapes",
        font_file=SARABUN,
        pages=(SyntheticPage(lines=Drawn(CRISP_PAGE), reference="".join(CRISP_PAGE)),),
    ),
)

SIGNATURE_LINE = "ลงชื่อ ................................................ ผู้ให้ทุน"
# A signature whose foot runs over the signature line after it.
SIGNATURE = Picture("signature", 140, 45, x=130, overlap=14)

# A signing page as a PDF printer draws it, its signature over the signer's name: PaddleOCR reads
# a long line of dots as a dot or two (ticket 18), which this page is not here to measure.
SIGNED_LINE = "ลงชื่อ นายสมชาย ใจดี ผู้ให้ทุน"
DRAWN_SIGNING_LINES: list[Line] = [
    *CLAUSES, "", Picture("photo", 120, 70), "", SIGNATURE, SIGNED_LINE, "", Picture("stamp", 70, 70, x=330)
]
DRAWN_SIGNING_REFERENCE = "".join(CLAUSES) + f"\n\n[รูปภาพ]\n\n[ลายเซ็น]\n\n{SIGNED_LINE}\n\n[ตราประทับ]"


def row_to_sign_on(signer: str, baseline: float) -> Styled:
    """A row to sign on left blank between its label and its signer, 175 points apart, room for
    a signature. A line of dots is left out: PaddleOCR reads one as a dot or two, which this corpus is
    not here to measure."""
    return Styled("ลงชื่อ" + " " * 45 + signer, y=baseline)


# A signing page with three rows to sign on, each with its signer's name in brackets below it:
# - a small signature in black ink, a blank line above its row: its ink ends about 20 points above
#   the row, between one and one and a half rows' height. The layout model misses it, so only the
#   black ink beside the row finds it; a larger one, which the model finds, would test less;
# - a blue signature with three rows of print over it, its foot on its row;
# - a row left blank.
SIGNING_SCAN_OPENING = ["สัญญานี้ทำขึ้นเป็นสองฉบับ มีข้อความถูกต้องตรงกัน", "คู่สัญญาได้อ่านและเข้าใจข้อความโดยตลอดแล้ว"]
PRINT_OVER_SIGNATURE = ["ผู้รับทุนรับรองว่าข้อมูลที่ให้ไว้", "ในสัญญานี้เป็นความจริงทุกประการ", "และพร้อมปฏิบัติตามสัญญาโดยเคร่งครัด"]
BLACK_SIGNED_AT, BLUE_SIGNED_AT, LEFT_BLANK_AT = 290.0, 520.0, 640.0  # the rows' baselines
SIGNING_SCAN = scanned(
    [
        *SIGNING_SCAN_OPENING,
        Picture("black signature", 100, 32, x=130, y=BLACK_SIGNED_AT - 60),
        row_to_sign_on("ผู้ให้ทุน", BLACK_SIGNED_AT),
        "(นายสมชาย ใจดี)",
        Picture("signature", 160, 120, x=130, y=BLUE_SIGNED_AT - 120),
        *(Styled(text, x=140, y=BLUE_SIGNED_AT - 79 + LINE_HEIGHT * index) for index, text in enumerate(PRINT_OVER_SIGNATURE)),
        row_to_sign_on("ผู้รับทุน", BLUE_SIGNED_AT),
        "(นางสาวสมหญิง รักงาน)",
        row_to_sign_on("พยาน", LEFT_BLANK_AT),
        "(นายสมศักดิ์ มั่นคง)",
    ],
    seed=47,
    colour=True,
)
SIGNING_SCAN_REFERENCE = "\n\n".join(
    [
        "".join(SIGNING_SCAN_OPENING),
        "[ลายเซ็น]",
        "ลงชื่อ ผู้ให้ทุน\n(นายสมชาย ใจดี)",
        "[ลายเซ็น]",
        "".join(PRINT_OVER_SIGNATURE),
        "ลงชื่อ ผู้รับทุน\n(นางสาวสมหญิง รักงาน)",
        "ลงชื่อ พยาน\n(นายสมศักดิ์ มั่นคง)",
    ]
)


def initialled(foot: tuple[float, float]) -> SyntheticPage:
    """A page drawn as shapes with initials at its foot, which the hand moves a little from page to page."""
    x, y = foot
    lines: list[Line] = [Styled(CLAUSES[0], y=160), *CLAUSES[1:], Picture("signature", 66, 17, x=x, y=y)]
    return SyntheticPage(lines=Drawn(lines), reference="".join(CLAUSES))


PLACEHOLDER_DOCUMENTS = (
    # A signing page: a picture, a signature on its signature line, and a stamp.
    SyntheticDocument(
        name="placeholders",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    *CLAUSES,
                    "",
                    Picture("photo", 120, 70),
                    "",
                    SIGNATURE,
                    SIGNATURE_LINE,
                    "",
                    Picture("stamp", 70, 70, x=330),
                ],
                reference="".join(CLAUSES) + f"\n\n[รูปภาพ]\n\n[ลายเซ็น]\n\n{SIGNATURE_LINE}\n\n[ตราประทับ]",
            ),
        ),
    ),
    # A PDF printer drew the text as shapes and kept the pictures as images: the signing page,
    # and pages initialled at the foot. OCR reads the text; the pictures are placeholders, and
    # the initials page furniture.
    SyntheticDocument(
        name="pictures-on-drawn-pages",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=Drawn(DRAWN_SIGNING_LINES), reference=DRAWN_SIGNING_REFERENCE),
            initialled((478, 766)),
            initialled((469, 759)),
        ),
    ),
    # The signing page scanned in colour, as every scan of the sample contracts is: the layout model
    # finds the photo and the stamp, and the signature, whose foot runs down to the signer's name, is
    # found by its blue ink beside the row to sign on.
    SyntheticDocument(
        name="pictures-in-scans",
        font_file=SARABUN,
        pages=(SyntheticPage(lines=scanned(DRAWN_SIGNING_LINES, seed=40, colour=True), reference=DRAWN_SIGNING_REFERENCE),),
    ),
    # Signatures the layout model can miss (ticket 47), on a signing page scanned in colour.
    SyntheticDocument(name="signing-scans", font_file=SARABUN, pages=(SyntheticPage(SIGNING_SCAN, SIGNING_SCAN_REFERENCE),)),
)

SIGNING_PAGE: list[Line] = [
    STAMP,
    Styled("สัญญาให้ทุนโครงการ", size=22, y=100),
    *CLAUSES,
    "",
    "1. เงื่อนไขของสัญญา",
    "2. ขอบเขตของการดำเนินงาน",
    Grid(rows=(("งวดที่", "จำนวนเงิน"), ("๑", "50,000")), widths=(150, 150)),
    SIGNATURE,
    SIGNATURE_LINE,
    Picture("stamp", 70, 70, x=330),
    Styled("หน้าที่ 1/2", size=14, y=800),
]
CLOSING_LINE = "ทั้งนี้ให้เป็นไปตามระเบียบของผู้ให้ทุน"
PAYMENT_PAGE: list[Line] = [
    STAMP,
    Styled("การจ่ายเงิน", size=18, y=100),
    *CLAUSES,
    # Below 595 pt, where a page stored landscape ends before its rotation turns it upright.
    Styled(CLOSING_LINE, y=700),
    Styled("หน้าที่ 2/2", size=14, y=800),
]
# Notes typed over a scan, each placed so that its position on the page as stored,
# taken as a position on the page as shown, lies over lines of the scan.
NOTE_BELOW = "หมายเหตุ ผู้ให้ทุนอนุมัติให้ขยายเวลาแล้ว"
NOTE_ABOVE = "แก้ไขตามบันทึกข้อตกลงฉบับที่สอง"

# Pages stored landscape and turned upright by a page rotation, as some scanners save them.
ROTATED_DOCUMENTS = (
    SyntheticDocument(
        name="rotated-text-pages",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=Rotated(SIGNING_PAGE, 90),
                reference=(
                    "# สัญญาให้ทุนโครงการ\n\n"
                    + "".join(CLAUSES)
                    + "\n\n- 1. เงื่อนไขของสัญญา\n- 2. ขอบเขตของการดำเนินงาน\n\n"
                    "| งวดที่ | จำนวนเงิน |\n| --- | --- |\n| ๑ | 50,000 |\n\n"
                    f"[ลายเซ็น]\n\n{SIGNATURE_LINE}\n\n[ตราประทับ]"
                ),
            ),
            SyntheticPage(
                lines=Rotated(PAYMENT_PAGE, 270),
                reference="## การจ่ายเงิน\n\n" + "".join(CLAUSES) + f"\n\n{CLOSING_LINE}",
            ),
        ),
    ),
    SyntheticDocument(
        name="rotated-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=Rotated(scanned(CLAUSES, overlay=[Styled(NOTE_BELOW, y=540)], seed=5), 270),
                reference="".join(CLAUSES) + f"\n\n{NOTE_BELOW}",
            ),
            SyntheticPage(
                lines=Rotated(
                    scanned([Styled(CLAUSES[0], y=300), *CLAUSES[1:]], overlay=[Styled(NOTE_ABOVE, y=200)], seed=6), 90
                ),
                reference=f"{NOTE_ABOVE}\n\n" + "".join(CLAUSES),
            ),
        ),
    ),
)

PRICES = (
    ("ลำดับ", "รายการ", "จำนวน", "ราคาต่อหน่วย", "จำนวนเงิน"),
    ("1", "ค่าตอบแทนผู้วิจัย", "12 เดือน", "8,000.00", "96,000.00"),
    ("2", "ค่าวัสดุและอุปกรณ์", "1 ชุด", "30,000.00", "30,000.00"),
    ("3", "ค่าเดินทางไปประชุม", "5 ครั้ง", "2,500.00", "12,500.00"),
)
# A price schedule as wide as a landscape sheet, and what a reader sees on it.
PRICE_SCHEDULE: list[str | Grid] = [
    "ตารางราคา (Price Schedule)",
    Grid(rows=PRICES, widths=(60, 230, 100, 130, 130)),
    "รวมทั้งสิ้น 138,500.00 บาท",
]
PRICE_SCHEDULE_REFERENCE = (
    "ตารางราคา (Price Schedule)\n\n"
    "| ลำดับ | รายการ | จำนวน | ราคาต่อหน่วย | จำนวนเงิน |\n"
    "| --- | --- | --- | --- | --- |\n"
    "| 1 | ค่าตอบแทนผู้วิจัย | 12 เดือน | 8,000.00 | 96,000.00 |\n"
    "| 2 | ค่าวัสดุและอุปกรณ์ | 1 ชุด | 30,000.00 | 30,000.00 |\n"
    "| 3 | ค่าเดินทางไปประชุม | 5 ครั้ง | 2,500.00 | 12,500.00 |\n\n"
    "รวมทั้งสิ้น 138,500.00 บาท"
)

# Sideways pages: the price schedule printed across a tall page, turned each way.
SIDEWAYS_DOCUMENTS = (
    SyntheticDocument(
        name="sideways-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=scanned(PRICE_SCHEDULE, seed=7, sideways=90), reference=PRICE_SCHEDULE_REFERENCE),
            SyntheticPage(lines=scanned(PRICE_SCHEDULE, seed=8, sideways=270), reference=PRICE_SCHEDULE_REFERENCE),
        ),
    ),
)


def sideways_headers_page(turn: Turn) -> list[Line]:
    """An upright page with a table of costs a year, whose column headers are set sideways to keep its
    columns narrow, as is a label beside three of its rows: read by turning the page `turn` degrees
    clockwise. Three headers are in Thai, two of them in two lines, and one in English."""

    def sideways(text: str, rowspan: int = 1) -> Cell:
        return Cell(text, rowspan=rowspan, turn=turn)

    return [
        "งบประมาณของโครงการแยกตามปี หน่วยเป็นพันบาท",
        Grid(
            rows=(
                (
                    "แผน",
                    "ปีงบประมาณ",
                    sideways("ค่าตอบแทนนักวิจัย\nและผู้ช่วยวิจัย"),
                    sideways("ค่าใช้สอยทั่วไป"),
                    sideways("ค่าวัสดุและอุปกรณ์\nสำนักงาน"),
                    sideways("Equipment"),
                ),
                (sideways("งานวิจัย", 3), "ปีที่ 1", "120", "35", "18", "250"),
                ("ปีที่ 2", "140", "42", "21", "80"),
                ("ปีที่ 3", "160", "48", "24", "60"),
                ("รวม", "ทั้งโครงการ", "420", "125", "63", "390"),
            ),
            widths=(50, 110, 60, 45, 60, 50),
        ),
        "ผู้รับทุนต้องใช้เงินตามหมวดที่ได้รับอนุมัติเท่านั้น",
    ]


SIDEWAYS_HEADERS_REFERENCE = (
    "งบประมาณของโครงการแยกตามปี หน่วยเป็นพันบาท\n\n"
    "<table>\n"
    "<tr><td>แผน</td><td>ปีงบประมาณ</td><td>ค่าตอบแทนนักวิจัยและผู้ช่วยวิจัย</td><td>ค่าใช้สอยทั่วไป</td>"
    "<td>ค่าวัสดุและอุปกรณ์สำนักงาน</td><td>Equipment</td></tr>\n"
    '<tr><td rowspan="3">งานวิจัย</td><td>ปีที่ 1</td><td>120</td><td>35</td><td>18</td><td>250</td></tr>\n'
    "<tr><td>ปีที่ 2</td><td>140</td><td>42</td><td>21</td><td>80</td></tr>\n"
    "<tr><td>ปีที่ 3</td><td>160</td><td>48</td><td>24</td><td>60</td></tr>\n"
    "<tr><td>รวม</td><td>ทั้งโครงการ</td><td>420</td><td>125</td><td>63</td><td>390</td></tr>\n"
    "</table>\n\n"
    "ผู้รับทุนต้องใช้เงินตามหมวดที่ได้รับอนุมัติเท่านั้น"
)
SIDEWAYS_HEADER_DOCUMENTS = (
    SyntheticDocument(
        name="sideways-headers",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=sideways_headers_page(90), reference=SIDEWAYS_HEADERS_REFERENCE),
            SyntheticPage(lines=sideways_headers_page(270), reference=SIDEWAYS_HEADERS_REFERENCE),
            SyntheticPage(lines=scanned(sideways_headers_page(90), seed=43), reference=SIDEWAYS_HEADERS_REFERENCE),
            SyntheticPage(lines=scanned(sideways_headers_page(270), seed=44), reference=SIDEWAYS_HEADERS_REFERENCE),
        ),
    ),
)

# Ruled tables as contracts and their attachments hold them, for tables on OCR pages.
# Wrapped text fills its cell before it wraps, as Word wraps it.
PAYMENT_SCHEDULE = Grid(
    rows=(
        ("งวดที่", "รายละเอียดงานที่ส่งมอบ", "จำนวนเงิน (บาท)"),
        ("๑", "ส่งแผนการดำเนินงานและรายงาน\nการทบทวนวรรณกรรมที่เกี่ยวข้อง", Cell("150,000", align="right")),
        ("๒", "ส่งรายงานความก้าวหน้าพร้อมผล\nการทดลองเบื้องต้นของต้นแบบ", Cell("250,000", align="right")),
        ("๓", "ส่งรายงานฉบับสมบูรณ์พร้อมคู่มือ\nการใช้งานระบบ", Cell("100,000", align="right")),
    ),
    widths=(60, 230, 130),
)
PAYMENT_SCHEDULE_REFERENCE = (
    "| งวดที่ | รายละเอียดงานที่ส่งมอบ | จำนวนเงิน (บาท) |\n"
    "| --- | --- | --- |\n"
    "| ๑ | ส่งแผนการดำเนินงานและรายงานการทบทวนวรรณกรรมที่เกี่ยวข้อง | 150,000 |\n"
    "| ๒ | ส่งรายงานความก้าวหน้าพร้อมผลการทดลองเบื้องต้นของต้นแบบ | 250,000 |\n"
    "| ๓ | ส่งรายงานฉบับสมบูรณ์พร้อมคู่มือการใช้งานระบบ | 100,000 |"
)
BUDGET = Grid(
    rows=(
        (Cell("รายการ", rowspan=2), Cell("งบประมาณ (บาท)", colspan=2)),
        ("ปีที่ 1", "ปีที่ 2"),
        ("ค่าตอบแทนผู้วิจัย", Cell("240,000", align="right"), Cell("240,000", align="right")),
        ("ค่าวัสดุและอุปกรณ์", Cell("45,000", align="right"), Cell("30,000", align="right")),
        ("ค่าเดินทาง", Cell("12,000", align="right"), Cell("-", align="right")),
    ),
    widths=(170, 110, 110),
)
BUDGET_REFERENCE = (
    "<table>\n"
    '<tr><td rowspan="2">รายการ</td><td colspan="2">งบประมาณ (บาท)</td></tr>\n'
    "<tr><td>ปีที่ 1</td><td>ปีที่ 2</td></tr>\n"
    "<tr><td>ค่าตอบแทนผู้วิจัย</td><td>240,000</td><td>240,000</td></tr>\n"
    "<tr><td>ค่าวัสดุและอุปกรณ์</td><td>45,000</td><td>30,000</td></tr>\n"
    "<tr><td>ค่าเดินทาง</td><td>12,000</td><td>-</td></tr>\n"
    "</table>"
)
DATES = Grid(
    rows=(("วันลงนามในสัญญา", "วันเริ่มดำเนินงาน", "วันสิ้นสุดโครงการ"), ("1 มีนาคม 2568", "15 มีนาคม 2568", "14 มีนาคม 2569")),
    widths=(140, 140, 140),
)
DATES_REFERENCE = (
    "| วันลงนามในสัญญา | วันเริ่มดำเนินงาน | วันสิ้นสุดโครงการ |\n"
    "| --- | --- | --- |\n"
    "| 1 มีนาคม 2568 | 15 มีนาคม 2568 | 14 มีนาคม 2569 |"
)
# A page for each of them, with text around it, and what a reader sees on it.
RULED_TABLE_PAGES: list[tuple[list[str | Grid], str]] = [
    (
        ["ผู้ให้ทุนจะจ่ายเงินทุนเป็นสามงวดตามตารางนี้", PAYMENT_SCHEDULE, "ทั้งนี้ไม่รวมภาษีมูลค่าเพิ่ม"],
        f"ผู้ให้ทุนจะจ่ายเงินทุนเป็นสามงวดตามตารางนี้\n\n{PAYMENT_SCHEDULE_REFERENCE}\n\nทั้งนี้ไม่รวมภาษีมูลค่าเพิ่ม",
    ),
    (
        ["งบประมาณโครงการแยกตามปีงบประมาณ", BUDGET, "ผู้รับทุนต้องใช้เงินตามหมวดที่ได้รับอนุมัติเท่านั้น"],
        f"งบประมาณโครงการแยกตามปีงบประมาณ\n\n{BUDGET_REFERENCE}\n\nผู้รับทุนต้องใช้เงินตามหมวดที่ได้รับอนุมัติเท่านั้น",
    ),
    (
        ["ระยะเวลาดำเนินโครงการเป็นไปตามตารางนี้", DATES],
        f"ระยะเวลาดำเนินโครงการเป็นไปตามตารางนี้\n\n{DATES_REFERENCE}",
    ),
    (
        ["งบประมาณโครงการแยกตามหมวดรายจ่าย", COARSE_TABLE],
        f"งบประมาณโครงการแยกตามหมวดรายจ่าย\n\n{COARSE_TABLE_REFERENCE}",
    ),
]


def light_ruled(page: tuple[list[str | Grid], str], rule: int, shaded: int | None = None) -> tuple[list[str | Grid], str]:
    """The page with its table's rules in this grey, and the table's header shaded in another."""
    lines, reference = page
    return [replace(line, rule=rule, shaded=shaded) if isinstance(line, Grid) else line for line in lines], reference


# Two of them with rules that scan light.
LIGHT_RULE_PAGES = [light_ruled(RULED_TABLE_PAGES[0], rule=190), light_ruled(RULED_TABLE_PAGES[1], rule=150, shaded=217)]
# One of them with rules that the scan broke, in the frame and between cells, as on the 110-page sample
# contract: gaps in points from the table's corner, whose rows' rules lie at 0, 28, 78, 128 and 178.
BROKEN_RULE_PAGE = (
    [
        replace(
            line,
            gaps=(
                (200, -2, 260, 2),
                (-2, 100, 2, 135),
                (410, 170, 424, 182),
                (58, 40, 62, 55),
                (288, 90, 292, 118),
                (120, 76, 200, 80),
            ),
        )
        if isinstance(line, Grid)
        else line
        for line in RULED_TABLE_PAGES[0][0]
    ],
    RULED_TABLE_PAGES[0][1],
)
# A schedule chart, whose filled cells say which task runs in which month, in two greys and black.
SCHEDULE_CHART = Grid(
    rows=(
        ("กิจกรรม", "เดือนที่ 1", "เดือนที่ 2", "เดือนที่ 3"),
        ("ทบทวนวรรณกรรม", Cell("", fill=200), "", ""),
        ("เก็บข้อมูลภาคสนาม", "", Cell("", fill=225), Cell("", fill=225)),
        ("ส่งรายงานฉบับสมบูรณ์", "", "", Cell("", fill=0)),
    ),
    widths=(170, 90, 90, 90),
)
SCHEDULE_CHART_REFERENCE = (
    "| กิจกรรม | เดือนที่ 1 | เดือนที่ 2 | เดือนที่ 3 |\n"
    "| --- | --- | --- | --- |\n"
    "| ทบทวนวรรณกรรม | ■ |  |  |\n"
    "| เก็บข้อมูลภาคสนาม |  | ■ | ■ |\n"
    "| ส่งรายงานฉบับสมบูรณ์ |  |  | ■ |"
)
SCHEDULE_CHART_PAGE: tuple[list[str | Grid], str] = (
    ["แผนการดำเนินงานของโครงการแยกตามเดือน", SCHEDULE_CHART],
    f"แผนการดำเนินงานของโครงการแยกตามเดือน\n\n{SCHEDULE_CHART_REFERENCE}",
)
RULED_TABLE_DOCUMENTS = (
    SyntheticDocument(
        name="ruled-table-scans",
        font_file=SARABUN,
        pages=tuple(
            SyntheticPage(lines=scanned(lines, seed=21 + number), reference=reference)
            for number, (lines, reference) in enumerate(RULED_TABLE_PAGES)
        ),
    ),
    SyntheticDocument(
        name="light-rule-table-scans",
        font_file=SARABUN,
        pages=tuple(
            SyntheticPage(lines=scanned(lines, seed=26 + number), reference=reference)
            for number, (lines, reference) in enumerate(LIGHT_RULE_PAGES)
        ),
    ),
    SyntheticDocument(
        name="broken-rule-table-scans",
        font_file=SARABUN,
        pages=(SyntheticPage(lines=scanned(BROKEN_RULE_PAGE[0], seed=28), reference=BROKEN_RULE_PAGE[1]),),
    ),
    # On a text page, and on a scan.
    SyntheticDocument(
        name="schedule-chart",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=SCHEDULE_CHART_PAGE[0], reference=SCHEDULE_CHART_PAGE[1]),
            SyntheticPage(lines=scanned(SCHEDULE_CHART_PAGE[0], seed=29), reference=SCHEDULE_CHART_PAGE[1]),
        ),
    ),
    # The same pages on OCR pages that are not scans: rendered from the PDF, rules and all.
    SyntheticDocument(
        name="ruled-tables-wrong-unicode-map",
        font_file=SARABUN,
        pages=tuple(SyntheticPage(lines=lines, reference=reference) for lines, reference in RULED_TABLE_PAGES),
        remap=KAR_AS_KAM,
    ),
    SyntheticDocument(
        name="ruled-tables-drawn-as-shapes",
        font_file=SARABUN,
        pages=tuple(SyntheticPage(lines=Drawn(lines), reference=reference) for lines, reference in RULED_TABLE_PAGES),
    ),
)



def unboxed(grid: Grid, boxed_rows: int = 0) -> Grid:
    """The table with only its first `boxed_rows` rows boxed: none for a table with no rules."""
    rows = tuple(
        tuple(replace(Cell(cell) if isinstance(cell, str) else cell, boxed=number < boxed_rows) for cell in row)
        for number, row in enumerate(grid.rows)
    )
    return replace(grid, rows=rows)


# Tables on scans that are seen but not fully ruled. A table whose header alone is boxed comes out
# as an incomplete table: its label, then its printed lines one by one. A table with no rules at
# all comes out one line per row with no label, as on text pages.
PRICE_LIST = Grid(
    rows=(
        ("ลำดับ", "รายการ", "จำนวนเงิน (บาท)"),
        ("1", "ค่าตอบแทนผู้วิจัย", Cell("96,000", align="right")),
        ("2", "ค่าวัสดุและอุปกรณ์", Cell("30,000", align="right")),
        ("3", "ค่าเดินทางไปประชุม", Cell("12,500", align="right")),
    ),
    widths=(60, 220, 140),
)
PRICE_LIST_ROWS = "ลำดับ รายการ จำนวนเงิน (บาท)\n\n1 ค่าตอบแทนผู้วิจัย 96,000\n\n2 ค่าวัสดุและอุปกรณ์ 30,000\n\n3 ค่าเดินทางไปประชุม 12,500"
UNRULED_DATES = replace(unboxed(DATES), widths=(160, 160, 160))
PART_RULED_TABLE_DOCUMENTS = (
    SyntheticDocument(
        name="boxed-header-table-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    ["ผู้ให้ทุนจะจ่ายเงินทุนเป็นสามงวดตามตารางนี้", unboxed(PAYMENT_SCHEDULE, 1), "ทั้งนี้ไม่รวมภาษีมูลค่าเพิ่ม"],
                    seed=31,
                ),
                reference=(
                    "ผู้ให้ทุนจะจ่ายเงินทุนเป็นสามงวดตามตารางนี้\n\n[ตารางอาจไม่สมบูรณ์]\n\n"
                    "งวดที่ รายละเอียดงานที่ส่งมอบ จำนวนเงิน (บาท)\n\n"
                    "๑ ส่งแผนการดำเนินงานและรายงาน 150,000\n\nการทบทวนวรรณกรรมที่เกี่ยวข้อง\n\n"
                    "๒ ส่งรายงานความก้าวหน้าพร้อมผล 250,000\n\nการทดลองเบื้องต้นของต้นแบบ\n\n"
                    "๓ ส่งรายงานฉบับสมบูรณ์พร้อมคู่มือ 100,000\n\nการใช้งานระบบ\n\n"
                    "ทั้งนี้ไม่รวมภาษีมูลค่าเพิ่ม"
                ),
            ),
            SyntheticPage(
                lines=scanned(["งบประมาณที่ขอรับการสนับสนุนมีดังนี้", unboxed(PRICE_LIST, 1)], seed=32),
                reference=f"งบประมาณที่ขอรับการสนับสนุนมีดังนี้\n\n[ตารางอาจไม่สมบูรณ์]\n\n{PRICE_LIST_ROWS}",
            ),
        ),
    ),
    SyntheticDocument(
        name="unruled-table-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        "งบประมาณที่ขอรับการสนับสนุนมีดังนี้",
                        unboxed(PRICE_LIST),
                        "ระยะเวลาดำเนินโครงการเป็นไปตามตารางนี้",
                        UNRULED_DATES,
                    ],
                    seed=33,
                ),
                reference=(
                    f"งบประมาณที่ขอรับการสนับสนุนมีดังนี้\n\n{PRICE_LIST_ROWS}\n\n"
                    "ระยะเวลาดำเนินโครงการเป็นไปตามตารางนี้\n\n"
                    "วันลงนามในสัญญา วันเริ่มดำเนินงาน วันสิ้นสุดโครงการ\n\n1 มีนาคม 2568 15 มีนาคม 2568 14 มีนาคม 2569"
                ),
            ),
        ),
    ),
)


def outside(text: str) -> Cell:
    """Text level with a row of a table, outside its rules."""
    return Cell(text, boxed=False)


def amount(text: str) -> Cell:
    return Cell(text, align="right")


# A budget sheet as a spreadsheet prints it: only the cells of its numbers are ruled. The items'
# names lie to their left, one of them on two lines, and the total's share to their right. The
# numbers are ruled in two blocks on the same rows, a gap apart, the first of them with its
# headings above its rules and nothing beside the total.
BUDGET_SHEET = Grid(
    rows=(
        (*map(outside, ("หมวดค่าตอบแทน", "คน", "ต่อเดือน", "")), "งวดที่ 1", "รวม", outside("ร้อยละ")),
        (outside("หัวหน้าโครงการ"), "1", amount("3,000"), outside(""), amount("18,000"), amount("36,000"), outside("")),
        (outside("นักวิจัยร่วมและ\nผู้ช่วยนักวิจัย"), "2", amount("2,000"), outside(""), amount("24,000"), amount("48,000"), outside("")),
        (*map(outside, ("รวมค่าตอบแทน", "", "", "")), amount("42,000"), amount("84,000"), outside("12.50")),
    ),
    widths=(125, 40, 60, 25, 65, 65, 60),
)
BUDGET_SHEET_PAGE: list[str | Grid] = ["งบประมาณของโครงการแยกตามหมวดรายจ่าย", BUDGET_SHEET, "ผู้รับทุนต้องใช้เงินตามรายการที่ได้รับอนุมัติเท่านั้น"]
BUDGET_SHEET_REFERENCE = (
    "งบประมาณของโครงการแยกตามหมวดรายจ่าย\n\n"
    "| หมวดค่าตอบแทน | คน | ต่อเดือน | งวดที่ 1 | รวม | ร้อยละ |\n"
    "| --- | --- | --- | --- | --- | --- |\n"
    "| หัวหน้าโครงการ | 1 | 3,000 | 18,000 | 36,000 |  |\n"
    "| นักวิจัยร่วมและผู้ช่วยนักวิจัย | 2 | 2,000 | 24,000 | 48,000 |  |\n"
    "| รวมค่าตอบแทน |  |  | 42,000 | 84,000 | 12.50 |\n\n"
    "ผู้รับทุนต้องใช้เงินตามรายการที่ได้รับอนุมัติเท่านั้น"
)
ROW_LABEL_DOCUMENTS = (
    SyntheticDocument(
        name="budget-sheet",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=BUDGET_SHEET_PAGE, reference=BUDGET_SHEET_REFERENCE),
            SyntheticPage(lines=scanned(BUDGET_SHEET_PAGE, seed=41), reference=BUDGET_SHEET_REFERENCE),
        ),
    ),
)

# Pages set in two columns of body text, each paragraph whole in its column, and a
# cover sheet whose labels are set apart from their values.
THAI_COLUMNS_TITLE = "ข้อกำหนดและเงื่อนไขการให้ทุนวิจัย"
THAI_COLUMNS = (
    [
        [
            "สัญญาฉบับนี้ทำขึ้นระหว่างหน่วยงานผู้",
            "ให้ทุนกับมหาวิทยาลัยผู้รับทุน เพื่อ",
            "สนับสนุนโครงการวิจัยตามข้อเสนอที่",
            "แนบท้ายสัญญา และให้ถือเป็น",
            "ส่วนหนึ่งของสัญญานี้",
        ],
        [
            "ผู้รับทุนตกลงจะเริ่มดำเนินงานภายใน",
            "สามสิบวันนับแต่วันลงนาม และ",
            "ดำเนินงานให้แล้วเสร็จภายในสิบสอง",
            "เดือน หากไม่อาจดำเนินงานได้",
            "ตามกำหนดต้องแจ้งเป็นหนังสือ",
            "ล่วงหน้า",
        ],
    ],
    [
        [
            "ผู้ให้ทุนจะจ่ายเงินทุนเป็นสามงวด งวด",
            "แรกเมื่อลงนามในสัญญา งวดที่สองเมื่อ",
            "ได้รับรายงานความก้าวหน้า และงวด",
            "สุดท้ายเมื่อได้รับรายงานฉบับสมบูรณ์",
        ],
        [
            "ผู้รับทุนต้องใช้เงินทุนตามแผน",
            "งบประมาณที่ได้รับอนุมัติเท่านั้น และ",
            "เก็บหลักฐานการจ่ายเงินไว้ให้ผู้ให้ทุน",
            "ตรวจสอบได้ตลอดระยะเวลาของ",
            "โครงการ",
        ],
    ],
)
ENGLISH_COLUMNS_TITLE = "GENERAL TERMS AND CONDITIONS OF PURCHASE"
ENGLISH_COLUMNS = (
    [
        ["1.1 Agreement means these terms and conditions", "together with the purchase order and any schedules", "attached to it."],
        ["1.2 Supplier means the person or company from", "whom the Buyer purchases the goods or services in", "the order."],
        ["1.3 Deliverables means all documents, products and", "materials that the Supplier develops as part of the", "services."],
    ],
    [
        ["2.1 The Supplier shall deliver the goods to the", "address stated in the order on the agreed date,", "during normal business hours."],
        ["2.2 Each delivery shall come with a delivery note", "stating the order number and the type and quantity", "of the goods."],
        ["2.3 The Buyer shall pay correctly rendered invoices", "within thirty days of receiving them."],
    ],
)
COVER_SHEET_INTRO = "ผู้รับทุนขอยืนยันรายละเอียดของโครงการตามรายการต่อไปนี้"
COVER_SHEET = [
    ("ชื่อโครงการ", "การพัฒนาระบบติดตามงานวิจัยแบบออนไลน์"),
    ("หัวหน้าโครงการ", "นางสาวสมหญิง รักดี"),
    ("หน่วยงาน", "คณะวิศวกรรมศาสตร์ มหาวิทยาลัยตัวอย่าง"),
    ("ระยะเวลา", "สิบสองเดือนนับแต่วันลงนามในสัญญา"),
    ("งบประมาณ", "หนึ่งล้านสองแสนบาทถ้วน"),
]


def column_lines(
    columns: Sequence[list[list[str]]], xs: Sequence[float], size: float, pitch: float, *, across: bool = False
) -> list[Line]:
    """Each column's paragraphs line under line from the same top, a blank line between them.
    Drawn one column after the other, as Word draws them, or with `across`, a row at a time
    across the columns, as some PDF writers do."""
    placed: list[tuple[int, int, Styled]] = []  # each line's row, its column, and the line
    for column, (x, paragraphs) in enumerate(zip(xs, columns, strict=True)):
        slot = 0
        for paragraph in paragraphs:
            for text in paragraph:
                placed.append((slot, column, Styled(text, size=size, x=x, y=150 + slot * pitch)))
                slot += 1
            slot += 1
    if across:
        placed.sort(key=lambda line: line[:2])
    return [line for _, _, line in placed]


SIGNING_CLOSE = "คู่สัญญาได้อ่านและเข้าใจข้อความโดยตลอดแล้ว จึงลงลายมือชื่อไว้เป็นสำคัญ"
# Each row: the signer's block on the left, the witness's beside it.
SIGNATURE_GRID = [
    ("ลงชื่อ ผู้ให้ทุน", "ลงชื่อ พยานผู้ให้ทุน"),
    ("(นางสาวสมหญิง รักดี)", "(นายสมศักดิ์ มีสุข)"),
    ("ผู้อำนวยการหน่วยบริหารทุน", "นักวิเคราะห์โครงการ"),
    ("ลงชื่อ ผู้รับทุน", "ลงชื่อ พยานผู้รับทุน"),
    ("(นายสมชาย ใจดี)", "(นางสาวสมใจ ดีมาก)"),
    ("คณบดีคณะวิศวกรรมศาสตร์", "หัวหน้าโครงการ"),
]
PANEL_LETTER = [
    "บริษัทขอแจ้งให้ทราบว่าได้รับเอกสารประกอบการเสนอราคา",
    "ของท่านครบถ้วนแล้ว และจะแจ้งผลการพิจารณาให้ทราบ",
    "ภายในสามสิบวันนับแต่วันที่ได้รับหนังสือฉบับนี้",
    "หากมีข้อสงสัยโปรดติดต่อเจ้าหน้าที่ตามที่อยู่ด้านข้าง",
    "จึงเรียนมาเพื่อโปรดทราบและขอขอบคุณมาในโอกาสนี้",
]
# The sender's offices and bank account, set small at the letter's edge.
SIDE_PANEL = [
    "สำนักงานใหญ่",
    "เลขที่ 99 ถนนพหลโยธิน",
    "กรุงเทพมหานคร 10400",
    "โทร 02 123 4567",
    "ธนาคารกรุงไทย สาขาสีลม",
    "บัญชี 123-4-56789-0",
]

# Blocks of details under their headings, two by two, in the body's own type, as on the five-page
# sample agreement (ticket 39): the bank and the account on the left, the transfer and the
# signatories on the right, each block starting on a row of its own. Lines 16 points apart.
FUNDS_INTRO = "ผู้ให้ทุนจะโอนเงินเข้าบัญชีของผู้รับทุนตามรายละเอียดต่อไปนี้"
BANK_BLOCKS = [
    ["ชื่อธนาคารและที่อยู่", "ธนาคารตัวอย่าง จำกัด (มหาชน)", "เลขที่ 99 ถนนสีลม เขตบางรัก", "กรุงเทพมหานคร"],
    ["ชื่อบัญชีและเลขที่บัญชี", "มหาวิทยาลัยตัวอย่าง", "เลขที่บัญชี 123-4-56789-0"],
]
TRANSFER_AND_SIGNATORY_BLOCKS = [
    ["วิธีการโอนเงิน", "โอนผ่านระบบ SWIFT รหัส EXAMTHBK"],
    [
        "ผู้มีอำนาจลงนาม",
        "ชื่อ นายสมชาย ใจดี ผู้อำนวยการศูนย์วิจัยตัวอย่าง",
        "ตำแหน่ง ผู้อำนวยการศูนย์วิจัยตัวอย่างแห่งชาติ",
        "ในนามสำนักงานพัฒนาวิทยาศาสตร์และเทคโนโลยี",
        "แห่งชาติ กระทรวงการอุดมศึกษาตัวอย่าง",
    ],
]
FUNDS_CLOSE = "ภายในหนึ่งเดือนหลังสิ้นสุดสัญญา ผู้รับทุนจะคืนเงินที่เหลือทั้งหมดแก่ผู้ให้ทุน"
# A table set apart without rules, in one type, as on the 110-page sample contract: each result
# beside who bears its costs, in lines 16 and 21 points apart. Its rows start together on both
# sides, as blocks side by side do not, so it is read row by row.
COSTS_INTRO = "ค่าใช้จ่ายในการบริหารจัดการผลงานแต่ละรายการ มีผู้รับผิดชอบดังนี้"
COST_ROWS = [
    (
        [
            "3.1 ต้นแบบผลิตภัณฑ์กาวชีวภาพจากลิกนิน",
            "สำหรับอุตสาหกรรมไม้แปรรูปและเฟอร์นิเจอร์",
            "รวมถึงสูตรการผลิตและกระบวนการทดสอบ",
            "ตามมาตรฐานผลิตภัณฑ์อุตสาหกรรม",
        ],
        ["สวทช. และบริษัทตัวอย่าง", "จำกัด ร่วมกัน", "สัดส่วนห้าสิบต่อห้าสิบ", "ตามการมีส่วนร่วมจริง"],
    ),
    (
        [
            "3.2 กระบวนการปรับปรุงสมบัติทางกายภาพ",
            "และเคมีของกากลิกนินจากโรงงานต้นแบบ",
            "เพื่อใช้เป็นวัตถุดิบในการผลิตกาวชีวภาพ",
            "ในระดับอุตสาหกรรมขนาดกลาง",
        ],
        ["บริษัทตัวอย่าง จำกัด", "เป็นผู้บริหารจัดการ", "โดยแจ้ง สวทช.", "ทุกหกเดือน"],
    ),
]


def in_blocks(blocks: list[list[str]], *, x: float, starts: list[float], pitch: float = 16) -> list[Styled]:
    """Each block's lines in 12 points, `pitch` points apart, the first of each on the baseline in `starts` beside it."""
    return [
        Styled(line, size=12, x=x, y=start + number * pitch)
        for block, start in zip(blocks, starts, strict=True)
        for number, line in enumerate(block)
    ]


def headed_blocks_page() -> list[Styled]:
    """The intro, the blocks two by two from 40 points under it, and the closing line under them."""
    top = TOP + 40
    return [
        Styled(FUNDS_INTRO, size=12, y=TOP),
        *in_blocks(BANK_BLOCKS, x=72, starts=[top, top + 80]),
        *in_blocks(TRANSFER_AND_SIGNATORY_BLOCKS, x=330, starts=[top + 16, top + 72]),
        Styled(FUNDS_CLOSE, size=12, y=top + 180),
    ]


def cost_table_page() -> list[Styled]:
    """The intro, then COST_ROWS from 40 points under it: results at x 72, their owners at x 330."""
    top = TOP + 40
    return [
        Styled(COSTS_INTRO, size=12, y=TOP),
        *(
            line
            for (results, owners), start in zip(COST_ROWS, [top, top + 84], strict=True)
            for line in [*in_blocks([results], x=72, starts=[start]), *in_blocks([owners], x=330, starts=[start], pitch=21)]
        ),
    ]


def cost_row_lines(row: tuple[list[str], list[str]]) -> str:
    """A row of COST_ROWS as printed lines, as a table without rules is read: results 16 points
    apart, owners 21, so each owner sits on the line of the result nearest it."""
    (result_1, result_2, result_3, result_4), (owner_1, owner_2, owner_3, owner_4) = row
    return "\n".join([f"{result_1} {owner_1}", f"{result_2} {owner_2}", result_3, f"{result_4} {owner_3}", owner_4])


# A form's choices, each after a check box, ticked or not (ticket 26): a row's label, then each
# box and the choice it qualifies, as (box's x, ticked, choice's x, choice).
CHOICE_ROWS = [
    ("ประเภทโครงการ", [(190, True, 210, "โครงการเดี่ยว"), (300, False, 320, "ชุดโครงการ")]),
    ("ระยะเวลาโครงการ", [(190, False, 210, "12 เดือน"), (300, True, 320, "18 เดือน")]),
    ("สถานะวิสาหกิจ", [(190, True, 210, "วิสาหกิจขนาดกลางและขนาดย่อม")]),
]
# The rights to each result of a project shared out by ticks in a ruled table, as the sample
# contract does it: which party owns each.
RIGHTS_HEADER = ("ผลงาน", "ผู้ให้ทุน", "ผู้รับทุน")
RIGHTS = [("ต้นแบบกาวชีวภาพ", False, True), ("สูตรกาวชีวภาพ", True, True), ("กระบวนการผลิต", True, False)]


def form_with_choices() -> list[Line]:
    """The choice rows, 28 points apart, their text in 14 points and their boxes two thirds as tall as a line."""
    lines: list[Line] = []
    for row, (label, choices) in enumerate(CHOICE_ROWS):
        y = TOP + row * 28
        lines.append(Styled(label, size=14, y=y))
        for box_x, ticked, x, choice in choices:
            lines += [CheckBox(box_x, y, "tick" if ticked else "none", size=14), Styled(choice, size=14, x=x, y=y)]
    return lines


def rights_table() -> list[Line]:
    """The rights table, with a box in the middle of each of its parties' cells."""
    grid = Grid(rows=(RIGHTS_HEADER, *((result, "", "") for result, _, _ in RIGHTS)), widths=(220, 90, 90), y=TOP)
    cells = [cell.rect for cell in laid_out_grid(grid, TOP).cells]
    boxes: list[Line] = [
        CheckBox(rect.x0 + rect.width / 2 - 8, rect.y0 + rect.height / 2 + 8, "tick" if ticked else "none", size=16)
        for row, (_, *owners) in enumerate(RIGHTS, start=1)
        for column, ticked in enumerate(owners, start=1)
        for rect in [cells[row * len(RIGHTS_HEADER) + column]]
    ]
    return [grid, *boxes]


def mark(ticked: bool) -> str:
    return TICKED if ticked else EMPTY


TWO_COLUMN_DOCUMENTS = (
    SyntheticDocument(
        name="two-column-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        Styled(THAI_COLUMNS_TITLE, size=18, bold=True, y=95, centered=True),
                        *column_lines(THAI_COLUMNS, xs=(72, 311), size=14, pitch=21),
                    ],
                    seed=11,
                ),
                reference="\n\n".join(
                    [THAI_COLUMNS_TITLE, *("".join(paragraph) for column in THAI_COLUMNS for paragraph in column)]
                ),
            ),
            SyntheticPage(
                lines=scanned(
                    [
                        Styled(ENGLISH_COLUMNS_TITLE, size=13, bold=True, y=95, centered=True),
                        *column_lines(ENGLISH_COLUMNS, xs=(72, 306), size=9.5, pitch=12.5),
                    ],
                    seed=12,
                ),
                reference=f"{ENGLISH_COLUMNS_TITLE}\n\n"
                + "\n".join(f"- {' '.join(clause)}" for column in ENGLISH_COLUMNS for clause in column),
            ),
            SyntheticPage(
                lines=scanned(
                    [
                        COVER_SHEET_INTRO,
                        "",
                        *(
                            Styled(text, x=x, y=TOP + (2 + row) * LINE_HEIGHT)
                            for row, (label, value) in enumerate(COVER_SHEET)
                            for x, text in ((72, label), (230, value))
                        ),
                    ],
                    seed=13,
                ),
                reference=f"{COVER_SHEET_INTRO}\n\n" + "\n".join(f"{label} {value}" for label, value in COVER_SHEET),
            ),
        ),
    ),
    # Short lines beside other text (ticket 32): signature blocks two rows deep, signers beside
    # their witnesses with no blank line between, and a letter with a panel in smaller type beside it.
    SyntheticDocument(
        name="short-line-columns-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        Styled(SIGNING_CLOSE, size=14, y=TOP),
                        *(
                            Styled(text, size=14, x=x, y=TOP + 2 * 21 + row * 21)
                            for row, pair in enumerate(SIGNATURE_GRID)
                            for x, text in zip((72, 320), pair)
                        ),
                    ],
                    seed=14,
                ),
                reference="\n\n".join(
                    [SIGNING_CLOSE]
                    + [
                        " ".join(pair[column] for pair in SIGNATURE_GRID[first : first + 3])
                        for first in (0, 3)
                        for column in (0, 1)
                    ]
                ),
            ),
            SyntheticPage(
                lines=scanned(
                    [
                        *(Styled(line, size=14, y=TOP + number * 21) for number, line in enumerate(PANEL_LETTER)),
                        *(Styled(line, size=9, x=440, y=TOP + number * 12.5) for number, line in enumerate(SIDE_PANEL)),
                    ],
                    seed=15,
                ),
                reference="".join(PANEL_LETTER) + "\n\n" + "\n".join(SIDE_PANEL),
            ),
        ),
    ),
    # Blocks of details under their headings side by side in the body's own type, read one column
    # after the other, and a table of the same type set apart without rules, read row by row (ticket 39).
    SyntheticDocument(
        name="headed-blocks-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(headed_blocks_page(), seed=18),
                reference="\n\n".join(
                    [
                        FUNDS_INTRO,
                        "\n".join(line for block in BANK_BLOCKS for line in block),
                        "\n".join(line for block in TRANSFER_AND_SIGNATORY_BLOCKS for line in block),
                        FUNDS_CLOSE,
                    ]
                ),
            ),
            SyntheticPage(
                lines=scanned(cost_table_page(), seed=19),
                reference="\n\n".join([COSTS_INTRO, *map(cost_row_lines, COST_ROWS)]),
            ),
        ),
    ),
    # Check boxes on scans, ticked or not, which OCR reads no text in (ticket 26).
    SyntheticDocument(
        name="check-box-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(form_with_choices(), seed=16),
                reference="\n\n".join(
                    " ".join([label, *(f"{mark(ticked)} {choice}" for _, ticked, _, choice in choices)])
                    for label, choices in CHOICE_ROWS
                ),
            ),
            SyntheticPage(
                lines=scanned(rights_table(), seed=17),
                reference="\n".join(
                    [
                        "| " + " | ".join(RIGHTS_HEADER) + " |",
                        "| --- | --- | --- |",
                        *(f"| {result} | {mark(funder)} | {mark(recipient)} |" for result, funder, recipient in RIGHTS),
                    ]
                ),
            ),
        ),
    ),
    # The scans' first page as a text page, drawn line by line across its columns.
    SyntheticDocument(
        name="two-column-drawn-across",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=[
                    Styled(THAI_COLUMNS_TITLE, size=18, bold=True, y=95, centered=True),
                    *column_lines(THAI_COLUMNS, xs=(72, 311), size=14, pitch=21, across=True),
                ],
                reference="\n\n".join(
                    [THAI_COLUMNS_TITLE, *("".join(paragraph) for column in THAI_COLUMNS for paragraph in column)]
                ),
            ),
        ),
    ),
)

# Upside-down pages, as when a sheet is fed into a scanner the wrong way round. The table fits
# a page upright, unlike the price schedule, which needs a sheet on its side.
UPSIDE_DOWN_DOCUMENTS = (
    SyntheticDocument(
        name="upside-down-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(lines=scanned([PAYMENT_SCHEDULE], seed=9, upside_down=True), reference=PAYMENT_SCHEDULE_REFERENCE),
            SyntheticPage(lines=scanned(CLAUSES, seed=10, upside_down=True), reference="".join(CLAUSES)),
        ),
    ),
)

# Passages someone marked in a PDF program, and notes they wrote there, on a text page and on a scan.
MARKED_PAGE: list[Line] = [
    Styled("ข้อตกลงเพิ่มเติม", size=18, bold=True),
    *CLAUSES,
    "",
    "ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน",
    "และรับเงินงวดสุดท้ายเป็นเงินสดหรือเงินโอน",
    "",
    Grid(rows=(("งวดที่", "จำนวนเงิน"), ("๑", "50,000"), ("๒", "30,000")), widths=(150, 200)),
]
MARKED_SCAN: list[Line] = [
    "ผู้รับจ้างต้องส่งงานงวดแรกภายในเจ็ดวัน",
    "",
    "ค่าจ้างทั้งหมด 80,000 บาท จ่ายเป็นเงินสด",
    "",
    "โครงการ BCG Economy ระยะที่ 2 ปี 2567",
]


def highlighter_over(lines: Sequence[Line], passage: str) -> Stroke:
    """A stroke drawn by hand over a passage on one line of a scan, not quite level."""
    [(left, top, right, foot)] = drawn_over(lines, passage)
    middle = (top + foot) / 2
    return Stroke(((left, middle - 1), (right, middle + 1)), width=14)


MARKED_DOCUMENTS = (
    SyntheticDocument(
        name="marks-and-notes",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=MARKED_PAGE,
                markup=(
                    # Over the end of one printed line and the start of the next, with a comment and an answer.
                    TextMark(
                        "highlight",
                        "ทุกหกเดือนโดยผู้ให้ทุนจะจ่ายเงิน",
                        comment="ขอเปลี่ยนเป็นทุกสามเดือน",
                        replies=(Reply("ตกลงตามที่ขอ"),),
                    ),
                    TextMark("underline", "ภายในสามสิบวัน"),
                    TextMark("strikeout", "เงินสดหรือ"),
                    TextMark("highlight", "50,000"),
                    Sticky("ช่องนี้รอฝ่ายการเงินยืนยัน", x=380, y=365),
                    Sticky("โน้ตที่ซ่อนไว้", x=520, y=130, flags=NO_VIEW),
                ),
                reference=(
                    "# ข้อตกลงเพิ่มเติม\n\n"
                    f"{CLAUSES[0]}และจะรายงานผลการดำเนินงานให้ผู้ให้ทุนทราบ==ทุกหกเดือนโดยผู้ให้ทุนจะจ่ายเงิน=="
                    f"ตามงวดที่กำหนดไว้ในสัญญา{CLAUSES[3]}{CLAUSES[4]}\n\n"
                    "[โน้ต: ขอเปลี่ยนเป็นทุกสามเดือน]\n\n"
                    "[โน้ต: ตกลงตามที่ขอ]\n\n"
                    "ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์<u>ภายในสามสิบวัน</u>และรับเงินงวดสุดท้ายเป็น~~เงินสดหรือ~~เงินโอน\n\n"
                    "| งวดที่ | จำนวนเงิน |\n"
                    "| --- | --- |\n"
                    "| ๑ | ==50,000== |\n"
                    "| ๒ | 30,000<br>[โน้ต: ช่องนี้รอฝ่ายการเงินยืนยัน] |"
                ),
            ),
            SyntheticPage(
                lines=scanned(MARKED_SCAN, seed=21),
                markup=(
                    TextMark("highlight", drawn_over(MARKED_SCAN, "ภายในเจ็ดวัน"), comment="ขอเพิ่มเป็นสิบห้าวันได้ไหม"),
                    TextMark("underline", drawn_over(MARKED_SCAN, "80,000")),
                    TextMark("strikeout", drawn_over(MARKED_SCAN, "เงินสด")),
                    # Drawn by hand, as every highlight of the sample contracts is.
                    highlighter_over(MARKED_SCAN, "ปี 2567"),
                    Sticky("ตรวจชื่อโครงการอีกครั้ง", x=500, y=175),
                ),
                reference=(
                    "ผู้รับจ้างต้องส่งงานงวดแรก==ภายในเจ็ดวัน==\n\n"
                    "[โน้ต: ขอเพิ่มเป็นสิบห้าวันได้ไหม]\n\n"
                    "ค่าจ้างทั้งหมด <u>80,000</u> บาท จ่ายเป็น~~เงินสด~~\n\n"
                    "โครงการ BCG Economy ระยะที่ 2 ==ปี 2567==\n\n"
                    "[โน้ต: ตรวจชื่อโครงการอีกครั้ง]"
                ),
            ),
        ),
    ),
)

# A form filled in by typing over its scan: answers beside their labels, each on its line; a remark over a
# clause, low enough to touch it; and a remark in a table's cell that touches the amount in the cell under it.
FILLED_FORM_TABLE = Grid(rows=(("งวดที่", "จำนวนเงิน"), ("1", ""), ("2", "50,000")), widths=(150, 200))
FILLED_FORM: list[Line] = [
    Styled("แบบขอรับทุนวิจัย", y=100),
    Styled("ชื่อผู้รับทุน", y=140),
    Styled("ตำแหน่ง", x=250, y=140),
    Styled("หน่วยงาน", y=170),
    Styled("วันที่", x=330, y=170),
    Styled("งบประมาณ", y=200),
    Styled("บาท", x=226, y=200),
    Styled("ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน", y=260),
    "",
    FILLED_FORM_TABLE,
]


def typed_in_form() -> list[Line]:
    """What someone typed over the form, a blank's first letter about a space's width after its label."""
    low = laid_out_grid(FILLED_FORM_TABLE, 304).cells[3].rect
    return [
        Styled("สมชาย ใจดี", x=148, y=140),
        Styled("นักวิจัย", x=306, y=140),
        Styled("คณะวิทยาศาสตร์", x=141, y=170, size=14),
        Styled("5 มกราคม 2570", x=366, y=170, size=14),
        Styled("250,000", x=158, y=200),
        Styled("ขอขยายเวลา", x=300, y=242, size=14),
        Styled("รอยืนยัน", x=low.x0 + 4, y=low.y1),
    ]


# Three scans under one letterhead, each with text typed far along its printed lines, so that the engine boxes
# the two apart: answers in several sizes, set higher or lower than their labels; a remark in the margin; and in
# the top edge band a stamp beside the letterhead, and a received number beside the label printed for it.
LETTERHEAD: list[Line] = [Styled("สัญญาเลขที่ T-62 ฉบับแก้ไขครั้งที่หนึ่ง", y=46), Styled("เลขที่รับ", y=72)]
ANSWERED_FORM: list[Line] = [
    *LETTERHEAD,
    Styled("แบบขอรับทุนวิจัย", y=130),
    Styled("ชื่อผู้รับทุน", y=180),
    Styled("หน่วยงาน", y=230),
    Styled("งบประมาณ", y=280),
    Styled("ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน", y=340),
    Styled("และต้องเก็บหลักฐานการจ่ายเงินไว้ไม่น้อยกว่าห้าปี", y=390),
]
ANSWERED_CLAUSES: list[list[Line]] = [
    [
        *LETTERHEAD,
        Styled("ผู้ให้ทุนจะจ่ายเงินทุนเป็นงวดตามความก้าวหน้าของงาน", y=180),
        Styled("และจะตรวจรับงานแต่ละงวดภายในสามสิบวัน", y=230),
    ],
    [
        *LETTERHEAD,
        Styled("ผู้รับทุนต้องแจ้งการเปลี่ยนแปลงเป็นหนังสือ", y=180),
        Styled("ก่อนวันสิ้นสุดโครงการไม่น้อยกว่าสองเดือน", y=230),
    ],
]


def typed_beside_letterhead(number: str) -> list[Line]:
    return [Styled("เอกสารปกปิด", x=440, y=42, size=14), Styled(number, x=250, y=68, size=14)]


# A form with so much typed over it that its text layer covers more of the page than its print does.
LONG_ANSWERS = (
    ("ชื่อผู้รับทุน", "บริษัท ตัวอย่างการวิจัยและพัฒนา จำกัด (มหาชน)"),
    ("ที่ตั้ง", "99 ถนนพหลโยธิน แขวงจตุจักร เขตจตุจักร กรุงเทพมหานคร"),
    ("โครงการ", "พัฒนาระบบตรวจวัดคุณภาพน้ำสำหรับเกษตรกรรายย่อย"),
    ("ผู้ประสานงาน", "นางสาวสมหญิง ใจดี ผู้จัดการฝ่ายวิจัยและพัฒนา"),
    ("งบประมาณ", "1,250,000 บาท (หนึ่งล้านสองแสนห้าหมื่นบาทถ้วน)"),
    ("ระยะเวลา", "ตั้งแต่วันที่ 5 มกราคม 2570 ถึงวันที่ 4 มกราคม 2571"),
)
LONG_ANSWER_BASELINES = [170 + 36 * number for number in range(len(LONG_ANSWERS))]
# Clauses of a scan made searchable, whose hidden text misses the third and the sixth.
HIDDEN_CLAUSES: list[Line] = [
    Styled(f"ข้อ {number} {clause}", y=90 + 40 * number)
    for number, clause in enumerate(
        (
            "ผู้รับทุนต้องส่งรายงานความก้าวหน้าทุกหกเดือน",
            "ผู้ให้ทุนจะจ่ายเงินทุนเป็นสามงวด",
            "งวดแรกจำนวน 150,000 บาท เมื่อลงนามในสัญญา",
            "ผู้รับทุนต้องเก็บหลักฐานการจ่ายเงินไว้ห้าปี",
            "คู่สัญญาเก็บเอกสารไว้ฝ่ายละฉบับ",
            "สัญญาสิ้นสุดวันที่ 30 กันยายน 2570",
            "ผลงานวิจัยเป็นของผู้ให้ทุน",
        ),
        start=1,
    )
]


TYPED_OVER_DOCUMENTS = (
    SyntheticDocument(
        name="filled-form-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(FILLED_FORM, overlay=typed_in_form(), seed=22),
                reference=(
                    "แบบขอรับทุนวิจัย\n\n"
                    "ชื่อผู้รับทุน สมชาย ใจดี ตำแหน่ง นักวิจัย\n\n"
                    "หน่วยงาน คณะวิทยาศาสตร์ วันที่ 5 มกราคม 2570\n\n"
                    "งบประมาณ 250,000 บาท\n\n"
                    "ขอขยายเวลา\n\n"
                    "ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน\n\n"
                    "| งวดที่ | จำนวนเงิน |\n"
                    "| --- | --- |\n"
                    "| 1 | รอยืนยัน |\n"
                    "| 2 | 50,000 |"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="answers-apart-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    ANSWERED_FORM,
                    overlay=[
                        *typed_beside_letterhead("101/2569"),
                        Styled("สมชาย ใจดี", x=300, y=174, size=20),
                        Styled("คณะวิทยาศาสตร์", x=300, y=236, size=12),
                        Styled("250,000 บาท", x=300, y=280),
                        Styled("แก้แล้ว", x=490, y=336, size=14),
                    ],
                    seed=62,
                ),
                reference=(
                    "เลขที่รับ 101/2569\n\n"
                    "แบบขอรับทุนวิจัย\n\n"
                    "ชื่อผู้รับทุน สมชาย ใจดี\n\n"
                    "หน่วยงาน คณะวิทยาศาสตร์\n\n"
                    "งบประมาณ 250,000 บาท\n\n"
                    "ผู้รับทุนต้องส่งรายงานฉบับสมบูรณ์ภายในสามสิบวัน แก้แล้ว\n\n"
                    "และต้องเก็บหลักฐานการจ่ายเงินไว้ไม่น้อยกว่าห้าปี"
                ),
            ),
            SyntheticPage(
                lines=scanned(ANSWERED_CLAUSES[0], overlay=typed_beside_letterhead("102/2569"), seed=63),
                reference=(
                    "เลขที่รับ 102/2569\n\n"
                    "ผู้ให้ทุนจะจ่ายเงินทุนเป็นงวดตามความก้าวหน้าของงาน\n\n"
                    "และจะตรวจรับงานแต่ละงวดภายในสามสิบวัน"
                ),
            ),
            SyntheticPage(
                lines=scanned(ANSWERED_CLAUSES[1], overlay=typed_beside_letterhead("103/2569"), seed=64),
                reference=(
                    "เลขที่รับ 103/2569\n\n"
                    "ผู้รับทุนต้องแจ้งการเปลี่ยนแปลงเป็นหนังสือ\n\n"
                    "ก่อนวันสิ้นสุดโครงการไม่น้อยกว่าสองเดือน"
                ),
            ),
        ),
    ),
    SyntheticDocument(
        name="print-left-out-scans",
        font_file=SARABUN,
        pages=(
            SyntheticPage(
                lines=scanned(
                    [
                        Styled("แบบขอรับทุนวิจัย", y=130),
                        *(Styled(label, y=y) for (label, _), y in zip(LONG_ANSWERS, LONG_ANSWER_BASELINES)),
                    ],
                    overlay=[Styled(answer, x=170, y=y) for (_, answer), y in zip(LONG_ANSWERS, LONG_ANSWER_BASELINES)],
                    seed=65,
                ),
                reference="\n\n".join(["แบบขอรับทุนวิจัย", *(f"{label} {answer}" for label, answer in LONG_ANSWERS)]),
            ),
            SyntheticPage(
                lines=replace(
                    scanned(HIDDEN_CLAUSES, seed=66),
                    searchable="over",
                    hidden=[*HIDDEN_CLAUSES[:2], *HIDDEN_CLAUSES[3:5], HIDDEN_CLAUSES[6]],
                ),
                reference="\n\n".join(line.text for line in HIDDEN_CLAUSES if isinstance(line, Styled)),
            ),
        ),
    ),
)

ALL_DOCUMENTS = (
    DOCUMENTS
    + SCANNED_DOCUMENTS
    + TEXT_LAYER_DOCUMENTS
    + PLACEHOLDER_DOCUMENTS
    + ROTATED_DOCUMENTS
    + SIDEWAYS_DOCUMENTS
    + SIDEWAYS_HEADER_DOCUMENTS
    + UPSIDE_DOWN_DOCUMENTS
    + TWO_COLUMN_DOCUMENTS
    + RULED_TABLE_DOCUMENTS
    + PART_RULED_TABLE_DOCUMENTS
    + ROW_LABEL_DOCUMENTS
    + FURNITURE_DOCUMENTS
    + LIST_MARKER_DOCUMENTS
    + MARKED_DOCUMENTS
    + TYPED_OVER_DOCUMENTS
)


@dataclass(frozen=True)
class SyntheticWordDocument:
    """A DOCX source, its blocks as Word holds them, and the reference text of each page Word laid out."""

    name: str
    blocks: tuple[word.Block, ...]
    references: tuple[str, ...]


WORD_DOCUMENTS = (
    SyntheticWordDocument(
        name="word-structure",
        blocks=(
            word.Heading("สัญญาให้ทุนโครงการ", 1),
            word.Heading("ข้อกำหนดทั่วไป", 2),
            # Sara am stored as nikhahit + sara aa, as some Word files hold it.
            f"ผู้รับทุนตกลงท{chr(0x0E4D)}{chr(0x0E32)}งานตามแผนงานที่ได้รับอนุมัติ",
            word.Numbered(("เงื่อนไขของสัญญา", "ขอบเขตของการดำเนินงาน", "ข้อตกลงด้านการเงิน")),
            "รายงานที่ต้องส่ง",
            word.Bulleted(("รายงานความก้าวหน้า", "รายงานฉบับสมบูรณ์")),
            word.PageBreak("rendered"),
            word.Heading("งบประมาณ", 2),
            word.Table(
                (
                    (Cell("รายการ", rowspan=2), Cell("งบประมาณ", colspan=2)),
                    ("ปีที่ ๑", "ปีที่ ๒"),
                    ("ค่าตอบแทนผู้วิจัย", "100,000", "120,000"),
                )
            ),
            word.Image(),
            "โครงการ BCG Economy ระยะที่ 2 แบ่งงานเป็นสามส่วน",
            word.Numbered(("งานวิจัย", "งานพัฒนา", "งานถ่ายทอดเทคโนโลยี"), levels=(("thaiLetters", "(%1)"),)),
        ),
        references=(
            "# สัญญาให้ทุนโครงการ\n\n"
            "## ข้อกำหนดทั่วไป\n\n"
            "ผู้รับทุนตกลงทำงานตามแผนงานที่ได้รับอนุมัติ\n\n"
            "- 1. เงื่อนไขของสัญญา\n- 2. ขอบเขตของการดำเนินงาน\n- 3. ข้อตกลงด้านการเงิน\n\n"
            "รายงานที่ต้องส่ง\n\n"
            "- รายงานความก้าวหน้า\n- รายงานฉบับสมบูรณ์",
            "## งบประมาณ\n\n"
            "<table>\n"
            '<tr><td rowspan="2">รายการ</td><td colspan="2">งบประมาณ</td></tr>\n'
            "<tr><td>ปีที่ ๑</td><td>ปีที่ ๒</td></tr>\n"
            "<tr><td>ค่าตอบแทนผู้วิจัย</td><td>100,000</td><td>120,000</td></tr>\n"
            "</table>\n\n"
            "[รูปภาพ]\n\n"
            "โครงการ BCG Economy ระยะที่ 2 แบ่งงานเป็นสามส่วน\n\n"
            "- (ก) งานวิจัย\n- (ข) งานพัฒนา\n- (ค) งานถ่ายทอดเทคโนโลยี",
        ),
    ),
)


CONTRACT_LINES = [
    "ผู้รับทุนตกลงดำเนินงานตามแผนที่กำหนดไว้ในสัญญาฉบับนี้",
    "และส่งรายงานความก้าวหน้าต่อผู้ให้ทุนทุกหกเดือน",
    "โครงการ BCG Economy ระยะที่ 2 ปี 2567",
    "ค่าตอบแทนผู้วิจัย 100,000 บาท ค่าวัสดุ 30,000 บาท",
    "ข้อ ๓ ผู้รับทุนต้องไม่โอนสิทธิตามสัญญานี้ให้ผู้อื่น",
    "หากผู้รับทุนผิดสัญญา ผู้ให้ทุนมีสิทธิบอกเลิกสัญญาได้ทันที",
    "การแก้ไขเพิ่มเติมสัญญาต้องทำเป็นหนังสือลงนามโดยคู่สัญญา",
    "ระยะเวลาดำเนินงาน ๑๒ เดือน นับแต่วันที่ลงนามในสัญญา",
    "The grantee shall submit the final report within 30 days.",
    "เงื่อนไขการเบิกจ่ายเป็นไปตามระเบียบของสำนักงานฯ",
    "หลักฐานการจ่ายเงินต้องมีลายมือชื่อผู้รับเงินทุกฉบับ",
    "ในกรณีมีข้อพิพาท ให้ใช้กฎหมายไทยบังคับแก่สัญญานี้",
]
# Amounts, percentages, codes, abbreviations and names, where a misread letter or digit changes
# the meaning, beside words in mixed case and codes that are right as they stand.
ENGLISH_CONTRACT_LINES = [
    "SERVICE AGREEMENT No. SA-2024/0117",
    "made on 15 March 2024 between ABC Trading Co., Ltd.",
    "and Dr. Somchai Rattanakul, PhD, of Bangkok, THAILAND.",
    "The Client shall pay a fee of 125,000.00 baht in total,",
    "of which 30% is due on signing and 70% on delivery.",
    "Budget code 6211-0450-B2 covers travel up to 18,500 baht.",
    "All work shall follow ISO 9001 and the TOR of 2 April 2024.",
    "Late delivery incurs a fine of 0.1% of the fee per day.",
    "I, the Consultant, accept the terms of Schedule II.",
    "This Agreement is governed by the laws of Thailand.",
]
# Resolution, grain and skew, from the corpus's own level of damage to a fax-like scan.
DAMAGE = [(200, 6, 0.4), (150, 18, 0.8), (110, 28, 1.2), (90, 36, 1.5), (75, 45, 1.8)]


def damaged_scans(name: str, lines: list[str], first_seed: int) -> SyntheticDocument:
    """The lines scanned once at each level of damage, a page each."""
    return SyntheticDocument(
        name=name,
        font_file=SARABUN,
        pages=tuple(
            SyntheticPage(
                # A blank line between lines makes each a paragraph of its own.
                lines=Scan(
                    [line for text in lines for line in (text, "")],
                    dpi=dpi,
                    angle=angle,
                    noise=noise,
                    seed=first_seed + level,
                ),
                reference="\n\n".join(lines),
            )
            for level, (dpi, noise, angle) in enumerate(DAMAGE)
        ),
    )


DEGRADED_DOCUMENTS = (
    damaged_scans("damaged-scans", CONTRACT_LINES, first_seed=10),
    damaged_scans("damaged-english-scans", ENGLISH_CONTRACT_LINES, first_seed=20),
)


def generate(folder: Path) -> None:
    """Write every document as `<name>.pdf` or `<name>.docx` plus `<name>/page-NNN.reference.md`."""
    _write_documents(folder, ALL_DOCUMENTS)
    for word_document in WORD_DOCUMENTS:
        (folder / f"{word_document.name}.docx").write_bytes(word.document(*word_document.blocks))
        _write_references(folder / word_document.name, list(word_document.references))


def generate_degraded(folder: Path) -> None:
    """Write the damaged scans the same way."""
    _write_documents(folder, DEGRADED_DOCUMENTS)


def _write_documents(folder: Path, documents: Sequence[SyntheticDocument]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for document in documents:
        source = pdf(*(page.lines for page in document.pages), font_file=document.font_file)
        if document.remap:
            source = remapped(source, document.remap)
        for number, page in enumerate(document.pages):
            if page.markup:
                source = marked(source, *page.markup, page=number)
        (folder / f"{document.name}.pdf").write_bytes(source)
        _write_references(folder / document.name, [page.reference for page in document.pages])


def _write_references(folder: Path, references: list[str]) -> None:
    folder.mkdir(exist_ok=True)
    for number, reference in enumerate(references, start=1):
        (folder / reference_file_name(number)).write_text(reference + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    shutil.rmtree(SYNTHETIC, ignore_errors=True)
    generate(SYNTHETIC)
    print(f"wrote {len(ALL_DOCUMENTS) + len(WORD_DOCUMENTS)} documents to {SYNTHETIC}")
    shutil.rmtree(DEGRADED, ignore_errors=True)
    generate_degraded(DEGRADED)
    print(f"wrote {len(DEGRADED_DOCUMENTS)} documents to {DEGRADED}")
