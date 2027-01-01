# 02: Marks in tables, on turned pages and on sideways text

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** On a text page, a mark lands on the right words wherever the text is: in a table's cell, in a sideways header, on a page the PDF stores turned, or in the second of two columns.

**Blocked by:** 01

**Status:** done

- [x] Marks show inside the cells of a plain table and of a table with merged cells, in both outputs.
- [x] A mark across several cells shows in each cell it covers, and counts as one.
- [x] A mark over a cell without text is reported as lying over no text. It does not make the cell a filled cell.
- [x] Marks land on the right words on pages stored turned 90, 180 and 270 degrees, for text marks and for highlighter strokes.
- [x] Marks show on sideways text, in a table's header and outside tables.
- [x] On a page in two columns, a mark in one column does not touch the other.
- [x] A `|` in a marked cell is still escaped, and the table still has all its cells.

## Comments

Built 2026-12-31 on `feat/marks-on-text-pages`.

- **A mark over a filled cell** (`■`) counts as lying over no text: the shade is not text a mark can lie on.
- **A mark on a cell whose lines keep their breaks** is written once per line, `==…==<br>==…==`, and still counts as one.
- **Where a character stands** is now told from the direction its line is printed in, so it holds for any direction, not only for text that runs across, up or down the page.
- **The harness** takes `==` and `~~` out of each cell before it compares tables.
- **For tickets 04 and 06:** `read_pdf` still drops the marks of every page that is not a text page, now in tables too (`PageRows.without_marks`). An OCR page's tables come from the engine, so `CellLine.marks` is empty there until ticket 04 fills it. An incomplete table's rows show no marks yet.
