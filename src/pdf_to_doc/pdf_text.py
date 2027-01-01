"""Reads the text layer of PDF pages: printed rows, and ruled tables with their cells."""

from dataclasses import dataclass, replace
from statistics import median
from typing import Any

import numpy as np
import pymupdf

from pdf_to_doc.filled_cells import filled_cells
from pdf_to_doc.grids import Grid, GridCell
from pdf_to_doc.layout import EDGE_BAND, Box, CellLine, PageRows, PlacedImage, PlacedTable, RawCell, Row, set_among, turned_to_read
from pdf_to_doc.marks import MarkedStretch, PlacedMark, Upright, marked_stretches
from pdf_to_doc.model import LARGEST_PAGE
from pdf_to_doc.pdf_images import placed_images
from pdf_to_doc.row_labels import down_the_page, with_row_labels
from pdf_to_doc.thai import is_thai

# PyMuPDF's defaults, except that a glyph with no Unicode mapping comes out as
# U+FFFD (visible, and countable when validating the text layer) instead of
# U+0000 (invisible in the output).
_FLAGS = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_CID_FOR_UNKNOWN_UNICODE
# A gap wider than this share of the font size separates two words; wider than
# the column gap, it separates them whatever their script, as a tab stop does.
_WORD_GAP = 0.2
_COLUMN_GAP = 2.0
# Within a printed line, a gap wider than this share of the font size ends a word,
# for deciding which table cell the word belongs to.
_WORD_BREAK_GAP = 0.5
# Cell edges closer than this (points) are the same grid line.
_GRID_TOLERANCE = 1.0
# How tall a letter without marks is taken to be, as a share of the font size, for telling whether
# a mark covers it. Fonts differ: a capital is about 0.7, and a Thai consonant 0.4 to 0.6.
_LETTER_HEIGHT = 0.6
# Lines whose baselines differ by less than this share of the font size are on one row.
_BASELINE_TOLERANCE = 0.3

# A printed line runs up or down the page when this much of its direction does: give or take 8 degrees.
_QUARTER_TURN = 0.99

# What fills a table's cells is looked at on a render of the page of 144 dpi.
_FILL_ZOOM = 2.0

# PyMuPDF's table finder otherwise prints a suggestion to install another package.
pymupdf.no_recommend_layout()


@dataclass(frozen=True)
class _Char:
    text: str
    box: Box
    size: float
    bold: bool
    line: int  # index of the printed line it belongs to
    turn: int  # how far a reader turns the page clockwise to read it: 90 or 270 for sideways text
    # The line up the character through its middle, as it lies on the page, whichever way its box is turned to be read.
    upright: Upright


@dataclass(frozen=True)
class _Word:
    """Characters that belong together; a word goes to one table cell, never split."""

    chars: tuple[_Char, ...]

    @property
    def text(self) -> str:
        return "".join(char.text for char in self.chars)

    @property
    def turn(self) -> int:
        """How far a reader turns the page clockwise to read it, as its characters have it."""
        return self.chars[0].turn

    @property
    def box(self) -> Box:
        """Where the word is seen: without the spaces after it."""
        return _around([char.box for char in self.chars if not char.text.isspace()] or [char.box for char in self.chars])

    @property
    def start(self) -> float:
        return self.chars[0].box[0]

    @property
    def baseline(self) -> float:
        return max(char.box[3] for char in self.chars)

    def centre_inside(self, box: Box) -> bool:
        x0, y0, x1, y1 = _around([char.box for char in self.chars])
        return _inside((x0 + x1) / 2, (y0 + y1) / 2, box)

    def starts_inside(self, box: Box) -> bool:
        first = self.chars[0].box
        return _inside((first[0] + first[2]) / 2, (first[1] + first[3]) / 2, box)


def _around(boxes: list[Box]) -> Box:
    return min(box[0] for box in boxes), min(box[1] for box in boxes), max(box[2] for box in boxes), max(box[3] for box in boxes)


def _inside(x: float, y: float, box: Box) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def text_rows(page: pymupdf.Page, marks: tuple[PlacedMark, ...] = ()) -> PageRows:
    """The page's text layer, and the images drawn on it, placed on the page as it is shown.
    Every character ends up exactly once: in a table cell, or in a row. The rows, and the lines in
    the cells, carry those of the page's `marks` that lie on them."""
    layout = _as_shown(page)
    images = placed_images(layout["blocks"])
    lines = [line for block in layout["blocks"] if block["type"] == 0 for line in block["lines"]]
    words = [word for index, line in enumerate(lines) for word in _words(index, line)]
    outside = tuple(words)
    grids: list[Grid] = []
    in_cells: dict[GridCell, list[_Word]] = {}
    for table in _ruled_tables(page):
        grid = _grid(table)
        held, outside = _in_cells(grid, outside)
        grids.append(grid)
        in_cells |= held
    if grids and words:
        size = median(char.size for word in words for char in word.chars)
        # Told by whole lines: a short word of a line printed down the page is no taller than others.
        upright = {
            index
            for index, line in enumerate(lines)
            if (boxes := [char["bbox"] for span in line["spans"] for char in span["chars"]])
            and not down_the_page(_around(boxes), size)
        }
        down = [word for word in outside if word.chars[0].line not in upright]
        across = [word for word in outside if word.chars[0].line in upright]
        labelled, in_cells, outside = with_row_labels(grids, in_cells, across, size)
        grids, outside = list(labelled), (*outside, *down)
    filled = _filled_cells(page, grids, in_cells)
    tables = tuple(_placed_table(grid, in_cells, filled, marks) for grid in grids)
    left_by_line: dict[int, list[_Char]] = {}
    for word in outside:
        for char in word.chars:
            left_by_line.setdefault(char.line, []).append(char)
    rows = tuple(
        _row(chars, marks) for _, chars in sorted(left_by_line.items()) if any(not char.text.isspace() for char in chars)
    )
    return PageRows(rows=rows, width=page.rect.width, height=page.rect.height, tables=tables, images=images, marks=marks)


def kept_pictures(page: pymupdf.Page) -> tuple[PlacedImage, ...]:
    """The images `text_rows` places on the page, each carrying the picture itself, as kept images
    show it. Read again for the pages that need them alone, as making the pictures takes time."""
    return placed_images(_as_shown(page)["blocks"], keep=True)


def _as_shown(page: pymupdf.Page) -> dict[str, Any]:
    """PyMuPDF's reading of the page's text layer and images, on the page as it is shown.

    PyMuPDF reads the text layer on the page as stored, before its rotation turns it
    upright. Rendering and the table finder see the page as shown, so the text layer is
    read turned the same way, and clipped to the page as shown.
    """
    shown = page.get_textpage(clip=page.rect, flags=_FLAGS, matrix=page.rotation_matrix)
    layout: dict[str, Any] = page.get_text("rawdict", textpage=shown)
    return layout


def _words(index: int, line: dict[str, Any]) -> list[_Word]:
    """Split a printed line at spaces and wide gaps; spaces stay with the word before them."""
    words: list[list[_Char]] = []
    previous: _Char | None = None
    turn = _turn(line)
    for span in line["spans"]:
        bold = _is_bold(span)
        for raw in span["chars"]:
            x0, y0, x1, y1 = raw["bbox"]
            upright = _upright((x0, y0, x1, y1), raw["origin"], line["dir"], span["size"])
            char = _Char(raw["c"], (x0, y0, x1, y1), span["size"], bold, index, turn, upright)
            starts_word = (
                previous is None
                or (previous.text.isspace() and not char.text.isspace())
                or char.box[0] - previous.box[2] > _WORD_BREAK_GAP * char.size
            )
            if starts_word:
                words.append([char])
            else:
                words[-1].append(char)
            previous = char
    return [_Word(tuple(chars)) for chars in words]


def _upright(box: Box, origin: tuple[float, float], along: tuple[float, float], size: float) -> Upright:
    """The line up a character through its middle, from its baseline, which starts at `origin` and
    runs in the direction `along` (see `Upright`)."""
    (x0, y0, x1, y1), (start_x, start_y), (along_x, along_y) = box, origin, along
    half_way = ((x0 + x1) / 2 - start_x) * along_x + ((y0 + y1) / 2 - start_y) * along_y
    foot_x, foot_y = start_x + half_way * along_x, start_y + half_way * along_y
    height = _LETTER_HEIGHT * size
    return (foot_x, foot_y), (foot_x + height * along_y, foot_y - height * along_x)


def _turn(line: dict[str, Any]) -> int:
    """How far a reader turns the page clockwise to read the printed line: 90 when it runs up the page,
    270 when it runs down it, and otherwise 0."""
    _, down = line["dir"]
    if abs(down) < _QUARTER_TURN:
        return 0
    return 90 if down < 0 else 270


def _row(chars: list[_Char], marks: tuple[PlacedMark, ...]) -> Row:
    text, placed = _spaced(chars)
    return Row(
        text=text,
        x0=min(char.box[0] for char in chars),
        y0=min(char.box[1] for char in chars),
        x1=max(char.box[2] for char in chars),
        y1=max(char.box[3] for char in chars),
        size=round(max(char.size for char in chars), 1),
        bold=all(char.bold for char in chars if not char.text.isspace()),
        marks=_stretches_on(text, placed, marks),
        stretches=tuple(_row(stretch, marks) for stretch in _set_apart(chars)),
        turn=chars[0].turn or (180 if _stands_on_its_head(chars[0]) else 0),
    )


def _stands_on_its_head(char: _Char) -> bool:
    foot, top = char.upright
    return top[1] > foot[1]


def _set_apart(chars: list[_Char]) -> list[list[_Char]]:
    """The characters of a printed line in the stretches that wide spaces set apart, without the spaces at
    their ends; none when the line has no such spaces, within it or at its ends."""
    stretches: list[tuple[int, int]] = []  # the first character of each, and the one after its last
    for number, char in enumerate(chars):
        if char.text.isspace():
            continue
        if stretches and char.box[0] - chars[stretches[-1][1] - 1].box[2] <= _COLUMN_GAP * char.size:
            stretches[-1] = (stretches[-1][0], number + 1)
        else:
            stretches.append((number, number + 1))
    return [] if stretches == [(0, len(chars))] else [chars[first:end] for first, end in stretches]


def _stretches_on(text: str, placed: list[_Char | None], marks: tuple[PlacedMark, ...]) -> tuple[MarkedStretch, ...]:
    """Where the marks lie on a printed line's text, made from the characters `placed` (see `_spaced`)."""
    return marked_stretches(text, [char.upright if char else None for char in placed], marks) if marks else ()


def _ruled_tables(page: pymupdf.Page) -> list[Any]:
    """Ruled tables on the page, leaving out tables inside other tables, and boxes at
    the page edge, which are ruled headers and footers (page furniture) more often."""
    if not _has_rules(page):
        return []
    found = page.find_tables().tables
    band = EDGE_BAND * page.rect.height
    return [
        table
        for table in found
        if not any(other is not table and pymupdf.Rect(other.bbox).contains(pymupdf.Rect(table.bbox)) for other in found)
        and not (table.bbox[3] <= band or table.bbox[1] >= page.rect.height - band)
    ]


def _has_rules(page: pymupdf.Page) -> bool:
    """Whether the page draws any lines or boxes; a ruled table needs them."""
    return any(item[0] in ("l", "re", "qu") for drawing in page.get_cdrawings() for item in drawing["items"])


def _grid(table: Any) -> Grid:
    """The table's cells as PyMuPDF found them, each with its row, its column and its spans."""
    boxes = [box for row in table.rows for box in row.cells if box]
    column_lines = _grid_lines([box[0] for box in boxes] + [box[2] for box in boxes])
    row_lines = _grid_lines([box[1] for box in boxes] + [box[3] for box in boxes])
    cells: list[GridCell] = []
    covered: set[tuple[int, int]] = set()
    for row_index, row in enumerate(table.rows):
        for column_index, box in enumerate(row.cells):
            if not box or (row_index, column_index) in covered:
                continue
            cell = GridCell(
                tuple(box), row_index, column_index, _span(row_lines, box[1], box[3]), _span(column_lines, box[0], box[2])
            )
            covered |= cell.places
            cells.append(cell)
    return Grid(tuple(table.bbox), len(table.rows), max(len(row.cells) for row in table.rows), tuple(cells))


def _in_cells(grid: Grid, words: tuple[_Word, ...]) -> tuple[dict[GridCell, list[_Word]], tuple[_Word, ...]]:
    """The words in each cell of the grid, and the words outside it.

    Words are assigned whole, never clipped to the cell box: vowels and tone
    marks reach past a tight box, and text can spill over a rule. A word belongs
    to the cell holding its centre, or else to the cell it starts in, as when
    the last column's text runs past the table's edge.
    """
    held: dict[GridCell, list[_Word]] = {}
    outside: list[_Word] = []
    for word in words:
        home = next((cell for cell in grid.cells if word.centre_inside(cell.box)), None) or next(
            (cell for cell in grid.cells if word.starts_inside(cell.box)), None
        )
        if home:
            held.setdefault(home, []).append(word)
        else:
            outside.append(word)
    return held, tuple(outside)


def _filled_cells(page: pymupdf.Page, grids: list[Grid], in_cells: dict[GridCell, list[_Word]]) -> set[GridCell]:
    """The filled cells of the page's tables, told from what the page draws in them, without a reader's
    own marks over it, such as a highlight. The page is drawn only when some cell holds no text."""

    def holds_text(cell: GridCell) -> bool:
        return any(word.text.strip() for word in in_cells.get(cell, []))

    if all(holds_text(cell) for grid in grids for cell in grid.cells if cell.ruled):
        return set()
    # A page larger than Word takes is drawn smaller, or it could fill the memory.
    zoom = _FILL_ZOOM * min(1.0, LARGEST_PAGE / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY, alpha=False, annots=False)
    grey = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, : pix.width]
    return filled_cells(grids, holds_text, grey, zoom)


def _placed_table(
    grid: Grid, in_cells: dict[GridCell, list[_Word]], filled: set[GridCell], marks: tuple[PlacedMark, ...]
) -> PlacedTable:
    """The grid as a table on the page, each cell holding its printed lines, and those the marks that lie on them."""
    x0, top, x1, bottom = grid.box

    def raw(cell: GridCell) -> RawCell:
        return RawCell(_cell_lines(in_cells.get(cell, []), marks), cell.rowspan, cell.colspan, cell.box, filled=cell in filled)

    rows = grid.laid_out(raw)
    return PlacedTable(x0=x0, top=top, x1=x1, bottom=bottom, rows=rows)


def _grid_lines(edges: list[float]) -> list[float]:
    lines: list[float] = []
    for edge in sorted(edges):
        if not lines or edge - lines[-1] > _GRID_TOLERANCE:
            lines.append(edge)
    return lines


def _span(grid: list[float], start: float, end: float) -> int:
    """How many grid intervals lie between two edges."""
    return max(1, sum(1 for line in grid if start + _GRID_TOLERANCE < line < end + _GRID_TOLERANCE))


def _cell_lines(words: list[_Word], marks: tuple[PlacedMark, ...]) -> tuple[CellLine, ...]:
    """A cell's printed lines, in the order they are read, and where each sits. Sideways text is
    laid out as it lies once turned to be read, and comes where the middle of it lies in the cell."""
    across = _printed_lines([word for word in words if not word.turn], 0, marks)
    sideways = []
    for turn in (90, 270):
        if turned := [word for word in words if word.turn == turn]:
            _, top, _, bottom = _around([word.box for word in turned])
            sideways.append(((top + bottom) / 2, _printed_lines([_turned_word(word) for word in turned], turn, marks)))
    return tuple(set_among([(line.centre, line) for line in across], sideways)) if sideways else across


def _turned_word(word: _Word) -> _Word:
    """The word, each of its characters where it lies once the page is turned to read it."""
    return _Word(tuple(replace(char, box=turned_to_read(char.box, char.turn)) for char in word.chars))


def _printed_lines(words: list[_Word], turn: int, marks: tuple[PlacedMark, ...]) -> tuple[CellLine, ...]:
    """The printed lines of a cell's words, all turned alike to be read, top to bottom.

    Words keep their own characters together, in the order they were printed.
    Words that a wide gap set apart, as a tab stop does, are joined with a space.
    """
    lines: list[list[_Word]] = []
    for word in sorted(words, key=lambda word: (word.baseline, word.start)):
        if lines and abs(word.baseline - lines[-1][0].baseline) <= _BASELINE_TOLERANCE * word.chars[0].size:
            lines[-1].append(word)
        else:
            lines.append([word])
    cell_lines = []
    for line in lines:
        text = ""
        placed: list[_Char | None] = []
        for word in sorted(line, key=lambda word: word.start):
            piece, placed_in_piece = _spaced(list(word.chars))
            if text and not text[-1].isspace() and not piece[:1].isspace():
                text += " "
                placed.append(None)
            text += piece
            placed += placed_in_piece
        printed = [char for word in line for char in word.chars]
        chars = [char for char in printed if not char.text.isspace()] or printed
        cell_lines.append(
            CellLine(
                text,
                x0=min(char.box[0] for char in chars),
                x1=max(char.box[2] for char in chars),
                centre=(min(char.box[1] for char in chars) + max(char.box[3] for char in chars)) / 2,
                size=max(char.size for char in chars),
                turn=turn,
                marks=_stretches_on(text, placed, marks),
            )
        )
    return tuple(cell_lines)


def _is_bold(span: dict[str, Any]) -> bool:
    return bool(span["flags"] & pymupdf.TEXT_FONT_BOLD) or "bold" in span["font"].lower()


def _spaced(chars: list[_Char]) -> tuple[str, list[_Char | None]]:
    """The text of one printed line's characters, with spaces where words are set apart, and what
    each character of it was made from: None for a space put in.

    PyMuPDF already separates Latin words that are set apart without a space
    character, and never splits Thai. It does not separate Thai from a
    neighbouring Latin word, nor pieces set apart by tab stops, so those
    boundaries are handled here.
    """
    text = ""
    placed: list[_Char | None] = []
    previous_end = 0.0
    for char in chars:
        start, end = char.box[0], char.box[2]
        if text and _starts_a_new_word(text[-1], char.text, start - previous_end, char.size):
            text += " "
            placed.append(None)
        text += char.text
        placed += [char] * len(char.text)
        previous_end = end
    return text, placed


def _starts_a_new_word(before: str, after: str, gap: float, font_size: float) -> bool:
    if before.isspace() or after.isspace():
        return False
    return gap > _COLUMN_GAP * font_size or (gap > _WORD_GAP * font_size and is_thai(before) != is_thai(after))
