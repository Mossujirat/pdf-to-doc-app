"""A fake OCR engine for tests: it reads each page as the next lines it was given, and
crops and turned images of a page as parts of that page."""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import ClassVar, Literal, NamedTuple

from pdf_builder import FONT_SIZE, LINE_HEIGHT, TOP, CheckBox, Grid, Picture, Styled, Turn, laid_out_grid, laid_out_picture

from pdf_to_doc.layout import Box, turned_box, turned_point
from pdf_to_doc.marks import Point
from pdf_to_doc.ocr import Language, PageImage, TextBox
from pdf_to_doc.pictures import FoundPicture, PictureLabel
from pdf_to_doc.word_places import LinePlace

# How sure the engine is of a line, unless the line says otherwise.
CONFIDENT = 0.99
# How sure it is of text it reads upside down.
UPSIDE_DOWN = 0.5
# How far, as a share of the font size, a box reaches past each end of a table cell's text,
# as a detector pads its boxes: over the rule beside text set 4 points from it.
DETECTOR_PADDING = 0.3


@dataclass(frozen=True)
class Unsure:
    """A line the engine reads with low confidence, as a real one reads a smudge or handwriting;
    or a table whose every cell it reads so."""

    line: str | Styled | Grid
    confidence: float = 0.5


@dataclass(frozen=True)
class Boxed:
    """A box the engine draws on its own, from `x` and from `top` to `bottom`, in points: a copy of
    a line's upper marks, which PaddleOCR boxes apart from the line and reads as junk such as "ญ"
    (see `marks_over`), or short text such as a dash or a footnote's number. It takes up no line
    of its own."""

    text: str
    x: float
    top: float
    bottom: float
    confidence: float = 0.5


def marks_over(baseline: float, x: float, text: str = "ญ ญ") -> Boxed:
    """A box of the upper marks of the line on `baseline`, from `x`, where PaddleOCR boxes them on
    the synthetic scans: a third as tall as the line's box, from a little over its top."""
    return Boxed(text, x, baseline - 1.25 * FONT_SIZE, baseline - 0.8 * FONT_SIZE)


Line = str | Styled | Grid | Picture | CheckBox | Unsure | Boxed


@dataclass(frozen=True)
class Sideways:
    """A sideways page: its lines lie on a landscape sheet, as `pdf_builder` draws a
    sideways `Scan`, which a reader turns `turn` degrees clockwise to read. Its `shown`
    lines are printed upright on the page as shown, as a note typed over the scan is.
    With `blank_crops`, the engine finds no text in a crop of it, as in a box drawn
    around a scribble."""

    lines: Sequence[Line]
    turn: Literal[90, 270]
    shown: Sequence[Line] = ()
    blank_crops: bool = False


@dataclass(frozen=True)
class UpsideDown:
    """An upside-down page: its lines lie a half turn round on the sheet, as `pdf_builder` draws
    an upside-down `Scan`. Its `shown` lines are printed upright on the page as shown."""

    lines: Sequence[Line]
    shown: Sequence[Line] = ()
    turn: ClassVar[int] = 180


@dataclass(frozen=True)
class Askew:
    """A page scanned `angle` degrees askew, as `pdf_builder` draws a `Scan` at that angle: the
    image turned, then shrunk to fit the page, about its centre. Like PaddleOCR, the engine
    straightens its boxes by the page's slant, so each lies where its line is drawn, brought in
    towards the page's centre as far as the image was shrunk."""

    lines: Sequence[Line]
    angle: float


class FakeEngine:
    """Lays the lines out as `pdf_builder` draws them, one box per line.

    A line is a string, or a `Styled` line with its own size and position; an
    empty string leaves a blank line. Either can be `Unsure`. A `Picture` gives no box,
    but takes up its room, as `pdf_builder` draws it; a `CheckBox` gives none either, as
    PaddleOCR reads none in one, or a box with no text. A `Grid` gives a box
    for each piece of text in its cells, as `pdf_builder` draws them in Sarabun, padded
    so that it reaches over the rules beside the text. A box is as tall as a real
    detector draws it, about one and a half times the font size.

    Each image of a page as shown starts the next page. Like PaddleOCR, it reads a
    line printed sideways as a tall box, which it turns counter-clockwise before
    reading it: so it reads a sideways page right one way and upside down the other.
    It reads an upside-down page as it is, but with little confidence.
    Any smaller image is a crop of one of a sideways page's lines: read upright, it
    has the confidence of the least sure of them, and upside down little.

    A line set sideways on an upright page, a `Styled` one or one in a `Grid`'s cell, is read
    likewise: right as it stands when it runs down the page, and right when it runs up the page
    only once the page is turned. The texts it `misses` it finds only on a turned page.

    Like PaddleOCR, it says where along each line its characters lie, all as wide as each other,
    unless `tells_places` is off. On an askew page, it says so of the line as it lies on the image.
    """

    name = "fake"

    def __init__(
        self,
        *pages: Sequence[Line] | Sideways | UpsideDown | Askew,
        misses: Sequence[str] = (),
        tells_places: bool = True,
    ) -> None:
        self.pages = list(pages)
        self.misses = misses
        self.tells_places = tells_places
        self.images: list[PageImage] = []  # every image it was asked to read

    def read(self, image: PageImage, languages: tuple[Language, ...]) -> tuple[TextBox, ...]:
        boxes = self._read(image)
        return boxes if self.tells_places else tuple(replace(box, place=None) for box in boxes)

    def _read(self, image: PageImage) -> tuple[TextBox, ...]:
        shown = [seen for seen in self.images if seen.turn == 0]
        if image.turn == 0:
            shown.append(image)
        page, page_image = self.pages[len(shown) - 1], shown[-1]
        self.images.append(image)
        # How far the image's text is turned clockwise from upright.
        off = (image.turn - page.turn) % 360 if isinstance(page, (Sideways, UpsideDown)) else image.turn
        if {image.width, image.height} != {page_image.width, page_image.height}:
            if isinstance(page, Sideways) and page.blank_crops:
                return ()
            lines = page.lines if isinstance(page, (Sideways, UpsideDown, Askew)) else page
            upright = min((piece.confidence for piece in _laid_out(lines, 1)), default=CONFIDENT)
            return (TextBox("-", (0, 0, image.width, image.height), UPSIDE_DOWN if off else upright),)
        if isinstance(page, (Sideways, UpsideDown)):
            return _read(page.lines, off, image) + _read(page.shown, image.turn, image)
        if isinstance(page, Askew):
            return _straightened(_read(page.lines, off, image), page.angle, image)
        read = _read(page, off, image)
        return read if off else tuple(box for box in read if box.text not in self.misses)


class _Piece(NamedTuple):
    """A piece of text on the upright sheet: its box there in pixels, how sure the engine is of it
    read upright, and how far a reader turns the sheet clockwise to read it."""

    text: str
    box: Box
    confidence: float
    turn: Turn = 0
    padding: float = 0.0  # how far the box reaches past each end of the text, in pixels

    @property
    def place(self) -> LinePlace:
        """Where its characters lie on the sheet, all as wide as each other."""
        x0, y0, x1, y1 = self.box
        across, down = (x0 + x1) / 2, (y0 + y1) / 2
        start, end = {0: ((x0, down), (x1, down)), 90: ((across, y1), (across, y0)), 270: ((across, y0), (across, y1))}[self.turn]
        padding = self.padding / math.dist(start, end)
        count = len(self.text)
        return LinePlace(start, end, tuple(padding + (1 - 2 * padding) * (at + 0.5) / count for at in range(count)))


def _read(lines: Sequence[Line], off: int, image: PageImage) -> tuple[TextBox, ...]:
    """The lines as read off an image on which they are turned `off` degrees clockwise
    from upright. Turned a quarter turn, they stand tall and are turned counter-clockwise
    to be read, so they read right when turned clockwise."""
    sheet = (image.height, image.width) if off % 180 else (image.width, image.height)
    return tuple(
        TextBox(
            piece.text,
            turned_box(piece.box, off, *sheet),
            piece.confidence if (off - piece.turn) % 360 in (0, 90) else UPSIDE_DOWN,
            piece.place.moved(lambda point: turned_point(point, off, *sheet)),
        )
        for piece in _laid_out(lines, image.dpi / 72)
    )


def _straightened(boxes: tuple[TextBox, ...], angle: float, image: PageImage) -> tuple[TextBox, ...]:
    """The boxes as an engine reads them on a page scanned `angle` degrees askew, once it has
    straightened them (see `Askew`), each with its line where it lies on the image."""
    size = image.width, image.height

    def brought_in(box: Box) -> Box:
        return (*_scanned(box[:2], angle, size, turn=0), *_scanned(box[2:], angle, size, turn=0))

    return tuple(
        replace(box, box=brought_in(box.box), place=box.place and box.place.moved(lambda point: scanned_askew(point, angle, size)))
        for box in boxes
    )


def scanned_askew(point: Point, angle: float, size: tuple[float, float]) -> Point:
    """Where a point of an upright sheet lies on a page of that size once scanned `angle` degrees
    askew: turned clockwise, then brought in as the image was shrunk to fit, about the centre."""
    return _scanned(point, angle, size, turn=angle)


def _scanned(point: Point, angle: float, size: tuple[float, float], *, turn: float) -> Point:
    """The point turned `turn` degrees, and brought in as far as an image turned `angle` degrees was shrunk."""
    width, height = size
    slant, turned = math.radians(abs(angle)), math.radians(turn)
    shrunk = min(
        width / (width * math.cos(slant) + height * math.sin(slant)),
        height / (height * math.cos(slant) + width * math.sin(slant)),
    )
    across, down = shrunk * (point[0] - width / 2), shrunk * (point[1] - height / 2)
    return (
        width / 2 + across * math.cos(turned) - down * math.sin(turned),
        height / 2 + across * math.sin(turned) + down * math.cos(turned),
    )


def passage_box(lines: Sequence[Line], passage: str) -> Box:
    """The box, in points on the upright sheet, that a reader who highlights the passage draws over it, as
    tall as the engine's box, where the engine takes its characters to lie."""
    [piece] = [piece for piece in _laid_out(lines, 1) if passage in piece.text]
    x0, y0, x1, y1 = piece.box
    before, after = piece.text.index(passage), piece.text.index(passage) + len(passage)
    letter = ((x1 - x0 if piece.turn == 0 else y1 - y0) - 2 * piece.padding) / len(piece.text)
    first, last = piece.padding + letter * before, piece.padding + letter * after
    if piece.turn == 90:
        return x0, y1 - last, x1, y1 - first
    if piece.turn == 270:
        return x0, y0 + first, x1, y0 + last
    return x0 + first, y0, x0 + last, y1


def _laid_out(lines: Sequence[Line], scale: float) -> list[_Piece]:
    """Each line's text, as it lies on the upright sheet."""
    boxes, _ = _laid_out_with_pictures(lines, scale)
    return boxes


def _laid_out_with_pictures(lines: Sequence[Line], scale: float) -> tuple[list[_Piece], list[tuple[Picture, Box]]]:
    """Each line's text, as it lies on the upright sheet, and each picture with its box there, in pixels."""
    boxes = []
    pictures = []
    baseline: float = TOP
    for entry in lines:
        if isinstance(entry, Boxed):
            right = entry.x + FONT_SIZE / 2 * len(entry.text)
            box = (entry.x * scale, entry.top * scale, right * scale, entry.bottom * scale)
            boxes.append(_Piece(entry.text, box, entry.confidence))
            continue
        line, confidence = (entry.line, entry.confidence) if isinstance(entry, Unsure) else (entry, CONFIDENT)
        if isinstance(line, Grid):
            grid = laid_out_grid(line, line.y if line.y is not None else baseline)
            padding = DETECTOR_PADDING * FONT_SIZE
            for text in (text for cell in grid.cells for text in cell.texts):
                box = _box(text.x, text.baseline, text.width, FONT_SIZE, scale, padding, text.turn)
                boxes.append(_Piece(text.text, box, confidence, text.turn, padding * scale))
            baseline = grid.next_baseline
            continue
        if isinstance(line, Picture):
            top, baseline = laid_out_picture(line, baseline)
            pictures.append((line, (line.x * scale, top * scale, (line.x + line.width) * scale, (top + line.height) * scale)))
            continue
        if isinstance(line, CheckBox):
            continue
        styled = line if isinstance(line, Styled) else Styled(line)
        length = styled.size / 2 * len(styled.text)
        if styled.turn:
            assert styled.y is not None, "sideways text says where it starts"
            box = _box(styled.x, styled.y, length, styled.size, scale, turn=styled.turn)
            boxes.append(_Piece(styled.text, box, confidence, styled.turn))
            continue
        baseline = styled.y if styled.y is not None else baseline
        if styled.text:
            boxes.append(_Piece(styled.text, _box(styled.x, baseline, length, styled.size, scale), confidence))
        baseline += max(LINE_HEIGHT, styled.size * 1.4) if isinstance(line, Styled) else LINE_HEIGHT
    return boxes, pictures


def _box(x: float, y: float, length: float, size: float, scale: float, padding: float = 0.0, turn: Turn = 0) -> Box:
    """The box a detector draws around text `length` points long, from (x, y) on its baseline, or from
    there up the page when `turn` is 90, or down it when 270, as pixels `scale` to a point: about one
    and a half times the font size across the line, and `padding` points past each of its ends."""
    before, after, over, under = -padding, length + padding, 1.1 * size, 0.4 * size
    if turn == 90:
        box = x - over, y - after, x + under, y - before
    elif turn == 270:
        box = x - under, y + before, x + over, y + after
    else:
        box = x + before, y - over, x + after, y + under
    return box[0] * scale, box[1] * scale, box[2] * scale, box[3] * scale


class FakePictures:
    """A picture finder that finds each `Picture` of a page where `pdf_builder` draws it, labelled
    "image", or as `labels` labels its kind of picture. Each image it is asked about is the next
    page's, as a converter asks once a scan, on the image the engine read last. On a sideways or
    upside-down page, it finds them where they lie on the image once turned to be read. Asked about
    an image turned any other way, it finds them turned with that image, and so out of place."""

    def __init__(
        self, *pages: Sequence[Line] | Sideways | UpsideDown, labels: dict[str, PictureLabel] | None = None
    ) -> None:
        self.pages = list(pages)
        self.labels = labels or {}
        self.images: list[PageImage] = []  # every image it was asked about

    def find(self, image: PageImage) -> tuple[FoundPicture, ...]:
        page = self.pages[len(self.images)]
        self.images.append(image)
        lines = page.lines if isinstance(page, (Sideways, UpsideDown)) else page
        off = (image.turn - page.turn) % 360 if isinstance(page, (Sideways, UpsideDown)) else image.turn
        sheet = (image.height, image.width) if off % 180 else (image.width, image.height)
        _, pictures = _laid_out_with_pictures(lines, image.dpi / 72)
        return tuple(
            FoundPicture(turned_box(box, off, *sheet), self.labels.get(picture.kind, "image")) for picture, box in pictures
        )


class BlankEngine:
    """Reads every page image as blank, for tests that only look at text pages."""

    name = "blank"

    def read(self, image: PageImage, languages: tuple[Language, ...]) -> tuple[TextBox, ...]:
        return ()


class FailingEngine:
    """Fails on the first page with the given message, which can quote the document, as a library's error might."""

    name = "failing"

    def __init__(self, message: str = "the engine broke") -> None:
        self.message = message

    def read(self, image: PageImage, languages: tuple[Language, ...]) -> tuple[TextBox, ...]:
        raise RuntimeError(self.message)
