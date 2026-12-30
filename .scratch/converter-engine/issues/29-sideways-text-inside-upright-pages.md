# 29: Sideways text inside upright pages is lost

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Some upright pages hold a little text printed a quarter turn, such as column headers set sideways to keep a table's columns narrow. On a scan, OCR reads that text as junk. It is marked uncertain, but its words are lost. Some of it is worse off, with nothing to warn the reader: a header or label the detector misses leaves an empty cell, and a header in two lines can come out with its lines swapped.

**Blocked by:** none

**Status:** ready-for-agent

**Seen on:** a 110-page Thai contract among the local samples in `docs/example_pdf/`, converted on 2026-10-23 with the user's permission. Upright tables on its scans have sideways column headers, and they came out as marked junk.

**What is known so far**
- **Split out of ticket 21.** That ticket turns a page whose whole content is sideways. These pages stay upright, rightly: on a synthetic upright table with sideways headers, the tall boxes held 0.12 of the text area, against 0.85 or more on a sideways page.
- **How PaddleOCR reads such text:** it turns every crop at least 1.5 times as tall as wide a quarter turn counter-clockwise before reading it. So headers turned clockwise may already read right, while headers turned the other way read upside down.
- **The same thing in a text layer has not been seen** in the samples: a text page whose rows run sideways.

**Measured on synthetic pages (2026-12-30)**
- **Pages:**
  - 8 made-up scans of one ruled table with five sideways headers: Thai in one line, Thai in two lines, English, and Thai with a sideways label beside three rows. Each was drawn reading bottom to top and top to bottom.
  - 48 pages of the corpus: its scans, its damaged scans and `budget-sheet`. Of them, 44 are upright, 2 sideways and 2 upside down.
- **Headers reading bottom to top** came out as junk, all marked. This is the way PaddleOCR reads upside down.
- **Headers reading top to bottom, in one line,** were read right, but for one misread, marked.
- **Headers reading top to bottom, in two lines,** came out with the lines swapped and no mark: "และค่าตอบแทน งบบุคลากร".
- **Text lost with no mark,** both ways: one of the five two-line headers, and the label beside the rows. Their cells came out empty.
- **Reading the whole page again, turned:**
  - Turned a quarter turn clockwise, it read 25 of the 26 lines that read bottom to top, at 0.88 or surer, including the label and one line of the header that were lost.
  - Turned the other way, on the pages that read top to bottom, it read the lost label and one line of the lost header.
- **Reading each tall box as a crop instead** took 0.1–0.7 s a box, so a page's headers cost about as much as the whole page does. It cannot find what the detector missed.
- **No harm on other pages:** none of the 44 upright pages had a box 1.5 times as tall as wide or more. Neither turned reading of them held a sure line (0.85, two characters or more, wider than tall) that the first reading lacked. The same held for the 2 upside-down pages.
- **Text pages:**
  - Headers in one line in a ruled cell read right, both ways.
  - Headers in two lines reading top to bottom came out swapped, and in one table they split the header into two rows.
  - The cause: `_cell_lines` in `pdf_text.py` orders a cell's words by their baselines, as if they ran across the page. Page layout then takes the lines for stacked items (`_sub_rows`). PyMuPDF gives each line's direction (`dir`).

**Decided at triage (2026-12-30, grilled with the user)**
- **When:** an OCR page is read again, whole and turned, only when its first reading shows sideways text. Such a page takes 2–3 s longer; every other page takes as long as before.
- **What is taken from the turned reading:** sideways text that it reads clearly better than the first reading, and surely; and sideways text that the first reading missed. Everything else stays as first read, marked as today.
- **Where it goes:** where it is printed. A header or a label lands in its cell, and its lines come in the order they are read, whichever way it is turned. Outside a table, the text is read right but keeps the place it has today.
- **Text pages are in scope,** by the user's choice, though only made-up pages show the fault: a cell's sideways lines come out in the order they are read, and do not split the row. Sideways text outside a table on a text page is out of scope.
- **Sideways pages** keep ticket 21's way.
- **Left out:** a page that holds sideways text but whose first reading shows none of it (ticket 58).

**To do**
- [ ] Fast tests with `FakeEngine`:
  - headers both ways, in one line and in two;
  - a label the first reading missed;
  - sideways text outside a table;
  - a turned reading that is no better, which must change nothing;
  - an upright page, which must be read only once.
- [ ] Fast tests for text pages: two-line headers both ways, in the right order and in one row.
- [ ] A synthetic page of sideways headers in the corpus, each way, with reference text. Confirm with PaddleOCR in `pytest -m ocr`.
- [ ] Set the thresholds and check the result on all four local samples, with the user's permission given on 2026-12-30: on this machine only, numbers only in the ticket, and the outputs deleted after. Check that pages without sideways text do not change.
- [ ] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.

## Comments

**2026-10-25, from grilling ticket 14 (scanned tables)**

- **Ticket 14 finds a ruled table's grid in the page image,** and places each OCR box in the cell that holds its centre. A sideways header, once read right, would therefore land in its header cell with no extra work, as long as the header sits in a ruled cell.
- Until then, its junk reading lands in that cell, marked uncertain.

**2026-10-30, triage**

- **After the next deploy:** the user chose to leave it for a later version. See `.scratch/next-deploy.md`.
- Status stays `needs-triage` until then.
