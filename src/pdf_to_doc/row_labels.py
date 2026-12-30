"""Row labels: text set outside a ruled table, level with its rows, that belongs to the table.
Budget sheets often rule only their numbers. Shared by OCR pages, whose text is the engine's
boxes, and text pages, whose text is the text layer's words."""

from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from typing import Literal

from pdf_to_doc.columns import Placed, printed_lines
from pdf_to_doc.grids import Box, Grid, GridCell
from pdf_to_doc.layout import CellLine, first_word_width

Side = Literal["left", "right"]

# Text beside a row is level with the row's own when their middles are closer than this share of
# the font size, and the rows of two tables side by side meet when their lines are. On the samples'
# budget sheets, every label was within 0.21 of its row's text, and such tables' lines within 0.15.
_LEVEL = 1 / 3
# Text that reaches further than this many font sizes out of its row, or over the rule beside it, is
# not the row's alone, as `ocr._THROUGH_A_RULE` tells the text of two cells. A box round tall marks
# reached 0.58 out of its row on the synthetic budget sheet; those of a header printed down the
# side of the samples' pages, 7 or more.
_REACH = 1.0
# Pieces of a printed line no further apart than this many font sizes are words of one text. A space
# is about a quarter of one; a label and the heading beside it were 0.69 apart on the synthetic
# budget sheet.
_SPACE = 0.5
# Text taller than this many font sizes, and taller than it is wide, is printed down the page. A box
# round one line is about 1.5 tall, and those headers reached 7 or more out of a row.
_DOWN_THE_PAGE = 3.0
# At least this many rows have a label, so that a line that happens to be level makes none.
_LABELLED_ROWS = 2
# A line above or below the text beside a table runs on from it when it is no further from it than
# this many times the least distance between that text's lines, taken as two of the table's shortest
# rows at most.
_NEXT_LINE = 1.25
# Such text is a paragraph when at least this share of its lines wrap into the next. On the samples,
# two lines in three did beside one table, whose labels are all short; and columns of text there,
# with a made-up table of two rows beside them at random, were taken for labels 15% of the time
# without this rule and 4% with it.
_WRAPPING = 0.7
# Above or below the shorter of two tables side by side, a paragraph has at least this many such
# lines: a title over the table's headings can look like one.
_WRAPPED_LINES = 2


def with_row_labels[P: Placed](
    grids: Sequence[Grid],
    in_cells: dict[GridCell, list[P]],
    outside: Sequence[P],
    size: float,
    incomplete: Sequence[Box] = (),
) -> tuple[tuple[Grid, ...], dict[GridCell, list[P]], tuple[P, ...]]:
    """The ruled tables with the text beside them that is theirs, the text in each cell, and the
    text left outside. `size` is the font size, in the unit of the boxes, and `incomplete` is where
    the page's incomplete tables lie: no table takes text, or joins another, across one.

    Tables side by side on the same rows are one table. A table's row labels are its first column.
    The text to the right of a table with row labels, such as each row's share of a total, is its
    last. Where it is not sure, as with a paragraph beside a table, the text stays outside."""
    tables = _Tables(grids, in_cells, outside, size, incomplete)
    tables.join_side_by_side()
    # The text between two tables labels the rows of the one to its right, if it can.
    labelled = [wider for grid in list(tables.grids) if (wider := tables.with_column(grid, "left"))]
    for grid in labelled:
        tables.with_column(grid, "right")
    return tuple(tables.grids), tables.in_cells, tuple(tables.outside)


def down_the_page(box: Box, size: float) -> bool:
    """Whether text in the box is printed down the page, such as a header along its edge."""
    x0, top, x1, bottom = box
    return bottom - top > max(x1 - x0, _DOWN_THE_PAGE * size)


class _Tables[P: Placed]:
    """The page's ruled tables, the text in their cells and the text outside them, as text is taken in."""

    def __init__(
        self,
        grids: Sequence[Grid],
        in_cells: dict[GridCell, list[P]],
        outside: Sequence[P],
        size: float,
        incomplete: Sequence[Box],
    ) -> None:
        self.grids = list(grids)
        self.in_cells = dict(in_cells)
        self.outside = list(outside)
        self.size = size
        self.incomplete = incomplete

    def _tables_but(self, *grids: Grid) -> list[Box]:
        """Where the page's other tables lie, the incomplete ones included."""
        return [*(other.box for other in self.grids if not any(other is grid for grid in grids)), *self.incomplete]

    def _texts_outside(self) -> list[P]:
        """The text outside the tables, without the blanks a text layer holds between words."""
        return [text for text in self.outside if text.text.strip()]

    def join_side_by_side(self) -> None:
        """Make one table of each two side by side whose rows meet, until there are none."""
        while pair := next(
            (
                (left, right, joined)
                for left in self.grids
                for right in self.grids
                if left.box[2] <= right.box[0] and (joined := self._joined(left, right))
            ),
            None,
        ):
            left, right, (grid, moved, taken) = pair
            self._put_for(left, grid, moved, taken)
            self.grids.remove(right)

    def _joined(self, left: Grid, right: Grid) -> tuple[Grid, dict[GridCell, GridCell], dict[GridCell, list[P]]] | None:
        """The two tables as one, where each of their cells goes, and the text it takes in: the text
        above and below the shorter one's rules, such as its headings, in the columns it lies in.
        None when a line around the shorter one's rows meets none of the other's, or two meet the
        same one, when text or another table lies between them, when the text above and below is not
        level with the other's rows, does not fit in those columns or is a paragraph, or when either
        grid is not regular."""
        if not (_regular(left) and _regular(right)):
            return None
        longer, shorter = (left, right) if left.rows >= right.rows else (right, left)
        rows = _grid_lines(longer, 1)
        met = [
            next((number for number, line in enumerate(rows) if abs(line - edge) <= _LEVEL * self.size), None)
            for edge in _grid_lines(shorter, 1)
        ]
        meets = [number for number in met if number is not None]
        if len(meets) < len(met) or len(set(meets)) < len(met):
            return None
        between = (left.box[2], rows[0], right.box[0], rows[-1])
        if any(_inside(text, between) for text in self._texts_outside()) or any(
            _overlap(box, between) for box in self._tables_but(left, right)
        ):
            return None
        shift = {id(left): 0, id(right): left.columns}
        moved = {cell: replace(cell, column=cell.column + shift[id(longer)]) for cell in longer.cells}
        for cell in shorter.cells:
            row, end = meets[cell.row], meets[cell.row + cell.rowspan]
            moved[cell] = replace(cell, row=row, rowspan=end - row, column=cell.column + shift[id(shorter)])
        unruled = [
            GridCell((x0, y0, x1, y1), row, column + shift[id(shorter)], ruled=False)
            for row, (y0, y1) in enumerate(pairwise(rows))
            if not meets[0] <= row < meets[-1]
            for column, (x0, x1) in enumerate(pairwise(_grid_lines(shorter, 0)))
        ]
        loose = [text for text in self._texts_outside() if not down_the_page(text.box, self.size)]
        taken = {cell: texts for cell in unruled if (texts := [text for text in loose if _inside(text, cell.box)])}
        if not all(
            self._level(texts, longer, cell.row) and all(self._fits(text, cell.box) for text in texts)
            for cell, texts in taken.items()
        ):
            return None
        if not self._stands_apart(shorter, [text for texts in taken.values() for text in texts]):
            return None
        box = (left.box[0], longer.box[1], right.box[2], longer.box[3])
        return Grid(box, longer.rows, left.columns + right.columns, (*moved.values(), *unruled)), moved, taken

    def with_column(self, grid: Grid, side: Side) -> Grid | None:
        """The table, now with the text on that side of it as a column of its own; None when the text
        is not the table's, and nothing changes."""
        if not _regular(grid):
            return None
        rows = list(pairwise(_grid_lines(grid, 1)))
        beside = self._beside(grid, side)
        by_row = [[text for text in beside if top <= _middle(text) < bottom] for top, bottom in rows]
        if not self._belongs(grid, side, by_row):
            return None
        x0, top, x1, bottom = grid.box
        if side == "left":
            start, end, column = min(text.box[0] for text in beside), x0, 0
        else:
            start, end, column = x1, max(text.box[2] for text in beside), grid.columns
        # A cell on the right is twice as wide as its text needs, so that no line looks wrapped for
        # want of room: two numbers in one row are not run together.
        edge = end if side == "left" else 2 * end - start
        cells = [GridCell((start, row[0], edge, row[1]), number, column, ruled=False) for number, row in enumerate(rows)]
        moved = {cell: replace(cell, column=cell.column + (side == "left")) for cell in grid.cells}
        wider = Grid((min(start, x0), top, max(end, x1), bottom), grid.rows, grid.columns + 1, (*cells, *moved.values()))
        self._put_for(grid, wider, moved, {cell: texts for cell, texts in zip(cells, by_row) if texts})
        return wider

    def _runs(self) -> list[list[P]]:
        """The text outside the tables, printed line by printed line, each cut where it leaves a gap."""
        runs: list[list[P]] = []
        for line in printed_lines(tuple(text for text in self.outside if not down_the_page(text.box, self.size))):
            for text in line:
                if text is line[0] or text.box[0] - max(before.box[2] for before in runs[-1]) > _SPACE * self.size:
                    runs.append([])
                runs[-1].append(text)
        return runs

    def _put_for(self, grid: Grid, wider: Grid, moved: dict[GridCell, GridCell], taken: dict[GridCell, list[P]]) -> None:
        """Put the wider table in the grid's place, its cells moved and the text it takes in."""
        self.grids[self.grids.index(grid)] = wider
        self.in_cells = {moved.get(cell, cell): texts for cell, texts in self.in_cells.items()} | taken
        self.outside = [text for text in self.outside if not any(_among(text, texts) for texts in taken.values())]

    def _beside(self, grid: Grid, side: Side) -> list[P]:
        """The text outside every table between the grid's top and its bottom, on that side of it, with
        no other table between them. Text printed down the page, such as a header, is beside no row."""
        between = [box for box in self._tables_but(grid) if (box[2] <= grid.box[0] if side == "left" else box[0] >= grid.box[2])]

        def hidden(text: P) -> bool:
            return any(
                box[1] <= _middle(text) <= box[3] and (_across(text) < box[2] if side == "left" else _across(text) > box[0])
                for box in between
            )

        return [
            text
            for text in self._texts_outside()
            if grid.box[1] <= _middle(text) < grid.box[3]
            and (_across(text) < grid.box[0] if side == "left" else _across(text) > grid.box[2])
            and not hidden(text)
            and not down_the_page(text.box, self.size)
        ]

    def _belongs(self, grid: Grid, side: Side, by_row: list[list[P]]) -> bool:
        """Whether the text beside each row is the table's: level with the row wherever the row holds
        text of its own, within the row, clear of the rules, and no running text. Labels, on the left, stand
        beside at least half of the table's rows, and level with two or more."""
        labelled = [row for row, texts in enumerate(by_row) if texts]
        level = [row for row in labelled if self._level(by_row[row], grid, row)]
        if not level:
            return False
        if side == "left" and (len(level) < _LABELLED_ROWS or 2 * len(labelled) < grid.rows):
            return False
        for row, texts in enumerate(by_row):
            if texts and row not in level and self._holds_its_own(grid, row):
                return False
            if any(self._outreaches(text, grid, row, side) for text in texts):
                return False
        return not self._running_text(grid, side, [text for texts in by_row for text in texts])

    def _held(self, grid: Grid, row: int) -> list[P]:
        """The text in the row's cells, the cells merged down into it included."""
        return [
            text
            for cell in grid.cells
            if cell.row <= row < cell.row + cell.rowspan
            for text in self.in_cells.get(cell, [])
            if text.text.strip()
        ]

    def _holds_its_own(self, grid: Grid, row: int) -> bool:
        """Whether a cell of that row alone holds text. The text of a cell merged down several rows
        lies midway down them, so it says nothing of where one row's text lies."""
        return any(
            text.text.strip()
            for cell in grid.cells
            if cell.row == row and cell.rowspan == 1
            for text in self.in_cells.get(cell, [])
        )

    def _fits(self, text: P, column: Box) -> bool:
        """Whether the text lies between the sides of the column."""
        reach = _REACH * self.size
        return column[0] - reach <= text.box[0] and text.box[2] <= column[2] + reach

    def _stands_apart(self, table: Grid, taken: list[P]) -> bool:
        """Whether the text taken in above and below the table is no paragraph: no line of it runs on
        past the table's sides, and its lines do not wrap into each other."""
        column = []
        for run in self._runs():
            if all(self._fits(text, table.box) for text in run):
                column += run
            elif any(_among(text, taken) for text in run):
                return False
        above = [text for text in taken if _middle(text) < table.box[1]]
        below = [text for text in taken if _middle(text) >= table.box[3]]
        for block in (above, below):
            wraps, _ = self._wraps(table, column, block) if block else ([], False)
            if sum(wraps) >= _WRAPPED_LINES and _mostly(wraps):
                return False
        return True

    def _level(self, texts: list[P], grid: Grid, row: int) -> bool:
        """Whether the first line of the text is level with text in the row."""
        first = printed_lines(tuple(texts))[0][0]
        return any(abs(_middle(first) - _middle(text)) <= _LEVEL * self.size for text in self._held(grid, row))

    def _outreaches(self, text: P, grid: Grid, row: int, side: Side) -> bool:
        """Whether the text reaches out of its row, or over a rule into the table."""
        rows, reach = _grid_lines(grid, 1), _REACH * self.size
        if text.box[1] < rows[row] - reach or text.box[3] > rows[row + 1] + reach:
            return True
        ruled = [cell.box for cell in grid.cells if cell.ruled and cell.row <= row < cell.row + cell.rowspan]
        if side == "left":
            return any(text.box[2] - reach > box[0] for box in ruled)
        return any(text.box[0] + reach < box[2] for box in ruled)

    def _running_text(self, grid: Grid, side: Side, beside: list[P]) -> bool:
        """Whether the text beside the table is part of a paragraph: it runs on into the line above it
        or below it, and most of its lines wrap into the next. A line wraps when the next line's
        first word would not have fitted after it in the widest line. A line above or below that
        runs on across the table is not of that text, whole on a scan or word by word on a text page."""
        reach = _REACH * self.size
        column = [
            text
            for run in self._runs()
            for text in run
            if _among(text, beside)
            or (run[-1].box[2] <= grid.box[0] + reach if side == "left" else run[0].box[0] >= grid.box[2] - reach)
        ]
        wraps, runs_on = self._wraps(grid, column, beside)
        return runs_on and _mostly(wraps)

    def _wraps(self, grid: Grid, column: list[P], some: list[P]) -> tuple[list[bool], bool]:
        """Whether each line wraps into the next, of some of a column's text and the lines close above
        and below it, and whether that text runs on so into the line above it or below it."""
        printed = printed_lines(tuple(column))
        inside = [number for number, texts in enumerate(printed) if any(_among(text, some) for text in texts)]
        lines = [_cell_line(texts, self.size) for texts in printed]
        first, last = inside[0], inside[-1]
        apart = [after.centre - before.centre for before, after in pairwise(lines[first : last + 1])]
        shortest_row = min(bottom - top for top, bottom in pairwise(_grid_lines(grid, 1)))
        next_line = _NEXT_LINE * min([*apart, 2 * shortest_row])
        start, end = first, last
        while start and lines[start].centre - lines[start - 1].centre <= next_line:
            start -= 1
        while end + 1 < len(lines) and lines[end + 1].centre - lines[end].centre <= next_line:
            end += 1
        widest = max(line.x1 - line.x0 for line in lines[start : end + 1])
        wraps = {
            number: line.x1 - line.x0 + first_word_width(following) > widest and following.x0 <= line.x0 + self.size
            for number, (line, following) in enumerate(pairwise(lines[start : end + 1]), start)
        }
        return list(wraps.values()), wraps.get(first - 1, False) or wraps.get(last, False)


def _mostly(wraps: list[bool]) -> bool:
    return sum(wraps) >= _WRAPPING * len(wraps)


def _among(text: Placed, texts: Sequence[Placed]) -> bool:
    """Whether the text is one of these, and not only equal to one."""
    return any(text is other for other in texts)


def _cell_line(texts: Sequence[Placed], size: float) -> CellLine:
    """A printed line, and where it sits."""
    text = " ".join(text.text.strip() for text in texts)
    return CellLine(text, texts[0].box[0], max(text.box[2] for text in texts), _middle(texts[0]), size)


def _grid_lines(grid: Grid, axis: Literal[0, 1]) -> list[float]:
    """Where the lines around the grid's columns lie (axis 0), or around its rows (axis 1)."""
    starts = {(cell.column, cell.row)[axis]: cell.box[axis] for cell in grid.cells}
    ends = {(cell.column + cell.colspan, cell.row + cell.rowspan)[axis]: cell.box[axis + 2] for cell in grid.cells}
    return [line for _, line in sorted((ends | starts).items())]


def _regular(grid: Grid) -> bool:
    """Whether a cell's edge lies on each of the grid's lines, one after the other, as when its rows and
    columns were counted along them. PyMuPDF counts its own."""
    counts = (grid.columns, grid.rows)
    return all(
        len(lines := _grid_lines(grid, axis)) == counts[axis] + 1 and all(before < after for before, after in pairwise(lines))
        for axis in (0, 1)
    )


def _overlap(box: Box, other: Box) -> bool:
    return box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3]


def _inside(text: Placed, area: Box) -> bool:
    return area[0] <= _across(text) < area[2] and area[1] <= _middle(text) < area[3]


def _middle(text: Placed) -> float:
    return (text.box[1] + text.box[3]) / 2


def _across(text: Placed) -> float:
    return (text.box[0] + text.box[2]) / 2
