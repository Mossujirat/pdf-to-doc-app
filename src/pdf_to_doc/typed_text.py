"""Text typed over a scan: which of the characters an OCR engine read there it covers."""

import re
from collections.abc import Iterator
from math import dist
from typing import NamedTuple

from pdf_to_doc.layout import Box
from pdf_to_doc.model import Span, without_spaces
from pdf_to_doc.thai import DIGIT, is_thai_mark
from pdf_to_doc.word_places import BOX_HEIGHT_PER_FONT_SIZE, LinePlace, word_spans

# Typed text lies on a printed line when the two share at least this much of the height of the less tall
# one. The lines over and under it reach into it by their boxes' edges, or the marks of its letters.
_ON_THE_LINE = 0.5
# An engine's places are off by up to this share of the font size: 99 in 100 of PaddleOCR's were, on
# synthetic scans (ticket 03 of highlights-and-notes). Typed text that reaches no further into a word
# only touches it, and a word that reaches no further out from under typed text is covered.
_PLACES_OFF = 0.35
# So it is for this share of a long word: an amount typed over another seldom lies on it to the digit.
_WORD_SHARE_OFF = 0.25
# What an engine read of typed text is told from the print beside it by reading the same, but for this
# share of its characters, which the engine may have misread; text shorter than this many characters
# could read the same by chance.
_MISREAD = 0.25
_SHORTEST_READING = 3
# And by lying where the typed text does, for this share of the shorter of the two.
_IN_ITS_PLACE = 0.5
# A number whose thousands are set apart by spaces, "1 250 000".
_SPACED_NUMBER = re.compile(rf"(?<!{DIGIT})(?<!{DIGIT}[.,]){DIGIT}{{1,3}}(?: {DIGIT}{{3}})+(?!{DIGIT})")


def on_the_line(place: LinePlace, height: float, typed: Box) -> bool:
    """Whether typed text lies on the printed line, and not only on the one over or under it. The line
    is `height` tall, and can slant, so it is looked at where the typed text is."""
    if place.start == place.end:
        return False
    first, last = place.under(typed)
    if last <= 0 or first >= 1:
        return False
    across = 1 if place.lies_across else 0
    middle = place.at((max(first, 0.0) + min(last, 1.0)) / 2)[across]
    low, high = typed[across], typed[across + 2]
    shared = min(high, middle + height / 2) - max(low, middle - height / 2)
    return shared >= _ON_THE_LINE * min(high - low, height)


class PrintLeft(NamedTuple):
    """Print left on one side of typed text: a stretch of the line's text, without spaces at its ends and
    empty when there is none, and whether all of it is surely print that the typed text leaves whole."""

    stretch: Span = (0, 0)
    sure: bool = True


class Covered(NamedTuple):
    """What typed text covers of a printed line, and the print it leaves before and after it."""

    before: PrintLeft
    under: Span
    after: PrintLeft


def covered(text: str, place: LinePlace, height: float, typed_text: str, typed: Box) -> Covered:
    """Which characters of a line that OCR read `typed`, the box of text someone typed on that line,
    covers. The line's box is `height` tall across it.

    Where the line reads as the typed text does, give or take a misread, that is the engine's reading of
    it, and the line is cut there, even within what reads as one word, as Thai puts no space between
    the two. Elsewhere the engine read what lies under the typed text, or misread it badly. That is told by
    whole words, as an engine's places are off by up to a character. A word only partly covered may be
    print: it is left with the print, which is then not sure."""
    first, last = place.under(typed)
    size = height / BOX_HEIGHT_PER_FONT_SIZE / dist(place.start, place.end)
    if found := _reading_of(typed_text, text, place, (first, last)):
        before = PrintLeft(without_spaces(text, 0, found[0]))
        after = PrintLeft(without_spaces(text, found[1], len(text)))
        return _with_numbers_told(text, Covered(before, found, after))
    left_of, under, right_of = PrintLeft(), (0, 0), PrintLeft()
    for word in _words(text):
        start, end = place.letters(word, size)
        inside = max(0.0, min(end, last) - max(start, first))
        outside = end - start - inside
        sure = min(inside, outside) <= max(_PLACES_OFF * size, _WORD_SHARE_OFF * (end - start))
        if sure and inside > outside:
            under = _joined(under, word)
        elif start + end < first + last:
            left_of = PrintLeft(_joined(left_of.stretch, word), left_of.sure and sure)
        else:
            right_of = PrintLeft(_joined(right_of.stretch, word), right_of.sure and sure)
    return _with_numbers_told(text, Covered(left_of, under, right_of))


def _with_numbers_told(text: str, found: Covered) -> Covered:
    """The same, the print beside a cut between digits that spaces set apart not sure: in "1 250 000", a "1"
    left by text typed over the rest is a number of its own, or the start of the one covered."""
    before, under, after = found
    if under[0] == under[1]:
        return found
    numbers = [number.span() for number in _SPACED_NUMBER.finditer(text)]
    return Covered(
        before._replace(sure=before.sure and not any(start < under[0] < end for start, end in numbers)),
        under,
        after._replace(sure=after.sure and not any(start < under[1] < end for start, end in numbers)),
    )


def _reading_of(typed_text: str, text: str, place: LinePlace, typed: tuple[float, float]) -> Span | None:
    """The stretch of the line that reads as the typed text does, and lies where it does, from and to
    the shares `typed` of the line's length; None when there is none. Spaces do not count. A part of a
    number is none: "50,000" typed over "150,000" covers it all, and does not leave its first digit."""
    wanted = "".join(typed_text.split())
    letters = [position for position, char in enumerate(text) if not char.isspace()]
    most = int(_MISREAD * len(wanted))
    if len(wanted) < _SHORTEST_READING or len(letters) < len(wanted) - most:
        return None
    starts_at, ends_at = (sum(place.middles[position] < edge for position in letters) for edge in typed)
    # For each number of wanted characters, the fewest misreads a stretch that ends here reads them with, how
    # far it starts from where the typed text does, and where it starts.
    so_far = [(count, starts_at, 0) for count in range(len(wanted) + 1)]
    best = (len(wanted), starts_at, ends_at, 0, 0)
    for end, position in enumerate(letters, start=1):
        above = so_far
        so_far = [(0, abs(end - starts_at), end)]
        for count, char in enumerate(wanted, start=1):
            read, skipped, added = above[count - 1], so_far[-1], above[count]
            so_far.append(
                min((read[0] + (text[position] != char), *read[1:]), (skipped[0] + 1, *skipped[1:]), (added[0] + 1, *added[1:]))
            )
        misreads, away, start_at = so_far[-1]
        best = min(best, (misreads, away, abs(end - ends_at), start_at, end))
    misreads, _, _, start_at, end = best
    if misreads > most or start_at == end:
        return None
    first, last = letters[start_at], letters[end - 1] + 1
    while last < len(text) and is_thai_mark(text[last]):  # a mark the engine added belongs to the letter before it
        last += 1
    if any(_within_a_number(text, cut) for cut in (first, last)):
        return None
    from_, to = place.edge(first), place.edge(last)
    shared = min(to, typed[1]) - max(from_, typed[0])
    return (first, last) if shared >= _IN_ITS_PLACE * min(to - from_, typed[1] - typed[0]) else None


def _within_a_number(text: str, cut: int) -> bool:
    """Whether a cut there would part the digits of one number, as the commas in it do not."""
    return bool(re.match(DIGIT, text[cut:]) and re.search(rf"{DIGIT}[.,]?\Z", text[:cut]))


def _words(text: str) -> Iterator[Span]:
    """Where the words of the line stand, without the spaces around them. Of what holds no letter or digit,
    such as the dots of a blank to fill in, each character is a word: typed text covers only some of it."""
    for start, end in word_spans(text):
        if any(char.isalnum() for char in text[start:end]):
            yield without_spaces(text, start, end)
        else:
            yield from ((at, at + 1) for at in range(start, end) if not text[at].isspace())


def _joined(stretch: Span, word: Span) -> Span:
    """The stretch as far as the word, which comes after it."""
    return (stretch[0], word[1]) if stretch[0] < stretch[1] else word
