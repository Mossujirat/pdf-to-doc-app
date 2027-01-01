"""Pictures: the picture finder interface, which finds signatures, stamps and pictures inside a
scan's image, and what tells a picture apart, in a PDF's image or in part of a scan: whether it is
big enough to be one, and whether it is a stamp."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol

import cv2
import numpy as np
import numpy.typing as npt

if TYPE_CHECKING:  # `ocr` reads scans with a finder, and so imports this module
    from pdf_to_doc.ocr import PageImage

# What a finder took a region for, in a layout model's own labels: "seal" is its word for a stamp.
# Its other labels, such as text or a table, are no picture.
PictureLabel = Literal["image", "chart", "seal"]
# What a picture was found as: one of those, or ink beside a row to sign on, where the finder found
# nothing (see `ink_marks`): coloured, as a pen or a stamp leaves it, or black.
FoundAs = PictureLabel | Literal["coloured ink", "black ink"]

# An image whose shorter side is under this (points) is a rule, a bullet or an ornament.
_SMALLEST_PICTURE = 8.0
# A pixel is ink when it is darker than this share of white, or more coloured than this saturation.
_PAPER = 0.85
_COLOURED = 0.25
# A stamp is a ring in colour: its box is nearly square, its ink well coloured, the
# corners outside the round hold little ink next to the inside, and the ink is densest
# in the round's outer band, where a stamp's border runs. On the sample contracts, a
# square signature's corners held 0.63 of its inside's ink, and a logo's 0.68. A pie
# chart or a photo cropped round has no border denser than its inside.
_SQUARE = (0.75, 1.33)
_STAMP_SATURATION = 0.4
_STAMP_CORNERS = 0.25
_STAMP_BORDER = 0.8  # share of the radius where the outer band starts
_STAMP_BORDER_INK = 1.5  # how many times denser the band's ink is than the ink inside it
# Ink in a scan that OCR did not read surely, as a pen or a stamp leaves it. Every scan of the sample
# contracts is in colour, and their signatures mostly in blue pen, some in black (tickets 38 and 47).
# It is looked for at this resolution, at which it was measured there.
_INK_DPI = 150
# A pixel is clearly coloured, not black, grey or paper, when its brightest channel is this share of
# white above its darkest: scanned black print, its edges tinted by the JPEG, stays well under it.
# On the samples' signing scans in black alone, it found no mark (ticket 03).
_INK_CHROMA = 0.2
# A pixel is black ink when it is not coloured and its brightest channel is under this share of white.
# Ticket 47 tried it, and the filters below, on the 13 rows to sign on of its three samples' scans, 2 of
# them blank, and the user judged every mark (2026-11-30).
_DARK = 0.6
# Coloured ink is grown this many points each way to join its strokes into marks, as a pen lifts and
# lands again within a signature. A guess, not measured: the synthetic signature's loops come out as
# one mark (ticket 03). Black strokes are joined further (see `ink_marks`).
_COLOURED_REACH = 3.0
# A mark holds at least this many ink pixels at `_INK_DPI`; fewer is a speck. Ticket 03's floor of
# 1,500 missed two small blue signatures of about 700 and 400 pixels on ticket 47's samples.
_INK_PIXELS = 300
# What is no signature: a mark over this many times as long as it is wide is a rule; one within this
# share of the image's side from its edge is the scan's edge; one whose ink covers over this share of
# its box is a block, as of a QR code or a photo. Tried on the samples, as `_DARK` was.
_LONG = 8.0
_EDGE = 0.02
_SOLID = 0.35
# Black ink in a straight line across or down at least this many points is a rule: a table's, or an
# underline OCR did not read. It is no ink, so a signature that crosses it stays a mark of its own and
# is not joined into one too long to be anything but a rule (code review of PR #35). Half an inch is
# far longer than any straight stroke of print at the samples' sizes. A guess, not measured.
RULE = 36.0
# A highlight is no ink: a mark whose box is this share or more bright colour, a channel above
# `_BRIGHT` and saturated above `_BRIGHT_SATURATION`, is the paper marked with a highlighter, and the
# print under it passed for ink. On the samples this dropped what the user checked was right to drop.
_BRIGHT = 0.85
_BRIGHT_SATURATION = 0.15
_HIGHLIGHT = 0.3


@dataclass(frozen=True)
class FoundPicture:
    """A picture a finder found: its box (x0, y0, x1, y1) in the image's pixels, and what it took it for."""

    box: tuple[float, float, float, float]
    label: FoundAs


class PictureFinder(Protocol):
    """Finds the pictures inside a page image: signatures, stamps, logos, photos, charts."""

    def find(self, image: PageImage) -> tuple[FoundPicture, ...]: ...


class NoPictures:
    """A finder that finds none: a scan's pictures are read as OCR reads them."""

    def find(self, image: PageImage) -> tuple[FoundPicture, ...]:
        return ()


def a_picture(width: float, height: float) -> bool:
    """Whether an image this size on the page, in points, is a picture, not a rule, a bullet or an ornament."""
    return min(width, height) >= _SMALLEST_PICTURE


@dataclass(frozen=True)
class InkMark:
    """A mark of ink in an image: its box (x0, y0, x1, y1) in the image's pixels, and whether most of
    its ink is coloured, as a pen's, rather than black."""

    box: tuple[float, float, float, float]
    coloured: bool


def ink_marks(
    rgb: npt.NDArray[np.uint8], dpi: float, printed: Sequence[tuple[float, float, float, float]], black_join: float
) -> list[InkMark]:
    """The marks of ink in an image, its 8-bit RGB samples `dpi` to the inch: the box of each, in the
    image's pixels, and whether most of its ink is coloured.

    Ink is coloured, or black outside the `printed` boxes (x0, y0, x1, y1), in the image's pixels, where
    OCR read print surely. Print is black, so coloured ink there is a pen or a stamp over it, and stays
    whole. A mark is strokes close enough to be one: coloured ones twice `_COLOURED_REACH` points apart,
    black ones `black_join` pixels apart, as the printed boxes cut a black signature that runs over its
    row into pieces. It holds enough ink not to be a speck. A rule, the scan's edge and a block are no mark
    (see `_LONG`), and highlights are not ink (see `_HIGHLIGHT`)."""
    shrink = min(1.0, _INK_DPI / dpi)
    small = cv2.resize(rgb, None, fx=shrink, fy=shrink, interpolation=cv2.INTER_AREA) if shrink < 1 else rgb
    colours = small.astype(np.float32) / 255
    brightest, darkest = colours.max(axis=2), colours.min(axis=2)
    coloured = brightest - darkest > _INK_CHROMA
    black = (brightest < _DARK) & ~coloured
    for x0, y0, x1, y1 in printed:
        black[max(0, int(y0 * shrink)) : max(0, math.ceil(y1 * shrink)), max(0, int(x0 * shrink)) : max(0, math.ceil(x1 * shrink))] = False
    black &= ~straight_lines(black, RULE * dpi * shrink / 72)
    ink = coloured | black
    bright = (brightest > _BRIGHT) & (brightest - darkest > _BRIGHT_SATURATION * brightest)
    joined = _grown(coloured, _COLOURED_REACH * dpi * shrink / 72) | _grown(black, black_join * shrink / 2)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(joined.astype(np.uint8), connectivity=8)
    least = _INK_PIXELS * (dpi * shrink / _INK_DPI) ** 2
    image_height, image_width = ink.shape
    marks = []
    for label in range(1, count):
        x, y, width, height = (int(value) for value in stats[label][:4])
        own = ink[y : y + height, x : x + width] & (labels[y : y + height, x : x + width] == label)
        ys, xs = np.nonzero(own)
        if len(ys) < least:
            continue
        x0, y0, x1, y1 = x + xs.min(), y + ys.min(), x + xs.max() + 1, y + ys.max() + 1
        long, short = max(x1 - x0, y1 - y0), min(x1 - x0, y1 - y0)
        at_edge = (
            x0 < _EDGE * image_width
            or image_width - x1 < _EDGE * image_width
            or y0 < _EDGE * image_height
            or image_height - y1 < _EDGE * image_height
        )
        if long > _LONG * short or at_edge or len(ys) > _SOLID * (x1 - x0) * (y1 - y0):
            continue
        if bright[y0:y1, x0:x1].mean() >= _HIGHLIGHT:
            continue
        mostly_coloured = 2 * coloured[y : y + height, x : x + width][own].sum() > len(ys)
        marks.append(InkMark((x0 / shrink, y0 / shrink, x1 / shrink, y1 / shrink), bool(mostly_coloured)))
    return marks


def straight_lines(ink: npt.NDArray[np.bool_], length: float) -> npt.NDArray[np.bool_]:
    """The ink that lies in straight lines across or down at least `length` pixels long. A line may
    drift a pixel either way along its length, as a rule does on a scan a little askew."""
    pixels = max(1, round(length))
    found = np.zeros_like(ink)
    for along, across in (((1, pixels), (3, 1)), ((pixels, 1), (1, 3))):
        thickened = cv2.dilate(ink.astype(np.uint8), np.ones(across, np.uint8))
        found |= cv2.morphologyEx(thickened, cv2.MORPH_OPEN, np.ones(along, np.uint8)) > 0
    return found & ink


def _grown(ink: npt.NDArray[np.bool_], reach: float) -> npt.NDArray[np.bool_]:
    """The ink grown `reach` pixels each way, at least one, so that strokes twice that apart touch."""
    pixels = max(1, round(reach))
    grown: npt.NDArray[np.bool_] = cv2.dilate(ink.astype(np.uint8), np.ones((2 * pixels + 1, 2 * pixels + 1), np.uint8)) > 0
    return grown


def ring_in_colour(rgb: npt.NDArray[np.float64], aspect: float, opaque: npt.NDArray[np.bool_] | None = None) -> bool:
    """Whether the ink of an image, its colours RGB from 0 to 1, is a ring in colour, as a stamp
    leaves (see `_SQUARE` and the rest). `aspect` is its width over its height as the page shows it.
    Only its `opaque` pixels count, when it lets some through; all of a scan's do."""
    if not _SQUARE[0] <= aspect <= _SQUARE[1]:
        return False
    brightest, darkest = rgb.max(axis=2), rgb.min(axis=2)
    saturation = np.where(brightest > 0, (brightest - darkest) / np.maximum(brightest, 1e-6), 0.0)
    ink = (brightest < _PAPER) | (saturation > _COLOURED)
    if opaque is not None:
        ink &= opaque
    if not ink.any() or saturation[ink].mean() < _STAMP_SATURATION:
        return False
    height, width = ink.shape
    y, x = np.mgrid[0:height, 0:width]
    radius = np.hypot((x + 0.5) / width * 2 - 1, (y + 0.5) / height * 2 - 1)  # 1 at the round's edge
    corners, band, inside = radius > 1, (radius > _STAMP_BORDER) & (radius <= 1), radius <= _STAMP_BORDER
    round_mark = ink[corners].mean() <= _STAMP_CORNERS * ink[radius <= 1].mean()
    return bool(round_mark and ink[band].mean() >= _STAMP_BORDER_INK * ink[inside].mean())
