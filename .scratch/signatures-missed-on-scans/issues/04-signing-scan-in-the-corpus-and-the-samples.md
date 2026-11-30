# 04: A signing scan in the corpus, and the check on the samples

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), the tests of its comment of 2026-11-30.

**What to build:** The corpus gains a signing scan that real OCR and the layout model run on, so the rules of tickets 01 to 03 are checked end to end. The samples are converted again to confirm what ticket 47 tried offline.

**Blocked by:** 01, 02, 03

**Status:** ready-for-agent

**Branch:** `fix/signatures-missed-on-scans`

**The corpus**
- [ ] **A new synthetic document:** a signing page scanned in colour, as the corpus's scans are, with reference text. It has three rows to sign on:
  - a signature in black ink, a blank line above its row;
  - a blue signature with three rows of print over it;
  - a blank row, with a name printed in brackets on the row below.
- [ ] **The corpus's existing files do not change:** they regenerate byte for byte the same.
- [ ] **Record the new document's figures** in Comments.

**Tests**
- [ ] Real-OCR tests (`pytest -m ocr`):
  - `[ลายเซ็น]` stands where the reference has it, at the black and the blue signature;
  - the blank row gets none;
  - the name printed below the blank row is kept;
  - the page passes the corpus's CER bound for OCR pages.
- [ ] **The harness:** every existing document's row is the same as before. Only the totals change, by the new page.
- [ ] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.

**On the samples,** on this machine, numbers only. Delete the outputs afterwards.
- [ ] **The rows to sign on:** count the rows that get `[ลายเซ็น]`. Ticket 47 found 9 of 9 signed rows and 0 of 2 blank ones offline.
- [ ] **What else changes:** list every placeholder added or removed beyond those rows, and every row of text that is lost or changed, for the user to check on crops kept on this machine only.
- [ ] **Time:** record the seconds per scan with the new rules, against ticket 02's figures.
