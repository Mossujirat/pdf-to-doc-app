# 12: A ruled table whose rules scan light comes out as lines

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong:** When a scan shows a table's rules in light grey, the converter finds no table. The text comes out as printed lines, with neither a table nor the label of an incomplete one to say so. Cells that lie side by side are read across, and a column header set sideways in several lines can come out with its lines in the wrong order, unmarked.

**Blocked by:** none

**Status:** ready-for-agent

**Split from:** converter-engine ticket 29, on 2026-12-30, during its check on the samples.

**Seen on:** 4 pages of the 110-page contract, one table running over them, whose 5 column headers are partly set sideways. They came out so before ticket 29 too.

**What is known so far**
- **The cause:** the rules scan lighter than the grey level that counts as ink, 160 (`_INK` in `grids.py`). At 220, the grid was found whole on the page looked at most closely, 7 rows by 6 columns; at 175 to 205, only in part, or as part rules.
- **At 220, ticket 29's headers landed right** on 3 of the 4 pages: each in its cell, a header of three lines in the right order. On one of the 3, a rule between two headers was still missed, so they shared a cell. On the fourth no grid held the header row.
- **Why the level is 160:** ticket 04 found that a lighter one lost a table, or its header row, where the header is shaded 30% grey. The user chose to keep 160 and record the limit, as the samples' scans are 300 dpi. These pages show that the limit is met at 300 dpi too.

**Decided while grilling, 2026-12-30**

*How light rules are found*
- [ ] **By contrast, not by a lighter grey level.** A pixel is part of a light rule when it is darker than the paper, or the shading, on both sides of it. A lighter level takes a shaded header for ink, and lost tables on the samples.
- [ ] **On every OCR page,** after the search at grey 160. A page can hold one table with dark rules and another with light ones.
- [ ] **The search at grey 160 stays.** Contrast alone lost tables or cells that it finds, on 9 pages of the samples. Why was not looked into.

*What is kept when both searches find something*
- [ ] **A table only the light search finds** is added.
- [ ] **A whole grid from the dark search stays,** unless a light grid keeps every one of its rules and closes off more cells. Then the light grid takes its place. One dark rule missing from the light grid, and the dark grid stays.
- [ ] **Dark part rules give way** to a whole light grid over the same place.
- [ ] **Light part rules make an incomplete table,** with its label, as dark ones do. Count the labels this adds on the samples, and look at each: too many false ones is a reason to come back to the user.
- [ ] A grid none of whose cells holds text is no table, as today.

*Left out*
- The order of a sideways header's lines where no table is found. If the final check still shows such a page, open a ticket with the number of pages.
- Rules with gaps in them: ticket 13.
- **A known limit:** a rule barely darker than the shading it lies on is still missed. Black rules on a 30% shaded header are found; rules of grey 150 on it are not.

**Measured while grilling**

A trial of the search, not the final code. On synthetic scans, contrast is a pixel at least 25 grey levels darker than both sides, within 13 pixels at half resolution.

- **Four made-up tables,** how many came out with the right grid:

  | Rules | Header | dpi | Grey 160 | Grey 220 | Contrast |
  | --- | --- | --- | --- | --- | --- |
  | black | shaded 30% | 200 | 4 | 0 | 4 |
  | grey 180 | plain | 300 | 0 | 4 | 4 |
  | grey 180 | shaded 10% | 200 | 0 | 4 | 4 |
  | grey 200 | plain | 200 | 0 | 0 | 4 |
  | black | plain | 100 | 0 | 4 | 4 |
  | grey 150 | shaded 30% | 300 | 0 | 0 | 0 |

- **No false table** on any page of `corpus/synthetic` and `corpus/degraded`: every method found the same grids there. Of six made-up traps (a soft photo, a brick wall, a table showing through the paper, a woven ground, fold marks and tinted bands), only the brick wall made a grid, one with no text in it.
- **Time:** the contrast search took 61 ms a page at the median and 220 ms at most, on top of today's 45 ms and 195 ms.
- **The four samples, 159 pages,** looking at the rules alone, with the box height taken as 70 pixels:
  - **All 4 pages of this ticket** came out as whole grids: 35, 27, 31 and 18 cells. At grey 220 two of them had fewer, 25 and 13.
  - **One more page** gained a table, open at both its sides. Today's code already takes the outer columns of such a table in as row labels, on a made-up page with dark rules; check it here.
  - **On 4 pages** the light grid kept every dark rule and had more cells: 17 to 20, 25 to 26, 6 to 12 and 45 to 49. The last three are ticket 13's pages.
  - **How much contrast:** at 15, one page gained a grid of two cells that looks false; at 40, all 4 pages of this ticket lost cells.

**Checks**
- [ ] Fast tests through the conversion function, each failing without its part:
  - a table with light rules;
  - light rules with a shaded header;
  - a dark and a light table on one page;
  - a dark grid that a light rule completes;
  - a dark grid that the light search finds only in part, which stays;
  - light part rules, which make an incomplete table;
  - light rules round no text, which make none.
- [ ] A page with light rules in the synthetic corpus, with reference text.
- [ ] A real-OCR test (`pytest -m ocr`) of a table with light rules.
- [ ] Set the contrast on the samples with the real box heights, and record the time per page.
- [ ] Convert the four samples before and after, and look at every page that changes. **The user's permission, given on 2026-12-30,** covers this ticket only: on this machine, no sub-agent, numbers only in the ticket, and every output deleted before the commit.
- [ ] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.
