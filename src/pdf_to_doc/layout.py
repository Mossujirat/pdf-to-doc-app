"""Page layout: turns the printed rows of each page, read from its text layer or with OCR, into document structure."""

import re
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence, Set
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from functools import cache, reduce
from itertools import islice
from math import ceil
from statistics import median
from typing import NamedTuple

from pdf_to_doc.look_alikes import find_misread_abbreviations
from pdf_to_doc.marks import MarkedStretch, PlacedMark, Point, marks_in_block
from pdf_to_doc.model import (
    DEEPEST_HEADING,
    FILLED_CELL,
    Block,
    Heading,
    IncompleteTable,
    KeptImage,
    ListItem,
    Mark,
    MarkKind,
    Note,
    PageKind,
    Paragraph,
    Placeholder,
    Span,
    Table,
    TableCell,
)
from pdf_to_doc.notes import PlacedBlock, PlacedCell, PlacedNote, down_the_page, with_notes
from pdf_to_doc.thai import DIGITS, MARK, THAI_CONSONANT, THAI_LETTER, THAI_WORD_START, join_lines, repair
from pdf_to_doc.uncertain import LOW_CONFIDENCE, Piece, uncertain_spans
from pdf_to_doc.words import first_word

# Rows this close to the top or bottom edge (share of page height) can be page furniture.
EDGE_BAND = 0.10
_NUMBER = DIGITS
_DASHES = r"[\s\-–—|]*"
# A page counter at the end of a row: "หน้าที่ 2/7", "หน้า 3 จาก 9", "Page 4 of 10",
# "Page | 6". The word must not end another Thai word, as in "ล่วงหน้า".
_PAGE_COUNTER = re.compile(
    rf"(?<!{THAI_LETTER})(?:หน้า(?:ที่)?|page){_DASHES}(?P<page>{_NUMBER})"
    rf"(?:\s*(?:/|จาก|of)\s*{_NUMBER})?{_DASHES}$",
    re.IGNORECASE,
)
# A row that is only a page number, such as "7", "- 7 -" or "7/12".
_BARE_PAGE_NUMBER = re.compile(rf"{_DASHES}(?P<page>{_NUMBER})(?:\s*/\s*{_NUMBER})?{_DASHES}")
# A number at the end of a row, after a space, with no word for "page" before it, as a form's
# footer numbers its pages: "Form 1.3 5", "Ref: 0042 2/7". On an OCR page it can be a page number.
_TRAILING_NUMBER = re.compile(rf"\s(?P<page>{_NUMBER})(?:\s*/\s*{_NUMBER})?$")
# On an OCR page, page furniture is also found where OCR reads it a little differently on each
# page, and a little further in than the edge band: within this reach, a share of the page's
# height from an edge, as on a scan pasted into a larger page. Measured on the sample contracts
# (2026-11-11): footers 81% of the way down, page numbers at 87-89%, a header's second line at 10.7%.
# A picture found in a scan that is taller than the reach is no page furniture either (see `_image_edge`).
_OCR_EDGE_REACH = 0.20
# Rows that OCR read within the reach are the same furniture when their middles lie less than this
# share of the page's height apart: the same furniture moved by up to 1% from page to page on the
# sample contracts, as the scans sat a little differently.
_SAME_HEIGHT = 0.015
# They must also say alike what OCR is sure of: the same, or, when both are at least
# `_ALIKE_LENGTH` characters long, this alike by difflib's ratio, unless they differ in their
# digits alone, which says different numbers. On the sample contracts, letterheads and footers
# OCR misread a little scored 0.9 or more; two lines of a body that differ in a word scored 0.81,
# and a form's label repeated in the body 0.79-0.85. Letterheads OCR garbled worse, at 0.80-0.89,
# are left in. Shorter rows, such as a word or a page number, must be the same: one letter
# misread already changes their ratio by a fifth or more.
_ALIKE = 0.9
_ALIKE_LENGTH = 8
# Inside the edge band, a row OCR read is furniture when another page has the same furniture.
# Beyond it, or with its page number found only at the end of the row, it must repeat on at
# least this many pages, one of them next to its own: a form's label repeated on every other
# page, as on the pages of researchers' résumés, is its content. On the sample contracts such
# labels sat at 12-14% on alternate pages.
_FURTHER_IN_PAGES = 3
# A row that says alike what was found as furniture at the same edge of at least this many other
# OCR pages is furniture at any height within the reach, as a form's footer that sits lower on a
# contract's first page, or a letterhead set lower on one page. On the sample contracts
# (2026-11-28), this found 6 such rows and no content, 5 with the size check below.
_ANOTHER_HEIGHT_PAGES = 3
# Such a row must also be set in type about as large as that furniture: its boxes' height within
# this share of the taller of it and the furniture's median height. A document's title in large
# type, which later pages carry as a small header, is content (found in review). On the sample
# contracts (2026-11-28), 95% of furniture rows lay within 0.14 of their own median, and the rows
# rule a found within 0.01-0.09, but for a logo's word at 0.26. A title less than about a quarter
# larger than the header is taken for it.
_SAME_ROW_SIZE = 0.2
# Rows that are only a page number, near the same edge of at least this many OCR pages in a row,
# their numbers following the pages, are page numbers at any height within the reach: an
# appendix's own numbers sat at 84-89% of the height on three scans of a sample (2026-11-28).
# On two pages, a lone number at the head of each is too likely content.
_PAGE_NUMBERS_IN_A_ROW = 3
# Text typed over scans is in the same place on two pages when it lies less than this share of the page's
# width and of its height from one to the other. Two texts stamped on 87 scans of a sample moved by nothing
# across the page, and one of them by up to 6.8 points of 842 down it (2027-01-02).
_SAME_TYPED_PLACE = 0.015
# Typed text is a stamp, and no answer, when it is in the same place on this many pages, as a header typed
# over a contract of two scans is.
_STAMPED_PAGES = 2
# Beside print that is no furniture it takes this many: the same answer can be typed in one place on two
# forms, beside labels that differ.
_STAMPED_BESIDE_CONTENT_PAGES = 3
# Print that is furniture at one height on this many pages is a letterhead, or a footer like one, and the
# same text typed beside it on each is a stamp, though placed by hand.
_LETTERHEAD_PAGES = 3
# A page with fewer lines of body than this shares half of them with a page by chance: on a sample
# contract, 4 of 6 pairs that shared half of the shorter body had a page with one line (2026-12-27).
_ENOUGH_LINES = 3
# Pages that share this many lines of their bodies, each at the same height on both, are copies of one
# form, though its answers are longer than what is printed on it. On the sample contracts (2026-12-29),
# 2 lines told no more pages as copies in a way that changed their rows, and 1 line gave a page back its
# footer. They must also be this share of the longer body: a contract signed at the same place on every
# page has three rows to sign on there, among many lines of its own (found in review).
_PRINTED_LINES = 3
_PRINTED_SHARE = 1 / 3
_DIGIT = re.compile(r"\d")  # Thai digits too
# A numbered list item starts with "1.", "1)", "(1)", "1.2" or "1.2.", or with a Thai
# letter in brackets, "(ก)" or "ก)", followed by a space. "ก." is left out: it is
# also how Thai abbreviates ตำบล, อำเภอ and the like.
_NUMBERED_ITEM = re.compile(rf"^\s*(?:\(?{_NUMBER}(?:\.{_NUMBER})*[.)]|{_NUMBER}(?:\.{_NUMBER})+|\(?{THAI_CONSONANT}\))\s")
# A word at the end of a row that a number follows as a reference, as in "ตามข้อ / 4.2",
# seen on a contract exported from Word: the number on the next row carries on the sentence.
# The words may end another, as in "ตามข้อ" and "หัวข้อ", but not "ทุก", every, which points at
# no number; "หน้า" must end none, as in "ล่วงหน้า". The English words are their counterparts.
_REFERENCE_AT_END = re.compile(
    rf"(?:(?<!ทุก)(?:ข้อ(?:ที่)?|มาตรา|วรรค|หมวด(?:ที่)?|ภาคผนวก|ตารางที่|รูปที่)|(?<!{THAI_LETTER})หน้า"
    r"|\b(?:clause|section|article|paragraph|item|table|figure|annex|appendix|page|no\.))\s*$",
    re.IGNORECASE,
)
# Symbol and Wingdings fonts, which Word draws bullets with, report their glyphs
# as Private Use Area characters in this range.
SYMBOL_FONT_CHARACTERS = f"{chr(0xF000)}-{chr(0xF0FF)}"
# The bullets that start a list item even joined to their word (see `_JOINED_MARKER`). A bullet
# item can also start with "*" or a Symbol font's glyph, but only with a space after it: "*" also
# marks a note, and only a text layer holds those glyphs.
_BULLETS = r"•●○◦▪■□‣⁃∙\-–"
_BULLET_ITEM = re.compile(rf"^\s*[{_BULLETS}*{SYMBOL_FONT_CHARACTERS}]\s+")
# A list marker OCR read joined to the word after it, at the start of a row: "(1)คำ", "(ก)คำ" or
# "-คำ". PaddleOCR drops the space when the marker is set close to the word, as on a sample contract
# and the corpus's `list-markers-scans`. Only before the first letter of a Thai word: a dash before
# a digit is a minus sign. Left out, as running text reads the same:
# - "1." and "1.2": an amount such as "2.5ล้าน", or a wrapped reference such as "4.2ของ";
# - "1)" and "ก)" with no opening bracket: the end of a bracket wrapped onto the row, as in
#   "(ฉบับที่ / 2)ซึ่ง" or "(ภาคผนวก / ก)ซึ่ง".
_JOINED_MARKER = re.compile(rf"^\s*(?:\((?:{_NUMBER}|{THAI_CONSONANT})\)|[{_BULLETS}])(?={THAI_WORD_START})")
_LEADING_BULLET = re.compile(rf"[{_BULLETS}]")
# Font sizes closer than this (points) count as the same size within a paragraph.
_SIZE_STEP = 0.5
# Text this much larger than the body can be a heading; heading sizes closer than
# the step (points) share a level; a heading is at most this many rows long.
_HEADING_SCALE = 1.06
_HEADING_SIZE_STEP = 0.6
_HEADING_MAX_ROWS = 2
# An image with this many rows of text printed over it is the page behind the text,
# as on a scan made searchable, or a watermark: not a picture of its own.
_BACKGROUND_ROWS = 3
# A row to sign on: "ลงชื่อ ........", "ลายมือชื่อ", or the English word "Signature". On an OCR
# page the Thai words may have lost their mai ek, the commonest misread: "ลงชือ". Not any mark,
# or "ลงช่อง" ("in the box") would count.
SIGNATURE_LINE = re.compile(r"ลงชื่?อ|ลายมือชื่?อ|\bsignature\b", re.IGNORECASE)
# A signature is at most this share of the page's width and height. On the sample
# contracts the largest was 199 pt wide and 118 pt tall.
_SIGNATURE_MAX_WIDTH = 0.4
_SIGNATURE_MAX_HEIGHT = 0.2
# A signature lies beside its row to sign on within this many rows' height of it, down the page. A
# picture drawn in a PDF has a margin of its own, so one row will do; a box found in a scan, by the
# layout model or round coloured ink, hugs the ink, so lies further out. On ticket 02's synthetic scan,
# a signature a blank line above its row lay 16.4 points from it, against a row of 14.7; on ticket
# 47's samples, one blue signature lay just over one row from its row.
_SIGNING_REACH = 1.0
_SIGNING_REACH_IN_SCAN = 1.5
# Images at one edge of two pages are the same furniture when each side differs by
# less than this share, and their centres by less than this many points each way.
# Initials signed at the foot of every page of a sample contract moved up to 21 pt.
_SAME_IMAGE_SIZE = 0.2
_SAME_IMAGE_PLACE = 36.0
# Lines whose baselines differ by less than this share of the font size are on one
# row; a gap wider than this many character widths sets the row out in columns, on
# text pages and OCR pages alike.
_BASELINE_TOLERANCE = 0.3
COLUMN_GAP = 2.0
# A gap between rows this share of the font size wider than the document's usual
# line spacing ends a paragraph. The usual spacing counts for at most the cap: in a
# short document most gaps may be between paragraphs. (Double-spaced text, rare in
# office documents, therefore splits into one paragraph per line.)
_PARAGRAPH_GAP = 0.4
_LINE_GAP_CAP = 0.75
# Items stacked in two cells of a row are on the same sub-row when the middles of their lines
# are less than this share of the font size apart. Lines of one sub-row share a baseline, and
# the next sub-row is a whole line lower, 1.4 font sizes on the corpus's tables.
_SAME_SUB_ROW = 0.4
_THAI_MARK = re.compile(MARK)

Box = tuple[float, float, float, float]
# Tells whether two pages, by their indexes, are copies of one page (see `_copies`).
Copies = Callable[[int, int], bool]
# Lines of a page's body, each with its middle as a share of the page's height.
PlacedLines = tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class Row:
    """One printed line of text and where it sits on the page."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    bold: bool = False  # every character in the row is bold
    in_columns: bool = False  # parts of the row are set apart in columns, as with tab stops
    # What the row was read from, in reading order: the OCR engine's boxes, and text
    # from the text layer beside them. Empty for a row taken from the text layer alone.
    pieces: tuple[Piece, ...] = ()
    # The reading order comes to the row from elsewhere on the page, as to the top of a
    # column: it starts a paragraph or list item, as the first row of a page does.
    starts_block: bool = False
    # On an OCR page, how tall the engine's boxes in the row are, their median in points: the row's
    # own type, where `size` is the page's. None for a row from the text layer.
    box_height: float | None = None
    # Sideways text set among rows it may lie beside: a paragraph of its own, no part of any of them.
    # One whose middle lies beside a paragraph's later lines comes after it.
    stands_apart: bool = False
    marks: tuple[MarkedStretch, ...] = ()  # where marked passages lie on its text
    # Which of the parts of the page, read one after the other, it lies in (see `columns.reading_parts`).
    # It only tells which column a note lies in, so it makes no row differ from another.
    part: int = field(default=0, compare=False)
    # A row from the text layer in the stretches that wide spaces set apart, each a row of its own, where
    # it has such spaces: typed over a scan, they can lie on print that shows between its words.
    stretches: tuple["Row", ...] = field(default=(), compare=False)
    # The rows it was joined from, left to right, where there are any: on an OCR page, print and the text
    # typed on its line, each looked at on its own as page furniture (see `_Judged`).
    joined_from: tuple["Row", ...] = field(default=(), compare=False)
    turn: int = 0  # how far a reader turns the page as shown clockwise to read it, when it is from the text layer
    # It is from the text layer, and the page hides it, as a scan made searchable does: it repeats the scan's
    # print, and nobody typed it. Told on OCR pages and kept pages only.
    hidden: bool = field(default=False, compare=False)
    # Where it lies on the page as shown, when it is from the text layer and was moved to lie among what OCR
    # read: on a page turned to be read, that is elsewhere.
    shown_at: Box | None = field(default=None, compare=False)

    @property
    def box(self) -> Box:
        return self.x0, self.y0, self.x1, self.y1

    @property
    def printed(self) -> tuple["Row", ...]:
        """Of the rows it was joined from, those that OCR read: the print, where the rest was typed on its line."""
        return tuple(row for row in self.joined_from if row.pieces)


def turned_box(box: Box, turn: int, width: float, height: float) -> Box:
    """Where a box (x0, y0, x1, y1) on a page or image `width` by `height` lies once that
    is turned `turn` degrees clockwise: 0, 90, 180 or 270."""
    x0, y0, x1, y1 = box
    if turn == 90:
        return height - y1, x0, height - y0, x1
    if turn == 180:
        return width - x1, height - y1, width - x0, height - y0
    if turn == 270:
        return y0, width - x1, y1, width - x0
    return box


def turned_point(point: Point, turn: int, width: float, height: float) -> Point:
    """Where a point lies once the page or image is turned, as for `turned_box`."""
    x, y, _, _ = turned_box((*point, *point), turn, width, height)
    return x, y


def turned_to_read(box: Box, turn: int) -> Box:
    """Where a box of sideways text lies once the page is turned `turn` degrees clockwise to read it:
    how far along its line and down from line to line, measured from no place in particular, so only
    boxes turned alike compare."""
    return turned_box(box, turn, 0, 0)


def set_among[L](across: Sequence[tuple[float, L]], sideways: Sequence[tuple[float, Sequence[L]]]) -> list[L]:
    """Lines of text that run across the page, in the order they come, with blocks of lines of sideways
    text set among them: each block whole, before the first line whose middle lies below its own. Each
    line, and each block, comes with its middle down the page."""
    lines = [line for _, line in across]
    for middle, block in sorted(sideways, key=lambda placed: placed[0], reverse=True):
        at = next((number for number, (line_middle, _) in enumerate(across) if line_middle > middle), len(across))
        lines[at:at] = block
    return lines


@dataclass(frozen=True)
class CellLine:
    """One printed line of a table cell, and where it sits on the page; sideways text, where it lies
    once turned to be read (see `turned_to_read`)."""

    text: str
    x0: float
    x1: float
    centre: float  # half way down the line
    size: float
    # What the line was read from, as a row's pieces: empty on a text page, whose text layer holds it.
    pieces: tuple[Piece, ...] = ()
    turn: int = 0  # how far a reader turns the page clockwise to read it: 90 or 270 for sideways text
    marks: tuple[MarkedStretch, ...] = ()  # where marked passages lie on its text


@dataclass(frozen=True)
class RawCell:
    """A table cell as printed: its lines of text, before they are joined and repaired."""

    lines: tuple[CellLine, ...]
    rowspan: int = 1
    colspan: int = 1
    box: Box | None = None  # its ruled edges (x0, y0, x1, y1)
    filled: bool = False  # it holds no text, and its shading is its content (see `filled_cells`)


@dataclass(frozen=True)
class PlacedTable:
    """A table found on the page, where it sits, and its cells row by row.

    Each row holds the cells that start in it; a merged cell covers the
    positions its spans reach in the rows and columns after it.
    """

    x0: float
    top: float
    x1: float
    bottom: float
    rows: tuple[tuple[RawCell, ...], ...]


@dataclass(frozen=True)
class PlacedIncompleteTable:
    """An incomplete table found on an OCR page, where it sits, and its printed lines as rows."""

    x0: float
    top: float
    x1: float
    bottom: float
    rows: tuple[Row, ...]


@dataclass(frozen=True)
class PlacedImage:
    """An image drawn on a text page, or on an OCR page that is not a scan, and where it sits."""

    x0: float
    top: float
    x1: float
    bottom: float
    stamp_like: bool = False  # a ring in colour, as a stamp leaves
    kept_image: KeptImage | None = None  # the picture itself, with images kept
    # Found inside a scan's image, where OCR read its ink as junk, and its box hugs the ink, so that
    # it may lie further from a row to sign on (see `beside_a_row_to_sign_on`).
    in_scan: bool = False
    # Found in a scan by its ink beside a row to sign on: pen strokes, not the page behind the text,
    # however many rows of print lie over it (see `stands_in`), and beside its row, as it was found
    # (see `_placeholder`).
    signing_ink: bool = False


@dataclass(frozen=True)
class PageRows:
    rows: tuple[Row, ...]  # text outside tables
    width: float
    height: float
    tables: tuple[PlacedTable, ...] = ()
    incomplete_tables: tuple[PlacedIncompleteTable, ...] = ()  # on OCR pages only
    images: tuple[PlacedImage, ...] = ()
    marks: tuple[PlacedMark, ...] = ()  # what someone marked on the page
    notes: tuple[PlacedNote, ...] = ()  # what someone wrote about it
    # On an OCR page the font size is estimated, so it cannot tell headings apart.
    kind: PageKind = "text"
    turn: int = 0  # how far an OCR page was turned clockwise from the page as shown, to be read

    def without_notes_repeating_passages(self) -> "PageRows":
        """The page without the notes that say only what the passages they are on say, spaces aside, as
        some programs copy the marked text into the note. The replies to them stay."""
        if not any(note.mark for note in self.notes):
            return self
        passages: dict[PlacedMark, str] = {}
        lines: tuple[Row | CellLine, ...] = (
            *self.rows,
            *(line for table in self.tables for row in table.rows for cell in row for line in cell.lines),
            *(row for table in self.incomplete_tables for row in table.rows),
        )
        for line in lines:
            for stretch in line.marks:
                passages[stretch.mark] = passages.get(stretch.mark, "") + line.text[stretch.start : stretch.end]

        def repeats(note: PlacedNote) -> bool:
            passage = passages.get(note.mark, "") if note.mark and not note.reply else ""
            return bool(passage) and "".join(repair(passage).split()) == "".join(note.text.split())

        return replace(self, notes=tuple(note for note in self.notes if not repeats(note)))


@dataclass(frozen=True)
class PageContent:
    """What the outputs give for a page."""

    blocks: tuple[Block, ...]  # the page's notes among them
    marks: tuple[MarkKind, ...]  # the kind of each mark that shows on the blocks' text, or in a kept page's image
    marks_over_no_text: int  # how many marks show in neither


def page_content(pages: list[PageRows]) -> list[PageContent]:
    """The content of each page: page furniture removed, rows grouped into headings,
    list items and paragraphs. Headings come from text pages only."""
    pages = remove_page_furniture([replace(page, rows=join_on_baselines(page.rows)) for page in pages])
    line_gap = _usual_line_gap(pages)
    groups_by_page = [_group_rows(page, line_gap) for page in pages]
    text_pages = [(groups, page) for groups, page in zip(groups_by_page, pages) if page.kind == "text"]
    levels = _heading_levels(
        [group for groups, _ in text_pages for group in groups], _body_size([page for _, page in text_pages])
    )
    misread_abbreviations = find_misread_abbreviations(text for page in pages for text in _texts(page))
    return [
        _in_reading_order(groups, page, levels if page.kind == "text" else {}, misread_abbreviations)
        for groups, page in zip(groups_by_page, pages)
    ]


def _texts(page: PageRows) -> Iterator[str]:
    """The text of each printed line of the page, in tables and out of them."""
    yield from (row.text for row in page.rows)
    yield from (line.text for table in page.tables for row in table.rows for cell in row for line in cell.lines)
    yield from (row.text for table in page.incomplete_tables for row in table.rows)


def _in_reading_order(
    groups: list[list[Row]], page: PageRows, levels: dict[float, int], misread_abbreviations: Set[str]
) -> PageContent:
    """The page's blocks, with each image placed before the first text that starts below it, and
    each table, incomplete ones too, in the text of its own column (see `_table_place`), and each note
    beside what it is about (see `notes.with_notes`). `misread_abbreviations` are uncertain text
    wherever OCR read them."""
    placed: list[tuple[int, float, PlacedBlock]] = []
    for table in page.tables:
        box = table.x0, table.top, table.x1, table.bottom
        cells = _table(table, misread_abbreviations)
        as_read = Table(rows=tuple(tuple(each.cell for each in row) for row in cells))
        marks = {mark for row in cells for each in row for mark in each.marks}
        placed.append((_table_place(table, groups), table.top, PlacedBlock(as_read, box, box, marks, cells)))
    for incomplete in page.incomplete_tables:
        box = incomplete.x0, incomplete.top, incomplete.x1, incomplete.bottom
        printed, marks_on_rows = _incomplete_table(incomplete, misread_abbreviations)
        placed.append((_table_place(incomplete, groups), incomplete.top, PlacedBlock(printed, box, box, marks_on_rows)))
    for image in page.images:
        if placeholder := _placeholder(image, page):
            box = image.x0, image.top, image.x1, image.bottom
            placed.append((_place(image.top, groups), image.top, PlacedBlock(placeholder, box, box)))
    placed.sort(key=lambda item: item[:2])
    parts: dict[int, list[Row]] = {}
    for row in (row for group in groups for row in group):
        parts.setdefault(row.part, []).append(row)
    columns = {part: _around(rows) for part, rows in parts.items()}
    blocks: list[PlacedBlock] = []
    for index, group in enumerate(groups):
        while placed and placed[0][0] <= index:
            blocks.append(placed.pop(0)[2])
        block, marks_on_block = _block(group, levels, misread_abbreviations)
        blocks.append(PlacedBlock(block, _around(group), columns[group[0].part], marks_on_block))
    blocks.extend(block for *_, block in placed)
    if page.kind == "kept":
        # Its image shows every mark, but of its notes only the icons. They come after all the text, not
        # among it, as the DOCX gives them alone.
        text = [each.block for each in blocks]
        notes = [Note(each.text) for each in down_the_page(page.notes)]
        return PageContent((*text, *notes), tuple(mark.kind for mark in page.marks), 0)
    shown = {mark for block in blocks for mark in block.marks}
    return PageContent(
        with_notes(blocks, page.notes, list(columns.values())),
        tuple(mark.kind for mark in sorted(shown, key=lambda mark: mark.number)),
        sum(mark not in shown for mark in page.marks),
    )


def _around(rows: Sequence[Row]) -> Box:
    return min(row.x0 for row in rows), min(row.y0 for row in rows), max(row.x1 for row in rows), max(row.y1 for row in rows)


def _place(top: float, groups: list[list[Row]]) -> int:
    """Where something whose top is at `top` goes among the groups: before the first that starts below it."""
    return next((index for index, group in enumerate(groups) if top <= group[0].y0), len(groups))


def _table_place(table: PlacedTable | PlacedIncompleteTable, groups: list[list[Row]]) -> int:
    """Where the table goes among the groups, which are in reading order, a column at a time on a page
    set in columns: before the first that starts below its top and lies under it, or else after the
    last above it that does, so that it is read in its own column. A table under no text is placed
    by its top alone."""
    under = [index for index, group in enumerate(groups) if any(_across(table, row) for row in group)]
    below = [index for index in under if table.top <= groups[index][0].y0]
    if below:
        return below[0]
    return under[-1] + 1 if under else _place(table.top, groups)


def _across(table: PlacedTable | PlacedIncompleteTable, row: Row) -> bool:
    """Whether the row and the table overlap across the page, one above the other."""
    return table.x0 < row.x1 and row.x0 < table.x1


def stands_in(image: PlacedImage, rows_over: int) -> bool:
    """Whether a placeholder stands for the image, with this many rows printed over it: always for a
    stamp, wherever it is pressed, even over a whole signature block, and for ink found beside a row
    to sign on, as a signature lies under rows of print on a sample's signing scan; for any other
    image, unless enough rows are printed over it for it to be the page behind them."""
    return image.stamp_like or image.signing_ink or rows_over < _BACKGROUND_ROWS


def under_print(image: PlacedImage, rows: tuple[Row, ...]) -> bool:
    """Whether 3 rows or more are printed over the image (`_BACKGROUND_ROWS`): as many as make any other
    image the page behind them. Counted as `stands_in` counts them here, on every row, sure or not."""
    return _rows_over(image, rows) >= _BACKGROUND_ROWS


def _rows_over(image: PlacedImage, rows: tuple[Row, ...]) -> int:
    """How many of the rows are printed over the image: their middles lie within it."""
    return sum(
        image.x0 <= (row.x0 + row.x1) / 2 <= image.x1 and image.top <= (row.y0 + row.y1) / 2 <= image.bottom
        for row in rows
    )


def _placeholder(image: PlacedImage, page: PageRows) -> Placeholder | None:
    """What stands in for the image, or None when it is the page behind the text (see `stands_in`).
    With images kept, it carries the picture.

    A stamp when the image is a ring in colour. A signature when it is small and sits on a row to
    sign on, or just above or below one. Ink found beside a row to sign on was judged so on the rows
    before junk in it went, which can shrink or drop that row, so it is not judged again. When it
    is unclear what an image shows, it is only an image: the converter does not guess.
    """
    if not stands_in(image, _rows_over(image, page.rows)):
        return None
    if image.stamp_like:
        return Placeholder("stamp", image.kept_image)
    small = (
        image.x1 - image.x0 <= _SIGNATURE_MAX_WIDTH * page.width
        and image.bottom - image.top <= _SIGNATURE_MAX_HEIGHT * page.height
    )
    if small and (image.signing_ink or any(beside_a_row_to_sign_on(image, row) for row in page.rows)):
        return Placeholder("signature", image.kept_image)
    return Placeholder("image", image.kept_image)


def beside_a_row_to_sign_on(image: PlacedImage, row: Row) -> bool:
    """Whether the row is one to sign on and the image lies beside it: within a row's height of it,
    or within one and a half for a picture found in a scan (see `_SIGNING_REACH_IN_SCAN`)."""
    reach = _SIGNING_REACH_IN_SCAN if image.in_scan else _SIGNING_REACH
    return bool(SIGNATURE_LINE.search(row.text)) and next_to(image, row, reach)


def next_to(image: PlacedImage, row: Row, reach: float = 1.0) -> bool:
    """Whether the image and the row overlap across the page, and lie no more than `reach` times
    the row's height apart down it."""
    across = image.x0 < row.x1 and row.x0 < image.x1
    gap = reach * row.size
    down = row.y0 - image.bottom <= gap and image.top - row.y1 <= gap
    return across and down


def _table(placed: PlacedTable, misread_abbreviations: Set[str]) -> tuple[tuple[PlacedCell, ...], ...]:
    """The table's rows as a reader takes them, each cell with where it lies and the marks that show on
    its text: items stacked in a row's cells that line up across them are sub-rows, and each cell's
    printed lines are joined into its items. What OCR read in a cell can be uncertain, as in a paragraph."""

    def as_read(raw: RawCell) -> PlacedCell:
        cell, marks = _table_cell(raw, misread_abbreviations)
        return PlacedCell(cell, raw.box, tuple(line.centre for line in raw.lines if not line.turn), marks)

    return tuple(tuple(map(as_read, row)) for row in _with_sub_rows(placed.rows))


def _incomplete_table(
    placed: PlacedIncompleteTable, misread_abbreviations: Set[str]
) -> tuple[IncompleteTable, Set[PlacedMark]]:
    """The incomplete table as a reader takes it, each printed line a paragraph of its own, and the marks
    that show on its text."""
    rows: list[Paragraph] = []
    shown: set[PlacedMark] = set()
    for row in placed.rows:
        if text := repair(row.text):
            marks, shown_on_row = _marks(text, [row])
            rows.append(Paragraph(text, _uncertain(text, [row], misread_abbreviations), marks))
            shown |= shown_on_row
    return IncompleteTable(rows=tuple(rows)), shown


def _table_cell(cell: RawCell, misread_abbreviations: Set[str]) -> tuple[TableCell, Set[PlacedMark]]:
    """The cell as a reader takes it, its items on lines of their own, and the marks that show on its text."""
    if cell.filled:
        return TableCell(FILLED_CELL, cell.rowspan, cell.colspan), frozenset()
    text = ""
    marks: list[Mark] = []
    shown: set[PlacedMark] = set()
    for item, lines in _cell_items(cell):
        text += "\n" if text else ""
        item_marks, shown_on_item = _marks(item, lines)
        marks += [mark.moved(len(text)) for mark in item_marks]
        shown |= shown_on_item
        text += item
    uncertain = uncertain_spans(text, [piece for line in cell.lines for piece in line.pieces], misread_abbreviations)
    return TableCell(text, cell.rowspan, cell.colspan, uncertain, tuple(marks)), shown


def _with_sub_rows(rows: tuple[tuple[RawCell, ...], ...]) -> list[list[RawCell]]:
    """The rows, each row whose cells stack items that line up across them split into a sub-row
    per item. The row's other cells, and the cells above that reach into it, span its sub-rows."""
    splits = [_sub_rows(row) for row in rows]
    counts = [count for count, _ in splits]
    split_rows: list[list[RawCell]] = []
    for row_index, (row, (count, lined_up)) in enumerate(zip(rows, splits)):
        parts: list[list[RawCell]] = [[] for _ in range(count)]
        for cell_index, cell in enumerate(row):
            if cell_index in lined_up:
                for part, line in zip(parts, cell.lines):
                    part.append(replace(cell, lines=(line,)))
            else:
                parts[0].append(replace(cell, rowspan=sum(counts[row_index : row_index + cell.rowspan])))
        split_rows += parts
    return split_rows


def _sub_rows(row: tuple[RawCell, ...]) -> tuple[int, set[int]]:
    """How many sub-rows the row splits into, and which of its cells hold them: two or more cells
    that each stack as many items, more than one, on lines that line up across them. A cell whose
    lines wrap holds a sentence, not items, and lines of sideways text lie side by side, on no line
    of the row's. (1, no cells) when the row does not split."""
    itemised = [
        cell_index
        for cell_index, cell in enumerate(row)
        if cell.rowspan == 1
        and len(cell.lines) > 1
        and not any(line.turn for line in cell.lines)
        and not any(_wraps(line, following, cell) for line, following in zip(cell.lines, cell.lines[1:]))
    ]
    for cell_index in itemised:
        lined_up = {other for other in itemised if _lines_up(row[cell_index], row[other])}
        if len(lined_up) > 1:
            return len(row[cell_index].lines), lined_up
    return 1, set()


def _lines_up(cell: RawCell, other: RawCell) -> bool:
    return len(cell.lines) == len(other.lines) and all(
        abs(line.centre - beside.centre) <= _SAME_SUB_ROW * max(line.size, beside.size)
        for line, beside in zip(cell.lines, other.lines)
    )


def _cell_items(cell: RawCell) -> list[tuple[str, list[CellLine]]]:
    """The cell's printed lines as a reader takes them, each item's text with the lines it was made
    of: a line that wraps joins the next by the Thai line rules, and a line that ends short of its
    cell ends an item. An item without text is left out."""
    items: list[list[CellLine]] = []
    for previous, line in zip((None, *cell.lines), cell.lines):
        if previous and _wraps(previous, line, cell):
            items[-1].append(line)
        else:
            items.append([line])
    texts = [(repair(join_lines([line.text for line in lines])), lines) for lines in items]
    return [(text, lines) for text, lines in texts if text]


def _wraps(line: CellLine, following: CellLine, cell: RawCell) -> bool:
    """Whether the line wraps into the next, as Word wraps a line: the line and the next line's
    first word would not have fitted across the cell together. Judged by widths, so it holds
    for text set flush left, flush right or centred. The cell's padding is the least room its
    text leaves at either edge, at most half a font size, as short centred lines leave more.
    Sideways text is judged as it lies once turned to be read, and never wraps into other text."""
    assert cell.box, "a cell that holds lines has a box"
    if line.turn != following.turn:
        return False
    left, _, right, _ = turned_to_read(cell.box, line.turn)
    alike = [each for each in cell.lines if each.turn == line.turn]
    padding = min(min(each.x0 for each in alike) - left, right - max(each.x1 for each in alike), line.size / 2)
    return line.x1 - line.x0 + first_word_width(following) > right - left - 2 * max(padding, 0.0)


def first_word_width(line: CellLine | Row) -> float:
    """How wide the line's first word is, by its share of the line's letters. Marks above and
    below the letters take no room."""
    letters = len(_THAI_MARK.sub("", line.text.strip()))
    return (line.x1 - line.x0) * len(_THAI_MARK.sub("", first_word(line.text))) / letters if letters else 0.0


def _heading_levels(groups: list[list[Row]], body_size: float) -> dict[float, int]:
    """Heading level by font size: the largest size is level 1."""
    sizes = sorted(
        {group[0].size for group in groups if len(group) <= _HEADING_MAX_ROWS and group[0].size >= body_size * _HEADING_SCALE},
        reverse=True,
    )
    levels: dict[float, int] = {}
    level = 0
    for index, size in enumerate(sizes):
        if index == 0 or sizes[index - 1] - size > _HEADING_SIZE_STEP:
            level += 1
        levels[size] = level
    return levels


def join_on_baselines(rows: tuple[Row, ...]) -> tuple[Row, ...]:
    """Rejoin pieces of one printed line.

    PyMuPDF splits a printed line at wide gaps, such as tab stops, into separate
    lines; consecutive pieces on one baseline, left to right, become one row.
    """
    joined: list[Row] = []
    for row in rows:
        previous = joined[-1] if joined else None
        apart = row.stands_apart or (previous is not None and previous.stands_apart)
        if previous and not apart and abs(row.y1 - previous.y1) <= _BASELINE_TOLERANCE * row.size and row.x0 >= previous.x1:
            joined[-1] = _joined(previous, row)
        else:
            joined.append(row)
    return tuple(joined)


def on_one_line(rows: Sequence[Row]) -> Row:
    """The row that print and the text typed on its line make, given in reading order. It lies where its
    print does, in the print's size, whatever the size and height the text was typed at."""
    if len(rows) == 1:
        return rows[0]
    lies_as = [row for row in rows if row.pieces] or rows
    size = lies_as[0].size
    gaps = [after.x0 - before.x1 for before, after in zip(rows, rows[1:])]
    return replace(
        reduce(_joined, rows),
        x0=min(row.x0 for row in rows),
        x1=max(row.x1 for row in rows),
        y0=median(row.y0 for row in lies_as),
        y1=median(row.y1 for row in lies_as),
        size=size,
        in_columns=any(row.in_columns for row in rows) or any(gap > COLUMN_GAP * size for gap in gaps),
        box_height=median(heights) if (heights := [row.box_height for row in lies_as if row.box_height]) else None,
    )


def _box_around(box: Box, other: Box) -> Box:
    """The box that holds both."""
    return min(box[0], other[0]), min(box[1], other[1]), max(box[2], other[2]), max(box[3], other[3])


def _joined(previous: Row, row: Row) -> Row:
    """The two rows as one, `row` after `previous` on its line."""
    before = f"{previous.text.rstrip()} "
    moved_by = len(before) - (len(row.text) - len(row.text.lstrip()))
    return replace(
        previous,
        text=before + row.text.lstrip(),
        marks=previous.marks + tuple(stretch.moved(moved_by) for stretch in row.marks),
        x1=row.x1,
        y0=min(previous.y0, row.y0),
        y1=max(previous.y1, row.y1),
        bold=previous.bold and row.bold,
        in_columns=previous.in_columns or row.x0 - previous.x1 > COLUMN_GAP * row.size,
        pieces=_pieces(previous) + _pieces(row) if previous.pieces or row.pieces else (),
        box_height=max((height for height in (previous.box_height, row.box_height) if height), default=None),
        joined_from=(previous.joined_from or (previous,)) + (row.joined_from or (row,)),
        hidden=previous.hidden and row.hidden,
        shown_at=_box_around(previous.shown_at, row.shown_at) if previous.shown_at and row.shown_at else None,
    )


def body_text_share(page: PageRows) -> float:
    """The share of the page that its rows and tables cover outside the edge bands."""
    area = sum(
        (row.x1 - row.x0) * (row.y1 - row.y0) for row in page.rows if row.text.strip() and not _edge(row.y0, row.y1, page)
    )
    area += sum((table.bottom - table.top) * page.width for table in page.tables)
    return area / (page.width * page.height)


def _edge(top: float, bottom: float, page: PageRows) -> str | None:
    """The edge whose band a row or image from `top` to `bottom` starts or ends in, where page furniture sits."""
    band = EDGE_BAND * page.height
    return "top" if top <= band else "bottom" if bottom >= page.height - band else None


def _image_edge(image: PlacedImage, page: PageRows) -> str | None:
    """The edge an image can be page furniture at. A picture found in a scan that is taller than the
    reach furniture is looked for in (`_OCR_EDGE_REACH`) is at none: the layout model takes a whole
    damaged scan for one picture, as it did on the corpus, and that holds the page's content."""
    if image.in_scan and image.bottom - image.top > _OCR_EDGE_REACH * page.height:
        return None
    return _edge(image.top, image.bottom, page)


def remove_page_furniture(pages: list[PageRows]) -> list[PageRows]:
    """Drop page furniture: rows at the same edge (top or bottom) that repeat on two or more
    pages, and images of the same size in about the same place at an edge of two or more pages.
    On OCR pages, rows that OCR read alike are furniture too, some of them further in and on
    three pages or more, and some at another height on a page or two (see `_furniture_read_alike`).

    Page numbers must follow the pages: a printed number repeats only if it
    stays the same distance from the PDF's own page number. A row near the edge
    of only one page is kept, unless the whole row is a page counter. So is an
    image near the edge of only one page, and a row with no page number that repeats
    only on copies of its page, such as a form's title (see `_copies`).

    Text typed over scans must repeat in the same place too, as a stamp does, or beside a letterhead: an
    answer typed near the edge of two forms is content (see `_typed_answers`).

    A page that would be left bare, with nothing that says anything but such answers, gets rows back. One left
    with pictures, such as a signed card, gets those that only bare pages say (see `_said_on_bare_pages_only`),
    so a contract's header still goes from its photo pages. One left with no picture either gets all but
    page numbers and what OCR read in pictures that are furniture: a blank page's header is better kept
    than a page's text lost.

    Pictures found in scans, such as initials at the foot of each page, go with what OCR read in
    them (see `_read_in_furniture`), unless they reach too far into the page (see `_image_edge`).

    Print and the text typed on its line are looked at each on its own, as OCR can read the print a
    little differently on each page, and what is left of the line is a row (see `_with_their_lines`).
    """
    lines = [page.rows for page in pages]
    judged = [_judged(rows) for rows in lines]
    pages = [replace(page, rows=tuple(each.row for each in page_judged)) for page, page_judged in zip(pages, judged)]
    copies = _copies(pages)
    images = [[(image, _image_edge(image, page)) for image in page.images] for page in pages]
    furniture = [
        [image for image, edge in page_images if edge and any(_repeats(image, edge, others) for others in images if others is not page_images)]
        for page_images in images
    ]
    in_scans = [[image for image in page_furniture if image.in_scan] for page_furniture in furniture]
    everywhere = [image for page_in_scans in in_scans for image in page_in_scans]
    outside_pictures = [
        [(row_index, each) for row_index, each in enumerate(page_judged) if not _read_in_furniture(each.row, own, everywhere)]
        for page_judged, own in zip(judged, in_scans)
    ]

    def without(page_index: int, rows: set[tuple[int, int]]) -> PageRows:
        """The page without its furniture, `rows` being the judged rows that are."""
        left = [each for row_index, each in outside_pictures[page_index] if (page_index, row_index) not in rows]
        return replace(
            pages[page_index],
            rows=_lines_left(lines[page_index], left),
            images=tuple(image for image in pages[page_index].images if image not in furniture[page_index]),
        )

    furniture_rows, with_answers = _furniture_rows(pages, judged, copies)
    left = [without(page_index, furniture_rows) for page_index in range(len(pages))]
    bare = {page_index for page_index in range(len(pages)) if _says_nothing(without(page_index, with_answers))}
    given_back = _said_on_bare_pages_only(pages, bare, furniture_rows)
    for page_index in bare:
        if left[page_index].images:
            left[page_index] = without(page_index, furniture_rows - given_back)
        else:
            no_number = [each for _, each in outside_pictures[page_index] if each.is_value or not _is_page_number(each.row)]
            left[page_index] = replace(left[page_index], rows=_lines_left(lines[page_index], no_number))
    return left


class _Judged(NamedTuple):
    """What is looked at on its own as page furniture: a row; or, of a row that holds both, the print,
    or text typed on its line."""

    row: Row
    line: int  # index of the page's row that it is, or is some of
    holds: tuple[Row, ...]  # which of the rows that one was joined from it holds
    print_beside: int | None = None  # for typed text, the index of the print on its line among the page's judged rows
    between_print: bool = False  # with print on both sides of it
    is_value: bool = False  # a number that the print beside it is the label of, so no page number


def _judged(rows: tuple[Row, ...]) -> list[_Judged]:
    """The rows, those that hold both print and typed text each as its print and then its typed text, what
    of it shares a baseline together. A page number that the two make, as "หน้า" and a typed "2", stays one row."""
    judged: list[_Judged] = []
    for number, line in enumerate(rows):
        typed = tuple(row for row in line.joined_from if not row.pieces)
        if not (line.printed and typed) or _is_page_number(line):
            judged.append(_Judged(line, number, line.joined_from))
            continue
        print_alone, beside = on_one_line(line.printed), len(judged)
        judged.append(_Judged(print_alone, number, line.printed))
        # A number typed at the end of print that ends in the word for "page" is its page number.
        numbers_the_page = bool(_page_counter(_plain(line))) and not _page_counter(_plain(print_alone))
        for row in join_on_baselines(typed):
            holds = row.joined_from or (row,)
            between = any(line.printed[0].x0 < stretch.x0 < line.printed[-1].x0 for stretch in holds)
            is_value = bool(_BARE_PAGE_NUMBER.fullmatch(_plain(row))) and not numbers_the_page
            judged.append(_Judged(row, number, holds, beside, between, is_value))
    return judged


def _lines_left(lines: tuple[Row, ...], left: list[_Judged]) -> tuple[Row, ...]:
    """The page's rows that hold what is left of it, each with that alone."""
    by_line: dict[int, list[_Judged]] = {}
    for each in left:
        by_line.setdefault(each.line, []).append(each)
    rows: list[Row] = []
    for number, left_of_it in by_line.items():
        line = lines[number]
        held = {id(row) for each in left_of_it for row in each.holds}
        rows_left = [row for row in line.joined_from if id(row) in held]
        if len(rows_left) < len(line.joined_from):
            line = replace(on_one_line(rows_left), starts_block=line.starts_block, part=line.part)
        rows.append(line)
    return tuple(rows)


def _said_on_bare_pages_only(pages: list[PageRows], bare: set[int], furniture: set[tuple[int, int]]) -> set[tuple[int, int]]:
    """The rows of `furniture` on the `bare` pages, those left with nothing that says anything but typed
    answers that repeat, that say what no other page says near an edge: they are the content of pages such
    as signed cards. Rows that end in a page counter are not among them. Whatever number ends them, two
    rows say the same when they are the same or, with either read by OCR, alike (see `_alike_texts`)."""

    def said(row: Row) -> str:
        return _TRAILING_NUMBER.sub("", _sure_text(row))

    elsewhere = {
        (said(row), page.kind == "ocr")
        for page_index, page in enumerate(pages)
        if page_index not in bare
        for row in page.rows
        if row.y0 <= _OCR_EDGE_REACH * page.height or row.y1 >= (1 - _OCR_EDGE_REACH) * page.height
    }

    def on_another_page(row: Row, ocr: bool) -> bool:
        text = said(row)
        return any(text == other or ((ocr or other_ocr) and _alike_texts(text, other)) for other, other_ocr in elsewhere)

    return {
        (page_index, row_index)
        for page_index, row_index in furniture
        if page_index in bare
        and not _page_counter(_sure_text(row := pages[page_index].rows[row_index]))
        and not on_another_page(row, pages[page_index].kind == "ocr")
    }


class _Furniture(NamedTuple):
    """Rows, each as (page index, row index)."""

    rows: set[tuple[int, int]]  # page furniture
    with_answers: set[tuple[int, int]]  # and what would be, if typed answers that repeat were furniture too


def _furniture_rows(pages: list[PageRows], judged: list[list[_Judged]], copies: Copies) -> _Furniture:
    """The rows that are page furniture (see `remove_page_furniture`), the pages' rows being those `judged`."""
    keys = [
        [_furniture_key(each, page, number) for each in page_judged]
        for number, (page, page_judged) in enumerate(zip(pages, judged), 1)
    ]
    pages_with: dict[str, set[int]] = {}
    for page_index, page_keys in enumerate(keys):
        for key in page_keys:
            if key:
                pages_with.setdefault(key, set()).add(page_index)

    def on_other_pages(each: _Judged, key: str, page_index: int) -> bool:
        """Whether the row is on another page too: for a row with no page number, one that is no copy of its own."""
        others = pages_with[key] - {page_index}
        if _numbers_a_page(each):
            return bool(others)
        return _enough_non_copies(page_index, others, 1, copies)

    # First, as `copies` learns its groups from the pages it is asked about: OCR pages that are copies of
    # each other are then known when a row is looked for on a page with a text layer.
    read_alike = _furniture_read_alike(pages, copies)
    repeated = {
        (page_index, row_index)
        for page_index, (page_judged, page_keys) in enumerate(zip(judged, keys))
        for row_index, (each, key) in enumerate(zip(page_judged, page_keys))
        if key and (_is_counter_only(each.row) or on_other_pages(each, key, page_index))
    }
    found = repeated | read_alike
    return _Furniture(
        _with_their_lines(found, judged, copies, _typed_answers(found, pages, judged, copies)),
        _with_their_lines(found, judged, copies, set()),
    )


def _with_their_lines(
    found: set[tuple[int, int]], judged: list[list[_Judged]], copies: Copies, answers: set[tuple[int, int]]
) -> set[tuple[int, int]]:
    """The rows `found` to be page furniture, once what is on one line is looked at together, none of the
    typed `answers` among them:

    - Text typed beside print that is furniture is furniture too where other pages have it beside theirs,
      at any height, as the print is found further in than typed text is.
    - Print stays with text typed beside it that is none: a label on every page, with a value that differs,
      or with an answer.
    - Typed text goes from print that is none, as a stamp beside a date; but not from between its words,
      where it would leave a hole in the sentence.
    """
    typed = [
        (page_index, row_index, each, (page_index, each.print_beside))
        for page_index, page_judged in enumerate(judged)
        for row_index, each in enumerate(page_judged)
        if each.print_beside is not None
    ]
    beside_furniture: dict[str, set[int]] = {}  # the pages that have each such text
    for page_index, _, each, print_beside in typed:
        if print_beside in found:
            beside_furniture.setdefault(_says(each, page_index + 1), set()).add(page_index)
    furniture = set(found)
    for page_index, row_index, each, print_beside in typed:
        if print_beside in found:
            if _enough_non_copies(page_index, beside_furniture[_says(each, page_index + 1)] - {page_index}, 1, copies):
                furniture.add((page_index, row_index))
        elif each.between_print:
            furniture.discard((page_index, row_index))
    furniture -= answers
    with_a_value = {print_beside for page_index, row_index, _, print_beside in typed if (page_index, row_index) not in furniture}
    return furniture - with_a_value


def _typed_answers(
    found: set[tuple[int, int]], pages: list[PageRows], judged: list[list[_Judged]], copies: Copies
) -> set[tuple[int, int]]:
    """The rows of text typed over scans that are told from a stamp by their place, `found` being the rows
    that repeat near an edge as page furniture does. An answer typed again lies elsewhere on another form;
    a stamp is in the same place (see `_in_the_same_place`):

    - on `_STAMPED_PAGES` pages, where it is alone on its line, or beside print that is furniture;
    - on `_STAMPED_BESIDE_CONTENT_PAGES`, beside other print.

    Beside a letterhead, typed text is a stamp wherever it was placed (see `_at_one_height`). Typed page
    numbers are told by their numbers, and text that a scan made searchable hides is its print: neither is
    an answer."""
    # What the rows of the text layer say, and where each lies on which pages: many lie in the very same place.
    same_text: dict[str, dict[_Place, set[int]]] = {}
    # Each such text beside print that is furniture, in the page's upper or lower half, and where that print lies.
    prints: dict[tuple[str, bool], list[tuple[int, float]]] = {}
    typed: list[tuple[int, int, _Judged]] = []
    beside: dict[tuple[int, int], tuple[str, bool]] = {}  # the typed rows beside such print, with their keys in `prints`
    for page_index, (page, page_judged) in enumerate(zip(pages, judged)):
        for row_index, each in enumerate(page_judged):
            if each.row.pieces:
                continue
            text = _says(each, page_index + 1)
            same_text.setdefault(text, {}).setdefault(_place_as_shown(each.row, page), set()).add(page_index)
            may_be_furniture = (page_index, row_index) in found or (page_index, each.print_beside) in found
            if not may_be_furniture or page.kind == "text" or each.row.hidden or _numbers_a_page(each):
                continue
            typed.append((page_index, row_index, each))
            if each.print_beside is not None and (page_index, each.print_beside) in found:
                print_row = page_judged[each.print_beside].row
                middle = (print_row.y0 + print_row.y1) / 2 / page.height
                beside[page_index, row_index] = text, middle < 0.5
                prints.setdefault((text, middle < 0.5), []).append((page_index, middle))
    beside_letterheads = {key for key, lie_at in prints.items() if _at_one_height(lie_at, copies)}

    @cache
    def pages_in_place(text: str, place: _Place) -> set[int]:
        return {page_index for other, there in same_text[text].items() if _in_the_same_place(place, other) for page_index in there}

    def a_stamp(page_index: int, row_index: int, each: _Judged) -> bool:
        key = beside.get((page_index, row_index))
        if key in beside_letterheads:
            return True
        in_its_place = pages_in_place(_says(each, page_index + 1), _place_as_shown(each.row, pages[page_index])) - {page_index}
        beside_content = each.print_beside is not None and key is None
        enough = _STAMPED_BESIDE_CONTENT_PAGES if beside_content else _STAMPED_PAGES
        return _enough_non_copies(page_index, in_its_place, enough - 1, copies)

    return {(page_index, row_index) for page_index, row_index, each in typed if not a_stamp(page_index, row_index, each)}


def _at_one_height(prints: list[tuple[int, float]], copies: Copies) -> bool:
    """Whether the `prints`, each with its page and its middle as a share of the page's height, lie at one
    height on `_LETTERHEAD_PAGES` pages, as a letterhead does. A label on different forms seldom does."""

    def others(page_index: int, middle: float) -> set[int]:
        return {other for other, at in prints if other != page_index and abs(at - middle) < _SAME_HEIGHT}

    return any(
        _enough_non_copies(page_index, others(page_index, middle), _LETTERHEAD_PAGES - 1, copies) for page_index, middle in prints
    )


class _Along(NamedTuple):
    """Where a row starts and ends across the page or down it, and the page's size that way."""

    start: float
    end: float
    side: float


class _Place(NamedTuple):
    across: _Along
    down: _Along


def _place_as_shown(row: Row, page: PageRows) -> _Place:
    """Where a row of the text layer lies on the page as shown."""
    width, height = (page.height, page.width) if page.turn % 180 else (page.width, page.height)
    x0, y0, x1, y1 = row.shown_at or row.box
    return _Place(_Along(x0, x1, width), _Along(y0, y1, height))


def _in_the_same_place(place: _Place, other: _Place) -> bool:
    """Whether text typed on two pages lies in the same place on both: across and down the page, as far
    from the same side of it, or at the same share of it, give or take `_SAME_TYPED_PLACE`. On pages of
    one size, the two are the same. On others, some programs keep the distance and some the share."""
    return _along_alike(place.across, other.across) and _along_alike(place.down, other.down)


def _along_alike(along: _Along, other: _Along) -> bool:
    off = _SAME_TYPED_PLACE * along.side
    return (
        abs(along.start - other.start) < off
        or abs((along.side - along.end) - (other.side - other.end)) < off
        or abs((along.start + along.end) / along.side - (other.start + other.end) / other.side) / 2 < _SAME_TYPED_PLACE
    )


def _says_nothing(page: PageRows) -> bool:
    """Whether a page is left with nothing that says anything, as with only pictures, or a rule read as
    a row of dashes. A kept page still shows its image."""
    says_something = any(char.isalnum() for row in page.rows for char in row.text)
    return page.kind != "kept" and not (says_something or page.tables or page.incomplete_tables)


def _read_in_furniture(row: Row, own: list[PlacedImage], everywhere: list[PlacedImage]) -> bool:
    """Whether the row is what OCR read in page furniture found in a scan, such as initials: text
    OCR read whose middle lies in such a picture on its own page, however surely; or a row OCR is
    sure of nothing in, such as a row of dots or a stray letter, beside one (see `next_to`). Beside
    one on any page will do, should the finder have missed the initials on the row's own: on a
    sample contract it found them on seven pages and missed them on one. A text layer's rows are
    exact text, never what OCR read in the ink, and stay."""
    if not (row.pieces and all(piece.confidence is not None for piece in row.pieces)):
        return False
    middle_x, middle_y = (row.x0 + row.x1) / 2, (row.y0 + row.y1) / 2
    if any(image.x0 <= middle_x <= image.x1 and image.top <= middle_y <= image.bottom for image in own):
        return True
    return _nothing_sure(row) and any(next_to(image, row) for image in everywhere)


def _nothing_sure(row: Row) -> bool:
    """Whether OCR is sure of no letter or digit in the row it read."""
    sure = (piece.text for piece in row.pieces if piece.confidence is not None and piece.confidence >= LOW_CONFIDENCE)
    return not any(character.isalnum() for text in sure for character in text)


def _repeats(image: PlacedImage, edge: str, others: list[tuple[PlacedImage, str | None]]) -> bool:
    """Whether another page has an image of the same size in about the same place at the same edge."""

    def close(a: float, b: float, share: float = _SAME_IMAGE_SIZE) -> bool:
        return abs(a - b) <= share * max(a, b)

    def near(a: float, b: float) -> bool:
        return abs(a - b) <= _SAME_IMAGE_PLACE

    return any(
        other_edge == edge
        and close(image.x1 - image.x0, other.x1 - other.x0)
        and close(image.bottom - image.top, other.bottom - other.top)
        and near((image.x0 + image.x1) / 2, (other.x0 + other.x1) / 2)
        and near((image.top + image.bottom) / 2, (other.top + other.bottom) / 2)
        for other, other_edge in others
    )


def _furniture_key(judged: _Judged, page: PageRows, number: int) -> str | None:
    """What the row would look like if it were page furniture, or None if it cannot be.

    Furniture sits near the top or bottom edge and says something: a row of
    dashes near the edge is more likely a table cell.
    """
    edge = _edge(judged.row.y0, judged.row.y1, page)
    if edge is None or not any(char.isalnum() for char in judged.row.text):
        return None
    return f"{edge}|{_says(judged, number)}"


def _says(judged: _Judged, number: int) -> str:
    """What the row says on the PDF's page `number`, a page counter replaced by its distance from that
    number, so "หน้าที่ 2/7" on page 2 and "หน้าที่ 3/7" on page 3 match."""
    text = _plain(judged.row)
    if _numbers_a_page(judged) and (counter := _page_counter(text)):
        offset = int(counter["page"]) - number
        return f"{text[: counter.start()].strip()}|page{offset:+d}"
    return text


def _numbers_a_page(judged: _Judged) -> bool:
    """Whether the row is a page number or ends in one."""
    return not judged.is_value and bool(_page_counter(_plain(judged.row)))


def _plain(row: Row) -> str:
    """The row's text, with single spaces and none at its ends."""
    return " ".join(row.text.split())


def _page_counter(text: str) -> re.Match[str] | None:
    """The page number in a row's text, when the row is only one or ends in a page counter."""
    return _BARE_PAGE_NUMBER.fullmatch(text) or _PAGE_COUNTER.search(text)


@dataclass(frozen=True)
class _Reading:
    """How a row that OCR read near an edge would look if it were page furniture: what OCR is sure
    of in it, and its page number's distance from the PDF page number, if it has one."""

    page: int  # index of its page
    row: int  # index of the row on the page
    edge: str
    middle: float  # share of the page's height
    in_band: bool  # it starts or ends in the edge band
    text: str
    box_height: float | None  # see `Row.box_height`
    offset: int | None = None
    trailing: bool = False  # the page number is a number at the end of the row

    @property
    def has_page_counter(self) -> bool:
        """Whether its page number is sure to be one, and no number that ends a line of content."""
        return self.offset is not None and not self.trailing


def _furniture_read_alike(pages: list[PageRows], copies: Copies) -> set[tuple[int, int]]:
    """The rows on OCR pages, as (page index, row index), that are page furniture by what OCR read:
    rows near the same edge of other OCR pages, at about the same height, say alike what OCR is
    sure of in them (see `_OCR_EDGE_REACH`). So a letterhead read a little differently on each page
    matches, and a footer whose line holds junk OCR read in initials beside it. Text from the text
    layer is matched by `_furniture_key` alone, as on a text page.

    In the edge band, a row that says the same as on one other page will do. A row that is only
    alike, or further in, or with a page number found only at the end of the row, must repeat on
    `_FURTHER_IN_PAGES` pages, one of them next to its own: two lines of a body a word apart can be
    as alike as a letterhead OCR misread. Copies of one page do not count for each other (see `_copies`),
    but for a row with a page counter: a number that only ends a row can be each person's on a form.

    Furniture at another height on some page is found too, near the same edge: a row alike what
    `_ANOTHER_HEIGHT_PAGES` other pages have as furniture (see `_at_another_height`), and page
    numbers on pages in a row (see `_page_numbers_in_a_row`).
    """
    readings = [reading for index, page in enumerate(pages) if page.kind == "ocr" for reading in _readings(page, index)]
    by_edge: dict[str, list[_Reading]] = {}
    for reading in sorted(readings, key=lambda reading: reading.middle):
        by_edge.setdefault(reading.edge, []).append(reading)
    found: set[tuple[int, int]] = set()
    for edge_readings in by_edge.values():
        middles = [reading.middle for reading in edge_readings]
        for reading in edge_readings:
            near = edge_readings[bisect_left(middles, reading.middle - _SAME_HEIGHT) : bisect_right(middles, reading.middle + _SAME_HEIGHT)]
            alike = [other for other in near if other.page != reading.page and _alike(reading, other)]
            same = {other.page for other in alike if other.text == reading.text}
            pages_alike = {other.page for other in alike}
            next_to_it = pages_alike & {reading.page - 1, reading.page + 1}
            if reading.in_band and not reading.trailing and _repeats_on(reading, same, 1, copies):
                found.add((reading.page, reading.row))
            elif _repeats_on(reading, next_to_it, 1, copies) and _repeats_on(reading, pages_alike, _FURTHER_IN_PAGES - 1, copies):
                found.add((reading.page, reading.row))
    return found | _at_another_height(readings, found, copies) | _page_numbers_in_a_row(readings)


def _repeats_on(reading: _Reading, others: set[int], enough: int, copies: Copies) -> bool:
    """Whether at least `enough` of the `others` count for the reading: copies of its page do only
    for a page counter."""
    if reading.has_page_counter:
        return len(others) >= enough
    return _enough_non_copies(reading.page, others, enough, copies)


def _at_another_height(
    readings: list[_Reading], found: set[tuple[int, int]], copies: Copies
) -> set[tuple[int, int]]:
    """The rows alike what `_ANOTHER_HEIGHT_PAGES` other pages have as furniture at the same edge, at
    any height within the reach, `found` being that furniture, and set in type about as large (see
    `_SAME_ROW_SIZE`): a title in large type that later pages carry as a small header stays. A page
    number counts too: one set lower on a page goes when other pages have the same page numbers as
    furniture. Copies of one page count for each other only as in `_repeats_on`.

    The furniture is grouped by what it says, so that each row is compared with each saying once,
    and with the median height of its boxes, which one page's box read taller does not move."""
    grouped: dict[tuple[str, int | None, str], list[_Reading]] = {}
    for reading in readings:
        if (reading.page, reading.row) in found:
            grouped.setdefault((reading.edge, reading.offset, reading.text), []).append(reading)
    sayings: dict[str, list[tuple[float | None, list[_Reading]]]] = {}
    for (edge, _, _), furniture in grouped.items():
        heights = [other.box_height for other in furniture if other.box_height]
        sayings.setdefault(edge, []).append((median(heights) if heights else None, furniture))
    at_another_height: set[tuple[int, int]] = set()
    for reading in readings:
        if (reading.page, reading.row) in found:
            continue
        pages_alike = {
            other.page
            for height, furniture in sayings.get(reading.edge, [])
            if _same_type_size(reading.box_height, height) and _alike(reading, furniture[0])
            for other in furniture
            if other.page != reading.page
        }
        if _repeats_on(reading, pages_alike, _ANOTHER_HEIGHT_PAGES, copies):
            at_another_height.add((reading.page, reading.row))
    return at_another_height


def _same_type_size(height: float | None, furniture: float | None) -> bool:
    """Whether a row whose boxes are `height` tall is set in type about as large as furniture whose
    boxes are `furniture` tall, as a median (see `_SAME_ROW_SIZE`). Not when either is unknown."""
    if not (height and furniture):
        return False
    return abs(height - furniture) <= _SAME_ROW_SIZE * max(height, furniture)


def _page_numbers_in_a_row(readings: list[_Reading]) -> set[tuple[int, int]]:
    """The rows that are only a page number, at the same edge of `_PAGE_NUMBERS_IN_A_ROW` pages in
    a row or more, their numbers the same distance from the PDF's page numbers, at any height."""
    numbers: dict[tuple[str, int], dict[int, list[int]]] = {}
    for reading in readings:
        if reading.offset is not None and not reading.text and not reading.trailing:
            numbers.setdefault((reading.edge, reading.offset), {}).setdefault(reading.page, []).append(reading.row)
    found: set[tuple[int, int]] = set()
    for rows_by_page in numbers.values():
        pages = sorted(rows_by_page)
        runs = [[pages[0]]]
        for page in pages[1:]:
            if page == runs[-1][-1] + 1:
                runs[-1].append(page)
            else:
                runs.append([page])
        for run in runs:
            if len(run) >= _PAGE_NUMBERS_IN_A_ROW:
                found.update((page, row) for page in run for row in rows_by_page[page])
    return found


def _readings(page: PageRows, index: int) -> list[_Reading]:
    """Each way a row that OCR read near an edge of the page can be read as furniture: as it stands,
    and, should a number end it, with that number as its page number. A page counter, as
    `_furniture_key` finds one, is read as one only. A row that holds text from the text layer
    too is left to `_furniture_key`, which matches it exactly."""
    readings: list[_Reading] = []
    for row_index, row in enumerate(page.rows):
        top, bottom = row.y0 / page.height, row.y1 / page.height
        edge = "top" if top <= _OCR_EDGE_REACH else "bottom" if bottom >= 1 - _OCR_EDGE_REACH else None
        text = _sure_text(row)
        read = bool(row.pieces) and all(piece.confidence is not None for piece in row.pieces)
        if edge is None or not read or not any(char.isalnum() for char in text):
            continue
        reading = _Reading(
            index, row_index, edge, (top + bottom) / 2, _edge(row.y0, row.y1, page) is not None, text, row.box_height
        )
        if counter := _page_counter(text):
            readings.append(replace(reading, text=text[: counter.start()].strip(), offset=int(counter["page"]) - index))
            continue
        readings.append(reading)
        if number := _TRAILING_NUMBER.search(text):
            readings.append(
                replace(reading, text=text[: number.start()].strip(), offset=int(number["page"]) - index, trailing=True)
            )
    return readings


def _copies(pages: list[PageRows]) -> Copies:
    """Tells whether two pages, by their indexes, are copies of one page, such as a form filled in for
    each of several people or a page scanned twice: they share half the lines of either's body or more,
    as one person's answers can be longer than another's; or half of both, when one has fewer than
    `_ENOUGH_LINES`; or a third of both, each line at the same height (see `_PRINTED_LINES`).
    What repeats on copies is their content. Pages that share a line or two, as a signatory's name, are
    none. Between two OCR pages, lines OCR read alike are shared too (see `_shared_lines`): on the
    corpus's damaged scans, copies of one page had as few as 2 lines in 10 the same.

    Each pair is compared once at most. Pages that share half of both bodies are put in one group, whose
    pages are all copies of each other, so that a batch of one form is not compared pair by pair."""
    placed_lines = cache(lambda index: _body_lines(pages[index]))
    body_lines = cache(lambda index: tuple(dict.fromkeys(text for text, _ in placed_lines(index))))
    single_lines = cache(lambda index: _single_lines(placed_lines(index)))
    letters = _Letters()
    groups = list(range(len(pages)))  # the group each page is in

    @cache
    def compared(page: int, other: int) -> bool:
        if groups[page] == groups[other]:
            return True
        fewer, more = sorted((body_lines(page), body_lines(other)), key=len)
        half_of_both = max(1, (len(more) + 1) // 2)
        needed = max(1, (len(fewer) + 1) // 2) if len(fewer) >= _ENOUGH_LINES else half_of_both
        ocr = pages[page].kind == pages[other].kind == "ocr"
        shared = _shared_lines(fewer, more, needed, half_of_both, letters if ocr else None)
        if shared >= half_of_both and len(fewer) >= _ENOUGH_LINES:
            joined, left = groups[page], groups[other]
            groups[:] = [joined if group == left else group for group in groups]
        printed = max(_PRINTED_LINES, ceil(_PRINTED_SHARE * len(more)))
        return shared >= needed or _printed_alike(single_lines(page), single_lines(other), printed, letters if ocr else None)

    return lambda page, other: compared(min(page, other), max(page, other))


class _Letters:
    """The letters of the lines of one document, kept so that how many two lines have in common is counted
    fast: most lines compared are nothing alike, and `SequenceMatcher` takes hundreds of times as long to tell."""

    def __init__(self) -> None:
        self._bits: dict[tuple[str, int], int] = {}  # a bit for the first "a" of a line, one for its second, and so on
        self._lines: dict[str, int] = {}

    def may_be_alike(self, text: str, other: str) -> bool:
        """Whether the texts have enough letters in common to be alike (see `_ALIKE`), in any order."""
        in_common = (self._of(text) & self._of(other)).bit_count()
        return 2 * in_common >= _ALIKE * (len(text) + len(other))

    def _of(self, text: str) -> int:
        if text not in self._lines:
            seen: Counter[str] = Counter()
            line = 0
            for char in text:
                seen[char] += 1
                line |= 1 << self._bits.setdefault((char, seen[char]), len(self._bits))
            self._lines[text] = line
        return self._lines[text]


def _shared_lines(fewer: tuple[str, ...], more: tuple[str, ...], needed: int, wanted: int, letters: _Letters | None) -> int:
    """How many lines of `fewer` are in `more`: the same or, given the document's `letters`, as OCR may
    read one line two ways (see `_alike_texts`). Counted up to `wanted`, or until fewer than `needed`
    can be found."""
    same = set(fewer) & set(more)
    shared, left = len(same), len(fewer) - len(same)
    if letters is None:
        return shared
    for line in fewer:
        if shared >= wanted or shared + left < needed:
            break
        if line not in same:
            shared += any(letters.may_be_alike(line, other) and _alike_texts(line, other) for other in more)
            left -= 1
    return shared


def _single_lines(lines: PlacedLines) -> PlacedLines:
    """The lines long enough to be told apart (see `_ALIKE_LENGTH`) that the page says once, as a form says
    what is printed on it. A value that repeats down a long table, such as a status, can lie at the same
    height on two of its pages by chance."""
    times = Counter(text for text, _ in lines)
    return tuple((text, middle) for text, middle in lines if len(text) >= _ALIKE_LENGTH and times[text] == 1)


def _printed_alike(lines: PlacedLines, others: PlacedLines, enough: int, letters: _Letters | None) -> bool:
    """Whether at least `enough` of the `lines` have one of the `others` at the same height that
    says the same or, given the document's `letters`, is alike (see `_shared_lines`). They must lie at
    `_PRINTED_LINES` heights or more: three people can sign side by side, on one line."""

    def printed_there_too(text: str, middle: float) -> bool:
        return any(
            abs(middle - other_middle) < _SAME_HEIGHT
            and (text == other or (letters is not None and letters.may_be_alike(text, other) and _alike_texts(text, other)))
            for other, other_middle in others
        )

    if len(lines) < enough:
        return False
    found = sorted(middle for text, middle in lines if printed_there_too(text, middle))
    heights: list[float] = []
    for middle in found:
        if not heights or middle - heights[-1] >= _SAME_HEIGHT:
            heights.append(middle)
    return len(found) >= enough and len(heights) >= _PRINTED_LINES


def _enough_non_copies(page: int, others: set[int], enough: int, copies: Copies) -> bool:
    """Whether at least `enough` of the `others` are no copies of the page, and so count for it.
    Looked for from the nearest page on, and no further than it takes, as most pages are no copies."""
    if len(others) < enough:
        return False
    non_copies = (other for other in sorted(others, key=lambda other: abs(other - page)) if not copies(page, other))
    return sum(1 for _ in islice(non_copies, enough)) >= enough


def _body_lines(page: PageRows) -> PlacedLines:
    """What tells the page from others: what OCR is sure of in its rows, each at least
    `_ALIKE_LENGTH` characters long, so that a word that repeats, such as a label, is not taken for a
    copied line; and in the lines of its tables, as a form is often set in one, however short, as amounts
    are what tells the pages of a long table apart. Lines near the page's edges (see `_OCR_EDGE_REACH`)
    are left out, as a header can be set in a table too. So is a table's first row, unless it has no
    other: its column headings, which repeat on each page the table runs over. Headings two rows deep
    cannot be told from a form with a label merged down its side (found in review)."""

    def placed(rows: Iterable[Row]) -> Iterator[tuple[str, float]]:
        return (
            (_sure_text(row), (row.y0 + row.y1) / 2 / page.height)
            for row in rows
            if row.y0 / page.height > _OCR_EDGE_REACH and row.y1 / page.height < 1 - _OCR_EDGE_REACH
        )

    in_cells = (
        (_sure_text(line), line.centre / page.height)
        for table in page.tables
        for row in table.rows[1:] or table.rows
        for cell in row
        for line in cell.lines
        if _OCR_EDGE_REACH < line.centre / page.height < 1 - _OCR_EDGE_REACH
    )
    in_incomplete_tables = placed(row for table in page.incomplete_tables for row in table.rows[1:] or table.rows)
    long_rows = ((text, middle) for text, middle in placed(page.rows) if len(text) >= _ALIKE_LENGTH)
    in_tables = ((text, middle) for text, middle in (*in_cells, *in_incomplete_tables) if any(char.isalnum() for char in text))
    return (*long_rows, *in_tables)


def _sure_text(row: Row | CellLine) -> str:
    """The text of a row, or of a line in a cell, without what OCR is unsure of, such as junk read in
    initials beside a footer; all of it when OCR is sure of none."""
    sure = [piece.text for piece in row.pieces if piece.confidence is None or piece.confidence >= LOW_CONFIDENCE]
    return " ".join(" ".join(sure).split()) or " ".join(row.text.split())


def _alike(reading: _Reading, other: _Reading) -> bool:
    """Whether two readings say the same furniture (see `_OCR_EDGE_REACH`)."""
    return reading.offset == other.offset and _alike_texts(reading.text, other.text)


def _alike_texts(text: str, other: str) -> bool:
    """Whether OCR may have read the two texts from the same print (see `_ALIKE`)."""
    if text == other:
        return True
    shorter, longer = sorted((len(text), len(other)))
    if shorter < _ALIKE_LENGTH or 2 * shorter < _ALIKE * (shorter + longer):  # too short, or too unlike in length
        return False
    if _DIGIT.sub("", text) == _DIGIT.sub("", other):
        return False
    matcher = SequenceMatcher(None, text, other, autojunk=False)
    return matcher.real_quick_ratio() >= _ALIKE and matcher.quick_ratio() >= _ALIKE and matcher.ratio() >= _ALIKE


def _is_page_number(row: Row) -> bool:
    """A row that says nothing but a page number, with a word for "page" or without."""
    return _is_counter_only(row) or bool(_BARE_PAGE_NUMBER.fullmatch(_plain(row)))


def _is_counter_only(row: Row) -> bool:
    """A row that says nothing but "หน้าที่ x/y" or "Page x of y"."""
    counter = _PAGE_COUNTER.search(row.text.strip())
    return bool(counter and counter.start() == 0)


def _usual_line_gap(pages: list[PageRows]) -> float:
    """The usual space between one row and the next, across the whole document.

    Most rows sit inside multi-line paragraphs, so the median is the line
    spacing, whether the document is set single, 1.5 or double spaced.
    """
    gaps = sorted(
        row.y0 - previous.y1
        for page in pages
        for previous, row in zip(page.rows, page.rows[1:])
        if abs(row.size - previous.size) <= _SIZE_STEP and 0 <= row.y0 - previous.y1 < 2 * row.size
    )
    return gaps[len(gaps) // 2] if gaps else 0.0


def _group_rows(page: PageRows, line_gap: float) -> list[list[Row]]:
    """Group the rows of one page into paragraphs and list items, in reading order."""
    rows = [row for row in page.rows if row.text.strip()]
    # Where full lines end, assuming the side margins match.
    right_edge = page.width - min((row.x0 for row in rows if not row.stands_apart), default=0.0)
    groups: list[list[Row]] = []
    waiting: list[list[Row]] = []  # rows that stand apart, until the paragraph they lie beside ends
    for row in rows:
        if row.stands_apart:
            waiting.append([row])
            continue
        # A paragraph never runs across a table that starts between two of its rows, under them;
        # beside a table in the next column, it carries on.
        table_between = bool(groups) and any(
            groups[-1][-1].y0 < table.top <= row.y0 and _across(table, row) for table in page.tables
        )
        if groups and not table_between and _continues(groups[-1], row, page, right_edge, line_gap):
            groups[-1].append(row)
        else:
            groups += [*waiting, [row]]
            waiting = []
    return groups + waiting


def _continues(group: list[Row], row: Row, page: PageRows, right_edge: float, line_gap: float) -> bool:
    """Whether the row carries on the paragraph or list item that the group holds so far."""
    previous = group[-1]
    in_list_item = _starts_list_item(group[0].text)
    same_size = abs(row.size - previous.size) <= _SIZE_STEP
    close_below = row.y0 - previous.y1 <= min(line_gap, _LINE_GAP_CAP * row.size) + _PARAGRAPH_GAP * row.size
    # A first-line indent: the row starts at least one character width further right.
    # Centred lines start wherever their length puts them, so they are not indents,
    # and a list item's later lines may sit under a hanging indent.
    indented = (
        row.x0 - previous.x0 > row.size
        and not (_centred(previous, page) and _centred(row, page))
        and not (in_list_item and row.x0 > group[0].x0)
    )
    # A row set out in columns is a line of its own, like a row of a table.
    in_columns = previous.in_columns or row.in_columns
    return (
        same_size
        and close_below
        and not indented
        and not in_columns
        and not row.starts_block
        and not _starts_new_item(row, previous, in_list_item, right_edge)
    )


def _starts_new_item(row: Row, previous: Row, in_list_item: bool, right_edge: float) -> bool:
    """A bullet always starts an item. Outside an item, a number starts one after a line that
    stops short; after a full line it is just a wrapped sentence, as in "2.5 ล้านบาท". Contract
    clauses often end on a full line, justified, so within an item a number starts the next one
    all the same. After a word that refers to it, as in "ตามข้อ", on a line the number's first
    word would not have fitted on, it is the reference's number, even within an item: a short
    heading such as "ภาคผนวก" is followed by its list."""
    if _BULLET_ITEM.match(row.text):
        return True
    if not _NUMBERED_ITEM.match(row.text):
        return False
    if _REFERENCE_AT_END.search(previous.text) and previous.x1 + first_word_width(row) > right_edge:
        return False
    stops_short = previous.x1 < right_edge - 2 * row.size
    return in_list_item or stops_short


def _centred(row: Row, page: PageRows) -> bool:
    return abs((row.x0 + row.x1) / 2 - page.width / 2) <= row.size


def _starts_list_item(text: str) -> bool:
    return bool(_NUMBERED_ITEM.match(text) or _BULLET_ITEM.match(text))


def with_marker_spaced(text: str) -> str:
    """The text a row starts with as OCR read it, with the space put back after a list marker read
    joined to the word after it, so that the row is a list item as on a text page."""
    marker = _JOINED_MARKER.match(text)
    return f"{text[: marker.end()]} {text[marker.end() :]}" if marker else text


def with_bullet(text: str) -> str:
    """The text a row starts with as OCR read it, where the image shows a list marker set a space
    from the word: with a bullet put back where OCR lost it, and the space after one it read joined
    to a word, such as an English one, so that the row starts a list item. As it is when it starts
    a list item already."""
    if _starts_list_item(text):
        return text
    text = text.lstrip()
    joined = _LEADING_BULLET.match(text)
    return f"{text[: joined.end()]} {text[joined.end() :]}" if joined else f"• {text}"


def _body_size(pages: list[PageRows]) -> float:
    """The font size that most of the text is set in."""
    sizes = Counter[float]()
    for page in pages:
        for row in page.rows:
            sizes[row.size] += len(row.text.strip())
    return sizes.most_common(1)[0][0] if sizes else 0.0


def _block(
    group: list[Row], levels: dict[float, int], misread_abbreviations: Set[str]
) -> tuple[Block, Set[PlacedMark]]:
    """The block the group's rows make, and the marks that show on its text.

    A heading when short and larger than the body; a list item when it starts with a
    number, letter or bullet; a heading again when short and all bold. A row set out in
    columns is a table row, never a list item or bold heading. Bold headings sit one
    level below the size-based ones."""
    text = repair(join_lines([row.text for row in group]))
    short = len(group) <= _HEADING_MAX_ROWS
    heading: int | None = None
    if short and group[0].size in levels:
        heading = levels[group[0].size]
    elif _starts_list_item(text) and not _print_in_columns(group[0]):
        item = _BULLET_ITEM.sub("", text)
        uncertain = _uncertain(item, group, misread_abbreviations)
        marks, shown = _marks(item, group, left_out=len(text) - len(item))
        return ListItem(item, bulleted=bool(_BULLET_ITEM.match(text)), uncertain=uncertain, marks=marks), shown
    elif short and all(row.bold and not row.in_columns for row in group):
        heading = max(levels.values(), default=0) + 1
    marks, shown = _marks(text, group)
    if heading is not None:
        return Heading(level=min(heading, DEEPEST_HEADING), text=text, marks=marks), shown
    return Paragraph(text, _uncertain(text, group, misread_abbreviations), marks), shown


def _print_in_columns(row: Row) -> bool:
    """Whether the row is set out in columns by more than text typed far along its line, as a remark is
    typed beside a clause."""
    if 0 < len(row.printed) < len(row.joined_from):
        return any(printed.in_columns for printed in row.printed)
    return row.in_columns


def _marks(text: str, lines: Sequence[Row | CellLine], left_out: int = 0) -> tuple[tuple[Mark, ...], Set[PlacedMark]]:
    """The marked passages in the text of a block, or of an item in a table's cell, made of the
    printed lines, and the marks they come from (see `marks_in_block`)."""
    if not any(line.marks for line in lines):
        return (), frozenset()
    found = marks_in_block(text, [(line.text, line.marks) for line in lines], left_out)
    return tuple(Mark(mark.kind, *span) for mark, spans in found.items() for span in spans), found.keys()


def _uncertain(text: str, group: list[Row], misread_abbreviations: Set[str]) -> tuple[Span, ...]:
    """The uncertain text of a block made of the group's rows. Only text that OCR read can be uncertain."""
    if not any(row.pieces for row in group):
        return ()
    return uncertain_spans(text, [piece for row in group for piece in _pieces(row)], misread_abbreviations)


def _pieces(row: Row) -> tuple[Piece, ...]:
    return row.pieces or (Piece(row.text),)
