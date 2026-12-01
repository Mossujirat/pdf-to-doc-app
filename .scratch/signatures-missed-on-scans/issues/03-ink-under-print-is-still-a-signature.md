# 03: Ink under print is still a signature

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), decision 3 of its comment of 2026-11-30.

**What to build:** A signature with three rows of print or more over it gets a placeholder, when its ink lies beside a row to sign on. Today it is taken for the page behind the text, as a whole scan is, and gets nothing. One signing scan of the 110-page sample has a blue signature under 3 rows of print. That rule was made for a region the layout model finds round a whole page, while ink found beside a row to sign on is pen strokes.

**Blocked by:** None (can start immediately)

**Status:** done

**Branch:** `fix/signatures-missed-on-scans`

**The rule**
- [x] **Ink found beside a row to sign on stands in** however many rows of print lie over it, as a stamp does. Its kind comes from ticket 24's rules: a small one is `[ลายเซ็น]`.
- [x] **No text is dropped from it** when 3 rows or more lie over it: those rows are print, and their text stays, sure or not.
- [x] **Unchanged:**
  - a region the layout model finds with 3 rows or more over it is still the page behind the text;
  - ink in such a region still counts, as in ticket 03.

**Tests**
- [x] Fast tests through the conversion function, with a fake finder that finds nothing:
  - a blue signature beside a row to sign on with three rows of print over it gives `[ลายเซ็น]`, and the text of all three rows stays, including a row read unsurely;
  - a region the fake finder finds round the whole page still gets no placeholder.
- [x] **Checked by breaking the code on purpose:** without the rule, the first test fails. Without the kept text, the unsure row is lost.
- [x] Run pytest and mypy.

## Comments

**2026-11-30, implemented on branch `fix/signatures-missed-on-scans`**

- **Stands in:** `layout.PlacedImage` has a new flag, `signing_ink`. `ocr._ocr_page` sets it on each mark of ink it keeps beside a row to sign on, and `layout.stands_in` lets such a mark stand in however many rows lie over it, as a stamp does. Its kind still comes from ticket 24's rules.
- **No text dropped:** junk read in coloured ink goes only when the ink is not under print (`layout.under_print`, 3 rows or more). Black ink drops none, as before.
- **Rows over the ink are counted as page layout counts them:** on the rows it gets, joined, unsure ones included. A picture the layout model finds is still counted on the rows read surely (`ocr._sure_rows_over`, renamed from `_rows_over` at code review), as before. Counted on sure rows only, the test's three rows would be two, and the unsure one would go as junk.
- **What it costs:** junk read in coloured ink that OCR sets out as 3 rows or more now stays, marked uncertain. A red stamp found by its ink under 3 rows of print keeps their text too: decision 3 of ticket 47 names all ink beside a row to sign on.
- **Refactor:** `standing` and `placeheld` in `_ocr_page` are replaced by `on_the_page`, and the pictures a placeholder stands for are worked out once (`held`).
- **Tests** (`tests/test_pictures_in_scans.py`), through `convert`:
  - a blue signature under three rows of print, the middle one read unsurely, with a finder that finds nothing, gives one `[ลายเซ็น]`, and the text of all three rows stays. Before this ticket, it gave `[ลายเซ็น]` already, since only two rows were read surely, but lost the unsure row;
  - a region the fake finder finds round the whole signing scan gets no placeholder, and the blue signature inside it still gives `[ลายเซ็น]`.
- **Broken on purpose:**
  - `stands_in` without `signing_ink`: the first test fails on its placeholder. With the unsure row now kept, page layout counts 3 rows over the ink and, without the flag, takes it for the page behind the text, as the sample's signature with 3 sure rows was;
  - junk dropped from coloured ink under print too: the first test fails on the unsure row.
- **Checks:** pytest, 851 passed, 1 skipped; mypy clean. The harness and `-m ocr` were not run: ticket 04 measures the corpus and the samples.

**2026-11-30, after code review (two axes)**

- **Kept, by the user's choice:** rows over the ink are counted sure or not. Junk read in coloured ink is no different from print read unsurely, so junk that makes the third row stays, marked uncertain.
- **Fixed:** `layout.under_print`'s docstring, and `ocr._rows_over` renamed `_sure_rows_over`, as it counts otherwise than `layout._rows_over`.
- **Left:**
  - the refactor of `standing` and `placeheld`: the old tuple tied "stands in" to "its junk goes", which this ticket parts;
  - `signing_ink` stays a flag beside `stamp_like` and `in_scan`, as the repo's style has it;
  - **for ticket 04:** black ink under print, and a large mark under print, have no test. The print mask cuts black ink under print apart, so the samples tell more than a synthetic page.
