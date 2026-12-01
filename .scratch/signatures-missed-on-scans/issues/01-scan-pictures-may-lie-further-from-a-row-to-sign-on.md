# 01: Pictures in a scan may lie further from a row to sign on

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), decision 2 of its comment of 2026-11-30.

**What to build:** A signature the layout model finds in a scan gets `[ลายเซ็น]`, not `[รูปภาพ]`, when it lies up to 1.5 rows' height from its row to sign on. Today the limit is one row's height, as for a picture drawn in a PDF. A box found in a scan hugs the ink, while a drawn picture has a margin of its own. On ticket 02's synthetic scan, a signature a blank line above its row lay 16.4 points from it, against a row of 14.7.

**Blocked by:** None (can start immediately)

**Status:** done

**Branch:** `fix/signatures-missed-on-scans`

**The rule**
- [x] **A picture found in a scan,** by the layout model or by its ink, is beside a row when it lies within 1.5 rows' height of it, above or below.
- [x] **A picture drawn in a PDF,** on a text page or an OCR page that is not a scan, keeps the limit of one row's height.
- [x] **One test of "beside" for both:** the ink beside a row to sign on is looked for with the same reach that page layout uses to give its kind, so the two never disagree.
- [x] **The constant says where it comes from:** ticket 02's synthetic scan, and ticket 47's samples, where one blue signature lay just over one row from its row.

**Tests**
- [x] Fast tests through the conversion function, with a fake finder:
  - a signature found in a scan, 1.2 rows' height above its row, gives `[ลายเซ็น]`;
  - the same picture drawn in a PDF gives `[รูปภาพ]`;
  - a picture found in a scan, 2 rows' height away, gives `[รูปภาพ]`.
- [x] **Checked by breaking the code on purpose:** with the scan's reach back at one row, the first test fails.
- [x] Run pytest and mypy.

## Comments

**2026-11-30, implemented on branch `fix/signatures-missed-on-scans`**

- **The rule:** `layout.beside_a_row_to_sign_on` says whether a picture lies beside a row to sign on. The reach is 1.5 rows for a picture found in a scan (`in_scan`) and 1 row for a picture drawn in a PDF (`_SIGNING_REACH_IN_SCAN`, `_SIGNING_REACH`). `next_to` now takes the reach in rows, 1 by default.
- **One test for both:** `layout._placeholder` and the ink search in `ocr._ink_beside_rows_to_sign_on` both call `beside_a_row_to_sign_on`. The ink search now passes its marks as found in a scan.
- **Left as it was:** page furniture still drops what OCR read beside initials found in a scan within one row (`_read_in_furniture`). The ticket's rule is about rows to sign on, and nothing was measured for the furniture.
- **Tests** (`tests/test_pictures_in_scans.py`), through `convert` with the fake finder:
  - a signature found in a scan, 1.2 rows above its row: `[ลายเซ็น]`;
  - the same page as a text page: `[รูปภาพ]`. A text row is a little taller than a scan's, so the picture lies 1.08 rows from it there, still between the two reaches;
  - a picture found in a scan, 2 rows above: `[รูปภาพ]`;
  - **added:** blue ink the finder missed, 1.2 rows above its row: `[ลายเซ็น]`. It covers the ink search's reach.
- **Broken on purpose:**
  - scan reach back at 1 row: the first test fails;
  - reaches widened to 1.5 and 2.5: the text-page and 2-row tests fail;
  - ink marks no longer counted as found in a scan: the ink test fails.
- **Checks:** pytest, 841 passed, 1 skipped; mypy clean. The harness and `-m ocr` were not run: the corpus's signing scan comes with ticket 04.

**2026-11-30, after code review (two axes)**

- **Fixed:** `next_to`'s reach is named `reach`, not `rows`, which read as a list of rows. The comment on `PlacedImage.in_scan` now says its box hugs the ink, so it reaches further.
- **Checked, not a fault:** Spec said the text-page test would not catch the scan's reach leaking to text pages. It would: at 1.5 rows, 1.08 rows is beside the row, and breaking it so made the test fail (see above).
- **Left, recorded:**
  - **Row height:** the ink search takes the font size from all the engine's boxes, and page layout from its printed lines once junk is dropped. Near the 1.5 limit the two could still disagree. This was so before this ticket, at one row. The user moved the fix to ticket 02.
  - **Page furniture** keeps one row (see above).
  - **Untested:** a drawn picture on an OCR page that is not a scan, and a picture below its row. Both take the same code as the tested cases.
