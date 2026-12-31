# 13: Tables whose scanned rules have gaps, and cells whose fill is their content

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong**
- **Rules with gaps.** On some scans a table's rules are broken into pieces. The spaces beside a gap are not closed off, so the table comes out as an incomplete table. A gap in a rule between two cells is worse: the two come out as one merged cell, with nothing to say so. A gap of 0.7 mm is enough.
- **Filled cells.** In a schedule chart, the filled cells say which task runs in which month. They come out as empty cells, with nothing to say so, on OCR pages and text pages alike.

**Blocked by:** 12 (done)

**Status:** ready-for-agent

**Split from:** ticket 12, on 2026-12-30, while grilling it.

**Seen on:** the 110-page contract: gaps on pages 106 to 109, one table running over them, and filled cells on pages 29 and 30. Page 26 of the 34-page file has both: black cells take the rules beside them with them.

**What is known,** from a trial on 2026-12-31, not the final code
- **Pages 106 to 109 come out as incomplete tables today,** all four with the label. Their text is there, but read across the cells.
- **Nothing is left of the rule in more than half of the gaps,** so looking for fainter traces cannot close them. The gaps are 0.2 to 5.8 box heights long.
- **A broken rule stops in the middle of a cell. A rule left out on purpose, to merge cells, stops at the rules across it.** This tells the two apart.

**Decided while grilling, 2026-12-31**

*Part 1: rules with gaps*
- [ ] **A rule that stops in the middle of a cell is carried on** to the next rule across it, or to the next piece in line with it. There must be a sign that it is a rule of the table: a piece in line with it on the far side of the gap, or pieces of it in two rows (or columns) at least. A line to sign on inside a cell has neither.
- [ ] **A side of the table's frame that is there over most of its length is closed all along.** No cell is merged with what lies outside.
- [ ] **A joined grid is used only where a table is found today, and only when it completes that table,** as a light grid must in ticket 12. It must also leave no space that no cell covers, and none of its rules may run through a text. Without these conditions, joining spoiled a table, and made tables of figures and of a QR code's edge.
- [ ] **When it cannot be told whether a rule is broken or left out, the table is incomplete,** with its label. That is a merged cell whose texts lie on both sides of a line that other rows have. None is left on the samples. A genuine merged cell can look so too: count the labels this adds on the corpus and the samples, and come back to the user if there are any.
- [ ] **A block of ink thicker than a rule is cut out by itself,** and no longer takes the rules that touch it with it. It is a filled cell, and is closed off as one.

*Part 2: filled cells*
- [ ] **A filled cell comes out as `■`,** in Markdown and in Word. One mark for every shade, black or grey.
- [ ] **Shading that only decorates gets no mark:** a cell with text, a heading or total row whose cells with text are filled too, and blocks filled because they are not used. The rule tried: a filled cell without text is marked when no cell with text in its row is filled, and its row or its columns hold a cell with neither text nor fill.
- [ ] **On OCR pages and on text pages, by the same rule.** On a scan the fill is the cell's own grey against the paper; on a text page it is what the PDF draws under the cell.
- [ ] **Page 26 of the 34-page file** should come out as a table of 29 rows by 13 columns with its marks. If it cannot be made whole, it stays an incomplete table: never a table with rows run together and no label.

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
- [ ] Fast tests through the conversion function, each failing without its part:
  - a gap in a rule down, and in a rule across;
  - gaps in the frame;
  - a merged cell, which stays merged;
  - a line to sign on that starts at a cell's edge, which stays a mark in the cell;
  - a joined grid with a rule through a text, which is not used;
  - texts on both sides of a line that other rows have, which make an incomplete table;
  - a black cell, whose neighbours keep their rules;
  - filled cells in a schedule chart, on a scan and on a text page, in Markdown and in Word;
  - a filled heading row and a filled unused block, with no mark.
- [ ] A scan with broken rules, and a schedule chart as a scan and as a text page, in the synthetic corpus with reference text.
- [ ] A real-OCR test (`pytest -m ocr`) of a table with broken rules, and of a schedule chart.
- [ ] Convert the four samples before and after, and look at every page that changes. **The user's permission, given on 2026-12-31,** covers this ticket only: on this machine, no sub-agent, numbers only in the ticket, and every output deleted before the commit.
- [ ] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.
