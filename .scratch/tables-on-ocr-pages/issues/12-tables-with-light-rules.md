# 12: A ruled table whose rules scan light comes out as lines

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong:** When a scan shows a table's rules in light grey, the converter finds no table. The text comes out as printed lines, with neither a table nor the label of an incomplete one to say so. Cells that lie side by side are read across, and a column header set sideways in several lines can come out with its lines in the wrong order, unmarked.

**Blocked by:** none

**Status:** needs-triage

**Split from:** converter-engine ticket 29, on 2026-12-30, during its check on the samples.

**Seen on:** 4 pages of the 110-page contract, one table running over them, whose 5 column headers are partly set sideways. They came out so before ticket 29 too.

**What is known so far**
- **The cause:** the rules scan lighter than the grey level that counts as ink, 160 (`_INK` in `grids.py`). At 220, the grid was found whole on the page looked at most closely, 7 rows by 6 columns; at 175 to 205, only in part, or as part rules.
- **At 220, ticket 29's headers landed right** on 3 of the 4 pages: each in its cell, a header of three lines in the right order. On one of the 3, a rule between two headers was still missed, so they shared a cell. On the fourth no grid held the header row.
- **Why the level is 160:** ticket 04 found that a lighter one lost a table, or its header row, where the header is shaded 30% grey. The user chose to keep 160 and record the limit, as the samples' scans are 300 dpi. These pages show that the limit is met at 300 dpi too.

**To decide at triage**
- Whether to look for rules a second time, at a lighter level, only when the first finds no table on the page.
- Whether a shaded header still keeps its cells then.
- Whether to order the lines of a sideways header where no table is found. Ticket 29 leaves such text where it was.
