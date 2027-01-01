"""Where the words that an OCR engine read lie along their printed line, and which of them someone marked."""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from itertools import accumulate, pairwise
from math import dist

from pdf_to_doc.layout import Box
from pdf_to_doc.marks import MarkedStretch, PlacedMark, Point, Upright, covers, stretches_on
from pdf_to_doc.model import Span
from pdf_to_doc.thai import INVISIBLE, SARA_AM, is_thai_mark
from pdf_to_doc.words import word_starts

# A mark covers a word when it covers at least this share of its width. Measured on synthetic scans
# (ticket 03 of highlights-and-notes, 2026-12-31), with each end of a highlight up to a quarter of a font
# size off: a third left no word out, and took one too many in 1.6 highlights of 100; half left one
# out in 0.8 of 100, and a quarter took one too many in 3.6.
_COVERED_WIDTH = 1 / 3
# How many places along a word are looked at to tell how much of its width a mark covers.
_LOOKS = 15
# Where a letter without marks stands in a detector's box, as shares of the box's height from its
# middle: from the baseline up to the top of the letter. A box is about 1.5 times as tall as the font
# size, 0.4 of it under the baseline, and a letter is taken to be 0.6 tall, as on a text page.
_BASELINE = (0.4 - 0.75) / 1.5
_LETTER_TOP = _BASELINE + 0.6 / 1.5
# How wide a character is taken to be, in font sizes, by those as wide as it in Sarabun; any other is
# `_USUAL_WIDTH`, as most Thai consonants, digits and capitals are.
_WIDTHS = {
    char: width
    for width, chars in {
        0.2: " !'ij|",
        0.3: "(),-.:;I[]_flr{}เๅ",
        0.4: '"*/J`stโใไ',
        0.5: f"$?LSabcdegknpqvxyzงฐธรวฯะา{SARA_AM}",
        0.7: "#&HNOQUwฑทปพฟษฬ๐๑๒๓๔๕๖๗๘๙",
        0.8: "@MWmฌญฒณ",
        0.9: "%",
    }.items()
    for char in chars
}
_USUAL_WIDTH = 0.6
# A detector draws a box about this many times as tall as the font size. Marks
# above and below the letters make a box taller: on real scans, one line in five
# was a fifth taller than the page's usual line, in the same font. So box heights
# cannot tell font sizes apart, and every line of a page gets the same size.
BOX_HEIGHT_PER_FONT_SIZE = 1.5


@dataclass(frozen=True)
class LinePlace:
    """Where the characters of a printed line lie: on a straight line through the middle of its height,
    from where its box starts to where it ends, in the direction it is read."""

    start: Point
    end: Point
    middles: tuple[float, ...]  # how far along it the middle of each character lies, from 0 to 1

    @property
    def lies_across(self) -> bool:
        """Whether it runs across the page or image, and not down or up it."""
        (x0, y0), (x1, y1) = self.start, self.end
        return abs(x1 - x0) >= abs(y1 - y0)

    def under(self, box: Box) -> tuple[float, float]:
        """From how far along it to how far along it the box lies; outside 0 to 1 is before or past its ends."""
        axis = 0 if self.lies_across else 1
        start, length = self.start[axis], self.end[axis] - self.start[axis]
        first, last = sorted((edge - start) / length for edge in (box[axis], box[axis + 2]))
        return first, last

    def letters(self, stretch: Span, size: float) -> tuple[float, float]:
        """From how far along it to how far along it the letters of a stretch of its characters reach, the font
        `size` a share of its length: half a usual letter past the middles of the first and the last, and not
        over their neighbours, though the space beside them is wide."""
        first, last = stretch
        half = _USUAL_WIDTH / 2 * size
        start = max(self.edge(first), self.middles[first] - half)
        return start, max(start, min(self.edge(last), self.middles[last - 1] + half))

    def moved(self, to: Callable[[Point], Point]) -> "LinePlace":
        """The place once each point of the page or image it is on lies where `to` says."""
        return LinePlace(to(self.start), to(self.end), self.middles)

    def part(self, first: int, last: int) -> "LinePlace":
        """The place of the characters from `first` up to `last`, not included."""
        start, end = self.edge(first), self.edge(last)
        length = end - start or 1.0
        middles = tuple((share - start) / length for share in self.middles[first:last])
        return LinePlace(self.at(start), self.at(end), middles)

    def edge(self, position: int) -> float:
        """How far along it the character at `position` starts, and the one before ends: half way between their middles."""
        if position <= 0:
            return 0.0
        if position >= len(self.middles):
            return 1.0
        return (self.middles[position - 1] + self.middles[position]) / 2

    def at(self, share: float) -> Point:
        (x0, y0), (x1, y1) = self.start, self.end
        return x0 + share * (x1 - x0), y0 + share * (y1 - y0)


def estimated_place(text: str, start: Point, end: Point) -> LinePlace:
    """The place of a line whose engine does not say where its characters lie, by how wide each usually is.
    Where the line's spaces are stretched, its words lie elsewhere."""
    widths = [_width(char) for char in text]
    room = sum(widths) or 1.0
    ends = accumulate(widths)
    return LinePlace(start, end, tuple((reached - width / 2) / room for reached, width in zip(ends, widths)))


def _width(char: str) -> float:
    """How wide the character usually is, in font sizes. A mark above or below a letter takes no room."""
    if (is_thai_mark(char) and char != SARA_AM) or char in INVISIBLE:
        return 0.0
    return _WIDTHS.get(char, _USUAL_WIDTH)


def marked_words(
    text: str, place: LinePlace, height: float, marks: Iterable[PlacedMark]
) -> tuple[MarkedStretch, ...]:
    """Where each of the marks lies on a line that OCR read, by whole words, its box `height` tall across
    the line. The words are cut as uncertain text cuts them."""
    if place.start == place.end:
        return ()
    ends = [point for share in (0.0, 1.0) for point in _upright(place, share, height)]
    around = min(x for x, _ in ends), min(y for _, y in ends), max(x for x, _ in ends), max(y for _, y in ends)
    words: list[tuple[Span, list[Upright]]] = []
    stretches: list[MarkedStretch] = []
    for mark in marks:
        shapes = mark.shapes_over(*around)
        if not shapes:
            continue
        words = words or [(span, _uprights(place, span, height)) for span in word_spans(text)]
        spans = [
            span
            for span, uprights in words
            if sum(covers(shapes, upright) for upright in uprights) >= _COVERED_WIDTH * len(uprights)
        ]
        stretches += stretches_on(text, mark, spans)
    return tuple(stretches)


def word_spans(text: str) -> Iterator[Span]:
    """Where each word of the text stands, spaces left out."""
    return ((start, end) for start, end in pairwise([*word_starts(text), len(text)]) if text[start:end].strip())


def _uprights(place: LinePlace, word: Span, height: float) -> list[Upright]:
    """Lines across the letters' height at even steps along the word."""
    start, end = (place.edge(position) for position in word)
    return [_upright(place, start + (end - start) * (look + 0.5) / _LOOKS, height) for look in range(_LOOKS)]


def _upright(place: LinePlace, share: float, height: float) -> Upright:
    """The line across a letter's height that far along the line, from its baseline up, as a reader sees it."""
    (x0, y0), (x1, y1) = place.start, place.end
    length = dist(place.start, place.end)
    up_x, up_y = height * (y1 - y0) / length, height * (x0 - x1) / length
    x, y = place.at(share)
    return (x + _BASELINE * up_x, y + _BASELINE * up_y), (x + _LETTER_TOP * up_x, y + _LETTER_TOP * up_y)
