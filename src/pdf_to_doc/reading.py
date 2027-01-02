"""Reads a PDF page by page: a text page from its text layer, an OCR page with the OCR engine.

A page whose text layer cannot be trusted, or leaves out print that the page shows, is also an
OCR page. With images kept, a scan is kept as an image of the page instead, and not read at all.
An OCR page that is not a scan, such as a page a PDF printer drew as shapes, is rendered from
the PDF, crisp, and softened before it is read; its pictures are hidden from OCR and become
placeholders, or are kept, as on a text page. A scan's pictures are part of its image: a picture
finder finds them there, and they become placeholders.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace

import numpy as np
import numpy.typing as npt
import pymupdf

from pdf_to_doc.columns import in_reading_order
from pdf_to_doc.layout import EDGE_BAND, Box, PageRows, PlacedImage, Row, body_text_share, page_content
from pdf_to_doc.marks import marks_hidden, page_marks
from pdf_to_doc.model import LARGEST_PAGE, Document, KeptImage, Page, PageKind, Placeholder
from pdf_to_doc.notes import page_notes
from pdf_to_doc.ocr import OcrEngine, PageImage, read_page, render, softened
from pdf_to_doc.pdf_images import kept_page, pictures_hidden
from pdf_to_doc.pdf_text import kept_pictures, text_rows
from pdf_to_doc.pictures import NoPictures, PictureFinder
from pdf_to_doc.print_left_out import pixels_of, shows_uncovered_print
from pdf_to_doc.progress import Progress
from pdf_to_doc.validation import trusted

# The body is the page outside the edge bands, where stamped headers and page
# counters sit. A page is an OCR page when its text layer covers little of the
# body, and the body shows more outside that text than the text itself covers:
# a scan, or text drawn as shapes. Text over a scan, such as a stamp, a note or
# a caption, is then still taken from the text layer. A text layer covering more
# than this share of the page is the page's text, as on a scan made searchable,
# unless it leaves print out (see `_leaves_print_out`).
_OCR_MAX_TEXT_SHARE = 0.05
# What the body shows is measured on a low-resolution grey render, of 50 dpi: a
# pixel lighter than this grey level counts as blank paper.
_DRAWN_ZOOM = 50 / 72
_BLANK = 245
# A page that needs OCR is a scan when at least this share of what its body shows outside
# its text lies in a picture of a page: an image covering at least this share of the body.
# Text drawn as shapes lies outside it, and so do the signatures and stamps of a signing
# page, small however much of its ink they hold. On the sample contracts, a scan's image
# covered 0.42 of its body at least, and a picture on a page drawn as shapes 0.01 at most.
_SCAN_INK_IN_IMAGES = 0.5
_PICTURE_OF_A_PAGE = 0.25
# A page that shows nothing but pictures, but for this share of its ink, is one too, as a logo
# alone on a page. On the sample contracts, a scan's images held all of its ink, and a page
# drawn as shapes held 8% of it in pictures at most.
_NOTHING_BUT_PICTURES = 0.98
# A page's text layer leaves print out when a picture of a page lies behind it and shows a line of
# print that no text lies on: a form with typed answers, or a scan made searchable with gaps in
# its hidden text. Here all the page's images count as one picture, as some scanners store a page
# in strips. It lies behind the text when at least this share of the text lies on it, unlike a
# picture beside the text of a page. Print is looked for at this resolution.
_TEXT_ON_THE_PICTURE = 0.5
_PRINT_DPI = 100
# A shape the page draws itself, at most this large (points), could pass for a letter of that print. Its
# line reaches this far past its box.
_SMALL_SHAPE = 48.0
_LINE_WIDTH = 1.0
# A scan made searchable hides the text of its picture: drawn invisible, or under an
# opaque image drawn after it. Text is under an image when this share of its box lies
# in the image's, nearly all, as a glyph's box reaches a little past what it draws; a row
# is hidden when hidden text covers most of it. Both were set on synthetic pages.
_TEXT_UNDER_AN_IMAGE = 0.9
_HIDDEN_ROW_SHARE = 0.5


def read_pdf(
    pdf: pymupdf.Document,
    ocr: Callable[[], OcrEngine],
    progress: Callable[[Progress], None],
    *,
    pictures: Callable[[], PictureFinder] = NoPictures,
    keep_images: bool = False,
) -> Document:
    """Read every page. `ocr` gives the engine, and is called once, when the first OCR page needs one.
    `pictures` gives the finder of pictures inside a scan, and is called once, when the first scan
    read with OCR needs one. With `keep_images`, a scan is kept as an image of the page instead.
    `progress` hears before each page image is made, and before each OCR page is read."""
    pages = list(pdf.pages())
    marks = [page_marks(page) for page in pages]
    notes = [page_notes(page, page_marked) for page, page_marked in zip(pages, marks)]
    with marks_hidden(pages):
        rows = [
            replace(text_rows(page, page_marked), notes=page_noted)
            for page, page_marked, page_noted in zip(pages, marks, notes)
        ]
        # A scan's text layer is checked too, as the text laid over it is kept.
        untrusted = {index for index, page_rows in enumerate(rows) if not trusted(page_rows)}
        kinds = [_kind(page, rows[index], index in untrusted, keep_images) for index, page in enumerate(pages)]
        # The OCR pages that are not scans, judged by the text layer before an untrusted one is
        # dropped. With images kept, every scan is kept, so every OCR page is one of them.
        crisp = {
            index
            for index, kind in enumerate(kinds)
            if kind == "ocr" and (keep_images or not _is_scan(pages[index], rows[index]))
        }
        rows = [
            page_rows if kind == "text" else _with_hidden_told(page, page_rows)
            for page, page_rows, kind in zip(pages, rows, kinds)
        ]
    for index in untrusted:
        # An untrusted text layer passes on nothing, not even its stamps, whether its page is
        # read with OCR or kept. A program copies a passage into a note as this layer has it.
        rows[index] = replace(rows[index].without_notes_repeating_passages(), rows=(), tables=())
    kept: dict[int, KeptImage] = {}
    kept_pages = [index for index, kind in enumerate(kinds) if kind == "kept"]
    for count, index in enumerate(kept_pages, start=1):
        progress(Progress(stage="images", current=count, total=len(kept_pages)))
        kept[index] = kept_page(pages[index])
        # The scan behind its text is the page itself, not a picture on it.
        rows[index] = replace(rows[index].without_notes_repeating_passages(), images=(), kind="kept")
    ocr_pages = [index for index, kind in enumerate(kinds) if kind == "ocr"]
    for index in ocr_pages:
        if index not in crisp:
            # A scan's images are its picture of a page, which OCR reads.
            rows[index] = replace(rows[index], images=())
    if keep_images:
        # Pictures on a text page, or on an OCR page that is not a scan, are kept as themselves.
        with_pictures = [index for index, kind in enumerate(kinds) if kind != "kept" and rows[index].images]
        for index in with_pictures:
            rows[index] = replace(rows[index], images=kept_pictures(pages[index]))
    text_pages = [index for index, kind in enumerate(kinds) if kind == "text"]
    for index in text_pages:
        rows[index] = in_reading_order(rows[index]).without_notes_repeating_passages()
    engines: dict[int, str] = {}
    # The engine and the finder live only as long as this call: each holds what it last read.
    engine: OcrEngine | None = None
    finder: PictureFinder | None = None
    for count, index in enumerate(ocr_pages, start=1):
        progress(Progress(stage="ocr", current=count, total=len(ocr_pages)))
        if engine is None:
            engine = ocr()
        # Only a scan holds pictures in its image; another OCR page's are images of their own.
        if finder is None and index not in crisp:
            finder = pictures()
        # A strikeout runs through the letters it lies on, and a highlight changes their ground.
        with marks_hidden([pages[index]]):
            image = _page_image(pages[index], rows[index], index in crisp)
        read = read_page(engine, image, rows[index], None if index in crisp else finder)
        # Only now is all of a passage known that lies on text typed over a scan and on the scan's own.
        rows[index] = read.without_notes_repeating_passages()
        engines[index] = engine.name
    return Document(
        pages=tuple(
            Page(
                number=index + 1,
                kind=rows[index].kind,
                # A kept page's own text, such as words typed over it, follows its placeholder, and then its notes.
                blocks=(Placeholder("scan", kept[index]), *content.blocks) if index in kept else content.blocks,
                engine=engines.get(index),
                marks=content.marks,
                marks_over_no_text=content.marks_over_no_text,
                untrusted_text_layer=index in untrusted,
            )
            for index, content in enumerate(page_content(rows))
        )
    )


def _page_image(page: pymupdf.Page, rows: PageRows, crisp: bool) -> PageImage:
    """The image of an OCR page for the engine to read. One that is not a scan is rendered from
    the PDF, crisp, so it is softened, and its pictures are hidden: they are pictures, as on a
    text page, not text."""
    if not crisp:
        return render(page)
    if not rows.images:
        return softened(render(page))
    with pictures_hidden(page) as hidden:
        return softened(render(hidden))


def _kind(page: pymupdf.Page, rows: PageRows, untrusted: bool, keep_images: bool) -> PageKind:
    """How the page is read. With images kept, a scan (see `_is_scan`) is not read at all.
    Otherwise a page is read from its text layer, unless that cannot be trusted, covers little of
    the body while the body shows more outside it, or leaves out print; then it is read with OCR."""
    if keep_images and _is_scan(page, rows):
        return "kept"
    if untrusted:
        return "ocr"
    return "text" if _ink_needing_ocr(page, rows) is None and not _leaves_print_out(page, rows) else "ocr"


def _is_scan(page: pymupdf.Page, rows: PageRows) -> bool:
    """Whether the page is a scan: judged by the text a reader sees on it, it would be read with
    OCR, and what it shows outside that text lies mostly in its images, or a picture of a page behind
    that text shows print besides. So a scan made searchable is one too, and so are a form with much
    typed over it and a scan whose text layer cannot be trusted."""
    shown = _shown(page, rows)
    inked = _ink_needing_ocr(page, shown)
    return (inked is not None and _in_a_picture_of_a_page(inked, shown)) or _leaves_print_out(page, shown)


def _ink_needing_ocr(page: pymupdf.Page, rows: PageRows) -> npt.NDArray[np.bool_] | None:
    """What the page shows outside the rows, as `_ink_beyond_text` finds it, when that makes it a page
    to read with OCR: the rows cover little of the body, and the body shows more outside them than
    they cover. None when the rows cover enough to be the page's text."""
    text = body_text_share(rows)
    if text >= _OCR_MAX_TEXT_SHARE:
        return None
    inked = _ink_beyond_text(page, rows)
    return inked if _body(inked).mean() > text else None


def _shown(page: pymupdf.Page, rows: PageRows) -> PageRows:
    """The rows a reader sees: without those that the text a scan made searchable hides covers."""
    return replace(rows, rows=tuple(row for row in _with_hidden_told(page, rows).rows if not row.hidden))


def _with_hidden_told(page: pymupdf.Page, rows: PageRows) -> PageRows:
    """The rows, each told whether the text a scan made searchable hides covers it (see `Row.hidden`)."""
    areas = _hidden_text(page)
    if not areas:
        return rows

    def told(row: Row) -> Row:
        box = pymupdf.Rect(row.x0, row.y0, row.x1, row.y1)
        hidden = sum((box & area).get_area() for area in areas) >= _HIDDEN_ROW_SHARE * box.get_area()
        return replace(row, hidden=hidden, stretches=tuple(replace(stretch, hidden=hidden) for stretch in row.stretches))

    return replace(rows, rows=tuple(told(row) for row in rows.rows))


def _hidden_text(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Where the page draws text that no one sees, on the page as shown: text drawn invisible, and
    text that an opaque image drawn after it covers.

    PyMuPDF logs what the page draws, in order, on the page as stored. It lists the page's images
    in the same order, saying which have a mask, which lets what lies under the image show through.
    Should the two not hold as many images, no image is taken to hide anything.
    """
    drawn = page.get_bboxlog()
    masked = [image["has-mask"] for image in page.get_image_info()]
    images = sum(1 for what, _ in drawn if what == "fill-image")
    opaque = [not mask for mask in masked] if len(masked) == images else [False] * images
    covering: list[pymupdf.Rect] = []  # the opaque images drawn after the text being looked at
    hidden: list[pymupdf.Rect] = []
    for what, box in reversed(drawn):
        area = pymupdf.Rect(box)
        if what == "fill-image":
            if opaque.pop():
                covering.append(area)
            continue
        under_an_image = sum((area & image).get_area() for image in covering) >= _TEXT_UNDER_AN_IMAGE * area.get_area()
        if what == "ignore-text" or (what in ("fill-text", "stroke-text") and under_an_image):
            hidden.append(area * page.rotation_matrix)
    return hidden


def _ink_beyond_text(page: pymupdf.Page, rows: PageRows) -> npt.NDArray[np.bool_]:
    """Which pixels of a low-resolution render of the page are drawn on outside the text layer's
    rows and tables: images, drawings, and text drawn as shapes."""
    zoom = _DRAWN_ZOOM  # pixels per point
    inked = _in_grey(page, zoom) < _BLANK
    for box in _covered(rows):
        inked[pixels_of(box, zoom)] = False
    return inked


def _in_grey(page: pymupdf.Page, zoom: float) -> npt.NDArray[np.uint8]:
    """The page as shown, in grey, `zoom` pixels to the point."""
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY, alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, : pix.width]


def _covered(rows: PageRows) -> list[Box]:
    """Where the text layer's rows and tables lie on the page."""
    covered = [(row.x0, row.y0, row.x1, row.y1) for row in rows.rows]
    return covered + [(0.0, table.top, rows.width, table.bottom) for table in rows.tables]


def _leaves_print_out(page: pymupdf.Page, rows: PageRows) -> bool:
    """Whether a picture of a page lies behind the rows and tables, and its body shows a line of print that
    none of them lies on. Print between two stretches of a row lies under its spaces alone, so it counts.
    Small shapes that the page draws itself, such as the boxes on a slide, are not in the picture, and do
    not. A page without text leaves nothing out: `_ink_needing_ocr` tells how it is read."""
    shape = (int(rows.height * _DRAWN_ZOOM) + 1, int(rows.width * _DRAWN_ZOOM) + 1)
    pictured = _pictured(shape, rows.images)
    if _body(pictured).mean() < _PICTURE_OF_A_PAGE:
        return False
    stretches = tuple(stretch for row in rows.rows for stretch in row.stretches or (row,))
    covered = _covered(replace(rows, rows=stretches))
    text = np.zeros(shape, dtype=np.bool_)
    for box in covered:
        text[pixels_of(box, _DRAWN_ZOOM)] = True
    if not text.any() or (text & pictured).sum() < _TEXT_ON_THE_PICTURE * text.sum():
        return False
    # A page larger than Word takes is drawn smaller, or it could fill the memory.
    zoom = _PRINT_DPI / 72 * min(1.0, LARGEST_PAGE / max(rows.width, rows.height))
    grey = _in_grey(page, zoom)
    scanned = _pictured(grey.shape, rows.images, zoom)
    for box in _small_shapes(page):
        scanned[pixels_of(box, zoom, _LINE_WIDTH)] = False
    band = EDGE_BAND * rows.height
    return shows_uncovered_print(grey, zoom, scanned, covered, band, rows.height - band)


def _small_shapes(page: pymupdf.Page) -> list[Box]:
    """Where the page draws shapes of its own no larger than a letter, on the page as shown."""
    shapes = [pymupdf.Rect(box) * page.rotation_matrix for what, box in page.get_bboxlog() if what in ("fill-path", "stroke-path")]
    return [(shape.x0, shape.y0, shape.x1, shape.y1) for shape in shapes if max(shape.width, shape.height) <= _SMALL_SHAPE]


def _in_a_picture_of_a_page(inked: npt.NDArray[np.bool_], rows: PageRows) -> bool:
    """Whether what the body shows outside the text, as `_ink_beyond_text` found it, lies mostly in
    a picture of a page, unlike text drawn as shapes and the pictures beside it. A page that shows
    nothing but pictures, such as a logo alone, counts as one too: its image is all there is to keep."""
    ink = _body(inked)
    body_area = ink.size
    pictured = _body(_pictured(inked.shape, rows.images))
    of_a_page = [image for image in rows.images if _body(_pictured(inked.shape, (image,))).sum() >= _PICTURE_OF_A_PAGE * body_area]
    in_a_page = (ink & _body(_pictured(inked.shape, of_a_page))).sum()
    return bool(in_a_page >= _SCAN_INK_IN_IMAGES * ink.sum() or (ink & pictured).sum() >= _NOTHING_BUT_PICTURES * ink.sum())


def _pictured(
    shape: tuple[int, ...], images: Sequence[PlacedImage], zoom: float = _DRAWN_ZOOM
) -> npt.NDArray[np.bool_]:
    """Which pixels of a render of the page, `zoom` of them to the point, the images cover."""
    pictured = np.zeros(shape, dtype=np.bool_)
    for image in images:
        pictured[pixels_of((image.x0, image.top, image.x1, image.bottom), zoom)] = True
    return pictured


def _body(pixels: npt.NDArray[np.bool_]) -> npt.NDArray[np.bool_]:
    """The rows of a render outside the edge bands, where stamped headers and page counters sit."""
    band = int(EDGE_BAND * len(pixels))
    return pixels[band : len(pixels) - band]
