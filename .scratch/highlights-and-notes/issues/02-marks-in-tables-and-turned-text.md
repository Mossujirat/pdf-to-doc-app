# 02: Marks in tables, on turned pages and on sideways text

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** On a text page, a mark lands on the right words wherever the text is: in a table's cell, in a sideways header, on a page the PDF stores turned, or in the second of two columns.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Marks show inside the cells of a plain table and of a table with merged cells, in both outputs.
- [ ] A mark across several cells shows in each cell it covers, and counts as one.
- [ ] A mark over a cell without text is reported as lying over no text. It does not make the cell a filled cell.
- [ ] Marks land on the right words on pages stored turned 90, 180 and 270 degrees, for text marks and for highlighter strokes.
- [ ] Marks show on sideways text, in a table's header and outside tables.
- [ ] On a page in two columns, a mark in one column does not touch the other.
- [ ] A `|` in a marked cell is still escaped, and the table still has all its cells.
