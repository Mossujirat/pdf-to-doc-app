"""Marked passages: reads the highlights, underlines and strikeouts that someone put on a PDF page with
a PDF program, tells which of a printed line's characters each lies on, and carries those stretches
through joining and repairing the lines to where they stand in a block's text."""

from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from itertools import pairwise
from math import atan2, hypot

import pymupdf

from pdf_to_doc.model import MarkKind, Span, merged
from pdf_to_doc.thai import INVISIBLE, is_thai_mark, join_lines, repair

Point = tuple[float, float]
Shape = tuple[Point, ...]  # a convex shape, by its corners in order round it
# A line up a character through its middle, from its baseline to the top of a letter.
Upright = tuple[Point, Point]

# The annotations made with a PDF program's text tools, by their type. A squiggly line is an underline.
_TEXT_MARKS: dict[str, MarkKind] = {
    "Highlight": "highlight",
    "Underline": "underline",
    "Squiggly": "underline",
    "StrikeOut": "strikeout",
}
# The type of a stroke drawn by hand, and what it says it is when a highlighter tool drew it. Any other is a pen's.
_INK, _HIGHLIGHTER = "Ink", "InkHighlight"
# The types of annotation that show only an icon where a note was put: a sticky note, and the caret of a comment
# on text to insert.
_ICONS = frozenset({"Text", "Caret"})
# The flags of an annotation that no one sees on screen: Hidden and NoView.
_HIDDEN, _NO_VIEW = 2, 32
# A mark covers a character when it covers at least this share of its letter's height. The next
# line's letters start a whole line lower, so a mark can run well past its own line and still only
# graze them: on lines 22 points apart in 16-point type, by 15 points from the foot of its letters.
_COVERED_SHARE = 0.5


@dataclass(frozen=True)
class PlacedMark:
    """A mark as someone made it, whether over a word or several lines, and what it covers of the page as shown."""

    number: int  # tells the page's marks apart: its place among the page's annotations
    kind: MarkKind
    # A text mark's box on each line it runs over, or each straight piece of a highlighter's
    # stroke, as wide as the stroke. None when the file does not say: it then lies over no text.
    shapes: tuple[Shape, ...] = field(compare=False)

    def shapes_over(self, x0: float, y0: float, x1: float, y1: float) -> list[Shape]:
        """The mark's shapes that may lie over some of the box, judged by the box around each."""
        return [
            shape
            for shape in self.shapes
            if min(x for x, _ in shape) <= x1
            and max(x for x, _ in shape) >= x0
            and min(y for _, y in shape) <= y1
            and max(y for _, y in shape) >= y0
        ]


@dataclass(frozen=True)
class MarkedStretch:
    """Where a mark lies on a printed line's text: from a character that is seen to another."""

    mark: PlacedMark
    start: int
    end: int

    def moved(self, by: int) -> "MarkedStretch":
        return replace(self, start=self.start + by, end=self.end + by)


def covers(shapes: Iterable[Shape], upright: Upright) -> bool:
    """Whether the shapes together cover enough of a character's height."""
    share = reached = 0.0
    for start, end in sorted(part for shape in shapes if (part := _within(upright, shape))):
        share += max(0.0, end - max(start, reached))
        reached = max(reached, end)
    return share >= _COVERED_SHARE


def _within(line: Upright, shape: Shape) -> tuple[float, float] | None:
    """The part of the line that lies in the convex shape, as shares of the line from its start; None if none does."""
    (x0, y0), (x1, y1) = line
    along_x, along_y = x1 - x0, y1 - y0
    crossings: list[float] = []
    for (ax, ay), (bx, by) in zip(shape, (*shape[1:], shape[0])):
        # How far each corner lies to one side of the line.
        a = along_x * (ay - y0) - along_y * (ax - x0)
        b = along_x * (by - y0) - along_y * (bx - x0)
        if a * b > 0 or a == b:
            continue
        share = a / (a - b)
        x, y = ax + share * (bx - ax), ay + share * (by - ay)
        crossings.append(((x - x0) * along_x + (y - y0) * along_y) / (along_x**2 + along_y**2))
    if not crossings:
        return None
    start, end = max(min(crossings), 0.0), min(max(crossings), 1.0)
    return (start, end) if start < end else None


# Reading them from the PDF


def page_marks(page: pymupdf.Page) -> tuple[PlacedMark, ...]:
    """The marks someone put on the page, placed on the page as it is shown."""
    marks: list[PlacedMark] = []
    for number, annotation in enumerate(annotations(page)):
        if not _is_mark(annotation) or is_hidden(annotation):
            continue
        kind = _TEXT_MARKS.get(annotation.type[1], "highlight")
        marks.append(PlacedMark(number, kind, tuple(_shapes(annotation, page.rotation_matrix))))
    return tuple(marks)


@contextmanager
def marks_hidden(pages: Iterable[pymupdf.Page]) -> Iterator[None]:
    """The pages without the marks on them and the icons of notes, while they are read: a page's text, tables
    and kind are told from what it draws, and a mark's lines and colour, or an icon, are not the page's own."""
    objects = [
        pymupdf.mupdf.pdf_annot_obj(annotation.this)
        for page in pages
        for annotation in annotations(page)
        if _is_mark(annotation) or annotation.type[1] in _ICONS
    ]
    flags = [pymupdf.mupdf.pdf_dict_get_int(each, pymupdf.mupdf.PDF_ENUM_NAME_F) for each in objects]
    _set_flags(objects, [value | _HIDDEN for value in flags])
    try:
        yield
    finally:
        _set_flags(objects, flags)


def _set_flags(objects: Sequence[pymupdf.mupdf.PdfObj], flags: Sequence[int]) -> None:
    for each, value in zip(objects, flags):
        pymupdf.mupdf.pdf_dict_put_int(each, pymupdf.mupdf.PDF_ENUM_NAME_F, value)


def annotations(page: pymupdf.Page) -> Iterator[pymupdf.Annot]:
    """The page's annotations, hidden ones too, but for links and form fields."""
    # Not `Page.annots`, which passes over an annotation that the page holds itself, with no number of its own.
    annotation = page.first_annot
    while annotation:
        yield annotation
        annotation = annotation.next


def value_of(annotation: pymupdf.Annot, key: str) -> pymupdf.mupdf.PdfObj:
    """What the PDF gives the annotation under the key; its `m_internal` is unset if nothing."""
    return pymupdf.mupdf.pdf_dict_gets(pymupdf.mupdf.pdf_annot_obj(annotation.this), key)


def is_hidden(annotation: pymupdf.Annot) -> bool:
    """Whether the file hides the annotation from whoever reads it on screen."""
    return bool(annotation.flags & (_HIDDEN | _NO_VIEW))


def _is_mark(annotation: pymupdf.Annot) -> bool:
    name = annotation.type[1]
    return name in _TEXT_MARKS or (name == _INK and _intent(annotation) == _HIGHLIGHTER)


def _intent(annotation: pymupdf.Annot) -> str:
    """What the annotation says it was made for, "" if nothing. Read from the PDF itself: PyMuPDF
    1.28.2's `Annot.type` leaves it out when it is a name, as the PDF standard has it."""
    intent: str = pymupdf.mupdf.pdf_to_name(value_of(annotation, "IT"))
    return intent


def _shapes(annotation: pymupdf.Annot, as_shown: pymupdf.Matrix) -> Iterator[Shape]:
    """What the mark covers, turned by `as_shown` to the page as shown (see `PlacedMark.shapes`)."""

    def shown(point: Point) -> Point:
        turned = pymupdf.Point(point) * as_shown
        return turned.x, turned.y

    vertices = annotation.vertices or []
    if annotation.type[1] == _INK:
        half = annotation.border.get("width", 1.0) / 2
        for stroke in vertices:
            points = [shown(point) for point in stroke]
            pieces = [_piece(start, end, half) for start, end in pairwise(points) if start != end]
            yield from pieces or [_piece((x - half, y), (x + half, y), half) for x, y in points[:1]]  # or a dot
        return
    for first in range(0, len(vertices) - 3, 4):
        # Some programs give a box's corners in order round it, as the PDF standard has them, and
        # others row by row, so they are put in order round its middle.
        corners = [shown(point) for point in vertices[first : first + 4]]
        middle_x, middle_y = sum(x for x, _ in corners) / 4, sum(y for _, y in corners) / 4
        yield tuple(sorted(corners, key=lambda corner: atan2(corner[1] - middle_y, corner[0] - middle_x)))


def _piece(start: Point, end: Point, half: float) -> Shape:
    """A straight piece of a stroke as a box, `half` its width to either side."""
    (x0, y0), (x1, y1) = start, end
    length = hypot(x1 - x0, y1 - y0) or 1.0  # a stroke without width covers nothing
    aside_x, aside_y = half * (y0 - y1) / length, half * (x1 - x0) / length
    return (x0 + aside_x, y0 + aside_y), (x1 + aside_x, y1 + aside_y), (x1 - aside_x, y1 - aside_y), (x0 - aside_x, y0 - aside_y)


# Placing them on text


def marked_stretches(
    text: str, uprights: Sequence[Upright | None], marks: Iterable[PlacedMark]
) -> tuple[MarkedStretch, ...]:
    """Where each of the marks lies on a printed line's text. `uprights` gives the line across each
    character's height, or None for a space put between words. A Thai vowel or tone mark goes
    with the consonant it is written on, and an invisible character with the one before it.
    Spaces at the ends of a stretch are left out."""
    points = [point for upright in uprights if upright for point in upright]
    if not points:
        return ()
    line = min(x for x, _ in points), min(y for _, y in points), max(x for x, _ in points), max(y for _, y in points)
    stretches: list[MarkedStretch] = []
    for mark in marks:
        shapes = mark.shapes_over(*line)
        if not shapes:
            continue
        spans: list[Span] = []
        covered = False
        for position, (char, upright) in enumerate(zip(text, uprights)):
            if not (position and (is_thai_mark(char) or char in INVISIBLE)):
                covered = upright is not None and covers(shapes, upright)
            if covered:
                spans.append((position, position + 1))
        stretches += stretches_on(text, mark, spans)
    return tuple(stretches)


def stretches_on(text: str, mark: PlacedMark, spans: list[Span]) -> Iterator[MarkedStretch]:
    """The stretches of a printed line's text that the mark covers, `spans` being what it covers piece
    by piece: pieces that touch or lie only spaces apart made one, and spaces at the ends left out."""
    for start, end in merged(text, spans):
        while start < end and _unseen(text[start]):
            start += 1
        while end > start and _unseen(text[end - 1]):
            end -= 1
        if start < end:
            yield MarkedStretch(mark, start, end)


def _unseen(char: str) -> bool:
    return char.isspace() or char in INVISIBLE


def marks_in_block(
    text: str, lines: Sequence[tuple[str, Sequence[MarkedStretch]]], left_out: int = 0
) -> dict[PlacedMark, tuple[Span, ...]]:
    """Where each mark lies in the text of a block, or of an item in a table's cell, which was made by
    joining and repairing the printed `lines`, each with the stretches marked on it. `left_out` is
    how many characters were then taken off its start, as a bullet is.

    Repairing changes how many characters there are, but only within a letter and its marks, so
    what comes before a position is repaired alike with or without what follows it."""
    found: dict[PlacedMark, list[Span]] = {}
    before: list[str] = []
    for line, stretches in lines:

        def reached(position: int) -> int:
            """How long the block's text is up to a position in the line."""
            return len(repair(join_lines([*before, line[:position]]))) - left_out

        for stretch in stretches:
            start, end = max(reached(stretch.start + 1) - 1, 0), reached(stretch.end)
            while 0 < start < len(text) and is_thai_mark(text[start]):
                start -= 1
            while 0 < end < len(text) and is_thai_mark(text[end]):
                end += 1
            if start < end:
                found.setdefault(stretch.mark, []).append((start, end))
        before.append(line)
    return {mark: merged(text, spans) for mark, spans in found.items()}
