"""Ruled grids: the cells that a table's rules make. On OCR pages they are found here, in the page
image; on text pages PyMuPDF finds them (see `pdf_text`).

Long horizontal and vertical rules are found in the image, and the cells are the
spaces they close off, with row and column spans where a rule is left out to merge cells.
The rules of a table that a scan broke are joined (see `broken_rules`). Rules that still make no
whole grid can show a table all the same, whose text cannot be placed in cells.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import cv2
import numpy as np

from pdf_to_doc.broken_rules import SHORTEST_PIECE, Piece, RulePieces, joined_cells
from pdf_to_doc.layout import EDGE_BAND, RawCell

Box = tuple[float, float, float, float]

# The image is searched at half its resolution, each pixel the darkest of the four it stands
# for, so that rules a pixel or two wide stay dark: it takes a quarter of the time.
_SHRINK = 2
# A pixel darker than this grey level is ink. Rules on synthetic scans of 150 dpi or more were
# darker. A lighter grey kept the rules of 100-dpi scans too, but took a table's header shaded
# 30% grey for ink, and lost the table.
_INK = 160
# Rules that scan lighter are told by how much darker they are than the paper, or the shading,
# around them: this many grey levels at least. A lighter grey for ink would take a shaded header for
# ink. On the sample contracts, 15 and 20 took marks on a few pages for rules, and 25 did not.
_CONTRAST = 25
# What is around a pixel is looked for within a square of this many pixels a side of the image
# searched: wider than any rule is thick. A square holds paper even where two rules cross; looked for
# only across each rule, it was missed there, and cells ran together on pages of the sample contracts.
_AROUND = 13
# Light marks are a table's rules only when two of them, as its top and its bottom, run across it, and
# one down it, over this share of its width and height at least. On the sample contracts, the second
# longest rule across ran right across every table the light search found but one, whose rules the
# scan broke, over 0.73 of it. A watermark printed in dots makes such marks too: they line up in short
# strokes that close off spaces, the second longest over 0.62 at most.
_RIGHT_ACROSS = 0.8
# A piece of rule thicker than this many pixels across its length, or this share of a box height
# where that is more, is no rule. Set while grilling, when a dark photo made an empty table: here,
# the dark wall between a photo's lit windows.
_THICKEST_PIXELS = 8
_THICKEST_SHARE = 0.15
# Ink thicker than that both ways is a block, such as a cell filled in black, when it is this share of a
# box height or more each way: no row or column is narrower.
_SMALLEST_BLOCK = 0.5
# Cell edges closer than this share of a box height lie on one grid line: the edges of two cells
# lie either side of the rule between them, a few pixels apart, and no row is so short.
_SAME_LINE = 0.5
# The page's slant is measured on rules found allowing for it: thickened down the page by this
# many pixels, a rule 3 degrees askew still runs along a row of pixels for twice a box height.
_SLANT_ALLOWANCE = 5


@dataclass(frozen=True)
class GridCell:
    """A cell of a grid: where it lies, between the rules around it, and the row and column it
    starts in, with its spans. A cell that is not `ruled` is a place beside the rules, where text of
    the table lies (see `row_labels`)."""

    box: Box
    row: int
    column: int
    rowspan: int = 1
    colspan: int = 1
    ruled: bool = True

    @property
    def places(self) -> set[tuple[int, int]]:
        """The rows and columns the cell covers."""
        return {
            (row, column)
            for row in range(self.row, self.row + self.rowspan)
            for column in range(self.column, self.column + self.colspan)
        }


@dataclass(frozen=True)
class Grid:
    """A table's grid of rules: its cells, and how many rows and columns its lines make."""

    box: Box
    rows: int
    columns: int
    cells: tuple[GridCell, ...]

    def laid_out(self, raw: Callable[[GridCell], RawCell]) -> tuple[tuple[RawCell, ...], ...]:
        """The grid row by row, `raw` giving each cell's text. A place in the grid that no cell
        covers is an empty cell, so the columns stay aligned."""
        starts = {(cell.row, cell.column): cell for cell in self.cells}
        covered = {place for cell in self.cells for place in cell.places}
        return tuple(
            tuple(
                raw(starts[row, column]) if (row, column) in starts else RawCell(lines=())
                for column in range(self.columns)
                if (row, column) in starts or (row, column) not in covered
            )
            for row in range(self.rows)
        )


@dataclass(frozen=True)
class PartRules:
    """Rules that show a table but make no whole grid of it: a boxed row of two or more cells
    with no ruled rows under it, as a table whose header alone is boxed, or rules that close off
    a space that is no rectangle, as when part of a rule is missing. Where they lie, the lines
    their columns' edges lie on, left to right, and how many rows of cells they rule."""

    box: Box
    columns: tuple[float, ...]
    rows: int


@dataclass(frozen=True)
class Rules:
    """The ruled tables on a page: whole grids, and rules that make no whole grid. `straight` is the
    page's image in grey, turned as the grids are."""

    straight: np.ndarray
    grids: tuple[Grid, ...] = ()
    parts: tuple[PartRules, ...] = ()


def ruled_tables(pixels: np.ndarray, unit: float, texts: Sequence[Box], reach: float) -> Rules:
    """The rules of the tables on a page image of 8-bit RGB samples, in its pixels. `unit`
    is the height of the OCR engine's usual box on it: a rule is at least that long, as text
    holds no stroke so long, and a table's rows are taller.

    Rules of a single row make no grid: a frame around a paragraph is boxed text, and a boxed
    row of two or more cells is part rules, as is a grid whose rules close off a space that is
    no rectangle. Rules wholly in the page's top or bottom edge band make neither: as on text
    pages, they are read as rows, so that a ruled header or footer stays page furniture. Rules
    drawn inside a cell of others are part of that cell, as on text pages.

    Rules are searched for twice, as those that scan light are no ink: first among the ink, then
    among what is darker than the paper or shading around it (see `_with_light`). `texts` are the
    boxes of the page's text, which tell a light mark across a table with dark rules from a rule of it:
    no rule runs through a text more than `reach` inside both its ends (see `through_a_rule`).

    The grids lie in the same frame as the boxes of an engine that straightens them by the
    page's slant, as PaddleOCR does: the image is turned back by the slant of its rules, about
    its centre, before they are found.
    """
    grey = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    length = max(round(unit / _SHRINK), 2)
    shrunk = _shrunk(grey)
    slant = _slant(_ink(shrunk), length)
    if slant is None:
        slant = _slant(_light_ink(shrunk), length)
    if slant is None:
        return Rules(grey)
    straight = _straightened(grey, slant)
    shrunk = _shrunk(straight)
    ink, light_ink = _ink(shrunk), _light_ink(shrunk)
    dark = _search(ink, length, unit)
    light = _search(light_ink, length, unit, _RIGHT_ACROSS)
    tolerance = _SAME_LINE * unit

    def gives_way(other: Grid | PartRules, grid: Grid) -> bool:
        return _completes(grid, other, tolerance) and not (
            isinstance(other, Grid) and _marked_across(grid, other, texts, reach, tolerance)
        )

    found = _with_light(dark, light, gives_way)
    if found:
        found = _with_joined(found, _to_join(ink, light_ink, unit), texts, unit, reach, gives_way)
    return Rules(
        straight,
        tuple(ruled for ruled in found if isinstance(ruled, Grid)),
        tuple(ruled for ruled in found if isinstance(ruled, PartRules)),
    )


def _search(ink: np.ndarray, length: int, unit: float, right_across: float = 0.0) -> list[Grid | PartRules]:
    """The ruled tables among the ink, whose rules are at least `length` long in its pixels. With
    `right_across`, only those with rules over that share of their width and height (see `_framed`)."""
    horizontal, vertical = _thin_rules(ink, length, unit)
    # Rules that meet leave no gap at the joint for a cell to leak through.
    rules = cv2.dilate(cv2.bitwise_or(horizontal, vertical), np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(rules, connectivity=8)
    found: list[Grid | PartRules] = []
    band = EDGE_BAND * len(ink)
    for label in range(1, count):
        x, y, width, height, _ = stats[label]
        if width < length or height < length or y + height <= band or y >= len(ink) - band:
            continue
        cells = _cells(labels[y : y + height, x : x + width] == label)
        boxes: list[Box] = [
            (_SHRINK * (x + x0), _SHRINK * (y + y0), _SHRINK * (x + x1), _SHRINK * (y + y1)) for x0, y0, x1, y1 in cells
        ]
        ruled = _grid(boxes, _SAME_LINE * unit)
        if ruled and (not right_across or _framed(ruled.box, horizontal, vertical, right_across)):
            found.append(ruled)
    return [ruled for ruled in found if not any(other is not ruled and _inside(ruled.box, other.box) for other in found)]


def _thin_rules(ink: np.ndarray, length: int, unit: float, cut: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The rules among the ink at least `length` long in its pixels and no thicker than a rule is, across
    and down, without the pixels in `cut`."""
    thickest = _thickest(unit)
    across = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, length), np.uint8))
    down = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((length, 1), np.uint8))
    if cut is not None:
        across, down = cv2.subtract(across, cut), cv2.subtract(down, cut)
    return _thin(across, cv2.CC_STAT_WIDTH, thickest), _thin(down, cv2.CC_STAT_HEIGHT, thickest)


def _thickest(unit: float) -> float:
    """How thick a rule is at most, in pixels of the shrunk image."""
    return max(_THICKEST_PIXELS, _THICKEST_SHARE * unit) / _SHRINK


def _to_join(ink: np.ndarray, light_ink: np.ndarray, unit: float) -> list[RulePieces]:
    """The page's pieces of rule, on the shrunk image, as `_search` finds them but shorter ones too: dark
    and light ones together, then the dark ones alone, as a light mark can lie across a table (see
    `_marked_across`). The rules that touch a block of ink are no part of it, and its own sides are rules too."""
    length = max(round(SHORTEST_PIECE * unit / _SHRINK), 2)
    joint = np.ones((3, 3), np.uint8)
    dark_blocks, light_blocks = _blocks(ink, unit), _blocks(light_ink, unit)
    blocks = cv2.bitwise_or(dark_blocks, light_blocks)
    sides = cv2.subtract(blocks, cv2.erode(blocks, joint))
    sides_across = cv2.morphologyEx(sides, cv2.MORPH_OPEN, np.ones((1, length), np.uint8))
    sides_down = cv2.morphologyEx(sides, cv2.MORPH_OPEN, np.ones((length, 1), np.uint8))

    def with_sides(across: np.ndarray, down: np.ndarray) -> RulePieces:
        return RulePieces(_pieces(cv2.bitwise_or(across, sides_across)), _pieces(cv2.bitwise_or(down, sides_down).T), blocks)

    dark = _thin_rules(ink, length, unit, cv2.dilate(dark_blocks, joint))
    light = _thin_rules(light_ink, length, unit, cv2.dilate(light_blocks, joint))
    return [with_sides(cv2.bitwise_or(dark[0], light[0]), cv2.bitwise_or(dark[1], light[1])), with_sides(*dark)]


def _blocks(ink: np.ndarray, unit: float) -> np.ndarray:
    """Which pixels lie in a block of ink thicker than a rule, as large as a cell could be: 1 for those."""
    side = int(_thickest(unit)) + 1
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((side, side), np.uint8)), connectivity=4
    )
    large = stats[:, [cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT]].min(axis=1) >= _SMALLEST_BLOCK * unit / _SHRINK
    large[0] = False  # the paper around the blocks
    return np.asarray(large[labels], dtype=np.uint8)


def _pieces(rules: np.ndarray) -> tuple[Piece, ...]:
    """The pieces of rule that run across the image, one for each that touches no other."""
    count, _, stats, centres = cv2.connectedComponentsWithStats(np.ascontiguousarray(rules), connectivity=8)
    starts, widths = stats[:, cv2.CC_STAT_LEFT], stats[:, cv2.CC_STAT_WIDTH]
    return tuple(
        Piece(float(centres[label][1]), float(starts[label]), float(starts[label] + widths[label])) for label in range(1, count)
    )


def _with_joined(
    found: list[Grid | PartRules],
    to_join: list[RulePieces],
    texts: Sequence[Box],
    unit: float,
    reach: float,
    gives_way: Callable[[Grid | PartRules, Grid], bool],
) -> list[Grid | PartRules]:
    """The tables found, each one that its broken rules, once joined (see `broken_rules`), make a whole
    grid of giving way to that grid, unless a joined rule runs through a text. A boxed row by itself may
    be no table, and joined rules make none."""
    shrunk_texts = [_shrunk_box(text) for text in texts]
    for ruled in found[:]:
        if isinstance(ruled, PartRules) and ruled.rows == 1:
            continue
        for pieces in to_join:
            if not any(ruled is other for other in found):
                break
            cells = joined_cells(pieces, shrunk_texts, _shrunk_box(ruled.box), unit / _SHRINK)
            boxes = [(_SHRINK * x0, _SHRINK * y0, _SHRINK * x1, _SHRINK * y1) for x0, y0, x1, y1 in cells or []]
            joined = _grid(boxes, _SAME_LINE * unit)
            if not isinstance(joined, Grid) or _through_a_text(joined, texts, reach):
                continue
            under = [other for other in found if overlap(joined.box, other.box)]
            if under and all(gives_way(other, joined) for other in under):
                found = [*(other for other in found if not any(other is one for one in under)), joined]
    return found


def _shrunk_box(box: Box) -> Box:
    x0, y0, x1, y1 = box
    return x0 / _SHRINK, y0 / _SHRINK, x1 / _SHRINK, y1 / _SHRINK


def _inside(box: Box, other: Box) -> bool:
    return other[0] <= box[0] and other[1] <= box[1] and box[2] <= other[2] and box[3] <= other[3]


def overlap(box: Box, other: Box) -> bool:
    """Whether the boxes share any space."""
    return box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3]


def through(start: float, end: float, rule: float, reach: float) -> bool:
    """Whether the rule runs through what lies from `start` to `end`, more than `reach` inside both."""
    return start + reach < rule < end - reach


def through_a_rule(text: Box, cell: Box, reach: float) -> bool:
    """Whether the text's box runs through a rule of its cell, more than `reach` inside both its ends,
    so that its text would belong to the cell beyond too, or, past the table's frame, to what lies
    beside the table. Reaching past a rule by a detector's padding, or by marks stacked over a
    line, it does not."""
    return any(through(text[side], text[side + 2], cell[edge], reach) for side in (0, 1) for edge in (side, side + 2))


def across_a_lost_rule(grid: Grid, cell: GridCell, texts: Sequence[Box], reach: float) -> bool:
    """Whether the cell's texts lie on both sides of a line that other rows have, and none runs through it
    (see `through`). It cannot be told then whether the cell is a merged one, or two whose rule the scan
    lost."""
    lines = {other.column: other.box[0] for other in grid.cells}
    for column in range(cell.column + 1, cell.column + cell.colspan):
        line = lines.get(column)
        if line is None or any(through(text[0], text[2], line, reach) for text in texts):
            continue
        before = {text[0] + text[2] < 2 * line for text in texts}
        if len(before) == 2:
            return True
    return False


def _with_light(
    dark: list[Grid | PartRules], light: list[Grid | PartRules], gives_way: Callable[[Grid | PartRules, Grid], bool]
) -> list[Grid | PartRules]:
    """The tables found among the ink, and those that only the light rules show. The light rules hold
    most of the dark ones too, but can miss some, as beside dark shading: so where both show a table,
    the dark one stays, unless the light rules make a whole grid that it gives way to."""
    kept, added = dark, []
    for ruled in light:
        under = [other for other in kept if overlap(ruled.box, other.box)]
        if all(isinstance(ruled, Grid) and gives_way(other, ruled) for other in under):
            kept = [other for other in kept if not any(other is one for one in under)]
            added.append(ruled)
    return [*kept, *added]


def _completes(grid: Grid, other: Grid | PartRules, tolerance: float) -> bool:
    """Whether the grid holds all that the other rules do: the space of part rules, or every rule of a
    whole grid, with more cells between them. Then each cell of the other is made up of the grid's own."""
    if isinstance(other, PartRules):
        x0, y0, x1, y1 = grid.box
        return _inside(other.box, (x0 - tolerance, y0 - tolerance, x1 + tolerance, y1 + tolerance))
    columns = sorted({edge for cell in grid.cells for edge in (cell.box[0], cell.box[2])})
    rows = sorted({edge for cell in grid.cells for edge in (cell.box[1], cell.box[3])})
    for cell in other.cells:
        x0, y0, x1, y1 = cell.box
        left, right = _nearest(columns, x0), _nearest(columns, x1)
        top, bottom = _nearest(rows, y0), _nearest(rows, y1)
        apart = (columns[left] - x0, columns[right] - x1, rows[top] - y0, rows[bottom] - y1)
        if any(abs(gap) > tolerance for gap in apart):
            return False
        places = {(row, column) for row in range(top, bottom) for column in range(left, right)}
        within = [part.places for part in grid.cells if part.places & places]
        if set().union(*within) != places:
            return False
    return len(grid.cells) > len(other.cells)


def _marked_across(grid: Grid, other: Grid, texts: Sequence[Box], reach: float, tolerance: float) -> bool:
    """Whether a rule that the grid has and the other has not is no rule but a mark across the table, as
    dust on a scanner's glass leaves one down the page: it runs through a text, or sets apart a column
    that holds none. (Where the text runs through a rule of the other too, the table is incomplete with
    either.) A row without text is no such sign, as forms leave rows blank to fill in."""
    if _through_a_text(grid, texts, reach):
        return True
    edges = {edge for cell in other.cells for edge in (cell.box[0], cell.box[2])}
    columns = {(cell.box[0], cell.box[2]) for cell in grid.cells if cell.colspan == 1}
    held = {(cell.box[0], cell.box[2]) for text in texts for cell in grid.cells if cell.colspan == 1 and _centred_in(text, cell.box)}
    return any(min(abs(edge - known) for known in edges) > tolerance for column in columns - held for edge in column)


def _through_a_text(grid: Grid, texts: Sequence[Box], reach: float) -> bool:
    return any(through_a_rule(text, cell.box, reach) for text in texts for cell in grid.cells if _centred_in(text, cell.box))


def _centred_in(text: Box, box: Box) -> bool:
    x, y = (text[0] + text[2]) / 2, (text[1] + text[3]) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _slant(ink: np.ndarray, length: int) -> float | None:
    """The page's slant, in radians clockwise: that of its horizontal rules, the longest counting
    most. None when the page has no rule at least twice `length` long, and so no table."""
    allowing = cv2.dilate(ink, np.ones((_SLANT_ALLOWANCE + 1, 1), np.uint8))
    pieces = cv2.morphologyEx(allowing, cv2.MORPH_OPEN, np.ones((1, 2 * length), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(pieces, connectivity=8)
    slants = []
    for label in range(1, count):
        x, y, width, height, _ = stats[label]
        ys, xs = np.nonzero(labels[y : y + height, x : x + width] == label)
        xs, ys = xs - xs.mean(), ys - ys.mean()
        slants.append((0.5 * math.atan2(2 * (xs * ys).mean(), (xs * xs).mean() - (ys * ys).mean()), int(width)))
    if not slants:
        return None
    slants.sort()
    reach, half = 0, sum(width for _, width in slants) / 2
    for slant, width in slants:
        reach += width
        if reach >= half:
            break
    return slant


def _straightened(grey: np.ndarray, slant: float) -> np.ndarray:
    """The image turned back by the slant about its centre, as such an engine turns its boxes."""
    height, width = grey.shape
    turn = cv2.getRotationMatrix2D((width / 2, height / 2), math.degrees(slant), 1.0)
    return cv2.warpAffine(grey, turn, (width, height), flags=cv2.INTER_LINEAR, borderValue=(255,))


def _thin(pieces: np.ndarray, along: int, thickest: float) -> np.ndarray:
    """The pieces no thicker than `thickest` across their length, on average. `along` says which of
    their sides is their length: `cv2.CC_STAT_WIDTH` for pieces across the page, or its height down it."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(pieces, connectivity=8)
    thin = stats[:, cv2.CC_STAT_AREA] <= thickest * stats[:, along]
    thin[0] = False  # the paper around the pieces
    return np.asarray(thin[labels], dtype=np.uint8)


def _framed(box: Box, horizontal: np.ndarray, vertical: np.ndarray, share: float) -> bool:
    """Whether two rules run across the table, and one down it, over this share of its width and height
    at least; its sides may be open. Only what lies within its box counts, not a line that runs out of it."""
    x0, y0, x1, y1 = (round(edge / _SHRINK) for edge in box)
    # The box runs along the inner edges of its outer rules: a rule's depth more takes them in.
    deep = _THICKEST_PIXELS // _SHRINK
    within = np.s_[max(y0 - deep, 0) : y1 + deep, max(x0 - deep, 0) : x1 + deep]

    def reaching(pieces: np.ndarray, along: int, size: int) -> int:
        _, _, stats, _ = cv2.connectedComponentsWithStats(pieces[within], connectivity=8)
        return int(np.count_nonzero(stats[1:, along] >= share * size))

    return reaching(horizontal, cv2.CC_STAT_WIDTH, x1 - x0) >= 2 and reaching(vertical, cv2.CC_STAT_HEIGHT, y1 - y0) >= 1


def _shrunk(grey: np.ndarray) -> np.ndarray:
    """The image at half its resolution, each pixel the darkest of the four it stands for."""
    return np.asarray(cv2.erode(grey, np.ones((_SHRINK, _SHRINK), np.uint8))[::_SHRINK, ::_SHRINK])


def _ink(shrunk: np.ndarray) -> np.ndarray:
    """Which pixels of the shrunk image are ink: 1 for ink, 0 for paper."""
    return cv2.threshold(shrunk, _INK - 1, 1, cv2.THRESH_BINARY_INV)[1]


def _light_ink(shrunk: np.ndarray) -> np.ndarray:
    """Which pixels of the shrunk image are darker than what is around them: 1 for those of thin
    marks, light ones too, 0 for paper and for shading."""
    around = cv2.morphologyEx(shrunk, cv2.MORPH_CLOSE, np.ones((_AROUND, _AROUND), np.uint8))
    return cv2.threshold(cv2.subtract(around, shrunk), _CONTRAST - 1, 1, cv2.THRESH_BINARY)[1]


def _cells(rules: np.ndarray) -> list[tuple[int, int, int, int]]:
    """The spaces that the rules close off, each as (x0, y0, x1, y1) in the rules' pixels."""
    count, _, stats, _ = cv2.connectedComponentsWithStats((~rules).astype(np.uint8), connectivity=4)
    height, width = rules.shape
    return [
        (int(x), int(y), int(x + cell_width), int(y + cell_height))
        for x, y, cell_width, cell_height, _ in stats[1:count]
        if x > 0 and y > 0 and x + cell_width < width and y + cell_height < height
    ]


def _grid(cells: list[Box], tolerance: float) -> Grid | PartRules | None:
    """The grid the cells make: the lines their edges lie on, each cell's place and spans along
    them. A space too narrow to make a row or column, as between the two rules of a double
    rule, is no cell. Part rules when a cell covers the same place as another, as when part of a
    rule was not found and the space it would have closed off is no rectangle, or when the cells
    make one row of two or more; None when they make one cell, or none."""
    if not cells:
        return None
    columns = _lines([edge for cell in cells for edge in (cell[0], cell[2])], tolerance)
    rows = _lines([edge for cell in cells for edge in (cell[1], cell[3])], tolerance)
    box = (columns[0], rows[0], columns[-1], rows[-1])
    placed: list[GridCell] = []
    covered: set[tuple[int, int]] = set()
    for x0, y0, x1, y1 in cells:
        left, right = _nearest(columns, x0), _nearest(columns, x1)
        top, bottom = _nearest(rows, y0), _nearest(rows, y1)
        places = {(row, column) for row in range(top, bottom) for column in range(left, right)}
        if not places:
            continue
        if places & covered:
            return PartRules(box, tuple(columns), len(rows) - 1)
        covered |= places
        placed.append(GridCell((columns[left], rows[top], columns[right], rows[bottom]), top, left, bottom - top, right - left))
    if len(placed) < 2:
        return None
    if len(rows) == 2:
        return PartRules(box, tuple(columns), 1)
    return Grid(box, len(rows) - 1, len(columns) - 1, tuple(placed))


def _lines(edges: list[float], tolerance: float) -> list[float]:
    """Where the grid's lines lie: edges closer than the tolerance lie on the same line, which is
    half way between them, as the edges of two cells lie on either side of the rule between them."""
    groups: list[list[float]] = []
    for edge in sorted(edges):
        if groups and edge - groups[-1][-1] <= tolerance:
            groups[-1].append(edge)
        else:
            groups.append([edge])
    return [(group[0] + group[-1]) / 2 for group in groups]


def _nearest(lines: list[float], edge: float) -> int:
    return min(range(len(lines)), key=lambda index: abs(lines[index] - edge))
