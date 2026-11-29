"""List markers OCR lost, for OCR pages: a bullet or dash at the start of a line that the engine
boxed with the line, but read no text for.

PaddleOCR drops a bullet that way, and now and then a dash, though they are set a full space from
their word (ticket 45). The line's box still starts at the marker, as its siblings' boxes do, so
the line looks like a paragraph at the list's margin. The marker's ink is still in the image: a
small, solid mark, whole within the line's height, that floats clear of the baseline, where Thai
letters rest, set a space apart from the text after it.
"""

from statistics import median
from typing import NamedTuple

import cv2
import numpy as np

Box = tuple[float, float, float, float]


class _Blot(NamedTuple):
    """A connected stretch of ink in the strip looked into, in its pixels."""

    x: int
    y: int
    width: int
    height: int
    area: int

    @property
    def foot(self) -> int:
        return self.y + self.height


# A pixel darker than this grey level is ink, as for check boxes and a table's rules.
_INK = 160
# How far into a line's box, in font sizes, its first mark is looked for, and how far before the
# box's left edge: on a sample's list, the detector's boxes of some lines started half way across
# their bullets, which a strip 0.2 font sizes wider than the box cut off.
_REACH = 4.0
_BEFORE = 0.6
# A blot of ink smaller than this share of the square of the font size is a speck, and passed
# over. A hyphen in Sarabun or Niramit, 12 points, is 0.016.
_SPECK = 0.005
# A letter's main body is at least this many font sizes tall. Thai consonants are 0.58 to 0.6 of
# the font size in Sarabun and Niramit; the lower vowels and the marks above the letters are 0.34
# at most.
_LETTER = 0.4
# A lost marker, measured in the x-height, the median height of the letters after it. Drawn at
# 12 and 16 points in Sarabun and Niramit, at 300 dpi:
# - its foot is at least this far over the baseline: a bullet's 0.24 to 0.29, a dash's 0.40 to
#   0.45 and a square bullet's 0.20, where every Thai letter's foot is on the baseline or under it;
_OVER_THE_BASELINE = 0.12
# - its top is no higher than this: a square bullet's is 1.03, and a quotation mark's, which
#   floats too, 1.12 to 1.27, as does an asterisk's;
_HIGHEST = 1.1
# - it is at least and at most this wide: a hyphen is 0.43 of the x-height and a dash 0.9, where an
#   em dash, which starts no list item on a text page either, is 1.34;
_NARROWEST = 0.3
_WIDEST = 1.2
# - and a space at least this wide sets it apart from the next mark: a marker and its word were
#   0.52 to 0.58 apart, where letters within a word, "ฯลฯ" among them, are 0.2 apart at most, and a
#   quotation mark is 0.1 from its word.
_SPACE = 0.3
# A lost marker is solid: its ink fills at least this share of the box around it. A bullet fills
# about 0.8 and a dash all of it. On the samples (2026-11-29), what was taken for a marker without
# this were broken strokes: a faint letterhead's letters, 0.38 full, and footnote numbers set high,
# 0.36 and 0.57; a logo's stroke cut off by the line's box was 0.59. A hollow bullet is left out too.
_SOLID = 0.65


def lost_marker(pixels: np.ndarray, box: Box, size: float) -> bool:
    """Whether the line's box, (x0, y0, x1, y1) in the pixels of an RGB page image, starts with a
    bullet or dash that the engine read no text for. `size` is the font size, in pixels."""
    x0, y0, x1, y1 = box
    height, width = pixels.shape[:2]
    left, right = max(0, int(x0 - _BEFORE * size)), min(width, int(min(x1, x0 + _REACH * size)) + 1)
    top, bottom = max(0, int(y0)), min(height, int(y1) + 1)
    if right <= left or bottom <= top:
        return False
    ink = (cv2.cvtColor(np.ascontiguousarray(pixels[top:bottom, left:right]), cv2.COLOR_RGB2GRAY) < _INK).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    blots = sorted(
        (_Blot(*(int(value) for value in stats[label][:5])) for label in range(1, count) if stats[label][4] >= _SPECK * size**2),
        key=lambda blot: blot.x,
    )
    letters = [blot for blot in blots if blot.height >= _LETTER * size]
    if not letters:
        return False
    x_height = median(blot.height for blot in letters)
    baseline = median(blot.foot for blot in letters)
    # Only what lies across the letters' height is the line's: a mark under the line above, or over
    # the line below, reaches into the box but not that far.
    blots = [blot for blot in blots if blot.y < baseline and blot.foot > baseline - x_height]
    if len(blots) < 2:
        return False
    first, *rest = blots
    next_mark = min(blot.x for blot in rest)
    # Ink that the strip cuts off is part of something larger than a marker, such as a logo.
    cut_off = first.x == 0 or first.y == 0 or first.x + first.width == ink.shape[1] or first.foot == ink.shape[0]
    return (
        not cut_off
        and first.area >= _SOLID * first.width * first.height
        and baseline - first.foot >= _OVER_THE_BASELINE * x_height
        and baseline - first.y <= _HIGHEST * x_height
        and _NARROWEST * x_height <= first.width <= _WIDEST * x_height
        and next_mark - (first.x + first.width) >= _SPACE * x_height
    )
