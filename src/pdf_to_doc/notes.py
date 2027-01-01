"""Notes: reads what people wrote about a PDF page in a PDF program without putting it on the page, in
sticky notes and in comments on marks and shapes, and sets each after the text it is beside."""

import re
from collections.abc import Sequence, Set
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

import pymupdf

from pdf_to_doc.marks import PlacedMark, annotations, is_hidden, value_of
from pdf_to_doc.model import Block, Note, Table, TableCell
from pdf_to_doc.thai import repair

Box = tuple[float, float, float, float]
CellPlace = tuple[int, int, int]  # a table's number among the page's blocks, and the cell's row and number in it

# The annotations that carry notes, by their type: the PDF standard's "markup annotations", but for typed
# text (FreeText), whose text is on the page itself.
_CARRY_NOTES = frozenset(
    ["Text", "Line", "Square", "Circle", "Polygon", "PolyLine", "Highlight", "Underline", "Squiggly", "StrikeOut"]
    + ["Stamp", "Caret", "Ink", "FileAttachment", "Sound", "Redact"]
)
# A date as PDFs write it, such as "D:20260105093000+07'00'", each part after the year left out at will.
_DATE = re.compile(r"(?:D:)?(\d{4})(\d\d)?(\d\d)?(\d\d)?(\d\d)?(\d\d)?(?:([+-])(\d\d)'?(\d\d)?)?")
# Characters that no output can hold: control characters, and halves of characters.
_UNWRITABLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff\ufffe\uffff]")
# A note is level with a block when they share this much of the height of the shorter of them, so that an
# icon that only reaches into the next line is not level with it.
_LEVEL = 0.5


@dataclass(frozen=True)
class PlacedNote:
    """A note, or a reply to one, and where on the page the note's icon or shape lies."""

    text: str
    box: Box
    mark: PlacedMark | None = None  # the mark it was written on, if any
    reply: bool = False


@dataclass(frozen=True)
class PlacedCell:
    """A table's cell as the outputs give it, and where it lies."""

    cell: TableCell
    box: Box | None
    lines: tuple[float, ...]  # how far down the page the middle of each of its printed lines lies
    marks: Set[PlacedMark]  # those that show on its text


@dataclass(frozen=True)
class PlacedBlock:
    """A block as the outputs give it, and where it lies."""

    block: Block
    box: Box
    # Around all the text of its column, or of the page where it is not set in columns. A table or an image
    # belongs to no column's text, so it gives its own box.
    column: Box
    marks: Set[PlacedMark] = frozenset()  # those that show on its text
    cells: tuple[tuple[PlacedCell, ...], ...] = ()  # a table's


# Reading them from the PDF


def page_notes(page: pymupdf.Page, marks: Sequence[PlacedMark]) -> tuple[PlacedNote, ...]:
    """The notes on the page, placed on it as it is shown, each followed by the replies to it, the oldest
    first, and the replies to those. `marks` are the page's, as `marks.page_marks` reads them.

    Left out are notes that a reader does not see: hidden ones, with the replies to them, empty ones, review
    states such as "Accepted", which a program writes, and the text of annotations grouped with
    another, whose own text alone PDF programs show."""
    found = list(annotations(page))
    numbers = {annotation.xref: number for number, annotation in enumerate(found) if annotation.xref}
    replies_to = [numbers.get(annotation.irt_xref) for annotation in found]
    replies: dict[int, list[int]] = {}
    for number, to in enumerate(replies_to):
        if to is not None:
            replies.setdefault(to, []).append(number)
    marked = {mark.number: mark for mark in marks}
    notes: list[PlacedNote] = []
    read: set[int] = set()
    # First those that reply to none; then any left, as annotations that reply to each other in a ring.
    for first in [*(number for number, to in enumerate(replies_to) if to is None), *range(len(found))]:
        x0, y0, x1, y1 = pymupdf.Rect(found[first].rect) * page.rotation_matrix
        waiting = [(first, False)]
        while waiting:
            number, hidden = waiting.pop()
            if number in read:
                continue
            read.add(number)
            annotation = found[number]
            hidden = hidden or is_hidden(annotation)
            if not hidden and (text := _written(annotation, reply=number != first)):
                notes.append(PlacedNote(text, (x0, y0, x1, y1), marked.get(first), reply=number != first))
            oldest_first = sorted(replies.get(number, []), key=lambda reply: _when(found[reply]))
            waiting += [(reply, hidden) for reply in reversed(oldest_first)]
    return tuple(notes)


def _written(annotation: pymupdf.Annot, reply: bool) -> str:
    """What someone wrote in the annotation, on one line and with its Thai repaired; "" if nothing."""
    if annotation.type[1] not in _CARRY_NOTES or any(value_of(annotation, key).m_internal for key in ("State", "StateModel")):
        return ""
    if reply and pymupdf.mupdf.pdf_to_name(value_of(annotation, "RT")) == "Group":
        return ""
    lines = (line.strip() for line in annotation.info["content"].splitlines())
    return repair(_UNWRITABLE.sub("", " ".join(line for line in lines if line))).strip()


def _when(annotation: pymupdf.Annot) -> tuple[bool, datetime]:
    """When the annotation was made, or last changed should it not say, to put replies in order: one that
    says neither comes last. Used for nothing else, as no output gives dates."""
    info = annotation.info
    date = _date(info["creationDate"]) or _date(info["modDate"])
    return (False, date) if date else (True, datetime.min.replace(tzinfo=timezone.utc))


def _date(written: str) -> datetime | None:
    """The date as a PDF writes it, None if it is not one."""
    found = _DATE.match(written.strip())
    if not found:
        return None
    year, month, day, hour, minute, second = (int(part) if part else None for part in found.groups()[:6])
    sign, *away = found.groups()[6:]
    hours, minutes = (int(part or 0) for part in away)
    offset = timedelta(hours=hours, minutes=minutes) * (-1 if sign == "-" else 1)
    try:
        return datetime(year or 0, month or 1, day or 1, hour or 0, minute or 0, second or 0, tzinfo=timezone(offset))
    except ValueError:  # no such date
        return None


# Placing them among the page's blocks


def down_the_page(notes: Sequence[PlacedNote]) -> list[PlacedNote]:
    """The notes from the top of the page down, each still followed by the replies to it."""
    return sorted(notes, key=lambda note: (round(note.box[1]), note.box[0]))


def with_notes(blocks: Sequence[PlacedBlock], notes: Sequence[PlacedNote], columns: Sequence[Box]) -> tuple[Block, ...]:
    """The blocks in the order they are read, each note among them as a block of its own after the one it
    belongs to, or at the end of its table's cell (see `_place`). `columns` are the boxes around the text
    of each column the page is set in. Notes that belong to the same block come down the page."""
    opening: list[Block] = []
    after: list[list[Block]] = [[] for _ in blocks]
    in_cells: dict[CellPlace, tuple[Note, ...]] = {}
    for placed in down_the_page(notes):
        note = Note(placed.text)
        place = _place(placed, blocks, columns)
        if place is None:
            opening.append(note)
        elif isinstance(place, int):
            after[place].append(note)
        else:
            in_cells[place] = (*in_cells.get(place, ()), note)

    def given(index: int, placed: PlacedBlock) -> Block:
        if not placed.cells or not any(block == index for block, _, _ in in_cells):
            return placed.block
        return Table(
            tuple(
                tuple(replace(each.cell, notes=in_cells.get((index, row, column), ())) for column, each in enumerate(cells))
                for row, cells in enumerate(placed.cells)
            )
        )

    return (*opening, *(block for index, placed in enumerate(blocks) for block in (given(index, placed), *after[index])))


def _place(note: PlacedNote, blocks: Sequence[PlacedBlock], columns: Sequence[Box]) -> int | CellPlace | None:
    """Where the note goes: after the block of this number, or in a table's cell; None before every block.

    A comment on a mark goes where the marked passage ends. Any other note, or one on a mark that shows
    on no text, goes in the table's cell its middle lies in, unless it is
    drawn round rows of the table, or else after the block it is level with,
    in its own column; or else after the nearest one above it there."""
    if note.mark:
        for index in reversed(range(len(blocks))):
            if note.mark in blocks[index].marks:
                ends = [(index, *cell_place) for cell_place, cell in _cells(blocks[index]) if note.mark in cell.marks]
                return ends[-1] if ends else index
    x, y = (note.box[0] + note.box[2]) / 2, (note.box[1] + note.box[3]) / 2
    holding = [
        # Rows that a table's row was split into share its cells' boxes: the line nearest the note tells them apart.
        (min((abs(line - y) for line in cell.lines), default=0.0), (index, *cell_place))
        for index, block in enumerate(blocks)
        if not _round_rows(note.box, block)
        for cell_place, cell in _cells(block)
        if cell.box and cell.box[0] <= x <= cell.box[2] and cell.box[1] <= y <= cell.box[3]
    ]
    if holding:
        return min(holding)[1]
    in_column = [index for index, block in enumerate(blocks) if not _in_another_column(block, x, columns)]
    level = [index for index in in_column if _overlap(blocks[index].box, note.box) >= _LEVEL * _shorter(blocks[index].box, note.box)]
    # Of two side by side at the note's height, such as a paragraph and a label set sideways beside it, the nearer.
    level = [index for index in level if not any(_nearer_beside(blocks[other].box, blocks[index].box, x) for other in level)]
    if level:
        # A shape drawn round several blocks is level with each: the last of them.
        return max(level, key=lambda index: (round(_overlap(blocks[index].box, note.box)), blocks[index].box[1]))
    above = [index for index in in_column if blocks[index].box[1] < y]
    return max(above, key=lambda index: (blocks[index].box[3], -_away(blocks[index].box, x)), default=None)


def _cells(block: PlacedBlock) -> list[tuple[tuple[int, int], PlacedCell]]:
    """The cells of a table, each with its row and its number in it."""
    return [((row, column), cell) for row, cells in enumerate(block.cells) for column, cell in enumerate(cells)]


def _round_rows(shape: Box, table: PlacedBlock) -> bool:
    """Whether the shape takes in cells of the table that lie one above the other, by their middles, as
    one drawn round the whole table does: it is about no one cell."""
    boxes = [cell.box for _, cell in _cells(table) if cell.box]
    taken = [
        box for box in boxes if shape[0] <= (box[0] + box[2]) / 2 <= shape[2] and shape[1] <= (box[1] + box[3]) / 2 <= shape[3]
    ]
    if not taken:
        return False
    highest, lowest = min(taken, key=lambda box: box[3]), max(taken, key=lambda box: box[1])
    return _overlap(highest, lowest) < _LEVEL * _shorter(highest, lowest)


def _in_another_column(block: PlacedBlock, x: float, columns: Sequence[Box]) -> bool:
    """Whether a note at `x` across the page lies in, or nearer to, a column set beside the block's own."""
    own = block.column
    return any(_overlap(own, column) > 0 and _nearer_beside(column, own, x) for column in columns)


def _nearer_beside(box: Box, other: Box, x: float) -> bool:
    """Whether the box lies clear of the other across the page, and nearer to `x`."""
    return (box[2] <= other[0] or other[2] <= box[0]) and _away(box, x) < _away(other, x)


def _away(box: Box, x: float) -> float:
    """How far across the page the box is from `x`; 0 when it reaches over it."""
    return max(box[0] - x, x - box[2], 0.0)


def _overlap(box: Box, other: Box) -> float:
    """How much of the page's height the boxes share, less than 0 when they lie apart."""
    return min(box[3], other[3]) - max(box[1], other[1])


def _shorter(box: Box, other: Box) -> float:
    """The height of the shorter of the boxes."""
    return min(box[3] - box[1], other[3] - other[1])
