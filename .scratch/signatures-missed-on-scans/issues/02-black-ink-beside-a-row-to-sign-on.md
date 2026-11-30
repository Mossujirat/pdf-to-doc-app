# 02: Black ink beside a row to sign on is a signature

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), decisions 1, 4 and 5 of its comment of 2026-11-30.

**What to build:** A signature in black ink that the layout model misses still gets `[ลายเซ็น]`, when it lies beside a row to sign on. Ticket 03 of the pictures-inside-scans feature found only coloured ink. Black ink looks the same as print, so what OCR read surely is taken for print and left out. Since most other ink OCR leaves unread is print too, no text is dropped from black ink: a wrong placeholder is the worst it can do.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

**Branch:** `fix/signatures-missed-on-scans`

**Finding the ink**
- [ ] **Ink:** pixels clearly coloured, as in ticket 03, or dark. Ticket 47 tried dark as a brightest channel under 0.6 of white, at 150 dpi.
- [ ] **Not read surely:** ink inside a box the engine read surely, padded by 0.3 font sizes, is print, and is left out. Ink in a box read unsurely stays, since OCR reads a signature as junk.
- [ ] **Not a speck:** 300 ink pixels or more at 150 dpi, for coloured ink too. Ticket 03's floor of 1,500 missed a small blue signature.
- [ ] **Not a rule, a scan's edge or a block:** these are left out:
  - marks over 8 times as long as they are wide;
  - marks within 2% of the page's edge;
  - solid marks, whose ink covers over 0.35 of their box.
- [ ] **Above the row's foot:** a mark must begin above the bottom of its row to sign on. A name printed in brackets on the row below is never taken.
- [ ] **Scans only,** and only beside a row `SIGNATURE_LINE` matches, as in ticket 03.
- [ ] **Not twice:** ink that lies in a picture found that a placeholder stands for adds nothing, as in ticket 03.
- [ ] **The constants say where they come from,** and that they were tried on 13 rows to sign on, 2 of them blank.
- [ ] **Rows judged as page layout judges them,** from ticket 01's spec review, moved here by the user on 2026-11-30.
  - **Today:** the ink search sets out its rows to sign on with a font size taken from the median height of every box the engine read, junk and unsure boxes included (`ocr._ink_beside_rows_to_sign_on`). Page layout takes it from the median height of the printed lines, once junk is dropped and the text layer is merged (`ocr._ocr_page`).
  - **Why it matters:** the two sizes can differ, so near the 1.5-row reach the ink search and page layout can still disagree on whether a mark is beside its row. Ticket 01's "so the two never disagree" holds for the reach only.
  - **The fix:** the ink search uses the same rows, or the same font size, that page layout will use. A test with junk boxes that would change the median shows the two agree.

**What it becomes**
- [ ] A picture on the page, whose kind ticket 24's rules give: a small one is `[ลายเซ็น]`.
- [ ] **Coloured ink:** junk OCR read in it goes, and sure text stays, as in ticket 03. A mark is coloured when most of its ink is.
- [ ] **Black ink:** no text OCR read in it is dropped, sure or not.

**Tests**
- [ ] Fast tests through the conversion function, with a fake finder that finds nothing:
  - a black signature beside a row to sign on gives `[ลายเซ็น]`, and the junk read in it stays;
  - a small blue signature, under 1,500 ink pixels, gives `[ลายเซ็น]`, and the junk read in it goes;
  - black ink wholly below the row, as a name printed in brackets, gives no placeholder, and its text stays;
  - a table's rule beside a row to sign on gives no placeholder;
  - a row to sign on with nothing signed gives no placeholder;
  - the existing tests of ticket 03 still pass.
- [ ] **Checked by breaking the code on purpose:** the sure-text mask, the floor, the rule and block filters, the row's foot, and the kept junk each have a test that fails without them.
- [ ] Run pytest and mypy.
