# 44: Some page furniture is still left on scans

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Ticket 22 removes most headers, footers and page numbers on OCR pages. Some still come out as lines of the body:
- **Letterheads OCR garbles,** read less than 0.9 alike from page to page (`_ALIKE` in `layout.py`).
- **Furniture outside the 10% band on fewer than 3 pages,** or on pages none of which is next to another, such as a short appendix's page numbers. The same holds for furniture inside the band that OCR read only alike, not the same.
- **Page numbers OCR misreads,** which no longer follow the pages.
- **A first page's footer at another height** from the rest.

They waste AI tokens, and a line left at the top of a page can join the paragraph that runs on from the page before.

**Blocked by:** none

**Status:** done

**Split from:** ticket 22, on 2026-11-11. Its comment of that day holds the measurements.

**Seen on:** the samples in `docs/example_pdf/`, converted on 2026-11-11 with the user's permission:
- the 110-page contract: 4 letterhead rows of a company certificate, and the form footer on its first page;
- the 34-page supplement: a few letterhead rows read on one page alone, form names printed once, and two page numbers at different heights.

Junk rows read in initials at the foot of the page are ticket 38's.

**To decide at triage**
- Whether a lower bar is safe where a row repeats on many pages, as a letterhead does. At 0.8, a form's label in the body matched as well (ticket 22).
- Whether furniture on a single page, such as a cover's contract number, should go at all.

## Comments

**2026-11-12, grilled together with ticket 38**

- **Its rules wait for ticket 38.** Ticket 38 drops initials at the foot of scans as page furniture, and finds pictures such as logos in scans, which changes what furniture is left. This ticket's two triage questions are settled after ticket 38 is built, on fresh measurements of the samples.

**2026-11-13, ticket 38 is built: ready to grill**

- **What ticket 38 changed:** it is built on branch `feat/pictures-inside-scans`, tickets 01 to 05 there.
  - Initials found at the foot of scans are page furniture.
  - What OCR read in and beside them goes with them.
- **The junk left at the foot of the samples' scans** is in the Comments of `.scratch/pictures-inside-scans/issues/04`:
  - none on the 10-page contract;
  - 2 rows read unsurely on the 110-page contract;
  - single letters on the supplement.
- **The furniture rows this ticket lists** were not measured again. Ticket 38 changed no row rule, only pictures and the rows read in them.

**2026-11-28, grilled**

- **Measured again** on `main` e4ffcc5, with ticket 38. The four samples were converted once on this machine, which took 18 minutes. The rows that reach `page_blocks` were pickled, and the rules were then tried on them offline. Numbers only.
- **What is left near the edges of OCR pages:**
  - **The 10-page contract:** no furniture, only the cover's contract number, on one page.
  - **The 5-page agreement:** none.
  - **The 110-page contract:**
    - the form footer on its first page, at 0.844 of the page's height where the other 52 pages have it at 0.820;
    - a company certificate's footer, read garbled, in about 13 rows over its 7 pages;
    - the page numbers of an order on 2 pages, plus one OCR misread as a letter.
  - **The 34-page supplement:**
    - 6 rows of its issuer's logo and letterhead, at other heights or garbled;
    - the page numbers of 3 consecutive pages, at 0.842, 0.887 and 0.850;
    - form names printed once.
  - **The single letters at the supplement's foot,** recorded in `.scratch/pictures-inside-scans/issues/04`, were not found this time.
- **Rules tried,** and what each removes beyond `main`. Every row removed was read.

  | Rule | Removes as well | Content lost |
  | --- | --- | --- |
  | a. Alike (0.9, as now) to furniture found at the same edge of 3 other pages or more, at any height within the reach | 110-page: 1 (the first page's footer). Supplement: 5 (logo and letterhead; first counted 6, see below) | none |
  | b. `_ALIKE` 0.8 everywhere | 110-page: 6. Supplement: 1 | **yes:** the certificate's list heading on 2 pages, which ticket 22 kept as content |
  | c. 0.8 or 0.85 at the bottom only | 110-page: 4 (the certificate's footer) | none on the samples |
  | d. Rows that are only a page number, following the pages, at the same edge of 3 pages in a row, at any height within the reach | Supplement: 3 | none |
  | d′. The same on 2 pages in a row | Supplement: 3. 110-page: 2 | none |

  The same rule with 5 other pages removes the same rows as rule a.
- **Decided with the user:**
  - **Rule a is built,** with 3 other pages besides the row's own (`_ANOTHER_HEIGHT_PAGES`). `_FURTHER_IN_PAGES`, also 3, counts the row's own page among its 3. Text that says the same at the other edge stays: on the 10-page contract, the footer of pages 2–10 is the title at the top of pages 1 and 2.
  - **`_ALIKE` stays at 0.9 everywhere.** Rule b loses content. Rule c gains 4 rows in one certificate, and 4 samples cannot show that two body lines a word apart at a page's foot are safe. The garbled footer stays.
  - **Rule d is built with 3 pages in a row,** not 2. A lone number on 2 consecutive pages is too likely to be content.
  - **No rule for page numbers OCR misreads as a letter.** Nothing tells such a letter from content.
  - **Furniture on one page only stays,** such as a cover's contract number or a form name printed once. Nothing tells it from content, and some of it, such as a contract number, is useful to the reader.
  - **No content may be lost:** every row a new rule removes on the samples is read, as in ticket 22. Furniture is left rather than risk it.
- **Tests:** fast tests through the conversion function with `FakeEngine`, each failing without its rule:
  - a first page's footer at another height goes when the same footer is furniture on 3 other pages, and stays with 2;
  - the same text as a footer, at the top as a heading, stays;
  - page numbers at different heights go on 3 pages in a row, and stay on 2.

  The synthetic corpus does not change. The samples are checked again from this round's pickles, with no new OCR, and the pickles are deleted afterwards.
- **What is left goes to a new ticket 48,** and this ticket is closed when built: the garbled certificate footer, page numbers on 2 pages, and a misread page number. The known limitation keeps its wording, and points to 48 when the release is written.
- **Deploy:** not yet. The user chose to deploy once tickets 45, 47 and 48 are done too, in one release with ticket 38 (PR #32) and this one.

**2026-11-28, implemented on branch `fix/page-furniture-left-on-scans`**

- **Rule a:** `layout._furniture_read_alike` now also takes a row that OCR read near an edge for furniture when it is alike (`_alike`, 0.9) to rows found as furniture at the same edge of `_ANOTHER_HEIGHT_PAGES` (3) other OCR pages, at any height within `_OCR_EDGE_REACH`. Pages that are copies of one page do not count for each other, as in ticket 22's rules.
- **Rule d:** `layout._page_numbers_in_a_row` takes rows that are only a page number for furniture when they follow the pages at the same edge of `_PAGE_NUMBERS_IN_A_ROW` (3) OCR pages in a row, at any height within the reach.
- **Tests:** `test_ocr_furniture.py` gained 5 fast tests through the conversion function with `FakeEngine`, and 3 more in the reviews (below):
  - a footer at another height on one page goes when 3 other pages have it as furniture;
  - it stays when 2 other pages have it;
  - a heading that says what other pages' footer says stays;
  - page numbers at different heights go on 3 pages in a row;
  - they stay on 2.
- **Checked by breaking the code on purpose:** each break fails exactly one test.

  | Broken | Test that fails |
  | --- | --- |
  | no rule a | the footer on 3 other pages |
  | rule a with 2 other pages | the footer on 2 other pages |
  | rule a at either edge | the heading |
  | no rule d | page numbers on 3 pages |
  | rule d on 2 pages | numbers on 2 pages |
- **On the samples,** from the rows pickled while grilling, numbers only. Every row removed as well was read; none is content, and no row comes back.
  - **The 110-page contract:** 1 row as well, its first page's form footer.
  - **The 34-page supplement:** 8 rows as well, 5 of the letterhead and 3 page numbers.
  - **The 10-page contract and the 5-page agreement:** unchanged.
  - **A correction to the grilling's count:** rule a was counted at 6 rows on the supplement. One of them, inside the top band, is already removed on `main`, by `_furniture_key`, which the grilling's trial left out. So 5.
- **The corpus:** unchanged. The harness gives every row the same as `main` e4ffcc5.
- **Checks:** `uv run pytest`: 812 passed, 1 skipped. `-m ocr`: 32 passed. `mypy` is clean.
- **`corpus/README.md`** says to leave out furniture at another height too.
- **What is left** is ticket 48.
- **Status is `ready-for-human`,** not done, until the release: the known limitation in `releases.py` still points here, and `test_every_known_limitation_stands_for_open_tickets` needs its ticket open. When the release is written, the limitation points to 48 with its wording kept, and this ticket is closed. Ticket 38 waits the same way.

**2026-11-28, after code review (two axes)**

- **Spec found a real fault:** when one page held two rows of the same page number at the same edge, rule d kept only the last, so the first stayed. Both go now. A new test of a number printed twice on one of three pages fails without the fix.
- **Spec: rule a takes page numbers too.** A page number at another height goes when 3 other pages have the same page numbers as furniture, even on pages not in a row with it. This is kept, as rule a's own case of furniture on other pages, and a new test pins it.
- **Spec: rule a counts only furniture `_furniture_read_alike` found,** not rows `_furniture_key` matched exactly. Left as it is: in the band, such rows are found both ways.
- **Standards:**
  - **Fixed:** stray lines at the end of ticket 48, and a constant misnamed in this ticket's decisions.
  - **Fixed:** rule a is its own function, `_at_another_height`. Rule d sorts the pages once into runs. The test helper `page_number` sits with the others. `remove_page_furniture`'s docstring mentions furniture at another height.
  - **Left:** the `ready-for-human` status, explained above; and bare heights in the tests, as the file's other tests have them.
- **Broken on purpose again:** each of 6 breaks fails one or two tests.
- **The samples' outputs** are the same as before these changes: 1 row as well on the 110-page contract, 8 on the supplement.

**2026-11-28, PR #33's review (`/code-review` and `/scrutinize`), before merging**

- **A real fault, content lost:** rule a took a document's title in large type at the head of page 1 for the small header later pages carry, which says the same. That header goes as furniture, so the title was nowhere in the output. A test reproduced it; on `main` the title stays.
- **Decided with the user: rule a compares type size too.**
  - **`Row.box_height`:** OCR pages set every row's height from the page's median type size, so a row did not tell its own. `ocr._row` now records the median height of the engine's boxes in each row. Only rule a reads it.
  - **The check:** a row's box height must lie within `_SAME_ROW_SIZE` (0.2) of the taller of it and the median box height of the furniture saying it is alike to. Against the median, one page whose box was read taller does not count.
  - **Measured on the samples,** converted again on this machine (19 minutes), numbers only:
    - against their own saying's median, 95% of furniture rows lay within 0.13 (110-page contract) and 0.14 (supplement);
    - the rows rule a took needed 0.01–0.09, but a logo's word on the supplement's price schedule, which needed 0.26.
  - **So at 0.2,** rule a takes 5 rows on the samples, no longer 6: the logo's word stays, for ticket 48. A title more than about a quarter larger than the header stays; a title closer in size is still taken for it.
  - **A new test:** a title in 24-point type on page 1, which three later pages carry as a 16-point header, stays. It fails without the size check.
- **A real cost, fixed:** rule a compared every row near an edge with every furniture row.
  - On a made-up worst case of 150 pages, 20 rows near the edges and 3 furniture rows on each, it took 38.7 s.
  - It now compares each row with each saying of furniture once. When the furniture says the same on every page, that takes 0.4 s.
  - `_alike` also checks the lengths first, before `difflib`. The check is the same as difflib's `real_quick_ratio`, so no answer changes.
  - When OCR garbles the furniture differently on all 150 pages, the made-up case still takes about a minute. On the samples, furniture removal took 0.95 s with rule a on the 110-page contract, against 0.75 s without.
- **Not changed, from the review:**
  - a footer's reading with a number at its end, which also counts as furniture by its page number: a row matches it only if its own number follows the pages, which a page-numbered footer's does;
  - rule d taking lone numbers that follow the pages on 3 pages in a row, such as clause numbers on rows of their own: none was seen, and a height check would defeat the rule.
- **This ticket's wording about `_FURTHER_IN_PAGES`** is corrected: it counts the row's own page, and rule a's 3 pages are others.
- **The samples' outputs now:** the 110-page contract loses 1 row more than on `main`, the supplement 7. Each was read; none is content, and no row comes back.

**2026-12-26, at the release**

The user approved the release's wording, which lists this ticket's fix. The known limitation on page furniture keeps its wording and points to ticket 48. This ticket is closed. It was deployed the same day (`3051620`).
