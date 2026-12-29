# 55: Content removed as page furniture, whole pages of it on damaged scans

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Page furniture removal (`remove_page_furniture` in `layout.py`) takes content away, with nothing in the output or its summary to say so. Three causes:

1. **Damaged scans come out empty.** The layout model takes a whole grainy scan for one picture. When two pages of a file have such a picture, `_repeats` finds them alike at the same edge, so both count as page furniture found in a scan, and `_read_in_furniture` drops every row in them. The pages need not be alike: a damaged Thai page and a damaged English page in one file both came out empty. A file with only one such page is read whole. In production since the release of 2026-12-26 (b6f41a9, ticket 38).
2. **Copies OCR misread differently lose lines.** The guard for copies of one page (`copies` in `_furniture_read_alike`) counts only body lines that are exactly the same. On damaged copies few are, so lines within 20% of the edge go as furniture.
3. **A form's title near the edge goes from every copy.** `_furniture_key` matches exact rows in the 10% edge band and has no guard for copies, on text pages and OCR pages alike. A form filled in for two people or more, its title 2.6 cm from the top, loses the title on every page.

**Blocked by:** none

**Status:** done

**Decided with the user, 2026-12-27:** all three in one PR.

- **A picture found in a scan** that is taller than `_OCR_EDGE_REACH` (20% of the page's height) is not page furniture, and nor is what OCR read in it. Such a picture that no text lies over, as a photo filling the page, gets its placeholder on every page, where it was dropped before when it repeated.
- **Copies of one page** are told by body lines that are alike (`_ALIKE`, 0.9), not only the same, when both pages are OCR pages. (Changed while building: see the comment "Built".)
- **A row that repeats only on copies of its own page** is content, in the edge band too, on text pages and OCR pages. Rows with a page counter that follows the pages stay furniture. Accepted cost: a file of nothing but copies of one page keeps its real header.
- **No page is emptied.** When removal would leave a page that has rows with no row, table or picture at all, the page keeps its rows. This covers short pages alike with no body lines to tell copies by. Accepted cost: a blank page keeps its printed header.

`GLOSSARY.md`, "Page furniture", already says the second and third of these as the domain's rule.

**Acceptance**
- [x] `corpus/degraded`: all five pages of both documents keep every row OCR read.
- [x] A test for each cause and for the page that would be emptied, each failing before the fix. One has two damaged scans whose texts differ.
- [x] A small picture repeated at an edge of scans, such as initials, still goes, with the junk read in it.
- [x] On the samples, no row is newly removed, against the measurements below.
- [x] Telling copies apart adds no more than about a second to the 110-page contract. The prototype compared every pair of lines and added 10 s for each time it ran.

## Comments

### 2026-12-27: measured with a prototype

The rules were patched over `layout.py` from outside the repo. The samples in `docs/example_pdf/` were read with OCR once, on this machine, and old and new rules were compared on the same rows.

| Document | Pages | OCR pages | Rows removed now | Newly removed | Back |
|---|---|---|---|---|---|
| 5-page agreement | 5 | 5 | 0 | 0 | 0 |
| 34-page supplement | 34 | 34 | 94 | 0 | 0 |
| 110-page contract | 110 | 91 | 290 | 0 | 2 |
| 10-page contract | 10 | 10 | 55 | 0 | 0 |

- **The 2 rows back** are a certificate's header on one page, from the second rule.
- **Emptied pages:** 5 pages of the samples keep no row, and all 5 hold a table, so the last rule changes none of them.
- **`corpus/degraded`:** pages 4 and 5 of both documents kept 0 rows, 8 to 10 with the first rule alone, and all of them with the first two.
- **Tests:** the 205 tests of `test_ocr_furniture`, `test_page_structure`, `test_placeholders`, `test_pictures_in_scans`, `test_ocr_tables` and `test_tables` pass with all the rules.

### 2026-12-27: Built and reviewed

On `fix/content-removed-as-page-furniture`. All of it is in `layout.py`: `_image_edge`, `_copies`, `_enough_non_copies` and `_emptied`.

**What differs from the plan**
- **A page with fewer than three lines of body** is a copy only of a page that shares half of both bodies. Before, half of the shorter body was enough at any length, so a page with one line was a copy of any page that held it: 4 of the 6 pairs told as copies on the 110-page contract. It also made copies of two different pages of `corpus/synthetic/rotated-text-pages`, which kept their header. With this, the certificate's header that the prototype gave back is removed again, as on main.
- **Lines in tables count as body lines.** A form set in a table has few others, and still lost its title.
- **A kept page is never emptied,** as it shows its image, so the last rule leaves it alone.
- **What OCR read in repeated initials is not given back** when a page keeps its rows. Found in review.

**Measured on the samples,** new code against main on the same rows: the same rows removed on all 159 pages, none newly removed and none back. Furniture removal took about 2 s on the 110-page contract, 1.4 s on main, and 1.6 s on the 34-page supplement, 0.3 s on main.

**Tests changed:** two tests had a header on nothing but copies of one page, which now stays (the accepted cost above). Each now has a page that is no copy as well.

**Found in review:** a first version asked for half of both bodies from every pair. A form whose answers differ in length then lost a title that main kept. It has a test now.

**Still lost:** the title of a form whose printed lines are less than half of every copy's body.

### 2026-12-27: reviewed on PR #39

`/code-review` and `/scrutinize` found six faults, each shown by a reproduction against main. All are fixed, each with a test that failed before.

- **Pages of a long table were told as copies,** and kept their header and footer: the column headings on each page were the only lines long enough to count. Now a table's first row does not count and its other lines do, however short.
- **A header set in a table** told pages as copies too. Lines near the edges no longer count, in tables as out of them.
- **A blank page's number came back** with its header. Only the header does now.
- **A page left with only a row of dashes** did not count as emptied, on main as well. It does now.
- **Rows with a page counter** above the band stayed on copies, against the spec. Now copies count for them. A row that only ends in a number stays on copies: it can be each person's number on a form.
- **Many copies of one form were slow:** 80 pages took 29 s, as every pair of pages was compared line by line. Now pages that share half of both bodies are put in one group, and lines with too few letters in common are passed over fast. 150 pages took 0.4 s, and 6 s in the slowest case tried, forms with answers of different lengths misread differently.

**Measured again on the samples,** read with OCR anew: the same rows removed as on main on all 159 pages. Furniture removal takes as long as on main, 1.2 s on the 110-page contract.

### 2026-12-29: merged

A second review of the fixes found nothing that main kept and this loses. What is left went to ticket 56, content still lost, and ticket 48, page furniture still kept. Merged as PR #39 (`2152592`).
