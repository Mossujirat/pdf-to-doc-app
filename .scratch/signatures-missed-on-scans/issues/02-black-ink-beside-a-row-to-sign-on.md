# 02: Black ink beside a row to sign on is a signature

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), decisions 1, 4 and 5 of its comment of 2026-11-30.

**What to build:** A signature in black ink that the layout model misses still gets `[ลายเซ็น]`, when it lies beside a row to sign on. Ticket 03 of the pictures-inside-scans feature found only coloured ink. Black ink looks the same as print, so what OCR read surely is taken for print and left out. Since most other ink OCR leaves unread is print too, no text is dropped from black ink: a wrong placeholder is the worst it can do.

**Blocked by:** None (can start immediately)

**Status:** done

**Branch:** `fix/signatures-missed-on-scans`

**Finding the ink**
- [x] **Ink:** pixels clearly coloured, as in ticket 03, or dark. Ticket 47 tried dark as a brightest channel under 0.6 of white, at 150 dpi.
- [x] **Not read surely:** ink inside a box the engine read surely, padded by 0.3 font sizes, is print, and is left out. Ink in a box read unsurely stays, since OCR reads a signature as junk.
- [x] **Not a speck:** 300 ink pixels or more at 150 dpi, for coloured ink too. Ticket 03's floor of 1,500 missed a small blue signature.
- [x] **Not a rule, a scan's edge or a block:** these are left out:
  - marks over 8 times as long as they are wide;
  - marks within 2% of the page's edge;
  - solid marks, whose ink covers over 0.35 of their box.
- [x] **Above the row's foot:** a mark must begin above the bottom of its row to sign on. A name printed in brackets on the row below is never taken.
- [x] **Scans only,** and only beside a row `SIGNATURE_LINE` matches, as in ticket 03.
- [x] **Not twice:** ink that lies in a picture found that a placeholder stands for adds nothing, as in ticket 03.
- [x] **The constants say where they come from,** and that they were tried on 13 rows to sign on, 2 of them blank.
- [x] **Rows judged as page layout judges them,** from ticket 01's spec review, moved here by the user on 2026-11-30.
  - **Today:** the ink search sets out its rows to sign on with a font size taken from the median height of every box the engine read, junk and unsure boxes included (`ocr._ink_beside_rows_to_sign_on`). Page layout takes it from the median height of the printed lines, once junk is dropped and the text layer is merged (`ocr._ocr_page`).
  - **Why it matters:** the two sizes can differ, so near the 1.5-row reach the ink search and page layout can still disagree on whether a mark is beside its row. Ticket 01's "so the two never disagree" holds for the reach only.
  - **The fix:** the ink search uses the same rows, or the same font size, that page layout will use. A test with junk boxes that would change the median shows the two agree.

**What it becomes**
- [x] A picture on the page, whose kind ticket 24's rules give: a small one is `[ลายเซ็น]`.
- [x] **Coloured ink:** junk OCR read in it goes, and sure text stays, as in ticket 03. A mark is coloured when most of its ink is.
- [x] **Black ink:** no text OCR read in it is dropped, sure or not.

**Tests**
- [x] Fast tests through the conversion function, with a fake finder that finds nothing:
  - a black signature beside a row to sign on gives `[ลายเซ็น]`, and the junk read in it stays;
  - a small blue signature, under 1,500 ink pixels, gives `[ลายเซ็น]`, and the junk read in it goes;
  - black ink wholly below the row, as a name printed in brackets, gives no placeholder, and its text stays;
  - a table's rule beside a row to sign on gives no placeholder;
  - a row to sign on with nothing signed gives no placeholder;
  - the existing tests of ticket 03 still pass.
- [x] **Checked by breaking the code on purpose:** the sure-text mask, the floor, the rule and block filters, the row's foot, and the kept junk each have a test that fails without them.
- [x] Run pytest and mypy.

## Comments

**2026-11-30, implemented on branch `fix/signatures-missed-on-scans`**

- **Finding the ink:** `pictures.ink_marks` replaces `coloured_ink`. Each mark it returns says whether most of its ink is coloured. `FoundAs` now has the labels "coloured ink" and "black ink", in place of "ink".
- **The constants:**
  - in `pictures.py`: `_DARK` 0.6, `_INK_PIXELS` 300, `_LONG` 8, `_EDGE` 0.02 and `_SOLID` 0.35, all tried on the samples' 13 rows to sign on;
  - in `ocr.py`: `_PRINT_PADDING` 0.3, tried there too, and `_BLACK_JOIN` 1.0, from the synthetic page alone.
- **Judged beside page layout's own rows** (moved here from ticket 01):
  - **Where the ink is judged:** `read_page` no longer looks for ink on its own. `_ocr_page` sets out the page's rows first (`laid_out`). It then looks for ink and judges each mark beside those rows, joined as page layout joins them (`_signs_a_row`, `layout.join_on_baselines`).
  - **The size the mask uses:** the padding round print and the join both come from that font size.
  - **Coloured ink:** its junk is dropped, and the rows are set out again only when some junk was dropped.
  - **Where they can still disagree, rarely:**
    - those second rows, after junk in coloured ink is dropped;
    - page furniture, which can drop a row to sign on before page layout sees it.
- **Three changes from the ticket's wording:**
  - **The sure-text mask covers black ink only.** Print is black, so coloured ink in a printed box is a pen or a stamp over it. Masked whole, a red stamp under its row lost its top, and ticket 03's stamp test gave `[ลายเซ็น]`. The ticket's line "ink inside a box the engine read surely … is print" is read as black ink.
  - **The row's foot is for black ink only.** This is a choice, not forced by the code. Ticket 03's stamp test presses the stamp just under its row, 2 points below the row's foot, and the rule exists for names printed in black. The cost: coloured print just under a row to sign on, such as a name in blue, can be taken.
  - **Black strokes up to a font size apart are one mark** (`ocr._BLACK_JOIN`). The print mask cut the black synthetic signature into two pieces, 8 points (half a font size) apart, which gave two `[ลายเซ็น]`. Coloured ink keeps ticket 03's join, grown 3 points each way: the user chose that at code review, so that a pen, a stamp and unread print do not fuse.
- **Tests** (`tests/test_pictures_in_scans.py`), through `convert`, with a finder that finds nothing:
  - a black signature gives `[ลายเซ็น]`, and its junk stays (the builder has a new `Picture` kind, "black signature");
  - a small blue signature of about 1,100 ink pixels gives `[ลายเซ็น]`, and its junk goes;
  - a name in brackets on the row below, read unsurely, gives no placeholder and stays. It is short: a longer one is over 8 times as long as it is tall, and goes as a rule would;
  - a row of empty table cells, 400 by 12 points, beside the row gives no placeholder;
  - a dark block beside the row gives no placeholder;
  - a row with nothing signed gives no placeholder;
  - **moved from ticket 01:** seven short junk boxes in a blue signature, 1.2 rows above its row, still give `[ลายเซ็น]`. Their boxes would have cut the old search's font size to a quarter.
  - a blue signature and a red stamp about 12 points apart stay two marks, `[ลายเซ็น]` and `[ตราประทับ]` (added at code review);
  - ticket 03's tests pass unchanged.
- **Broken on purpose,** each through `pytest tests/test_pictures_in_scans.py`:
  - sure-text mask off: 15 tests fail, the unsigned row and the black signature among them;
  - floor back at 1,500: the small blue signature fails;
  - no rule filter: the table rule fails;
  - no block filter: the dark block fails;
  - no row's foot: the name in brackets fails;
  - junk dropped from black ink too: the black signature fails;
  - rows set out from all the boxes, as before: the junk-boxes test fails;
  - coloured ink joined as far as black: the signature-and-stamp test fails.
- **Untested:** the scan's edge filter. The ticket's tests do not name it.
- **Checks:** pytest, 849 passed, 1 skipped; mypy clean. The harness and `-m ocr` were not run: ticket 04 measures the corpus and the samples.

**2026-11-30, after code review (two axes)**

- **Fixed:**
  - **Coloured ink's join:** Spec found that the join of a font size reached coloured ink too, so a pen, a stamp and unread print could fuse. The user chose to keep it for black ink only (see above), and a new test covers it.
  - **Constants:** each now says whether it was tried on the samples or comes from the synthetic page.
  - **Labels:** `_coloured` is the one check for ink found coloured, used by `_signs_a_row` and by the junk drop.
  - **Joined rows:** `join_on_baselines` runs once a page, not once a mark.
  - **Docstrings:** `ink_marks` and `pdf_builder.Picture` are wrapped again.
- **Left:**
  - **`laid_out`:** it stays a closure inside `_ocr_page`. It is the old body moved as it was, and as a module function it would take seven of `_ocr_page`'s values.
  - **`_LaidOut`:** it stays a `NamedTuple`, and `find_ink` stays a flag.
  - **For ticket 04 to check on the samples:**
    - a printed underline OCR did not read, which can join a black signature and make it look like a rule;
    - the scan's edge filter, which has no test.
