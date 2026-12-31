# 13: Tables whose scanned rules have gaps, and cells whose fill is their content

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong**
- **Rules with gaps.** On some scans a table's rules are broken into pieces. The spaces beside a gap are not closed off, so the table comes out as an incomplete table. A gap in a rule between two cells is worse: the two come out as one merged cell, with nothing to say so. A gap of 0.7 mm is enough.
- **Filled cells.** In a schedule chart, the filled cells say which task runs in which month. They come out as empty cells, with nothing to say so, on OCR pages and text pages alike.

**Blocked by:** 12 (done)

**Status:** done

**Split from:** ticket 12, on 2026-12-30, while grilling it.

**Seen on:** the 110-page contract: gaps on pages 106 to 109, one table running over them, and filled cells on pages 29 and 30. Page 26 of the 34-page file has both: black cells take the rules beside them with them.

**What is known,** from a trial on 2026-12-31, not the final code
- **Pages 106 to 109 come out as incomplete tables today,** all four with the label. Their text is there, but read across the cells.
- **Nothing is left of the rule in more than half of the gaps,** so looking for fainter traces cannot close them. The gaps are 0.2 to 5.8 box heights long.
- **A broken rule stops in the middle of a cell. A rule left out on purpose, to merge cells, stops at the rules across it.** This tells the two apart.

**Decided while grilling, 2026-12-31**

*Part 1: rules with gaps*
- [x] **A rule that stops in the middle of a cell is carried on** to the next rule across it, or to the next piece in line with it. There must be a sign that it is a rule of the table: a piece in line with it on the far side of the gap, or pieces of it in two rows (or columns) at least. A line to sign on inside a cell has neither.
- [x] **A side of the table's frame that is there over most of its length is closed all along.** No cell is merged with what lies outside.
- [x] **A joined grid is used only where a table is found today, and only when it completes that table,** as a light grid must in ticket 12. It must also leave no space that no cell covers, and none of its rules may run through a text. Without these conditions, joining spoiled a table, and made tables of figures and of a QR code's edge.
- [x] **When it cannot be told whether a rule is broken or left out, the table is incomplete,** with its label. That is a merged cell whose texts lie on both sides of a line that other rows have. None is left on the samples. A genuine merged cell can look so too: count the labels this adds on the corpus and the samples, and come back to the user if there are any.
- [x] **A block of ink thicker than a rule is cut out by itself,** and no longer takes the rules that touch it with it. It is a filled cell, and is closed off as one.

*Part 2: filled cells*
- [x] **A filled cell comes out as `■`,** in Markdown and in Word. One mark for every shade, black or grey.
- [x] **Shading that only decorates gets no mark:** a cell with text, a heading or total row whose cells with text are filled too, and blocks filled because they are not used. The rule tried: a filled cell without text is marked when no cell with text in its row is filled, and its row or its columns hold a cell with neither text nor fill.
- [x] **On OCR pages and on text pages, by the same rule.** On a scan the fill is the cell's own grey against the paper; on a text page it is what the PDF draws under the cell.
- [x] **Page 26 of the 34-page file** should come out as a table of 29 rows by 13 columns with its marks. If it cannot be made whole, it stays an incomplete table: never a table with rows run together and no label.

*Left out*
- A table no part of which is found today. Joined rules never make a new table.
- What a fill's colour means.

**Measured in the trial**

- **The four pages came out whole:** 36, 24, 59 and 48 cells. Today they have 26, 12, 49 and 3. No character was lost on any of them. That was compared before the last step, closing the frame, was added, so check it again.
- **No other page of the 159 changed** in its tables (page 26 of the 34-page file was held back, as it still had a space no cell covered).
- **Page 26:** with the black blocks cut out, 29 rows by 13 columns were found, with one place still covered twice. Its row of years is shorter than half a box height, which is taken as no row today.
- **Ten made-up traps stayed as they are:** lines to sign on, underlined text, merged cells, two tables side by side with and without rules running out, a box in a cell, and rules across and down part of a cell.
- **Eleven kinds of gap in a made-up table,** 1 to 40 points long: 7 come out silently wrong today, 2 as incomplete and 2 right; joined, all 11 are right. With a whole rule gone between two cells, both are silently wrong, which the label above is for.
- **Filled cells without text on the samples:** 45 on pages 29 and 30, all marked, and each row of page 29 checked against the page. 79 more on 5 pages only decorate, and none was marked. No text page of the samples or the corpus has any.
- **Time:** the search took 439 ms a page at the median and 1.9 s at most, against 168 and 244 today, on 25 pages. The trial was not written for speed, and searched parts twice. Join only on pages where a table is found, and record the time.

**Checks**
- [x] Fast tests through the conversion function, each failing without its part:
  - a gap in a rule down, and in a rule across;
  - gaps in the frame;
  - a merged cell, which stays merged;
  - a line to sign on that starts at a cell's edge, which stays a mark in the cell;
  - a joined grid with a rule through a text, which is not used;
  - texts on both sides of a line that other rows have, which make an incomplete table;
  - a black cell, whose neighbours keep their rules;
  - filled cells in a schedule chart, on a scan and on a text page, in Markdown and in Word;
  - a filled heading row and a filled unused block, with no mark.
- [x] A scan with broken rules, and a schedule chart as a scan and as a text page, in the synthetic corpus with reference text.
- [x] A real-OCR test (`pytest -m ocr`) of a table with broken rules, and of a schedule chart.
- [x] Convert the four samples before and after, and look at every page that changes. **The user's permission, given on 2026-12-31,** covers this ticket only: on this machine, no sub-agent, numbers only in the ticket, and every output deleted before the commit.
- [x] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.

## Comments

**2026-12-31, built on `fix/tables-with-broken-rules`**

- **Where:** `broken_rules.py` joins the rules, `grids._with_joined` decides whether the joined grid is used, `grids.across_a_lost_rule` tells the merged cell that may be two, and `filled_cells.py` tells the filled cells, on the scan's image or on a render of the text page. `RawCell.filled` carries them to the outputs as `■`.
- **The four samples, 159 pages,** before and after, from one reading by PaddleOCR: 7 pages change. No character is lost or gained on any of them.
  - **Pages 106 to 109** come out as whole tables of 36, 24, 59 and 48 cells, as in the trial, without the label they had.
  - **Page 26 of the 34-page file** comes out as a table of 29 rows by 13 columns with 34 marks, each checked against the page.
  - **Page 30** gains 15 marks and nothing else.
  - **Page 94** has some printed lines joined into paragraphs. Its own rules and text are the same: the usual gap between lines is taken over the whole document, and the new tables change it. The joined lines read on from each other.
- **Page 29 still has no marks in the output.** All 30 are found, but the page is an incomplete table, as before: OCR read two of its month numbers as one text, which runs through a rule. An incomplete table is lines, with no cells to mark.
- **Labels added: none,** on the samples or the corpus. The corpus had 3, one of them on the new page with broken rules, and has 2.
- **Two conditions were added to the rule for fills.** A fill is even, so a picture or a QR code in a cell is none. A merged cell counts as in the columns of an empty one only when that one spans them all: without it, one merged cell that only decorates was marked, on page 33.
- **Two conditions were added to the joining.** The strokes of texts are no pieces of rule: the feet of figures in a row line up as one, on 4 sample pages. And the joining starts from rules that meet the table's sides, so a QR code in a cell does not part it.
- **A test of ticket 12 has a new result, a better one:** where neither the dark rules nor the light ones make the table whole, they now do together.
- **Checked by breaking the code on purpose,** each part has a test that fails without it.

**2026-12-31, after code review (two axes)**

- **Spec found a real fault, fixed:** a line to sign on that stops just short of both sides of its cell split the cell, in a table that was right before. So did one in a merged cell, level with a rule beside it. Now a piece of rule in a cell that touches neither side of it is a mark in the cell. No piece of the five tables joined on the samples is like that.
- **Spec also found** that texts at different heights on the two sides of a line got no label. They do now, as decided above; it adds no label either.
- **Kept as decided, though Spec asked:** the label is for a line down the table that other rows have. A whole rule *across* gone between two cells still makes one merged cell with no label, as cells of two lines are too common to doubt them all.
- **Standards: no written rule broken. Fixed:** names in `grids.py`, one search for thin rules shared by both searches, the pieces of rule in one type, and docstrings.
- **Time:** the search takes 735 ms a page at the median and 981 ms at most, against 343 and 442 before, on 30 pages with tables of the 110-page contract, run alone on one processor thread. Pages with no table take no longer.

- **Run on the final code:** pytest, 1117 tests, and mypy, on Windows and in the Linux image with the working copy mounted; `pytest -m ocr` (41), `-m slow` and the harness in the image. One OCR test lists the lines that the engine drops from the corpus and gets back. It failed until the new chart's one such line, read right, was added to its list; it was then run again by itself.
- **The harness:** the 77 pages there were give the same outputs as `main`. The new page with broken rules scores CER 0.0197 with 8 of 12 cells, against 0.0164 and 9 for the same table with whole rules; the chart 16 of 16 cells as a text page, and CER 0.0145 with 14 of 16 as a scan, every mark in its place.
- **What is left over** is in ticket 14.

**2026-12-31, after `/code-review` and `/scrutinize` on PR #47**

Each was shown first on made-up pages, against `main`, and has a test that failed before its fix, but for the last.

- **Lines to sign on in two cells side by side,** each drawn from one side of its cell, split the row in a table that was right before. As decided above, pieces in two columns were a sign of a rule. They are no longer enough: the line must have a stretch still whole, or a piece that runs on through a rule across it.
- **A blank form with every other row shaded** got a mark in every shaded cell. A row filled from end to end now only decorates.
- **One empty cell lighter than the paper,** as under correction tape, made the other empty cells of a blank form look filled. The paper is now told from what the texts lie on too.
- **A pale word printed large across a table,** as a watermark, gave marks in cells its letters cross. A fill must now cover its cell.
- **A very large text page** was drawn at full size to look at its fills. A table on a page of 5,000 points a side took 191 MB more; it now takes 19 MB, with the same marks. No test holds this, as it shows only in the memory used.
- **The four samples, 159 pages,** read again with PaddleOCR on the same terms: every page gives the same Markdown as before these fixes, with its 34 marks on page 26 of the 34-page file, 15 on page 30, and no label more or fewer. The readings are deleted.
- **Not changed:** a chart whose task names are shaded gets no marks, as the rule says. It is in ticket 14.
- **Run on the final code:** pytest, 1128 tests, and mypy on Windows; mypy, `pytest -m ocr` (41), `-m slow` and the harness in the Linux image with the working copy mounted. The new corpus pages score as before.

**Known limits**

- **A line to sign on from the side of a merged cell, level with a rule beside the cell,** splits the cell. It cannot be told from a rule whose end the scan lost.
- **Black cells that touch across two rows,** such as a task's last month over the next one's first, can hide the table from the search altogether, and it comes out as lines with no label, as before. The block takes the rules that touch it there: it is cut out only where a table is found, as joined rules make no new table.
- **A light streak through a text** that makes a broken dark table whole by itself keeps it an incomplete table.
- **A shadow over the only empty cells of a table** could pass for a fill.
