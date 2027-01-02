"""OCR pages: the OCR engine interface, the converter's second seam, and turning what
an engine reads into rows that page layout treats like rows of a text layer."""

import math
import re
import unicodedata
from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from itertools import groupby
from os.path import commonprefix
from statistics import median
from typing import Literal, NamedTuple, Protocol

import cv2
import numpy as np
import pymupdf

from pdf_to_doc.check_boxes import EMPTY, TICKED, CheckBox, check_boxes
from pdf_to_doc.columns import on_one_baseline, on_the_line_of, printed_lines, reading_parts
from pdf_to_doc.filled_cells import filled_cells
from pdf_to_doc.grids import Grid, GridCell, PartRules, Rules, across_a_lost_rule, ruled_tables, through, through_a_rule
from pdf_to_doc.layout import (
    COLUMN_GAP,
    SIGNATURE_LINE,
    Box,
    CellLine,
    PageRows,
    PlacedImage,
    PlacedIncompleteTable,
    PlacedTable,
    RawCell,
    Row,
    beside_a_row_to_sign_on,
    join_on_baselines,
    on_one_line,
    set_among,
    stands_in,
    turned_box,
    turned_point,
    turned_to_read,
    under_print,
    with_bullet,
    with_marker_spaced,
)
from pdf_to_doc.markers import lost_marker
from pdf_to_doc.marks import MarkedStretch, PlacedMark, Point
from pdf_to_doc.pictures import FoundPicture, PictureFinder, a_picture, ink_marks, ring_in_colour
from pdf_to_doc.row_labels import with_row_labels
from pdf_to_doc.thai import UPPER_MARK
from pdf_to_doc.typed_text import Covered, PrintLeft, covered, on_the_line
from pdf_to_doc.uncertain import LOW_CONFIDENCE, Piece
from pdf_to_doc.word_places import BOX_HEIGHT_PER_FONT_SIZE, LinePlace, estimated_place, marked_words
from pdf_to_doc.words import unknown_words, word_starts

Language = Literal["th", "en"]
LANGUAGES: tuple[Language, ...] = ("th", "en")
# Pages are rendered at this resolution; the detector scales its own input down.
DPI = 300
# A page rendered from the PDF is crisp, unlike a scan. PaddleOCR's detector shrinks a
# page to 1280 pixels on its longest side, about a third of a 300-dpi A4 page, without
# smoothing it first; the thin strokes where upper marks join a line then break up, the
# line scores under the detector's threshold, and is dropped. Blurred first by this much,
# in pixels, every line of such pages was read; 1.0 still lost lines, and 2.0 lost them
# again on pages with tables.
_SOFTENING = 1.5
# A detector's box also reaches about this share of the font size past each end of its text:
# PaddleOCR's boxes in the synthetic scans' table cells reached 3 to 7 points past text 16 points tall.
_BOX_PADDING = 0.3
# A rule more than this many font sizes inside both ends of a box runs through its text, not its
# padding or its marks. PaddleOCR's boxes reached 0.44 of the font size past text in the synthetic
# scans' cells; on the real samples, one reached 0.53 past the rule beside its text, in small
# print, and two boxes of lines whose upper marks stack high, in tight rows, 0.58 and 0.62 over
# the rule above them. The one box there that held the text of two cells reached 2.9 font sizes
# past the rule on its shorter side.
_THROUGH_A_RULE = 1.0
# A box less tall than this share of the page's usual box can be a copy of a line's marks, boxed
# apart from the line (see `_without_stray_marks`). On the synthetic table pages, such copies were
# 0.45 of the usual box at most.
_STRAY_MARKS = 0.5
# Where such a copy lies along its line is judged by its share of the line's characters, give or
# take this many: marks take no room, so that share is off by a mark or two, and every copy on the
# synthetic table pages lay within 3 characters of an upper vowel or tone mark of its line's.
_MARKS_NEAR = 3
_UPPER_MARK = re.compile(UPPER_MARK)
# A row of a text layer is about this many times as tall as its font size.
_ROW_HEIGHT_PER_FONT_SIZE = 1.2
# A box at least this many times as tall as wide runs down the page; a single
# upright digit reaches 1.5. A page is sideways when such boxes hold this share of
# its text's area: sideways pages held 0.79 or more, on the samples and synthetic
# ones alike, and synthetic upright ones 0.12 at most, a table with sideways column
# headers among them. No upright page of the samples was taken for sideways.
_TALL = 2.0
_SIDEWAYS = 0.5
# Which way a sideways page reads is told by how sure the engine is of its largest
# tall box, read as it was and read turned a quarter turn: a line read upright has
# the engine's confidence, upside down it has not. On the samples' sideways pages
# the two differed by 0.22 or more, on synthetic ones by 0.29 or more, and the
# reading taken for upright was 0.90 sure or more.
_CLEARLY_BETTER = 0.15
_READ_UPRIGHT = 0.8
# A page the engine reads less surely than that may be upside down, if it read this many
# characters or more: it is read again turned round, and taken that way when that reads
# clearly better, and surely, as above. Read upside down, pages of synthetic scans, damaged
# scans and the samples' scans read 0.42 to 0.75 sure, per character, and turned round 0.91
# or more; the samples' upright scans read 0.87 or more, the damaged ones 0.96. The shortest
# page read upside down held 26 characters.
_UPSIDE_DOWN_CHARACTERS = 20
# A box this many times as tall as wide, with this many characters, may be sideways text, for which the
# page is read again, turned: PaddleOCR turns every such box before reading it. Characters are counted
# as `_letters` does. 7 of the samples' upright OCR pages showed one.
TURNED_BY_THE_ENGINE = 1.5
_SIDEWAYS_CHARACTERS = 2
# A line across the turned page, or such a box read surely, is taken for sideways text when it is read
# this surely, holds this many characters, as upright ones up to two can stand taller than wide, and
# this many for each time it is as long as its box is tall. On the samples' upright pages, all read
# turned both ways, 18 lines of sideways text were read 0.88 sure or more, with 2.5 characters or more
# to that length. Two numbers printed upright, one over the other, were read as one line, 0.86 sure,
# with 0.9; other junk of three characters or more, 0.73 sure at most.
_SURE_SIDEWAYS = LOW_CONFIDENCE
_SIDEWAYS_LINE_CHARACTERS = 3
_CHARACTERS_ALONG = 1.5
# Such a line and a box of the first reading are the same text when they share this much of the smaller one.
_SAME_TEXT = 0.5
# How sure a check box found in the image is: as sure as can be, or unsure, below the confidence
# under which a box's text is uncertain (`uncertain.LOW_CONFIDENCE`), so that it is marked.
_SURE_CHECK_BOX = 1.0
_UNSURE_CHECK_BOX = LOW_CONFIDENCE / 2
# How sure print is that may hold text typed over it: unsure, likewise.
_UNSURE_PRINT = LOW_CONFIDENCE / 2
# How alike, as `difflib` tells it, what the engine read under a text-layer row and the row are, when that is
# a reading of the row, whose font may report many letters wrongly, and not print that it was typed over.
_A_READING_OF_IT = 0.6
# The engine's reading of a check box: a box of text lying this share or more on a check box. When
# it reads a tick, as PaddleOCR read some as "V" or "√", it gives way to the check box; when it
# reads a digit or a letter, the square is a box a character is written in, and no check box.
_ON_A_CHECK_BOX = 0.5
_TICK_READINGS = frozenset("VvXx×√✓✔/口ロ□")
# The engine's box is cut around a check box it took in at a word's start no more than this many
# characters from where the check box lies: the box itself stands where a character or two would.
_CUT_REACH = 3
# A mark of ink lies in a picture already found when this share of its box or more does:
# half, as a lost line's boxes are counted (see `paddle._INSIDE_A_LOST_LINE`). Not measured: on the
# samples, no mark lay in a picture a placeholder stood for (ticket 03).
_IN_A_PICTURE = 0.5
# Black ink within this share of the font size of a box the engine read surely is the print it read: a
# box's edge cuts close to its strokes. Tried on the samples, as `pictures._DARK` was.
_PRINT_PADDING = 0.3
# Strokes of black ink up to this share of the font size apart are one mark: the boxes of print cut a
# black signature that runs over its row into pieces, half a font size apart on the synthetic signing
# page. Not measured on the samples.
_BLACK_JOIN = 1.0


@dataclass(frozen=True)
class PageImage:
    """A rendered page, or part of one: 8-bit RGB samples, row by row."""

    width: int
    height: int
    dpi: float
    samples: bytes
    turn: int = 0  # degrees it was turned clockwise from the page as shown: 0, 90, 180 or 270


@dataclass(frozen=True)
class TextBox:
    """Text an engine read, the box around it (x0, y0, x1, y1) in image pixels, and how sure it is (0 to 1)."""

    text: str
    box: Box
    confidence: float
    # Where each character lies on the image as it was given, though the engine straightened the box;
    # None from an engine that does not tell, and the places are then estimated from the box.
    place: LinePlace | None = None
    # Where marked passages lie on the text. The converter finds them, and an engine leaves them out.
    marks: tuple[MarkedStretch, ...] = ()
    # What is left of a box after text typed over it was cut out, from where that text ends: it starts no
    # printed line. The converter cuts boxes, and an engine leaves this out too.
    after_typed: bool = False


class OcrEngine(Protocol):
    """Reads the text on a page image, or on part of one, in the given languages."""

    name: str  # shown in the conversion summary

    def read(self, image: PageImage, languages: tuple[Language, ...]) -> tuple[TextBox, ...]: ...


def render(page: pymupdf.Page) -> PageImage:
    zoom = DPI / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False)
    return PageImage(pix.width, pix.height, DPI, pix.samples)


def softened(image: PageImage) -> PageImage:
    """The image blurred a little, as a scan is: for a page rendered from the PDF, which is crisp."""
    return _image(cv2.GaussianBlur(_pixels(image), (0, 0), _SOFTENING), image.dpi, image.turn)


def read_page(engine: OcrEngine, image: PageImage, text_layer: PageRows, finder: PictureFinder | None = None) -> PageRows:
    """The page's rows, read by the engine; a sideways page is turned upright and read again,
    and so is an upside-down one (see `_read_upright`). An upright page that shows sideways text is
    read again for it (see `_with_sideways_text`). On a scan, the finder finds the pictures in the
    image as it was read, upright."""
    boxes = engine.read(image, LANGUAGES)
    turn = _sideways_turn(engine, image, boxes)
    if turn:
        image = _turned(image, turn)
        boxes = engine.read(image, LANGUAGES)
    image, boxes = _read_upright(engine, image, boxes)
    if not turn:
        boxes = _with_sideways_text(engine, image, boxes)
    found = finder.find(image) if finder else ()
    return _ocr_page(boxes, image, text_layer, found, find_ink=finder is not None)


def _ink(image: PageImage, boxes: tuple[TextBox, ...], size: float, scale: float, held: list[Box]) -> tuple[FoundPicture, ...]:
    """The marks of ink on the image outside what the engine read surely (see `pictures.ink_marks`),
    the page's font size `size` points and its image's pixels `scale` points apart, as pictures found
    in coloured or black ink. Ink in a picture `held`, which a placeholder stands for, adds nothing."""
    pad = _PRINT_PADDING * size / scale
    printed = [
        (box.box[0] - pad, box.box[1] - pad, box.box[2] + pad, box.box[3] + pad)
        for box in boxes
        if box.text.strip() and box.confidence >= LOW_CONFIDENCE
    ]
    return tuple(
        FoundPicture(mark.box, "coloured ink" if mark.coloured else "black ink")
        for mark in ink_marks(_pixels(image), image.dpi, printed, _BLACK_JOIN * size / scale)
        if not any(_overlap(mark.box, box) >= _IN_A_PICTURE * _box_area(mark.box) for box in held)
    )


def _coloured(found: FoundPicture) -> bool:
    return found.label == "coloured ink"


def _signs_a_row(found: FoundPicture, picture: PlacedImage, rows: tuple[Row, ...]) -> bool:
    """Whether ink `found` lies beside one of the `rows` that is a row to sign on, where it lies on the
    page, by page layout's own test (see `layout.beside_a_row_to_sign_on`). Page layout trusts that
    judgement, so the rows are its rows, once joined as it joins them, and the rows in tables' cells.
    Black ink must also begin above the row's foot, so that a name printed in brackets on the row below
    is never taken. Coloured ink is no print, and a stamp pressed just under its row, as in ticket 03's
    test, is still one: a choice made in building ticket 47, where the samples' signatures all began
    above their rows."""
    return any(beside_a_row_to_sign_on(picture, row) and (_coloured(found) or picture.top < row.y1) for row in rows)


def _box_area(box: Box) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])


def _without_junk(boxes: tuple[TextBox, ...], pictures: list[Box]) -> tuple[TextBox, ...]:
    """The boxes without what the engine read unsurely in the pictures: junk read in their ink. The
    label of a row to sign on is print, though a signature over it makes it read unsurely: it stays,
    or its row would go with it (seen on a sample, ticket 04)."""
    return tuple(
        box
        for box in boxes
        if box.confidence >= LOW_CONFIDENCE
        or SIGNATURE_LINE.search(box.text)
        or not any(_centred_in(box, area) for area in pictures)
    )


class _LaidOut(NamedTuple):
    """An OCR page's rows and tables, and the font size of its rows, in points."""

    rows: tuple[Row, ...]
    tables: tuple[PlacedTable, ...]
    incomplete_tables: tuple[PlacedIncompleteTable, ...]
    size: float
    # The printed lines in tables' cells, whole tables' and incomplete ones', as rows: not page layout's
    # rows, but a signing block set in a table has its rows to sign on there.
    in_tables: tuple[Row, ...] = ()


def _read_upright(engine: OcrEngine, image: PageImage, boxes: tuple[TextBox, ...]) -> tuple[PageImage, tuple[TextBox, ...]]:
    """The image and what the engine read on it, turned round and read again when the page
    may be upside down and reads clearly better, and surely, that way. A page read unsurely
    may be upside down; one read surely, or with little text on it, is taken as it is. So is
    one whose text still runs down the page, which `_sideways_turn` left as it is: turned
    round, the engine would read its tall boxes surely, but in the wrong order, unmarked."""
    as_read = _confidence(boxes)
    if (
        as_read >= _READ_UPRIGHT
        or sum(len(box.text.strip()) for box in boxes) < _UPSIDE_DOWN_CHARACTERS
        or _runs_down(boxes)
    ):
        return image, boxes
    turned = _turned(image, 180)
    turned_boxes = engine.read(turned, LANGUAGES)
    if _clearly_better(_confidence(turned_boxes), as_read):
        return turned, turned_boxes
    return image, boxes


@dataclass(frozen=True)
class _SidewaysBox(TextBox):
    """A line of sideways text on an upright page, its box as it lies there."""

    turn: int = field(kw_only=True)  # how far a reader turns the page clockwise to read it: 90 or 270
    missed: bool = field(default=False, kw_only=True)  # the first reading of the page had nothing where it lies


def _with_sideways_text(engine: OcrEngine, image: PageImage, boxes: tuple[TextBox, ...]) -> tuple[TextBox, ...]:
    """What the engine read on an upright page, with its sideways text read right.

    Tall boxes show such text. The engine has turned them one way itself to read them (see
    `_sideways_turn`): text it read surely runs down the page, and any other may run up it. The whole
    page is read again, turned the way such text reads, as that also finds lines the first reading
    missed; both ways when it shows both. Of a turned reading, only the lines it read surely are
    taken, where the first reading had nothing, or read what it had there clearly less surely. Text
    read surely at first stays as it is, but its lines are ordered as they are read; unless it is as
    short as upright characters in a tall box can be, which are left as they are.
    A page whose text mostly runs down it is a sideways page, left as `_sideways_turn` left it."""
    if _runs_down(boxes):
        return boxes
    tall = [
        box for box in boxes if _height(box) >= TURNED_BY_THE_ENGINE * _width(box) and _letters(box) >= _SIDEWAYS_CHARACTERS
    ]
    read_surely = [box for box in tall if box.confidence >= _SURE_SIDEWAYS]
    turns = [turn for turn, shown in ((90, len(read_surely) < len(tall)), (270, bool(read_surely))) if shown]
    runs_down = [box for box in read_surely if _surely_sideways(box)]
    boxes = tuple(_sideways(box, 270) if any(box is other for other in runs_down) else box for box in boxes)
    for turn in turns:
        boxes = _with_lines_read_turned(boxes, _sideways_lines(engine, image, turn))
    return boxes


def _sideways(box: TextBox, turn: int) -> _SidewaysBox:
    return _SidewaysBox(box.text, box.box, box.confidence, box.place, box.marks, turn=turn)


def _sideways_lines(engine: OcrEngine, image: PageImage, turn: int) -> list[_SidewaysBox]:
    """The lines the engine reads across the page once it is turned `turn` degrees clockwise, surely or
    not, where they lie on the page before it is turned."""
    turned = _turned(image, turn)
    back = 360 - turn, turned.width, turned.height
    return [
        _sideways(
            replace(
                box,
                box=turned_box(box.box, *back),
                place=box.place and box.place.moved(lambda point: turned_point(point, *back)),
            ),
            turn,
        )
        for box in engine.read(turned, LANGUAGES)
        if box.text.strip() and _width(box) > _height(box)
    ]


def _surely_sideways(line: TextBox) -> bool:
    """Whether a tall box, or a line read across the turned page, is sideways text, read surely, and
    not upright characters that stand one over another."""
    letters = _letters(line)
    enough = letters >= _SIDEWAYS_LINE_CHARACTERS and letters * _width(line) >= _CHARACTERS_ALONG * _height(line)
    return line.confidence >= _SURE_SIDEWAYS and enough


def _with_lines_read_turned(boxes: tuple[TextBox, ...], lines: list[_SidewaysBox]) -> tuple[TextBox, ...]:
    """The boxes with the lines of a turned reading that are surely sideways text, and that they lack or
    read clearly less surely. A box gives way to the lines taken that lie over most of it, unless
    another line lies on it that is not taken: its text would then be lost with nothing to show it."""

    def on(box: TextBox) -> list[_SidewaysBox]:
        return [line for line in lines if _overlap(box.box, line.box) >= _SAME_TEXT * min(_area(box), _area(line))]

    first = [(box, on(box)) for box in boxes]
    taken = {}
    for number, line in enumerate(lines):
        there = [box for box, over in first if any(line is other for other in over)]
        if _surely_sideways(line) and all(_clearly_better(line.confidence, box.confidence) for box in there):
            taken[number] = replace(line, missed=not there)

    def part_of_one_taken(line: _SidewaysBox) -> bool:
        """Whether it lies on a line that is taken, as a tone mark boxed apart from its line does."""
        return any(_overlap(line.box, other.box) >= _SAME_TEXT * _area(line) for other in taken.values())

    left_out = [line for number, line in enumerate(lines) if number not in taken and not part_of_one_taken(line)]

    def gives_way(box: TextBox, over: list[_SidewaysBox]) -> bool:
        return sum(_overlap(box.box, line.box) for line in taken.values()) >= _SAME_TEXT * _area(box) and not any(
            line is other for line in over for other in left_out
        )

    kept = [box for box, over in first if not gives_way(box, over)]
    return (*kept, *taken.values()) if taken else boxes


def _letters(box: TextBox) -> int:
    """How many characters the box's text holds, without spaces, tone marks and vowels below. Vowels above
    count, as Unicode gives them no combining class: the thresholds were measured with this count."""
    return sum(not character.isspace() and not unicodedata.combining(character) for character in box.text)


def _clearly_better(reading: float, other: float) -> bool:
    """Whether a reading this sure, per character, reads clearly better than the other, and surely."""
    return reading >= _READ_UPRIGHT and reading - other >= _CLEARLY_BETTER


def _turned(image: PageImage, turn: int) -> PageImage:
    """The image turned `turn` degrees clockwise: 90, 180 or 270."""
    return _image(np.rot90(_pixels(image), k=-turn // 90), image.dpi, (image.turn + turn) % 360)


def _sideways_turn(engine: OcrEngine, image: PageImage, boxes: tuple[TextBox, ...]) -> int:
    """How far to turn the page clockwise to read it: 90 or 270 when its text runs
    down the page and the way it reads is clear, and otherwise 0, as for a page that
    reads as it is.

    The engine has read the largest tall box once; it is read again turned a quarter
    turn clockwise. When that reads clearly better, and surely, the page turns that
    way. When the first reading was clearly better, and sure, the engine had turned
    the box the other way itself, as PaddleOCR turns every box at least one and a
    half times as tall as wide counter-clockwise before reading it, and the page turns
    270. An engine that does not would never turn a page 270, rather than turn one
    wrongly. Reading the box turned that way too would cost more: a crop takes a tenth
    to a quarter of the time a page does.
    """
    if not _runs_down(boxes):
        return 0
    largest = max(_tall(boxes), key=_area)
    as_read = _confidence((largest,))
    clockwise = _confidence(engine.read(_turned(_crop(image, largest), 90), LANGUAGES))
    if _clearly_better(clockwise, as_read):
        return 90
    if _clearly_better(as_read, clockwise):
        return 270
    return 0


def _runs_down(boxes: tuple[TextBox, ...]) -> bool:
    """Whether the text runs down the page: its tall boxes hold most of its area."""
    tall = _tall(boxes)
    return bool(tall) and sum(map(_area, tall)) >= _SIDEWAYS * sum(map(_area, (box for box in boxes if box.text.strip())))


def _tall(boxes: tuple[TextBox, ...]) -> list[TextBox]:
    """The boxes with text that run down the page."""
    return [box for box in boxes if box.text.strip() and _height(box) >= _TALL * _width(box)]


def _crop(image: PageImage, box: TextBox) -> PageImage:
    """The part of the image around a box, with a margin of the page around it."""
    x0, y0, x1, y1 = box.box
    margin = min(x1 - x0, y1 - y0) / 2
    left, top = max(0, int(x0 - margin)), max(0, int(y0 - margin))
    right, bottom = min(image.width, int(x1 + margin) + 1), min(image.height, int(y1 + margin) + 1)
    return _image(_pixels(image)[top:bottom, left:right], image.dpi, image.turn)


def _pixels(image: PageImage) -> np.ndarray:
    return np.frombuffer(image.samples, dtype=np.uint8).reshape(image.height, image.width, 3)


def _image(pixels: np.ndarray, dpi: float, turn: int) -> PageImage:
    pixels = np.ascontiguousarray(pixels)
    return PageImage(pixels.shape[1], pixels.shape[0], dpi, pixels.tobytes(), turn)


def _confidence(boxes: tuple[TextBox, ...]) -> float:
    """How sure the engine is of what it read, per character; 0 when it read nothing.
    A crop catches bits of the lines beside it, which count for little."""
    read = [(len(box.text.strip()), box.confidence) for box in boxes if box.text.strip()]
    characters = sum(length for length, _ in read)
    return sum(length * confidence for length, confidence in read) / characters if characters else 0.0


def _ocr_page(
    boxes: tuple[TextBox, ...],
    image: PageImage,
    text_layer: PageRows,
    found: tuple[FoundPicture, ...] = (),
    find_ink: bool = False,
) -> PageRows:
    """The page's rows, in PDF points: the text layer's rows, and what the engine read elsewhere.

    Typed text over a scan, and a header stamped there, is taken from the text layer, which
    holds it exactly. What the engine read under it is dropped, while the print beside it stays
    (see `_without_typed`), with the typed text in its place on the same line (see
    `_lines_with_typed`); unless the engine's reading of a row holds fewer words outside the
    word list, as when the row's font reports some letters wrongly. Each row the engine read gets
    the geometry of a text-layer row: the page's font size, estimated from the usual box height,
    and a height in proportion to it.

    On an image turned to read a sideways page, the rows lie on the page turned the
    same way. The text layer was written on the page as shown: its rows are compared
    with the boxes where they lie on the turned image, but each keeps its share of the
    page's height and width, so a header still opens the page at its top edge.

    A page set in columns gives each column's rows in turn, top to bottom (see
    `_reading_parts`); a text-layer row goes with the column it lies in.

    A ruled table on the image (see `grids`) takes the boxes whose centres lie in its
    cells, and the text-layer rows too, such as a note typed in a cell of a scanned table;
    the boxes and rows outside every cell are the page's rows. Copies of a line's upper marks,
    boxed apart from it, are dropped (see `_without_stray_marks`), a cell's apart from the
    rest, so that none is taken across a rule. A grid none of whose cells holds text is no table.

    A table whose text cannot be placed in its cells with certainty is an incomplete table of its
    printed lines: a grid with a box that runs through one of its rules (see `through_a_rule`), with
    a cell that could be two whose rule the scan lost (see `across_a_lost_rule`), or with text within it
    that no cell holds, as where a scan lost part of a rule; and rules that make no whole grid, with the
    rows set out under them (see `_part_ruled`).

    The pictures `found` in a scan's image are pictures on the page (see `_scan_picture`). What the
    engine read in one unsurely is junk read in its ink, and is dropped; what it read surely there,
    such as a signer's name printed under a signature, stays. With `find_ink`, marks of ink beside a
    row to sign on are pictures too (see `_ink`), judged beside the very rows page layout gets, unless
    they lie in a picture found that a placeholder stands for: not in one found behind the text, as a
    layout model took a sample's whole signature block, rows of print and all, for one image. Such ink
    is pen strokes, and a placeholder stands for it however many rows lie over it (see
    `layout.stands_in`). Junk read in coloured ink is dropped as in a picture found, and the rows are
    set out again without it; but not where enough rows lie over the ink for a picture to be the page
    behind them: those rows are print, sure or not. Black ink looks the same as print, and most ink
    OCR leaves unread is print, so none of its text is dropped.
    """
    width, height = (text_layer.height, text_layer.width) if image.turn % 180 else (text_layer.width, text_layer.height)
    scale = width / image.width
    # Where each text-layer row lies on the image; and each stretch of them, which typed text is taken by.
    on_image = [_turned_row(row, image.turn, text_layer) for row in text_layer.rows]
    typed = [
        _LayerRow.of(stretch, _turned_row(stretch, image.turn, text_layer), scale, whole=row, turn=image.turn)
        for row in text_layer.rows
        for stretch in row.stretches or (row,)
    ]

    def on_the_page(pictures: tuple[FoundPicture, ...]) -> list[tuple[FoundPicture, PlacedImage]]:
        """Each picture big enough to be one, and where it lies on the page."""
        pictures = tuple(picture for picture in pictures if a_picture(*_sides(picture.box, scale)))
        return [(picture, _scan_picture(picture, image, scale)) for picture in pictures]

    def laid_out(boxes: tuple[TextBox, ...]) -> _LaidOut:
        """The page's rows and tables, set out from what the engine read, and the font size they take."""
        layer_rows = [row for row in typed if not _reads_better(boxes, row)]
        texts = _without_typed([box for box in boxes if box.text.strip()], layer_rows)
        unit = median(map(_line_height, texts)) if texts else 0.0
        texts = _with_check_boxes(texts, check_boxes(_pixels(image), unit) if texts else [])
        texts = [_with_marks(box, image, scale, text_layer.marks) for box in texts]
        reach = _THROUGH_A_RULE * unit / BOX_HEIGHT_PER_FONT_SIZE
        pixels = _pixels(image)
        rules = ruled_tables(pixels, unit, [box.box for box in [*texts, *layer_rows]], reach) if texts else Rules(pixels[..., 0])
        in_cells, outside = _in_cells([*texts, *layer_rows], rules.grids)
        # A cell's boxes are looked at apart from the rest, so no copy is taken across a rule.
        in_cells = {cell: _without_stray_marks(boxes_in_cell, unit) for cell, boxes_in_cell in in_cells.items()}
        outside = tuple(_without_stray_marks(outside, unit))
        whole: list[Grid] = []
        incomplete: list[list[TextBox]] = []
        incomplete_areas: list[Box] = []
        # Rules round no text, such as the printed dots of a watermark, make no table.
        for grid in (grid for grid in rules.grids if any(in_cells.get(cell) for cell in grid.cells)):
            stray = [box for box in outside if _centred_in(box, grid.box)]
            held = [(cell, [box.box for box in in_cells.get(cell, [])]) for cell in grid.cells]
            if (
                stray
                or any(through_a_rule(box, cell.box, reach) for cell, boxes_in_cell in held for box in boxes_in_cell)
                or any(across_a_lost_rule(grid, cell, boxes_in_cell, reach) for cell, boxes_in_cell in held)
            ):
                outside = _without(outside, stray)
                incomplete.append([*(box for cell in grid.cells for box in in_cells.pop(cell, [])), *stray])
                incomplete_areas.append(grid.box)
            else:
                whole.append(grid)
        for part_rules in rules.parts:
            taken, outside = _part_ruled(part_rules, outside, unit, reach)
            incomplete.append(taken)
            if taken:
                x0, top, x1, bottom = part_rules.box
                incomplete_areas.append((x0, top, x1, max(bottom, *(box.box[3] for box in taken))))
        size = unit / BOX_HEIGHT_PER_FONT_SIZE
        grids, in_cells, outside = with_row_labels(whole, in_cells, outside, size, incomplete_areas)
        filled = filled_cells(grids, lambda cell: bool(in_cells.get(cell)), rules.straight)

        def with_markers(lines: list[list[TextBox]]) -> list[list[TextBox]]:
            found = [_line_with_marker_found(line, pixels, unit / BOX_HEIGHT_PER_FONT_SIZE) for line in lines]
            return [_line_with_marker_spaced(line) for line in found]

        def moved(row: Row) -> Row:
            return _placed(row, width / text_layer.width, height / text_layer.height)

        lines_by_table = [with_markers(_lines_down(boxes)) for boxes in incomplete if boxes]
        # Sideways text that only a turned reading found is set among the rows once they are told, so
        # that it changes none of them.
        missed = [box for box in outside if _missed(box)]
        outside = _without(outside, missed)
        read = tuple(box for box in outside if not isinstance(box, _LayerRow))
        parts = _reading_parts(read, tuple(box for box in outside if isinstance(box, _LayerRow)))
        lines_by_part = [with_markers(_lines_with_typed(part)) for part in parts]
        lines = [line for part_lines in lines_by_part for line in part_lines]
        lines_in_cells = {cell: _lines_in_cell(boxes_in_cell) for cell, boxes_in_cell in in_cells.items()}
        # A row label can be an item of a list, as a line of the page can.
        lines_in_cells |= {
            cell: with_markers(printed)
            for cell, printed in lines_in_cells.items()
            if cell.column == 0 and not cell.ruled
        }
        # The font size is told by the engine's boxes; a text-layer row's height is its own font's.
        cell_lines = [
            line
            for printed in lines_in_cells.values()
            for line in printed
            if not all(isinstance(box, _LayerRow) for box in line)
        ]
        table_lines = [line for table in lines_by_table for line in table if not all(isinstance(box, _LayerRow) for box in line)]
        line_heights = [median(map(_line_height, _read_by_engine(line))) for line in lines]
        line_heights += [median(map(_line_height, line)) for line in [*cell_lines, *table_lines]]
        size = median(line_heights) * scale / BOX_HEIGHT_PER_FONT_SIZE if line_heights else 0.0
        tables = tuple(_table(grid, lines_in_cells, filled, scale, size) for grid in grids)
        incomplete_tables = tuple(_incomplete_table(table, scale, size) for table in lines_by_table)
        rows: list[Row] = []
        for number, (part, part_lines) in enumerate(zip(parts, lines_by_part)):
            on_lines = [box for line in part_lines for box in line]
            part_rows = [
                moved(row) for row in _put_together([box for box in _without(part, on_lines) if isinstance(box, _LayerRow)])
            ]
            part_rows += [_row_with_typed(line, scale, size, moved) for line in part_lines]
            part_rows += [
                replace(_row(_line_with_marker_spaced([box]), scale, size), stands_apart=True)
                for box in missed
                if _nearest(parts, box) == number
            ]
            part_rows = _down_the_page([replace(row, part=number) for row in part_rows])
            first = next((index for index, row in enumerate(part_rows) if not row.stands_apart), None)
            if len(parts) > 1 and first is not None:
                part_rows[first] = replace(part_rows[first], starts_block=True)
            rows += part_rows
        in_tables = tuple(_row(line, scale, size) for line in [*cell_lines, *table_lines])
        return _LaidOut(tuple(rows), tables, incomplete_tables, size, in_tables)

    scan_pictures = on_the_page(found)
    placed = [on_page for _, on_page in scan_pictures]
    stood_for = [  # the pictures that a placeholder will stand for
        picture.box
        for picture, on_page in scan_pictures
        if stands_in(on_page, _sure_rows_over(picture.box, boxes, on_image, scale))
    ]
    # Junk goes first, so that it never stands in for a text-layer row typed over the picture; and only
    # from a picture that a placeholder will stand for, not one found behind the text.
    without_junk = _without_junk(boxes, stood_for)
    laid = laid_out(without_junk)
    # Ink is judged beside the rows page layout joins, and the rows in tables' cells, each on its own.
    signing_rows = (*join_on_baselines(laid.rows), *laid.in_tables) if find_ink else ()
    # Ink is looked for only on a scan with a row to sign on: it takes about a quarter of a second a scan.
    if any(SIGNATURE_LINE.search(row.text) for row in signing_rows):
        inked = [
            (found_as, replace(on_page, signing_ink=True))
            for found_as, on_page in on_the_page(_ink(image, boxes, laid.size, scale, stood_for))
            if _signs_a_row(found_as, on_page, signing_rows)
        ]
        placed += [on_page for _, on_page in inked]
        in_coloured_ink = [
            found_as.box for found_as, on_page in inked if _coloured(found_as) and not under_print(on_page, signing_rows)
        ]
        if len(_without_junk(without_junk, in_coloured_ink)) < len(without_junk):
            laid = laid_out(_without_junk(without_junk, in_coloured_ink))
    pictures = tuple(_turned_image(picture, image.turn, text_layer) for picture in text_layer.images)
    pictures += tuple(placed)
    return PageRows(
        rows=laid.rows,
        width=width,
        height=height,
        tables=laid.tables,
        incomplete_tables=laid.incomplete_tables,
        images=pictures,
        marks=text_layer.marks,
        notes=tuple(
            replace(note, box=turned_box(note.box, image.turn, text_layer.width, text_layer.height)) for note in text_layer.notes
        ),
        kind="ocr",
        turn=image.turn,
    )


def _with_marks(box: TextBox, image: PageImage, scale: float, marks: tuple[PlacedMark, ...]) -> TextBox:
    """The box with those of the page's marks that lie on its words. The marks lie on the page as it is
    shown, in points, and the image may be turned from it, its pixels `scale` points apart."""
    if not marks:
        return box

    def shown(point: Point) -> Point:
        x, y = turned_point(point, (360 - image.turn) % 360, image.width, image.height)
        return x * scale, y * scale

    place, height = _its_line(box)
    return replace(box, marks=marked_words(box.text, place.moved(shown), height * scale, marks))


def _estimated_place(box: TextBox) -> LinePlace:
    """Where the box's characters lie, told by the box alone, for an engine that does not tell. Text in a
    tall box is read down the page, as the engine reads it, unless it is known to run up it."""
    x0, y0, x1, y1 = box.box
    turn = box.turn if isinstance(box, _SidewaysBox) else None
    top, foot = (_centre_across(box), y0), (_centre_across(box), y1)
    if turn == 90:
        return estimated_place(box.text, foot, top)
    if turn == 270 or _height(box) >= TURNED_BY_THE_ENGINE * _width(box):
        return estimated_place(box.text, top, foot)
    return estimated_place(box.text, (x0, _centre(box)), (x1, _centre(box)))


def _sure_rows_over(area: Box, boxes: tuple[TextBox, ...], layer: list[Row], scale: float) -> int:
    """How many rows will lie over a picture found in this area of the image, for page layout to
    tell whether it is the page behind the text (see `layout.stands_in`): the printed lines of what
    the engine read surely there, and the text-layer rows. Junk is not yet dropped, so it is not
    counted, as it is not once dropped. The layout model took a whole damaged scan of the corpus for
    one image."""
    sure = tuple(box for box in boxes if box.confidence >= LOW_CONFIDENCE and _centred_in(box, area))
    x0, y0, x1, y1 = (edge * scale for edge in area)
    typed = sum(x0 <= (row.x0 + row.x1) / 2 <= x1 and y0 <= (row.y0 + row.y1) / 2 <= y1 for row in layer)
    return len(_lines_down(sure)) + typed


def _missed(box: TextBox) -> bool:
    return isinstance(box, _SidewaysBox) and box.missed


def _lines_down(boxes: Sequence[TextBox]) -> list[list[TextBox]]:
    """The boxes in printed lines, top to bottom. Sideways text that only a turned reading found is a
    line of its own: standing as tall as several lines, it would otherwise join them into one."""
    lines = printed_lines(tuple(box for box in boxes if not _missed(box)))
    return set_among([(_centre(line[0]), line) for line in lines], [(_centre(box), [[box]]) for box in boxes if _missed(box)])


def _nearest(parts: list[tuple[TextBox, ...]], box: TextBox) -> int:
    """Which of a page's parts the box's middle lies in, or nearest to."""
    x, y = _centre_across(box), _centre(box)

    def away(part: tuple[TextBox, ...]) -> float:
        if not part:
            return math.inf
        left, right = min(other.box[0] for other in part), max(other.box[2] for other in part)
        top, bottom = min(other.box[1] for other in part), max(other.box[3] for other in part)
        return max(left - x, x - right, 0.0) + max(top - y, y - bottom, 0.0)

    return min(range(len(parts)), key=lambda number: away(parts[number]))


def _lines_in_cell(boxes: list[TextBox]) -> list[list[TextBox]]:
    """A cell's boxes in printed lines, in the order they are read. Lines of sideways text lie side by
    side: they are told apart, and ordered, as they lie once turned to be read, and come where the
    middle of them lies in the cell. A tall box beside them is one of them, though not known to be, as
    a line read unsurely either way."""
    turns = Counter(box.turn for box in boxes if isinstance(box, _SidewaysBox))
    if not turns:
        return printed_lines(tuple(boxes))
    [(usual, _)] = turns.most_common(1)
    unknown = [box for box in _tall(tuple(boxes)) if not isinstance(box, _SidewaysBox | _LayerRow)]
    known = [box for box in boxes if isinstance(box, _SidewaysBox)] + [_sideways(box, usual) for box in unknown]
    across = printed_lines(tuple(box for box in _without(tuple(boxes), unknown) if not isinstance(box, _SidewaysBox)))
    sideways: list[tuple[float, list[list[TextBox]]]] = []
    for turn in turns:
        block = [box for box in known if box.turn == turn]
        lines = printed_lines(tuple(replace(box, box=turned_to_read(box.box, turn)) for box in block))
        middle = (min(box.box[1] for box in block) + max(box.box[3] for box in block)) / 2
        # Told apart, the lines' boxes are turned back to where they lie on the page.
        sideways.append((middle, [[replace(box, box=turned_box(box.box, 360 - turn, 0, 0)) for box in line] for line in lines]))
    return set_among([(_centre(line[0]), line) for line in across], sideways)


def _sides(box: Box, scale: float) -> tuple[float, float]:
    """The width and height of a box in an image's pixels, in points, its pixels `scale` points apart."""
    x0, y0, x1, y1 = box
    return (x1 - x0) * scale, (y1 - y0) * scale


def _scan_picture(found: FoundPicture, image: PageImage, scale: float) -> PlacedImage:
    """A picture found in a scan's image, where it lies on the page as read, in points, its box kept
    within the image. Whether it is a ring in colour is told by its ink in the image, all of which
    shows, as no image of its own lets anything through."""
    x0, y0, x1, y1 = found.box
    left, top = max(0, int(x0)), max(0, int(y0))
    right, bottom = min(image.width, max(left + 1, round(x1))), min(image.height, max(top + 1, round(y1)))
    rgb = _pixels(image)[top:bottom, left:right].astype(np.float64) / 255
    stamp = ring_in_colour(rgb, (right - left) / (bottom - top))
    return PlacedImage(left * scale, top * scale, right * scale, bottom * scale, stamp_like=stamp, in_scan=True)


def _with_check_boxes(texts: list[TextBox], found: list[CheckBox]) -> list[TextBox]:
    """The boxes the engine read, with each check box found in the image as a box of its own: ☒ when
    ticked and ☐ when empty, uncertain when it is unsure whether ticked, or where it stands in the
    text around it. The engine's own reading of a check box or its tick gives way to it, and one of
    a character makes it no check box (see `_ON_A_CHECK_BOX`)."""
    readings = {id(check_box): [text for text in texts if _overlap(text.box, check_box.box) >= _ON_A_CHECK_BOX * _area(text)] for check_box in found}
    found = [check_box for check_box in found if all(_a_tick(text.text) for text in readings[id(check_box)])]
    taken = {id(text) for check_box in found for text in readings[id(check_box)]}
    kept = [text for text in texts if id(text) not in taken]
    marks = []
    for check_box in found:
        placed = True
        cut: list[TextBox] = []
        for text in kept:
            pieces = _split_around(text, check_box.box)
            placed = placed and pieces is not None
            cut += pieces if pieces is not None else [text]
        kept = cut
        sure = check_box.sure and placed
        marks.append(TextBox(TICKED if check_box.ticked else EMPTY, check_box.box, _SURE_CHECK_BOX if sure else _UNSURE_CHECK_BOX))
    return kept + marks


def _a_tick(text: str) -> bool:
    """Whether the engine's reading of a check box is of a tick, or of nothing."""
    return all(character in _TICK_READINGS for character in text.strip())


def _split_around(text: TextBox, box: Box) -> list[TextBox] | None:
    """The engine's box cut around a check box it took in, as PaddleOCR takes a box into the text
    beside it and drops it: cut where a word starts, nearest the share of its characters that lie
    left of the check box, and set either side of it, without a tick it read there. Where that is the
    start or the end of the text, it is moved clear of the check box, which then comes before or
    after it. As it is when it does not reach over the check box, or is sideways text; None when no
    word starts near."""
    x0, y0, x1, y1 = text.box
    if isinstance(text, _SidewaysBox) or not (x0 < box[2] and box[0] < x1 and y0 < (box[1] + box[3]) / 2 < y1):
        return [text]
    shown = [index for index, character in enumerate(text.text) if not unicodedata.combining(character)]
    before = (box[0] - x0) / (x1 - x0) * len(shown)
    cuts = {0, len(text.text), *word_starts(text.text)}
    cut = min(cuts, key=lambda place: abs(bisect_left(shown, place) - before))
    if abs(bisect_left(shown, cut) - before) > _CUT_REACH:
        return None
    left = text.text[:cut].rstrip().rstrip("".join(_TICK_READINGS)).rstrip()
    right = text.text[cut:].lstrip().lstrip("".join(_TICK_READINGS)).lstrip()
    whole = len(text.text)
    left_place = text.place and text.place.part(0, len(left))
    right_place = text.place and text.place.part(whole - len(right), whole)
    return [
        *([TextBox(left, (x0, y0, min(x1, box[0]), y1), text.confidence, left_place)] if left else []),
        *([TextBox(right, (max(x0, box[2]), y0, x1, y1), text.confidence, right_place)] if right else []),
    ]


def _overlap(box: Box, other: Box) -> float:
    """The area two boxes share."""
    return max(0.0, min(box[2], other[2]) - max(box[0], other[0])) * max(0.0, min(box[3], other[3]) - max(box[1], other[1]))


def _without_stray_marks(boxes: Sequence[TextBox], unit: float) -> list[TextBox]:
    """The boxes without the copies of a line's upper marks that the detector boxed apart from the
    line, and read as junk such as "ญ": the line's own reading already holds them. A box is such a
    copy only when it is short, and sits over the top half of another box, which spans it across the
    page and whose text holds upper vowels or tone marks where it lies. Short text of its own, such
    as a "-" or a footnote's number, has no such box around it, or sits lower."""
    return [box for box in boxes if not any(_copies_marks_of(under, box, unit) for under in boxes)]


def _copies_marks_of(under: TextBox, box: TextBox, unit: float) -> bool:
    """Whether the box is a copy of the upper marks of the box under it, as `_without_stray_marks` tells them."""
    if _height(box) >= _STRAY_MARKS * unit:
        return False
    spanned = under.box[0] <= box.box[0] and box.box[2] <= under.box[2]
    over_its_top = under.box[1] < box.box[3] and _centre(box) < _centre(under)
    if isinstance(under, _SidewaysBox) or not (spanned and over_its_top):
        return False
    at = round((_centre_across(box) - under.box[0]) / _width(under) * len(under.text))
    return bool(_UPPER_MARK.search(under.text[max(0, at - _MARKS_NEAR) : at + _MARKS_NEAR + 1]))


def _in_cells(boxes: list[TextBox], grids: tuple[Grid, ...]) -> tuple[dict[GridCell, list[TextBox]], tuple[TextBox, ...]]:
    """The boxes in each cell of the grids, and the boxes outside every cell: the engine's, and
    text-layer rows as boxes. A box goes to the cell that holds its centre: the engine's boxes reach
    over the rules around their text only by the detector's padding, and no box crossed a rule
    through its middle on the test pages."""
    in_cells: dict[GridCell, list[TextBox]] = {}
    outside: list[TextBox] = []
    for box in boxes:
        x, y = _centre_across(box), _centre(box)
        home = next(
            (
                cell
                for grid in grids
                for cell in grid.cells
                if cell.box[0] <= x <= cell.box[2] and cell.box[1] <= y <= cell.box[3]
            ),
            None,
        )
        if home:
            in_cells.setdefault(home, []).append(box)
        else:
            outside.append(box)
    return in_cells, tuple(outside)


def _centred_in(box: TextBox, area: Box) -> bool:
    x0, y0, x1, y1 = area
    return x0 <= _centre_across(box) <= x1 and y0 <= _centre(box) <= y1


def _part_ruled(
    part: PartRules, outside: tuple[TextBox, ...], unit: float, reach: float
) -> tuple[list[TextBox], tuple[TextBox, ...]]:
    """The boxes of the incomplete table that part rules show, and the boxes left outside it.

    It takes the boxes whose centres lie within the rules, and the printed lines that follow
    under them, each less than a box height below the last, with no box running through a
    column's rule: so a sentence under the table ends it. The first such line must be set out in
    two or more columns, as a row is; later ones may lie in one, as the wrapped line of a cell
    does. A boxed row with no row under it shows no table, and its text is read as lines.
    Only boxes whose centres lie across the rules' width are looked at, so the column beside a
    table in a column is left to be read on its own."""
    x0, y0, x1, y1 = part.box
    within = [box for box in outside if x0 <= _centre_across(box) <= x1]
    taken = [box for box in within if y0 <= _centre(box) <= y1]
    rows, bottom = part.rows, y1  # rows counts ruled rows and lines taken under them
    for line in printed_lines(tuple(box for box in within if _centre(box) > y1 and not _missed(box))):
        # Which of the spaces between the rules each box's centre lies in.
        set_out = {sum(edge < _centre_across(box) for edge in part.columns) for box in line}
        if (
            min(box.box[1] for box in line) - bottom >= unit
            or (len(set_out) < 2 and rows == part.rows)
            or any(through(box.box[0], box.box[2], edge, reach) for box in line for edge in part.columns)
        ):
            break
        taken += line
        rows, bottom = rows + 1, max(box.box[3] for box in line)
    if rows < 2:
        return [], outside
    return taken, _without(outside, taken)


def _without(boxes: tuple[TextBox, ...], taken: list[TextBox]) -> tuple[TextBox, ...]:
    """The boxes but those taken, each told by itself: two boxes can read the same."""
    return tuple(box for box in boxes if not any(box is other for other in taken))


def _incomplete_table(lines: list[list[TextBox]], scale: float, size: float) -> PlacedIncompleteTable:
    """The printed lines of an incomplete table as rows on the page, in points, and where it lies."""
    boxes = [box for line in lines for box in line]
    return PlacedIncompleteTable(
        x0=min(box.box[0] for box in boxes) * scale,
        top=min(box.box[1] for box in boxes) * scale,
        x1=max(box.box[2] for box in boxes) * scale,
        bottom=max(box.box[3] for box in boxes) * scale,
        rows=tuple(_row(line, scale, size) for line in lines),
    )


def _table(
    grid: Grid, lines_in_cells: dict[GridCell, list[list[TextBox]]], filled: set[GridCell], scale: float, size: float
) -> PlacedTable:
    """The grid as a table on the page, in points, each cell holding its printed lines."""

    def raw(cell: GridCell) -> RawCell:
        lines = tuple(_cell_line(line, scale, size) for line in lines_in_cells.get(cell, []))
        x0, y0, x1, y1 = (edge * scale for edge in cell.box)
        return RawCell(lines, cell.rowspan, cell.colspan, (x0, y0, x1, y1), filled=cell in filled)

    x0, top, x1, bottom = (edge * scale for edge in grid.box)
    return PlacedTable(x0=x0, top=top, x1=x1, bottom=bottom, rows=grid.laid_out(raw))


def _cell_line(line: list[TextBox], scale: float, size: float) -> CellLine:
    """A printed line in a cell, and where its text sits, in points: within its boxes, by the
    detector's padding, as a cell's line on a text page is measured by its characters."""
    turn = line[0].turn if isinstance(line[0], _SidewaysBox) else 0
    boxes = [turned_to_read(box.box, turn) for box in line]
    x0, x1 = boxes[0][0] * scale, max(box[2] for box in boxes) * scale
    padding = min(_BOX_PADDING * size, (x1 - x0) / 2)
    text, marks = _joined(line)
    return CellLine(
        text=text,
        x0=x0 + padding,
        x1=x1 - padding,
        centre=median((top + bottom) / 2 for _, top, _, bottom in boxes) * scale,
        size=size,
        pieces=_pieces(line),
        turn=turn,
        marks=marks,
    )


def _pieces(line: list[TextBox]) -> tuple[Piece, ...]:
    """What a printed line was read from. A text-layer row's text is exact, and never uncertain."""
    return tuple(Piece(box.text) if isinstance(box, _LayerRow) else Piece(box.text, box.confidence) for box in line)


@dataclass(frozen=True)
class _LayerRow(TextBox):
    """A text-layer row as a box on the image, so that it is placed in a column with the
    boxes; sure of its text, which the text layer holds exactly."""

    row: Row = field(kw_only=True)
    whole: Row = field(kw_only=True)  # the row as typed, of which `row` is a stretch, or all of it
    # It reads another way than the print: sideways, or upside down, as text typed upright does on a page
    # that was turned to be read, unless it was typed turned too, to read with the print.
    another_way: bool = field(kw_only=True)

    @classmethod
    def of(cls, row: Row, on_image: Row, scale: float, whole: Row, turn: int) -> "_LayerRow":
        box = (on_image.x0 / scale, on_image.y0 / scale, on_image.x1 / scale, on_image.y1 / scale)
        return cls(row.text, box, 1.0, marks=row.marks, row=row, whole=whole, another_way=row.turn != turn)


def _as_typed(rows: Sequence[_LayerRow]) -> list[list[_LayerRow]]:
    """The stretches of each text-layer row that are among these, in the order they were typed."""
    by_row: dict[int, list[_LayerRow]] = {}
    for row in rows:
        by_row.setdefault(id(row.whole), []).append(row)
    return list(by_row.values())


def _put_together(rows: Sequence[_LayerRow]) -> list[Row]:
    """The text-layer rows on no printed line, whole again; and the stretches left of any other, as where a
    table's cell holds one."""
    together: list[Row] = []
    for stretches in _as_typed(rows):
        whole = stretches[0].whole
        together += [whole] if len(stretches) == max(len(whole.stretches), 1) else [stretch.row for stretch in stretches]
    return together


def _down_the_page(rows: list[Row]) -> list[Row]:
    """The rows from the top down, and those of the text layer that follow each other on one baseline from
    left to right: a row's font can set its top higher than that of the row before it."""
    ordered: list[Row] = []
    on_baseline: list[Row] = []  # the last of them, as long as they are typed on one baseline
    for row in sorted(rows, key=lambda row: row.y0):
        if row.pieces or not (on_baseline and on_one_baseline(on_baseline[0], row)):
            ordered += on_baseline
            on_baseline = []
        if row.pieces:
            ordered.append(row)
        else:
            on_baseline = sorted([*on_baseline, row], key=lambda row: row.x0)
    return ordered + on_baseline


def _reading_parts(read: tuple[TextBox, ...], layer: tuple[TextBox, ...]) -> list[tuple[TextBox, ...]]:
    """The engine's boxes and the text layer's rows in the parts a reader reads one after
    the other: down the page, and where it is set in columns, each column to its end
    before the one to its right. A page without columns is one part. Distances are
    measured in the engine's median box height."""
    read = tuple(box for box in read if box.text.strip())
    boxes = read + tuple(box for box in layer if box.text.strip())
    return reading_parts(boxes, median(_height(box) for box in read)) if read else [boxes]


def _turned_row(row: Row, turn: int, page: PageRows) -> Row:
    """Where the row lies once the page is turned `turn` degrees clockwise."""
    x0, y0, x1, y1 = turned_box(row.box, turn, page.width, page.height)
    return replace(row, x0=x0, y0=y0, x1=x1, y1=y1)


def _turned_image(image: PlacedImage, turn: int, page: PageRows) -> PlacedImage:
    """Where the image lies once the page is turned `turn` degrees clockwise, beside the rows read on it."""
    x0, top, x1, bottom = turned_box((image.x0, image.top, image.x1, image.bottom), turn, page.width, page.height)
    return replace(image, x0=x0, top=top, x1=x1, bottom=bottom)


def _placed(row: Row, across: float, down: float) -> Row:
    """The row of the page as shown moved to the same share of a page `across` times as wide and `down`
    times as tall."""
    return replace(row, shown_at=row.box, x0=row.x0 * across, y0=row.y0 * down, x1=row.x1 * across, y1=row.y1 * down)


def _row(line: list[TextBox], scale: float, size: float) -> Row:
    """The printed line as a row. Boxes set apart by a gap as wide as a text page's tab stops
    set its parts apart (`in_columns`), so it stays a line of its own: a table's row, or a label
    and its value. On the corpus's scans, only such rows, signature lines and junk had a gap
    that wide; the detector cuts body text at ordinary spaces."""
    centre = median(_centre(box) for box in line) * scale
    half = _ROW_HEIGHT_PER_FONT_SIZE * size / 2
    gaps = [(after.box[0] - before.box[2]) * scale for before, after in zip(line, line[1:])]
    text, marks = _joined(line)
    return Row(
        text=text,
        x0=line[0].box[0] * scale,
        y0=centre - half,
        x1=line[-1].box[2] * scale,
        y1=centre + half,
        size=size,
        in_columns=any(gap > COLUMN_GAP * size for gap in gaps),
        pieces=_pieces(line),
        box_height=median(map(_line_height, _read_by_engine(line) or line)) * scale,
        marks=marks,
    )


def _row_with_typed(line: list[TextBox], scale: float, size: float, moved: Callable[[Row], Row]) -> Row:
    """The printed line as a row, joined from its print and any text typed on it (see `Row.joined_from`).
    `moved` gives a text-layer row as it lies on the page as read: it keeps its share of the page's height,
    as one on no printed line does, while it is set among the print by where it lies on the image."""
    parts: list[Row] = []
    for _, boxes in groupby(line, key=lambda box: isinstance(box, _LayerRow)):
        run = list(boxes)
        typed = [
            replace(moved(box.row), x0=box.box[0] * scale, x1=box.box[2] * scale) for box in run if isinstance(box, _LayerRow)
        ]
        parts += typed or [_row(run, scale, size)]
    return on_one_line(parts)


def _joined(line: list[TextBox]) -> tuple[str, tuple[MarkedStretch, ...]]:
    """The text of a printed line's boxes, joined with spaces, and where marked passages lie on it."""
    texts: list[str] = []
    marks: list[MarkedStretch] = []
    start = 0  # where the box's text starts
    for box in line:
        texts.append(box.text.strip())
        led_by = len(box.text) - len(box.text.lstrip())
        marks += [stretch.moved(start - led_by) for stretch in box.marks]
        start += len(texts[-1]) + 1
    return " ".join(texts), tuple(marks)


def _line_with_marker_spaced(line: list[TextBox]) -> list[TextBox]:
    """The line with the space put back after a list marker that the engine read joined to the
    word after it (see `with_marker_spaced`), where its print starts (see `_print_start`)."""
    start = _print_start(line)
    if start is None:
        return line
    return [*line[:start], _with_text(line[start], with_marker_spaced(line[start].text)), *line[start + 1 :]]


def _print_start(line: list[TextBox]) -> int | None:
    """Which box of the line its print starts with, text typed before it or not; None where it starts
    with none, as what is left after typed text was cut from the start of a box may be anything. A
    text-layer row's text is exact, and no marker is looked for in it."""
    start = next((at for at, box in enumerate(line) if not isinstance(box, _LayerRow)), None)
    return None if start is None or line[start].after_typed else start


def _line_with_marker_found(line: list[TextBox], pixels: np.ndarray, size: float) -> list[TextBox]:
    """The line with a bullet put back where the engine boxed a list marker with the line but read
    no text for it, as its ink shows (see `markers.lost_marker`). A text-layer row's text is exact,
    a check box is no marker, and sideways text does not start at its box's left, so all three stay as
    they are (see `_print_start`). `size` is the font size, in pixels."""
    start = _print_start(line)
    if start is None:
        return line
    first = line[start]
    if isinstance(first, _SidewaysBox) or first.text in (TICKED, EMPTY) or not lost_marker(pixels, first.box, size):
        return line
    return [*line[:start], _with_text(first, with_bullet(first.text)), *line[start + 1 :]]


def _with_text(box: TextBox, text: str) -> TextBox:
    """The box with its text as `text` has it, a list marker or the space after one put in at its start,
    the passages marked on it still on the same words."""
    put_in = len(text) - len(box.text)
    same = len(commonprefix([box.text[::-1], text[::-1]]))  # how much of its end is as it was
    changed = len(box.text) - same

    def now(position: int) -> int:
        return position + put_in if position > changed else position

    marks = tuple(replace(stretch, start=now(stretch.start + 1) - 1, end=now(stretch.end)) for stretch in box.marks)
    return replace(box, text=text, marks=marks)


def _reads_better(boxes: tuple[TextBox, ...], row: _LayerRow) -> bool:
    """Whether the engine's reading of the row, what it read under it, holds fewer words outside the word
    list. What reads unlike the row is no reading of it, but the print that someone typed over."""
    under = [box.text[slice(*_covered(box, row).under)] for box in boxes if _on_its_line(box, row)]
    reading = " ".join(text for text in under if text)
    alike = SequenceMatcher(None, "".join(reading.split()), "".join(row.text.split()), autojunk=False).ratio()
    return alike >= _A_READING_OF_IT and unknown_words(reading) < unknown_words(row.text)


def _without_typed(boxes: list[TextBox], rows: list[_LayerRow]) -> list[TextBox]:
    """The boxes without what the engine read of the text-layer rows typed over the image, which the text
    layer holds exactly, and of the print that they cover. A box that holds both is cut: the print before
    and after the typed text stays. Where it cannot be told which characters are whose, they stay with the
    print, as text given twice is better than text lost, and the print beside them is uncertain."""
    for row in rows:
        boxes = [piece for box in boxes for piece in (_cut_around(box, row) if _on_its_line(box, row) else [box])]
    return boxes


def _cut_around(box: TextBox, row: _LayerRow) -> list[TextBox]:
    """The print in the box before and after the row typed on its line, or the box as it is when the
    row takes nothing of it and lies at one of its ends."""
    before, under, after = _covered(box, row)
    print_left = [left for left in (before, after) if left.stretch[0] < left.stretch[1]]
    if under[0] == under[1] and len(print_left) == 1 and print_left[0].sure:
        return [box]
    # A word partly covered can start before the typed text, and is still set after it.
    first, last = _its_line(box)[0].under(row.box)
    middle = min(max((first + last) / 2, 0.0), 1.0)
    return [
        _part_of(box, left, (0.0, 1.0))
        if left is before
        else replace(_part_of(box, left, (middle, 1.0)), after_typed=True)
        for left in print_left
    ]


def _part_of(box: TextBox, left: PrintLeft, within: tuple[float, float]) -> TextBox:
    """The box of a stretch of its text, kept `within` two shares of its line's length; unsure when the
    stretch may not all be print."""
    place, height = _its_line(box)
    first, last = place.letters(left.stretch, height / BOX_HEIGHT_PER_FONT_SIZE / math.dist(place.start, place.end))
    first, last = first if left.stretch[0] else 0.0, last if left.stretch[1] < len(box.text) else 1.0
    first = max(first, within[0])
    last = min(max(first, last), within[1])
    x0, y0, x1, y1 = box.box
    if place.lies_across:
        x0, x1 = x0 + first * (x1 - x0), x0 + last * (x1 - x0)
    elif place.end[1] < place.start[1]:  # read up the page
        y0, y1 = y1 - last * (y1 - y0), y1 - first * (y1 - y0)
    else:
        y0, y1 = y0 + first * (y1 - y0), y0 + last * (y1 - y0)
    return replace(
        box,
        text=box.text[slice(*left.stretch)],
        box=(x0, y0, x1, y1),
        confidence=box.confidence if left.sure else min(box.confidence, _UNSURE_PRINT),
        place=place.part(*left.stretch),
    )


def _lines_with_typed(part: tuple[TextBox, ...]) -> list[list[TextBox]]:
    """The printed lines of a part of the page, as the engine read them, each with the text typed on it
    among its words or beside them, from left to right, whatever its size and however far along the line
    it lies. Typed text on no printed line, or that reads another way than the print, is in none of them;
    nor is text beside print that runs up or down the page, as tall as several lines."""
    printed = printed_lines(tuple(_read_by_engine(part)))
    lines = [list(line) for line in printed]
    for stretches in _as_typed([box for box in part if isinstance(box, _LayerRow) and not box.another_way]):
        near = [
            (abs(_centre(row) - _centre(box)), number)
            for number, line in enumerate(printed)
            for box in line
            if not isinstance(box, _SidewaysBox) and _height(box) < _TALL * _width(box)
            for row in stretches
            if on_the_line_of([box], row)
        ]
        if near:
            lines[min(near)[1]] += stretches
    return [_from_left_to_right(line) for line in lines]


def _from_left_to_right(line: list[TextBox]) -> list[TextBox]:
    """The boxes of a printed line from left to right; but text typed there in lines one under the other,
    as an address beside its label, from the top line down."""
    stacks: list[list[TextBox]] = []
    for box in sorted(line, key=lambda box: box.box[0]):
        if stacks and any(_one_under_the_other(box, other) for other in stacks[-1]):
            stacks[-1].append(box)
        else:
            stacks.append([box])
    in_lines = [[stack] if len(stack) == 1 else printed_lines(tuple(stack)) for stack in stacks]
    return [box for typed_lines in in_lines for typed_line in typed_lines for box in typed_line]


def _one_under_the_other(box: TextBox, other: TextBox) -> bool:
    """Whether both are typed, on two baselines, over about the same stretch of the page's width: half of
    the narrower one or more."""
    if not (isinstance(box, _LayerRow) and isinstance(other, _LayerRow)) or on_one_baseline(box, other):
        return False
    shared = min(box.box[2], other.box[2]) - max(box.box[0], other.box[0])
    return shared >= min(_width(box), _width(other)) / 2


def _read_by_engine(boxes: Sequence[TextBox]) -> list[TextBox]:
    """The boxes that the engine read, without the text-layer rows set among them."""
    return [box for box in boxes if not isinstance(box, _LayerRow)]


def _covered(box: TextBox, row: _LayerRow) -> Covered:
    """What the row, typed on the box's line, covers of its text."""
    return covered(box.text, *_its_line(box), row.text, row.box)


def _on_its_line(box: TextBox, row: _LayerRow) -> bool:
    """Whether the row is typed on the box's line, and not only over its edge."""
    return bool(box.text.strip()) and on_the_line(*_its_line(box), row.box)


def _its_line(box: TextBox) -> tuple[LinePlace, float]:
    """Where the box's characters lie, and how tall the box is across their line."""
    place = box.place or _estimated_place(box)
    return place, _height(box) if place.lies_across else _width(box)


def _line_height(box: TextBox) -> float:
    """How tall the box's line is: across the page, for sideways text."""
    return _width(box) if isinstance(box, _SidewaysBox) else _height(box)


def _centre(box: TextBox) -> float:
    return (box.box[1] + box.box[3]) / 2


def _centre_across(box: TextBox) -> float:
    return (box.box[0] + box.box[2]) / 2


def _height(box: TextBox) -> float:
    return box.box[3] - box.box[1]


def _width(box: TextBox) -> float:
    return box.box[2] - box.box[0]


def _area(box: TextBox) -> float:
    return _width(box) * _height(box)
