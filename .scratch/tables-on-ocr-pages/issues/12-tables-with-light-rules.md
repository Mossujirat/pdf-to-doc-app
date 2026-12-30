# 12: A ruled table whose rules scan light comes out as lines

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong:** When a scan shows a table's rules in light grey, the converter finds no table. The text comes out as printed lines, with neither a table nor the label of an incomplete one to say so. Cells that lie side by side are read across, and a column header set sideways in several lines can come out with its lines in the wrong order, unmarked.

**Blocked by:** none

**Status:** done

**Split from:** converter-engine ticket 29, on 2026-12-30, during its check on the samples.

**Seen on:** 4 pages of the 110-page contract, one table running over them, whose 5 column headers are partly set sideways. They came out so before ticket 29 too.

**What is known so far**
- **The cause:** the rules scan lighter than the grey level that counts as ink, 160 (`_INK` in `grids.py`). At 220, the grid was found whole on the page looked at most closely, 7 rows by 6 columns; at 175 to 205, only in part, or as part rules.
- **At 220, ticket 29's headers landed right** on 3 of the 4 pages: each in its cell, a header of three lines in the right order. On one of the 3, a rule between two headers was still missed, so they shared a cell. On the fourth no grid held the header row.
- **Why the level is 160:** ticket 04 found that a lighter one lost a table, or its header row, where the header is shaded 30% grey. The user chose to keep 160 and record the limit, as the samples' scans are 300 dpi. These pages show that the limit is met at 300 dpi too.

**Decided while grilling, 2026-12-30**

*How light rules are found*
- [x] **By contrast, not by a lighter grey level.** A pixel is part of a light rule when it is darker than the paper, or the shading, on both sides of it. A lighter level takes a shaded header for ink, and lost tables on the samples.
- [x] **On every OCR page,** after the search at grey 160. A page can hold one table with dark rules and another with light ones.
- [x] **The search at grey 160 stays.** Contrast alone lost tables or cells that it finds, on 9 pages of the samples. Why was not looked into.

*What is kept when both searches find something*
- [x] **A table only the light search finds** is added.
- [x] **A whole grid from the dark search stays,** unless a light grid keeps every one of its rules and closes off more cells. Then the light grid takes its place. One dark rule missing from the light grid, and the dark grid stays.
- [x] **Dark part rules give way** to a whole light grid over the same place.
- [x] **Light part rules make an incomplete table,** with its label, as dark ones do. Count the labels this adds on the samples, and look at each: too many false ones is a reason to come back to the user.
- [x] A grid none of whose cells holds text is no table, as today.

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
- [x] Fast tests through the conversion function, each failing without its part:
  - a table with light rules;
  - light rules with a shaded header;
  - a dark and a light table on one page;
  - a dark grid that a light rule completes;
  - a dark grid that the light search finds only in part, which stays;
  - light part rules, which make an incomplete table;
  - light rules round no text, which make none.
- [x] A page with light rules in the synthetic corpus, with reference text.
- [x] A real-OCR test (`pytest -m ocr`) of a table with light rules.
- [x] Set the contrast on the samples with the real box heights, and record the time per page.
- [x] Convert the four samples before and after, and look at every page that changes. **The user's permission, given on 2026-12-30,** covers this ticket only: on this machine, no sub-agent, numbers only in the ticket, and every output deleted before the commit.
- [x] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.

## Comments

**2026-12-30, built on `fix/tables-with-light-rules`**

- **Where:** `grids.ruled_tables`. The search for tables among ink is run a second time on the pixels that are at least 25 grey levels darker than what is around them, and `_with_light` puts the two together.
- **Around a pixel is a square,** 13 pixels a side at half resolution. The trial while grilling looked only up and down, or to each side. Where two rules cross, that found ink both ways and left a gap, so cells ran together: this was why contrast alone lost tables on 9 pages. With a square it does worse than grey 160 on 3 pages, so the search at grey 160 still stays.
- **One condition was added: a light table has a top and a bottom rule.** Two of its rules run across it, and one down it, over 0.8 of its width and height at least; its sides may be open. Without it, a watermark printed in dots on a certificate gave 3 pages a false label, and broke up the clauses under it. The second longest rule across ran over 1.0 of every table's width but one's, whose rules the scan broke (0.73), and over 0.62 at most in the watermark. The dark search is unchanged. What it costs: a light table whose top or bottom rule the scan broke into short pieces comes out as lines, with no label, as before this ticket.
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

## Comments

**2026-12-30, built on `fix/tables-with-light-rules`**

- **Where:** `grids.ruled_tables`. The search for tables among ink is run a second time on the pixels that are at least 25 grey levels darker than what is around them, and `_with_light` puts the two together.
- **Around a pixel is a square,** 13 pixels a side at half resolution. The trial while grilling looked only up and down, or to each side. Where two rules cross, that found ink both ways and left a gap, so cells ran together: this was why contrast alone lost tables on 9 pages. With a square it does worse than grey 160 on 3 pages, so the search at grey 160 still stays.
- **One condition was added: a light table has a rule right across it, and one down it,** over 0.7 of its width and height at least. Without it, a watermark printed in dots on a certificate gave 3 pages a false label, and broke up the clauses under it. The longest rule of each side ran over 0.82 or more in every table, and 0.56 at most in the watermark. The dark search is unchanged.
- **The four samples, 159 pages,** before and after, from one reading by PaddleOCR: 6 pages change, all checked by eye against the page.
  - **The 4 pages of this ticket** come out as tables, sideways headers in their cells and in the right order, and every tick in its column. No text is lost that was read before; two header lines that converter-engine ticket 58 notes as never read are still missing.
  - **One page's table** has its header row back inside it.
  - **One page of ticket 13** gains the label of an incomplete table, which it is. The first column's numbers come after the table there, as its rules are broken.
  - **No false label** is left.
  - **The page thought to be a table open at both sides** is a coloured figure. It is read across its columns, as before.
- **A fault in a test, found by breaking the code:** the test of a dark table that stays passed with any rule for choosing between the two. It was drawn again, once with the header shaded and once with one cell.
- **Checked by breaking the code on purpose,** each part has a test that fails without it: the second search, on pages with a dark table too; a dark grid replaced, and kept; part rules giving way; light part rules labelled; contrast and not a lighter grey; the square; the slant from light rules; the top and bottom rules.

**2026-12-30, after code review (two axes)**

- **Spec found a real fault:** the added condition measured rules against all that was joined to the table, so a light line running out of a table's side lost the whole table. It now measures them within the table's own box. That let the watermark back in on one page, and the condition, until then one long rule each way, became the top and bottom rules above. Tests cover both.
- **Spec also found** that the square had no test. One was found after all: a column narrower than a line is tall, whose rules across are cut to pieces at each rule down without it.
- **Standards: no written rule broken. Fixed:** a box-overlap test that `row_labels.py` also had is now one, in `grids.py`; the search is named `_search`; the corpus names each light page's greys beside it.
- **Run on the final code:**
  - pytest, 1070 tests, and mypy, on Windows and in the Linux image with the working copy mounted; `pytest -m ocr` (39) and `-m slow` in the image. On Windows, `-m ocr` passed before the review's fixes and was not run again.
  - **The harness** gives the same figures as `main` on all 75 pages it had. The two new pages score as the same tables with black rules do: CER 0.0164 with 9 of 12 cells, and 0.0240 with 11 of 13.
  - **Time:** the search takes 191 ms a page at the median and 246 ms at most, against 115 ms and 130 ms before, on 30 pages of the 110-page contract.
