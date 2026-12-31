"""Joins the rules of a table that a scan broke: the cells its rules made before pieces of them were lost.

A broken rule stops in the middle of a cell. A rule left out on purpose, to merge cells, stops at the
rules across it. So the table's rules are laid on the lines they lie on, across and down, and each
stretch of a line between two lines across it is told by itself: ruled whole, broken, or left out.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

Box = tuple[float, float, float, float]

# Pieces of rule closer than this share of a box height, across their length, lie on one line: a
# double rule is one, and no row is so short.
_SAME_LINE = 0.5
# Two rules meet when each stops no further than this share of a box height short of the other. A rule
# that runs on past another by less than that ends there. A row of one line is over a box height tall.
_MEETING = 0.3
# A piece of rule touches a line across it when it stops no further than this share of a box height short.
# A line to sign on, drawn from one side of its cell to the other, was found to stop further off.
_TOUCHING = 0.08
# In a cell so narrow that this would take most of it, no more than this share of it at each end.
_MEETING_SHARE = 0.25
# A piece of rule shorter than a box height, as is left between two gaps, could be a stroke of text. It
# counts only this near, as a share of a box height, to the line of a longer one. Even so, no piece is
# shorter than this share of one: letters stand about half a box height tall.
_IN_LINE = 0.2
SHORTEST_PIECE = 0.6
# What starts or ends within a text's box is a stroke of it, as the feet of the figures in a row line up,
# or a line under it. A rule beside the text can lie this share of a line's height inside the box's edge.
_AT_ITS_EDGE = 0.2
# A side of the table's frame is closed all along when more than this share of it is there.
_MOST = 0.5
# A block of ink covers a stretch of a line when it holds this share of it.
_IN_A_BLOCK = 0.8


@dataclass(frozen=True)
class Piece:
    """A piece of rule: how far across the page's other axis it lies, and where it starts and ends."""

    at: float
    start: float
    end: float


@dataclass(frozen=True)
class RulePieces:
    """What the rules of a page's tables are joined from: the pieces of rule across the page and down it,
    and which of its pixels lie in a block of ink thicker than a rule, which hides the rules under it."""

    across: Sequence[Piece]
    down: Sequence[Piece]
    blocks: np.ndarray


@dataclass(frozen=True)
class _Line:
    """The pieces of rule on one line across the table or down it, in order, none touching the next."""

    at: float
    pieces: tuple[Piece, ...]

    def reaches(self, place: float, near: float) -> bool:
        return any(piece.start - near <= place <= piece.end + near for piece in self.pieces)

    def within(self, start: float, end: float) -> list[tuple[float, float]]:
        """The stretches of rule that lie between the two places."""
        cut = [(max(piece.start, start), min(piece.end, end)) for piece in self.pieces]
        return [(first, last) for first, last in cut if first < last]


def joined_cells(page: RulePieces, texts: Sequence[Box], table: Box, unit: float) -> list[Box] | None:
    """The cells of the table whose rules lie in this box, or run on from there, once its broken rules
    are joined. `texts` are the boxes of the page's text, and `unit` is a box height.

    A rule that stops in the middle of a cell is carried on to the next line across it, when something
    shows that it is a rule of the table: a piece in line with it on the far side of the gap, or elsewhere
    on its line a stretch still whole, or a piece that runs on through a line across it. A line to sign on
    inside a cell has none of these, even in line with one in the next cell, or touches no side of the cell,
    which a piece of a broken rule does at one end. A side of the table's frame that is there over
    most of its length is closed all along. None when the rules so joined still leave a space open; two of
    the boxes overlap when one is no rectangle."""
    near = _MEETING * unit
    across = _without_strokes(page.across, texts)
    down = _without_strokes(page.down, [(y0, x0, y1, x1) for x0, y0, x1, y1 in texts])
    across, down = _of_the_table(across, down, table, unit)
    rows, columns = _crossing(_lines(across, _SAME_LINE * unit), _lines(down, _SAME_LINE * unit), near)
    if len(rows) < 2 or len(columns) < 2:
        return None
    ruled_across = _ruled(rows, [column.at for column in columns], unit, page.blocks)
    ruled_down = _ruled(columns, [row.at for row in rows], unit, page.blocks.T)
    _carry_on(ruled_across, ruled_down)
    return _spaces(ruled_across, ruled_down, [row.at for row in rows], [column.at for column in columns])


def _without_strokes(pieces: Sequence[Piece], texts: Sequence[Box]) -> list[Piece]:
    """The pieces of rule across, without the strokes of the texts: a piece that lies in a text's box, and
    the end of one that stops in it, as where a tall letter touches the rule under it."""
    kept = []
    for piece in pieces:
        start, end = piece.start, piece.end
        for x0, y0, x1, y1 in texts:
            edge = _AT_ITS_EDGE * min(x1 - x0, y1 - y0)
            if not y0 + edge < piece.at < y1 - edge:
                continue
            if x0 <= piece.start <= x1:
                start = max(start, x1)
            if x0 <= piece.end <= x1:
                end = min(end, x0)
        if start < end:
            kept.append(Piece(piece.at, start, end))
    return kept


def _of_the_table(across: Sequence[Piece], down: Sequence[Piece], table: Box, unit: float) -> tuple[list[Piece], list[Piece]]:
    """The pieces of rule a box height long or more that meet the table's sides, or meet one that does, and the
    others that lie among them in line with one of them: short ones, and ones broken at both ends."""
    near = _MEETING * unit
    # Where each piece lies. A short one is put where it meets nothing.
    nowhere = (np.inf, np.inf, -np.inf, -np.inf)
    places = [(piece.start, piece.at, piece.end, piece.at) if piece.end - piece.start >= unit else nowhere for piece in across]
    places += [(piece.at, piece.start, piece.at, piece.end) if piece.end - piece.start >= unit else nowhere for piece in down]
    if not places:
        return [], []
    boxes = np.array(places)
    x0, y0, x1, y1 = table
    # A box drawn in a cell, or a QR code, meets no rule of the table.
    inside = (boxes[:, :2] > (x0 + near, y0 + near)).all(axis=1) & (boxes[:, 2:] < (x1 - near, y1 - near)).all(axis=1)

    def touching(box: np.ndarray) -> np.ndarray:
        return np.asarray(((boxes[:, :2] <= box[2:] + near) & (boxes[:, 2:] >= box[:2] - near)).all(axis=1))

    taken = touching(np.array(table)) & ~inside
    waiting = list(np.flatnonzero(taken))
    while waiting:
        new = touching(boxes[waiting.pop()]) & ~taken
        taken |= new
        waiting += list(np.flatnonzero(new))
    if not taken.any():
        return [], []
    x0, y0 = boxes[taken, :2].min(axis=0)
    x1, y1 = boxes[taken, 2:].max(axis=0)

    def with_loose(pieces: Sequence[Piece], taken: np.ndarray, sides: Box) -> list[Piece]:
        held = [piece for piece, is_taken in zip(pieces, taken) if is_taken]
        start, first, end, last = sides
        return held + [
            piece
            for piece, is_taken in zip(pieces, taken)
            if not is_taken
            and start <= piece.start
            and piece.end <= end
            and first <= piece.at <= last
            and any(abs(piece.at - other.at) <= _IN_LINE * unit for other in held)
        ]

    return with_loose(across, taken[: len(across)], (x0, y0, x1, y1)), with_loose(down, taken[len(across) :], (y0, x0, y1, x1))


def _lines(pieces: Sequence[Piece], tolerance: float) -> list[_Line]:
    """The lines the pieces lie on, in order. Pieces that overlap along a line are one."""
    groups: list[list[Piece]] = []
    for piece in sorted(pieces, key=lambda piece: piece.at):
        if groups and piece.at - groups[-1][-1].at <= tolerance:
            groups[-1].append(piece)
        else:
            groups.append([piece])
    lines = []
    for group in groups:
        at = float(np.average([piece.at for piece in group], weights=[piece.end - piece.start for piece in group]))
        merged: list[Piece] = []
        for piece in sorted(group, key=lambda piece: piece.start):
            if merged and piece.start <= merged[-1].end:
                merged[-1] = Piece(at, merged[-1].start, max(merged[-1].end, piece.end))
            else:
                merged.append(Piece(at, piece.start, piece.end))
        lines.append(_Line(at, tuple(merged)))
    return lines


def _crossing(rows: list[_Line], columns: list[_Line], near: float) -> tuple[list[_Line], list[_Line]]:
    """The lines that meet two others at least, across them. A line to sign on, which meets one side of
    its cell or none, is no rule of the table."""

    def meets_two(line: _Line, others: list[_Line]) -> bool:
        return sum(line.reaches(other.at, near) and other.reaches(line.at, near) for other in others) >= 2

    while True:
        kept_rows = [row for row in rows if meets_two(row, columns)]
        kept_columns = [column for column in columns if meets_two(column, kept_rows)]
        if len(kept_rows) == len(rows) and len(kept_columns) == len(columns):
            return rows, columns
        rows, columns = kept_rows, kept_columns


def _ruled(lines: list[_Line], places: list[float], unit: float, blocks: np.ndarray) -> np.ndarray:
    """Which stretches of each line, from one place to the next, are ruled, once the broken ones are
    joined. `blocks` has a row of pixels for each step from line to line."""
    ruled = np.zeros((len(lines), len(places) - 1), dtype=bool)
    clear = [min(_MEETING * unit, _MEETING_SHARE * (last - first)) for first, last in pairwise(places)]
    for number, line in enumerate(lines):
        # The pieces in each stretch, but for the ends of those of the stretches beside it.
        held = [
            [(start, end) for start, end in line.within(first, last) if end > first + inside and start < last - inside]
            for (first, last), inside in zip(pairwise(places), clear)
        ]
        # Whether the pieces in each stretch touch the place it starts at, and the one it ends at.
        touches = [
            (bool(pieces) and pieces[0][0] - first <= _TOUCHING * unit, bool(pieces) and last - pieces[-1][1] <= _TOUCHING * unit)
            for pieces, (first, last) in zip(held, pairwise(places))
        ]
        runs_on = any(before and after for (_, before), (after, _) in pairwise(touches))
        a_rule = runs_on or any(start and end for start, end in touches)
        for stretch, ((first, last), inside) in enumerate(zip(pairwise(places), clear)):
            ruled[number, stretch] = a_rule and any(touches[stretch])
            hidden = blocks[round(line.at), round(first + inside) : round(last - inside)]
            ruled[number, stretch] |= hidden.size > 0 and hidden.mean() >= _IN_A_BLOCK
        if number in (0, len(lines) - 1):
            there = sum(end - start for start, end in line.within(places[0], places[-1]))
            if there > _MOST * (places[-1] - places[0]):
                ruled[number] = True
    return ruled


def _carry_on(across: np.ndarray, down: np.ndarray) -> None:
    """Carry on each rule that stops where no other rule meets it, stretch by stretch, until one does."""
    changed = True
    while changed:
        changed = False
        for row in range(1, len(across) - 1):
            for column in range(1, len(down) - 1):
                left, right = across[row, column - 1], across[row, column]
                above, below = down[column, row - 1], down[column, row]
                if int(left) + int(right) + int(above) + int(below) == 1:
                    if left or right:
                        across[row, column - 1 : column + 1] = True
                    else:
                        down[column, row - 1 : row + 1] = True
                    changed = True


def _spaces(across: np.ndarray, down: np.ndarray, rows: list[float], columns: list[float]) -> list[Box] | None:
    """The box of each space the rules close off, or None when one is open to the outside. A space that is
    no rectangle shares some of its box with another."""
    if not (across[0].all() and across[-1].all() and down[0].all() and down[-1].all()):
        return None
    free = {(row, column) for row in range(len(rows) - 1) for column in range(len(columns) - 1)}
    spaces: list[Box] = []
    while free:
        waiting = [free.pop()]
        space = set(waiting)
        while waiting:
            row, column = waiting.pop()
            beside = [
                (not across[row, column], (row - 1, column)),
                (not across[row + 1, column], (row + 1, column)),
                (not down[column, row], (row, column - 1)),
                (not down[column + 1, row], (row, column + 1)),
            ]
            for is_open, place in beside:
                if is_open and place in free:
                    free.remove(place)
                    space.add(place)
                    waiting.append(place)
        top, bottom = min(row for row, _ in space), max(row for row, _ in space) + 1
        left, right = min(column for _, column in space), max(column for _, column in space) + 1
        spaces.append((columns[left], rows[top], columns[right], rows[bottom]))
    return spaces
