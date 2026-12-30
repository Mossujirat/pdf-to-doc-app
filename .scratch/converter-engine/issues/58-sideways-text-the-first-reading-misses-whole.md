# 58: Sideways text is lost when the first reading shows none of it

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Ticket 29 reads an OCR page again, turned, when its first reading shows sideways text. When OCR's detector misses all the sideways text on a page, such as a lone label beside several rows of a table, the page is not read again. The text is lost, and its cell comes out empty. Nothing in the output or its summary says so.

**Blocked by:** ticket 29

**Status:** needs-triage

**Split from:** ticket 29, on 2026-12-30. Not seen on the samples. On made-up scans, the detector missed a sideways label beside three rows, whichever way it was turned. Those pages had sideways headers too, so ticket 29 reads them again; a page with the label alone was not tried.

**What is known so far** (ticket 29)
- **Reading the page turned** did read the missed label, at 0.90 one way and 0.95 the other.
- **Reading every page with a ruled table again** was decided against: each such page would take about twice as long.
- **Reading a page again when a table's empty cell has ink in it** was put to the user and not chosen: it needs a test for ink, written and measured, and could slow some pages for nothing.

**To decide at triage**
- Whether a real file shows this. Ticket 29's check on the samples may tell.
- Whether ink in an empty cell that is taller than wide is a sure enough sign.
- Whether to mark such a cell instead of reading it, so that the reader is at least warned.
