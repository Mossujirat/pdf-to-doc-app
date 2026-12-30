# 56: Content still removed as page furniture after ticket 55

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Ticket 55 keeps what repeats only on copies of one page, and keeps the rows of a page that would be left empty. In a few cases content near the edge still goes, with nothing in the output to say so. All of these were lost before ticket 55 too.

**Blocked by:** none

**Status:** done

**Split from:** ticket 55, on 2026-12-29. Its second review on PR #39 found the first two, each shown by a reproduction with made-up pages. None was seen on the samples.

- **A short page left with only a signature or a picture.** `_emptied` counts an image as something to show, so the rows are not given back: two cards, each with its lines near the edges and a signature, come out as `[ลายเซ็น]` alone. Take this one first, as a page loses all its text.
- **A form set in a table on scans, with junk OCR read beside its cells.** `_body_lines` takes a cell's whole text, where a row outside a table goes through `_sure_text`, which leaves out what OCR is unsure of. The cells then differ from copy to copy, and the form's title goes.
- **A form whose printed lines are less than half of every copy's body,** as long answers outnumber them.
- **Copies OCR misread so badly** that most lines are less than 0.9 alike (`_ALIKE`).

**Decided with the user, 2026-12-29:** four rules in one PR (three in the end: the fourth was dropped in review), all in `layout.py`. (Changed while building: see the comment "Built and reviewed".) The fourth comes from ticket 48's comment "what ticket 55 leaves".

1. **A page left with nothing but pictures.** Pages that removal leaves with no row that says something, no table, and only pictures count as copies of each other. So a line that repeats only on such pages stays. A line that is also on another kind of page still goes, such as a contract's header on its photo pages, and so do page counters. Accepted cost: an annex of nothing but photos, with a header of its own, keeps that header on every page. `GLOSSARY.md`, "Page furniture", says so.
2. **Junk OCR read beside a table's cells.** `_body_lines` takes from a cell's line only what OCR is sure of, as `_sure_text` does for a row, and the whole line when it is sure of none.
3. **A form whose answers outnumber its printed lines.** Two pages are also copies when they share at least 3 lines of `_ALIKE_LENGTH` characters or more, each at the same height on both (`_SAME_HEIGHT`). Rows and lines in cells count; lines near the edges and a table's column headings do not. Between two OCR pages, lines alike (`_ALIKE`) count as shared.
4. **Column headings two rows deep.** When a cell of a table's first row spans more rows, all the rows it spans are column headings, and none counts as a line of the body. A heading with no such merged cell is still taken for one row.

**Not in this ticket**
- Forms that rule 3 does not reach, and copies OCR misread badly: ticket 57.
- Tables with few rows a page and values that repeat, and narrow strips down the page: they stay in ticket 48.

**Acceptance**
- [x] A test for each rule that fails before it: signed cards; a form in a table with junk beside its cells; a form with long answers and 3 printed lines in place. (The fourth, a long table with a merged two-row heading, went with its rule.)
- [x] A contract's header still goes from its pages that hold only a photo, and from signed cards inside the contract, while the cards' own lines stay.
- [x] On the samples, the same rows are removed as on `main` on all 159 pages.
- [x] Furniture removal stays fast: about 2 s or less on the 110-page contract and on the 34-page supplement, and the test with 80 copies of one page still passes.
- [x] The known limitation in `releases.py` that points here points to ticket 57 instead, its wording kept.

**In the same PR, as a commit of its own: the deploys of December**
- [x] `.scratch/next-deploy-2026-12.md` records the deploys of 26 December (production `3051620`) and 29 December (`d12116a`). Neither is recorded in the repo.
- [x] Tickets 38, 44 and 47 no longer say "not deployed yet": they went live on 26 December.
- [x] `docs/DEPLOY.md`: before a production deploy, the command for the logs gives the whole log with times, not its last 100 lines.

**The deploy:** none after the merge. It goes out with the next piece of work, as nothing here was seen in a real file, and a deploy would clear the counters of refused uploads that have been counting since 29 December (web-service ticket 17). It went live on 30 December, with tables ticket 10 (production `ee25e29`).

## Comments

### 2026-12-29: measured with a prototype

The rules were patched over `layout.py` from outside the repo.

**On made-up pages:**

| Case | `main` | With the rules |
|---|---|---|
| Two cards, each with a signature | lines lost | lines kept |
| Contract with 2 photo pages that carry its header | header removed | header removed |
| Contract with 2 signed cards that carry its header | cards' lines lost | cards' lines kept, header removed |
| Photo pages alone, with a header | header removed | header kept (the accepted cost) |
| Form in a table, junk beside its cells | title lost | title kept |
| Form with 5 long answers and 3 printed lines in place | title lost | title kept |
| The same with 2 printed lines, or with printed lines that move 20 points a copy | title lost | title lost |
| Copies with 1 letter in 8 misread | title lost | title lost |
| Two-row heading with a merged cell, 1 row on the last page | header kept on the last page | header removed |
| The same with no merged cell | header kept on the last page | header kept on the last page |

**On the samples,** read with OCR once on this machine, with the user's permission for this ticket, `/implement` included:

| Document | Pages | OCR pages | Rows removed on `main` | Newly removed | Back | Time, `main` | Time, new |
|---|---|---|---|---|---|---|---|
| 5-page agreement | 5 | 5 | 0 | 0 | 0 | 0.01 s | 0.01 s |
| 34-page supplement | 34 | 34 | 94 | 0 | 0 | 0.3 s | 1.9 s |
| 110-page contract | 110 | 91 | 290 | 0 | 0 | 1.5 s | 2.1 s |
| 10-page contract | 10 | 10 | 55 | 0 | 0 | 0.06 s | 0.13 s |

- **Rule 3's 3 lines have room to spare:** with 2 lines nothing changes either; with 1, a row comes back on one page of the 110-page contract.
- **What the samples cannot show:** none of their pages is left with only pictures, so they say that rule 1 breaks nothing, not that it works. That rests on the made-up pages.
- **Tests:** the 224 tests of `test_ocr_furniture`, `test_page_structure`, `test_placeholders`, `test_pictures_in_scans`, `test_tables` and `test_ocr_tables` pass with the rules.
- **Decided against, a lower `_ALIKE` for copies:** the worst page of `corpus/degraded` has a CER of 3.4%, and the copies that fail had about 12% of their letters misread. Pages that are no copies could be taken for some, and keep their header.
- **Decided against, another OCR model:** see ticket 15. OpenThai misreads fewer letters, but drops whole pieces of a page unmarked, at about 4 minutes a page.

### 2026-12-29: Built and reviewed

On `fix/form-titles-and-cards-near-the-edge`. All of it is in `layout.py`: `_said_on_bare_pages_only`, `_printed_alike`, `_single_lines`, `_heading_rows`, and `_sure_text` for the lines of cells.

**What differs from the plan**
- **Rule 1 gives rows back by what they say,** not by counting the pages as copies of each other. A row removed from a page left bare comes back when no other page says the same near an edge. The first version kept a contract's header on its photo pages when it took several pages to tell the header, as with 2 pages of text and 4 of photos.
- **Rule 1 also counts pages left with nothing at all,** such as a card whose signature the finder missed. Without this, the signed cards beside it lost the lines they share. The cost: when one page has a photo and another nothing but the same header, the photo page keeps the header.
- **Rule 3 counts only lines that a page says once.** A value that repeats down a long table, such as a status, lay at the same height on three pages, and told them as copies.
- **Rule 4 is narrower,** as the plan's version lost titles that `main` kept. It took a label merged down the side of a form for column headings. Now it needs a heading in the first row that stands over several columns, and one table at least twice as long as the other.

**Checks**
- **The samples:** the same rows removed as on `main` on all 159 pages. Furniture removal takes about as long, 1.1 s on the 110-page contract and 0.3 s on the 34-page supplement.
- **Random made-up pages, against `main`:** about 87,000 files of 2 to 4 pages, made to look like forms and tables with merged cells. 56 of them (0.07%) lost a line that `main` kept, against 1.3% before rule 4 was narrowed. The ones looked at are tables of a few rows whose first row looks like column headings. About 20,000 kept a line that `main` removed.
- **Each rule broken on purpose,** in 10 ways: each fails at least one test.
- **Slowest case tried:** 150 copies of a form told only by rule 3, each misread differently, take about 13 s, against 0.3 s on `main`, which lost their titles.

**Still left:** a long table can keep its header and footer when 3 long values, each said once a page, lie at the same height on its pages. It is in ticket 48. The two-row headings that rule 4 does not reach are there too.

### 2026-12-29: Reviewed on PR #41

`/code-review` and `/scrutinize` found two faults, each shown by a reproduction against `main`. The user chose to fix both before the merge.

- **Rule 4 is dropped.** A label merged down the side of a form, beside a cell over two columns, still looked like column headings when another copy's table was twice as long, and the form lost a title that `main` kept. Of about 41,700 random made-up files whose tables differ more in length than those tried before, 1.7% lost a line that `main` kept, so the 0.07% above was too good. The rule only took a header off the last page of a long table, and headings cannot be told from such a form. That header is back in ticket 48.
- **Rule 3 asks for a third of the longer body as well.** A contract with three rows to sign on at the same height on every page, above the bottom 20%, was told as copies of one form and kept its header everywhere. A form with 3 printed lines and 8 answers now loses its title again, as on `main`: ticket 57.

**Checked after the fixes**
- **Random made-up pages:** about 33,500 files, and none lost a line that `main` kept.
- **The samples were not measured again:** their captured rows were deleted before the first commit. Both changes only tell fewer pages as copies than the version measured, which already removed the same rows as `main`.
- **Slowest case tried:** 150 copies of a form told only by rule 3, each misread differently, take about 9 s, against 0.2 s on `main`, which lost their titles.

**Second round, the same day,** on the fixes. Two faults that left a header in are fixed, each with a test that failed before:
- **A header misread on photo scans** came back when the other pages have it in their text layer, as rows were taken as alike only between two OCR pages. Now one of the two is enough.
- **Three people signing side by side,** in the cells of one row, counted as three printed lines, so short pages kept their header. Rule 3's lines must now lie at 3 heights or more.

**A title lost that `main` keeps,** found by comparing with `main` on wider random pages, which mix scans with pages that have a text layer. `_copies` learns its groups from the pages it is asked about, and ticket 56's code had moved the exact match ahead of the match between OCR pages. So a page was not yet known as a copy when the only link was a page between. The order is back as on `main`, with a test that fails without it. Of 92,444 random files, 1 then lost a line `main` keeps: a header that repeats on all 5 pages. `main` took every row off that page and so gave them all back; now its second row stays, and only the header goes.

Left for later: cards with a stray mark read on one of them (ticket 57), and long tables of unsure amounts (ticket 48). A big batch of one form is slower, but a file has 150 pages at most, which takes about 9 s.
