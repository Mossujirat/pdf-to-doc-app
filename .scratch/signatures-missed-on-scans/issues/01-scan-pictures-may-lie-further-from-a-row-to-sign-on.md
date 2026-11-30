# 01: Pictures in a scan may lie further from a row to sign on

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), decision 2 of its comment of 2026-11-30.

**What to build:** A signature the layout model finds in a scan gets `[ลายเซ็น]`, not `[รูปภาพ]`, when it lies up to 1.5 rows' height from its row to sign on. Today the limit is one row's height, as for a picture drawn in a PDF. A box found in a scan hugs the ink, while a drawn picture has a margin of its own. On ticket 02's synthetic scan, a signature a blank line above its row lay 16.4 points from it, against a row of 14.7.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

**Branch:** `fix/signatures-missed-on-scans`

**The rule**
- [ ] **A picture found in a scan,** by the layout model or by its ink, is beside a row when it lies within 1.5 rows' height of it, above or below.
- [ ] **A picture drawn in a PDF,** on a text page or an OCR page that is not a scan, keeps the limit of one row's height.
- [ ] **One test of "beside" for both:** the ink beside a row to sign on is looked for with the same reach that page layout uses to give its kind, so the two never disagree.
- [ ] **The constant says where it comes from:** ticket 02's synthetic scan, and ticket 47's samples, where one blue signature lay just over one row from its row.

**Tests**
- [ ] Fast tests through the conversion function, with a fake finder:
  - a signature found in a scan, 1.2 rows' height above its row, gives `[ลายเซ็น]`;
  - the same picture drawn in a PDF gives `[รูปภาพ]`;
  - a picture found in a scan, 2 rows' height away, gives `[รูปภาพ]`.
- [ ] **Checked by breaking the code on purpose:** with the scan's reach back at one row, the first test fails.
- [ ] Run pytest and mypy.
