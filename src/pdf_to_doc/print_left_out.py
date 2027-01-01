"""Print that a scan shows and its text layer leaves out: whether the image of a page shows a line of it."""

from collections.abc import Sequence

import cv2
import numpy as np
import numpy.typing as npt

from pdf_to_doc.layout import Box
from pdf_to_doc.pictures import RULE, straight_lines

# A pixel is ink when it is this many grey levels darker than the paper round it, which may be grey or
# shaded: the lightest within this many points.
_INK_CONTRAST = 60
_PAPER_REACH = 9.0
# A piece of ink is like a letter when it is this tall and this wide (points). A wide one can be several
# letters that a coarse scan runs together; most signatures are wider. These and the numbers below were
# set on synthetic scans (ticket 64): with them, a label of three letters and a title of 48 points were
# found. Some signatures as tall as they are wide, and small or squashed stamps, are taken for print,
# which costs the time to read the page.
_LETTER_HEIGHT = (3.0, 48.0)
_LETTER_WIDTH = (1.0, 40.0)
# This many of them side by side make a line of print, each at most this far (points) from the one
# before it, and sharing this much of the height of the less tall one.
_LINE = 3
_LETTER_GAP = 12.0
_SIDE_BY_SIDE = 0.5
# Two letters do when a mark lies over or under one of them, as in "ชื่อ". Letters that few are told from
# the strokes of a stamp more strictly: they are no taller than this (points), lie this close (points),
# and share this much of the height of the taller one.
_TALLEST_OF_TWO = 24.0
_GAP_OF_TWO = 6.0
_SIDE_BY_SIDE_OF_TWO = 0.8
# A mark is at most this share of its letter's height and of its width, lies over the letter for this
# share of its own width, and is at most this share of the letter's height away from it.
_MARK_HEIGHT = 0.8
_MARK_WIDTH = 1.3
_MARK_OVER_LETTER = 0.6
_MARK_GAP = 0.25
# What the text layer holds reaches this far (points) past its rows' boxes, as hidden text lies a little
# off the print that it repeats.
_ROW_PADDING = 2.0


def shows_uncovered_print(
    grey: npt.NDArray[np.uint8], zoom: float, scanned: npt.NDArray[np.bool_], covered: Sequence[Box], top: float, bottom: float
) -> bool:
    """Whether a line of print lies between `top` and `bottom` on a page, where it is `scanned`, outside the
    boxes that its text layer has `covered`. `grey` is the page as shown, `zoom` pixels to the point, and
    `scanned` tells its pixels that an image covers; the rest is in points."""
    reach = 2 * round(_PAPER_REACH * zoom) + 1
    paper = cv2.morphologyEx(grey, cv2.MORPH_CLOSE, np.ones((reach, reach), np.uint8))
    ink = (cv2.subtract(paper, grey) > _INK_CONTRAST) & scanned
    ink &= ~straight_lines(ink, RULE * zoom)
    for box in covered:
        ink[pixels_of(box, zoom, _ROW_PADDING)] = False
    _, _, pieces, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    boxes = [(x / zoom, y / zoom, (x + width) / zoom, (y + height) / zoom) for x, y, width, height, _ in pieces[1:]]
    letters = sorted(box for box in boxes if _like_a_letter(box) and top < (box[1] + box[3]) / 2 < bottom)
    # Sideways print runs down the page, so its letters lie side by side on the page on its side.
    on_its_side = sorted((y0, x0, y1, x1) for x0, y0, x1, y1 in letters)
    return _holds_a_line(letters) or _holds_a_line(on_its_side) or _holds_two_letters_and_a_mark(letters)


def pixels_of(box: Box, zoom: float, padding: float = 0.0) -> tuple[slice, slice]:
    """The pixels of a render of the page, `zoom` of them to the point, that a box on the page covers,
    `padding` points wider on every side."""
    x0, y0, x1, y1 = box
    left, top = (max(0, int((edge - padding) * zoom)) for edge in (x0, y0))
    right, bottom = (max(0, int((edge + padding) * zoom)) for edge in (x1, y1))
    return slice(top, bottom + 1), slice(left, right + 1)


def _like_a_letter(piece: Box) -> bool:
    x0, y0, x1, y1 = piece
    return _LETTER_WIDTH[0] <= x1 - x0 <= _LETTER_WIDTH[1] and _LETTER_HEIGHT[0] <= y1 - y0 <= _LETTER_HEIGHT[1]


def _holds_a_line(letters: list[Box]) -> bool:
    """Whether enough of the pieces, sorted from left to right, lie side by side to be a line of print."""
    lines: list[tuple[Box, int]] = []  # the last letter of each line so far, and how many it holds
    for letter in letters:
        lines = [line for line in lines if letter[0] - line[0][2] <= _LETTER_GAP]  # the rest have ended
        for number, (last, count) in enumerate(lines):
            shared = min(last[3], letter[3]) - max(last[1], letter[1])
            if shared >= _SIDE_BY_SIDE * min(last[3] - last[1], letter[3] - letter[1]):
                if count + 1 >= _LINE:
                    return True
                lines[number] = (letter, count + 1)
                break
        else:
            lines.append((letter, 1))
    return False


def _holds_two_letters_and_a_mark(pieces: list[Box]) -> bool:
    """Whether two of the pieces, sorted from left to right, are letters side by side, one with a mark."""
    for number, first in enumerate(pieces):
        for second in pieces[number + 1 :]:
            if second[0] - first[2] > _GAP_OF_TWO:
                break
            tallest = max(_height(first), _height(second))
            shared = min(first[3], second[3]) - max(first[1], second[1])
            if second[0] < first[2] - 1 or tallest > _TALLEST_OF_TWO or shared < _SIDE_BY_SIDE_OF_TWO * tallest:
                continue
            if any(_marks(piece, letter) for piece in pieces for letter in (first, second)):
                return True
    return False


def _marks(piece: Box, letter: Box) -> bool:
    """Whether a piece of ink lies over or under a letter as its vowel or tone mark does."""
    width, height = piece[2] - piece[0], _height(letter)
    over = min(piece[2], letter[2]) - max(piece[0], letter[0])
    gap = max(letter[1] - piece[3], piece[1] - letter[3])
    return (
        _height(piece) <= _MARK_HEIGHT * height
        and width <= _MARK_WIDTH * (letter[2] - letter[0])
        and over >= _MARK_OVER_LETTER * width
        and 0 <= gap <= _MARK_GAP * height
    )


def _height(box: Box) -> float:
    return box[3] - box[1]
