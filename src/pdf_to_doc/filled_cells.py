"""Filled cells: the cells of a table without text whose shading is their content, such as the months in
which a task runs on a schedule chart. Told from the page's image, by one rule on OCR pages and text pages."""

from collections.abc import Callable, Iterable
from itertools import pairwise

import cv2
import numpy as np

from pdf_to_doc.grids import Grid, GridCell

# A cell is measured inside its rules, clear of them by this share of its shorter side.
_CLEAR = 0.2
# Its grey is told in squares of this many pixels a side, at 300 dpi: a shade printed in dots is no
# longer dots, and a speck is little of any square.
_SQUARE = 5
# The empty cells are paper as far as their greys, from the lightest on, lie no further apart than
# this, as paper lit unevenly shades off (see `_paper`); those after a wider step are filled. On the
# sample contracts every empty cell with no fill was as light as the paper, and the lightest fill, a
# grey printed in lines, was 8 levels darker.
_STEP = 5
# A fill is even: a tenth of its squares at either end lie no further apart than this. A picture in a cell,
# such as a logo or a QR code, is not; those of the sample contracts lay 150 levels apart or more.
_EVEN = 60
# It covers its cell: its lightest squares, but for this share of them, are darker than the paper too. A
# letter of a watermark, printed pale and large across the table, leaves paper in the cells it crosses.
_BUT_FOR = 10
# A text covers less than three quarters of its cell, so the lightest quarter shows what it lies on.
_BEHIND_TEXT = 75


def filled_cells(
    grids: Iterable[Grid], holds_text: Callable[[GridCell], bool], grey: np.ndarray, scale: float = 1.0
) -> set[GridCell]:
    """The filled cells of the page's tables, on its grey image, `scale` of its pixels to one unit of the grids."""
    return {cell for grid in grids for cell in _filled_in_table(grid, holds_text, grey, scale)}


def _filled_in_table(grid: Grid, holds_text: Callable[[GridCell], bool], grey: np.ndarray, scale: float) -> set[GridCell]:
    """The filled cells of one table.

    Shading can also only decorate: a heading, a total, a part of the table that is not used, or every
    other row of a form. So a cell with no text counts when it is filled, no cell with text in its rows
    is, none of its rows is filled from end to end, and its rows or its columns hold a cell with neither
    text nor fill, which it would otherwise read the same as. A merged cell is in the columns of another
    only when that one spans them all."""
    cells = [cell for cell in grid.cells if cell.ruled]
    empty = [cell for cell in cells if not holds_text(cell)]
    greys = {cell: _squares(cell, grey, scale) for cell in empty}
    levels = {cell: float(np.median(squares)) for cell, squares in greys.items() if squares.size}
    if not levels:
        return set()
    behind_text = {
        cell: float(np.percentile(squares, _BEHIND_TEXT))
        for cell in cells
        if cell not in greys and (squares := _squares(cell, grey, scale)).size
    }
    paper = _paper(list(levels.values()), list(behind_text.values()))
    blank = [cell for cell, level in levels.items() if level >= paper]
    shaded_rows = {row for cell, level in behind_text.items() if level < paper - _STEP for row in _rows(cell)}

    def is_filled(cell: GridCell) -> bool:
        lightest, darkest = np.percentile(greys[cell], (100 - _BUT_FOR, 10))
        return bool(levels[cell] < paper and lightest < paper and lightest - darkest <= _EVEN)

    filled = {cell for cell in levels if is_filled(cell)}
    not_all_filled = {row for cell in grid.cells if cell not in filled for row in _rows(cell)}
    return {
        cell
        for cell in filled
        if not shaded_rows & _rows(cell)
        and _rows(cell) <= not_all_filled
        and any(_rows(cell) & _rows(other) or _columns(cell) <= _columns(other) for other in blank)
    }


def _paper(empty: list[float], behind_text: list[float]) -> float:
    """The darkest grey that is still paper, of a table's empty cells: the greys no wider step parts from the
    one nearest to the lightest its texts lie on, or from the lightest where it has no text. One cell can be
    lighter than the paper, as under correction tape."""
    lightest_first = sorted(empty, reverse=True)
    near = max(behind_text, default=lightest_first[0])
    start = min(range(len(empty)), key=lambda place: abs(lightest_first[place] - near))
    from_there = lightest_first[start:]
    return next((level for level, darker in pairwise(from_there) if level - darker > _STEP), from_there[-1])


def _squares(cell: GridCell, grey: np.ndarray, scale: float) -> np.ndarray:
    """The mean grey of each small square of the cell, inside its rules; none when it has no inside."""
    x0, y0, x1, y1 = (edge * scale for edge in cell.box)
    clear = _CLEAR * min(x1 - x0, y1 - y0)
    inside = grey[round(max(y0 + clear, 0)) : round(y1 - clear), round(max(x0 + clear, 0)) : round(x1 - clear)]
    if not inside.size:
        return np.empty(0)
    height, width = inside.shape
    return np.asarray(cv2.resize(inside, (max(width // _SQUARE, 1), max(height // _SQUARE, 1)), interpolation=cv2.INTER_AREA))


def _rows(cell: GridCell) -> set[int]:
    return set(range(cell.row, cell.row + cell.rowspan))


def _columns(cell: GridCell) -> set[int]:
    return set(range(cell.column, cell.column + cell.colspan))
