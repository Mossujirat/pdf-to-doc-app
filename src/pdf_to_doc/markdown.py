"""Renders the document model as Markdown for AI chats, and reads its page markers back."""

import html
import re
from collections.abc import Callable
from typing import Literal

from pdf_to_doc.model import (
    Block,
    Document,
    Heading,
    IncompleteTable,
    ListItem,
    Mark,
    MarkKind,
    Note,
    Paragraph,
    Span,
    Table,
    TableCell,
    marks_on,
    uncertain_text,
    without_spaces,
)
from pdf_to_doc.summary import Summary


# What goes around each kind of marked passage, and around uncertain text.
_AROUND_MARKS: dict[MarkKind, tuple[str, str]] = {
    "underline": ("<u>", "</u>"),
    "highlight": ("==", "=="),
    "strikeout": ("~~", "~~"),
}
_AROUND_UNCERTAIN = ("<mark>", "</mark>")
# Which of them goes outside the others where a stretch of text has several, the outermost first. By
# CommonMark's rules, "~~" between a letter, which Thai has where English has a space, and the "<" of
# a tag opens nothing, and viewers that know "==" read it alike, so the tags go outside both.
_NESTING: tuple[MarkKind | Literal["uncertain"], ...] = ("underline", "uncertain", "highlight", "strikeout")


def render_markdown(document: Document, summary: Summary) -> str:
    # The markings are written as code, so that viewers show them instead of highlighting, and they are not counted.
    headline = summary.headline(
        f"ครอบไว้ด้วย `{_AROUND_UNCERTAIN[0]}`",
        {kind: f"ครอบไว้ด้วย `{opening}`" for kind, (opening, _) in _AROUND_MARKS.items()},
        f"แสดงเป็น `{Note('…').label}`",
    )
    parts = [f"> **สรุปการแปลง** {headline}"]
    for page in document.pages:
        parts.append(_page_marker(page.number))
        previous: Block | None = None
        for block in page.blocks:
            if isinstance(block, ListItem) and isinstance(previous, ListItem):
                # Items of one list sit on consecutive lines.
                parts[-1] += "\n" + _render_block(block)
            else:
                parts.append(_render_block(block))
            previous = block
    return "\n\n".join(parts) + "\n"


def _render_block(block: Block) -> str:
    if isinstance(block, Heading):
        return f"{'#' * block.level} {_marked(block.text, (), marks_on(block))}"
    if isinstance(block, ListItem):
        return f"{'  ' * block.level}- {_marked(block.text, uncertain_text(block), marks_on(block))}"
    if isinstance(block, Table):
        return _html_table(block) if block.has_merged_cells else _gfm_table(block)
    if isinstance(block, IncompleteTable):
        # The label as a paragraph of its own, then each printed row as one.
        return "\n\n".join([block.label, *(_render_block(row) for row in block.rows)])
    if isinstance(block, Paragraph):
        return _marked(block.text, uncertain_text(block), marks_on(block))
    if isinstance(block, Note):
        return block.label
    return block.text


def _marked(
    text: str,
    uncertain: tuple[Span, ...],
    marks: tuple[Mark, ...] = (),
    escaped: Callable[[str], str] = lambda text: text,
) -> str:
    """The text, escaped as where it goes needs, with each marked passage and each stretch of uncertain
    text wrapped in its markings. They always nest: where two overlap in part, the inner one is
    closed and opened again. No marking starts or ends at a space, where Markdown would not read it."""
    layers = [
        (_AROUND_UNCERTAIN, list(uncertain))
        if kind == "uncertain"
        else (_AROUND_MARKS[kind], [(mark.start, mark.end) for mark in marks if mark.kind == kind])
        for kind in _NESTING
    ]

    def wrapped(start: int, end: int, layer: int) -> str:
        if layer == len(layers):
            return escaped(text[start:end])
        (opening, closing), spans = layers[layer]
        written = ""
        position = start
        for span_start, span_end in _clipped(text, spans, start, end):
            inside = wrapped(span_start, span_end, layer + 1)
            written += f"{wrapped(position, span_start, layer + 1)}{opening}{inside}{closing}"
            position = span_end
        return written + wrapped(position, end, layer + 1)

    return wrapped(0, len(text), 0)


def _clipped(text: str, spans: list[Span], start: int, end: int) -> list[Span]:
    """The parts of the spans between two positions, in order, those that touch or overlap made one,
    without the spaces at their ends."""
    parts: list[Span] = []
    for span_start, span_end in sorted(spans):
        span_start, span_end = max(span_start, start), min(span_end, end)
        if span_start >= span_end:
            continue
        if parts and span_start <= parts[-1][1]:
            parts[-1] = (parts[-1][0], max(span_end, parts[-1][1]))
        else:
            parts.append((span_start, span_end))
    return [trimmed for part in parts if (trimmed := without_spaces(text, *part))[0] < trimmed[1]]


def _gfm_table(table: Table) -> str:
    """A GitHub-flavoured Markdown table; the first row is the header. A line break kept
    inside a cell is a <br>, as a GFM row cannot hold one."""
    lines = []
    for index, row in enumerate(table.rows):
        lines.append("| " + " | ".join(_cell(cell, lambda text: text.replace("|", "\\|")) for cell in row) + " |")
        if index == 0:
            lines.append("| " + " | ".join("---" for _ in row) + " |")
    return "\n".join(lines)


def _html_table(table: Table) -> str:
    """An HTML table, for merged cells that Markdown tables cannot express."""
    lines = ["<table>"]
    for row in table.rows:
        cells = []
        for cell in row:
            spans = ""
            if cell.rowspan > 1:
                spans += f' rowspan="{cell.rowspan}"'
            if cell.colspan > 1:
                spans += f' colspan="{cell.colspan}"'
            text = _cell(cell, lambda text: html.escape(text, quote=False))
            cells.append(f"<td{spans}>{text}</td>")
        lines.append("<tr>" + "".join(cells) + "</tr>")
    lines.append("</table>")
    return "\n".join(lines)


def _cell(cell: TableCell, escaped: Callable[[str], str]) -> str:
    """A cell's text, escaped as its table needs, with its marked passages and uncertain text in their
    markings, and a <br> where it keeps a line break and before each of its notes."""
    text = _marked(cell.text, uncertain_text(cell), marks_on(cell), escaped).replace("\n", "<br>")
    return "<br>".join([*([text] if text else []), *(escaped(note.label) for note in cell.notes)])


_PAGE_MARKER = re.compile(r"^<!-- page (\d+) -->$", re.MULTILINE)


def _page_marker(number: int) -> str:
    return f"<!-- page {number} -->"


def split_pages(markdown: str) -> dict[int, str]:
    """The Markdown of each page, keyed by page number, without the summary."""
    parts = _PAGE_MARKER.split(markdown)
    # parts = [summary, "1", page-1 text, "2", page-2 text, ...]
    return {int(number): text.strip() for number, text in zip(parts[1::2], parts[2::2])}
