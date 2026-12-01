# 04: A signing scan in the corpus, and the check on the samples

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), the tests of its comment of 2026-11-30.

**What to build:** The corpus gains a signing scan that real OCR and the layout model run on, so the rules of tickets 01 to 03 are checked end to end. The samples are converted again to confirm what ticket 47 tried offline.

**Blocked by:** 01, 02, 03

**Status:** done

**Branch:** `fix/signatures-missed-on-scans`

**The corpus**
- [x] **A new synthetic document:** a signing page scanned in colour, as the corpus's scans are, with reference text. It has three rows to sign on:
  - a signature in black ink, a blank line above its row;
  - a blue signature with three rows of print over it;
  - a blank row, with a name printed in brackets on the row below.
- [x] **The corpus's existing files do not change:** they regenerate byte for byte the same.
- [x] **Record the new document's figures** in Comments.

**Tests**
- [x] Real-OCR tests (`pytest -m ocr`):
  - `[ลายเซ็น]` stands where the reference has it, at the black and the blue signature;
  - the blank row gets none;
  - the name printed below the blank row is kept;
  - the page passes the corpus's CER bound for OCR pages.
- [x] **The harness:** every existing document's row is the same as before. Only the totals change, by the new page.
- [x] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.

**On the samples,** on this machine, numbers only. Delete the outputs afterwards.
- [x] **The rows to sign on:** count the rows that get `[ลายเซ็น]`. Ticket 47 found 9 of 9 signed rows and 0 of 2 blank ones offline.
- [x] **What else changes:** list every placeholder added or removed beyond those rows, and every row of text that is lost or changed, for the user to check on crops kept on this machine only.
- [x] **Time:** record the seconds per scan with the new rules, against ticket 02's figures.

## Comments

**2026-11-30, the corpus, the harness and the samples**

- **The corpus:** `signing-scans`, one colour scan (`corpus/generate.py`, `SIGNING_SCAN`), three rows to sign on, each with a name in brackets below it.
  - **Black signature:** 100 by 32 points, its ink ending about 20 points above its row, between 1 and 1.5 rows. The layout model misses it, so only ticket 02's black ink finds it. A first try at 140 by 45 points was found by the model, which left ticket 02 untested.
  - **Blue signature** under three rows of print, its foot on its row.
  - **The rows leave the place to sign blank,** not dotted. Tried with 30 dots, PaddleOCR read the dots as one or two, and the black signature gave two `[ลายเซ็น]`.
  - **The print over the blue ink was reworded once:** the first wording gave a space inside a word ("จึง ได้"), which the corpus's gate of zero broken text on OCR pages fails.
  - **The existing files regenerate byte for byte the same.**
- **The new page's figures:** CER 0.0286, Thai CER 0.0173, no broken text, 5 stretches of uncertain text, 0.33 of edits unmarked. Junk read in the black signature stays, marked (decision 4).
- **Real-OCR test** (`test_corpus.py`): the placeholders and the rows to sign on come in the reference's order, the witness's name is kept, and the page is within the CER bound.
  - **Broken on purpose,** through the converter with each rule turned off:
    - ticket 01's reach back at 1 row: the black signature is lost;
    - ticket 02's black ink off: the black signature is lost;
    - ticket 03's ink under print off: the blue signature is lost;
    - the print mask off: placeholders all over the page.
  - **Not tested here:** ticket 02's row's foot. OCR reads the names surely, so the print mask already leaves them out.
- **The harness, against `main` (e4ffcc5's code):** every existing document's row is the same. Only the new row and the totals change:
  - all pages: CER 0.0069 over 68 pages → 0.0073 over 69;
  - OCR pages: 0.0091 over 48 → 0.0096 over 49.
  - On `main`, the new page reads at CER 0.0794: it misses both signatures.

**On the samples,** on this machine, numbers only. As in pictures-inside-scans 05, `main` and the branch read the same pages from one cache of PaddleOCR's and the layout model's readings.

- **Three changes, made after the first measure (the user chose to fix them in this ticket):**
  - **Ink judged once** (`layout._placeholder`): 3 of the 12 new marks came out `[รูปภาพ]`. The ink search found them beside a row to sign on. Once junk in coloured ink went, the rows were set out again, and that row shrank (from x 273–492 to 273–304 points) or went. Ink found beside a row to sign on is now not judged again. Fast test: a row whose junk reached under the ink.
  - **The label of a row to sign on is never junk** (`ocr._without_junk`): on the 110-page contract, "ลงชื่อ" under a blue signature was read unsurely and went as junk, with its row. A box `SIGNATURE_LINE` matches now stays, marked uncertain. This covers pictures the layout model finds too. Fast test: a label read unsurely in blue ink.
  - **Ink looked for only on a scan with a row to sign on,** as before ticket 02. Its marks elsewhere were thrown away, but it cost 24 s on the 110-page contract. The outputs are byte for byte the same with the guard.
- **Placeholders, `main` → the branch:**

  | File | `[ลายเซ็น]` | `[รูปภาพ]` | Uncertain spans |
  | --- | --- | --- | --- |
  | The 5-page agreement | 0 → 0 | 2 → 2 | 5 → 5 |
  | The 34-page supplement | 0 → 2 | 3 → 3 | 128 → 128 |
  | The 110-page contract | 8 → 13 | 33 → 33 | 1,136 → 1,134 |
  | The 10-page contract | 1 → 4 | 2 → 2 | 20 → 18 |

  Every new placeholder is from ink (none from the model). Only three pages change, one in each file with scans.
- **The rows to sign on** on those pages, as the ink search sees them:
  - **the supplement's signing page:** 3 rows. Two black marks lie side by side between rows 1 and 2, each beside both. Row 3 gets none.
  - **the 110-page contract's:** 4 rows, in two columns. Each gets ink. One row gets two marks whose boxes overlap: it may be one signature split in two, which ticket 47 did not see offline.
  - **the 10-page contract's:** 5 rows. Four get one mark each, 2 black and 2 blue. Row 1 gets none.
  - **10 of 12 rows get `[ลายเซ็น]`,** with 11 marks. With the row the model found before, on another scan of the 110-page contract, 11 of the 13 rows ticket 47 counted have one. Ticket 47 found 9 signed and 2 blank. Which rows are blank, and whether the split row is one signature, is for the user's look at the crops.
- **What else changes:**
  - **Text:** no character that was not marked uncertain is lost. Lost were junk marked uncertain: 19 characters on the 10-page contract, and 18 net on the 110-page contract. The 5 unmarked characters there that went from one place came back in another.
  - **Added:** the label of a row to sign on on the 110-page contract's signing page, marked uncertain.
  - **Removed:** no placeholder.
- **Time, seconds per scan on this machine,** from the run that filled the cache:

  | File | Scans | Whole conversion | OCR and layout model | Ink search |
  | --- | --- | --- | --- | --- |
  | The 110-page contract | 91 | 7.7 | 6.8 | 0.27, 0.01 with the guard |
  | The 10-page contract | 10 | 6.4 | 5.5 | 0.25, 0.02 with the guard |
  | The 34-page supplement | 34 | 9.3 | 8.2 | 0.27, 0.01 with the guard |

  Pictures-inside-scans 05 measured 6.7, 5.5 and 7.4 s for OCR and the layout model, and 1.1 s of ink search over the whole 110-page contract. With the guard, the ink search takes 1.0 s there.

**2026-12-01, the user's look at the crops, and the checks**

- **The crops of the 12 new `[ลายเซ็น]`:**
  - **the supplement's signing page:** both are right.
  - **the 110-page contract's:** a stamp is among the 5 marks, and it got `[ลายเซ็น]`. Which mark was not recorded. It goes to ticket 51: only a ring in colour is taken for a stamp, as ticket 47 knew of black stamps.
  - **the 10-page contract's:** two marks at the bottom right have no placeholder. They are the initials at the foot, in the same place on pages 2 to 10, which the pictures-inside-scans feature made page furniture. The user wants them to get `[ลายเซ็น]`, so ticket 53 is opened.
- **The rows with no `[ลายเซ็น]`:** the user named no signature missed beside a row to sign on.
- **Checks:**
  - **on this machine:** pytest (853 passed, 1 skipped), `pytest -m ocr` (34 passed), mypy, the harness;
  - **in the Linux container,** as `ci.yml` runs them, all passed:
    - mypy;
    - pytest: 844 passed, 10 skipped;
    - `-m ocr`: 34 passed;
    - `-m slow`: 1 passed;
    - the harness with `--max-broken 0`, the same figures as on this machine;
    - a mounted conversion;
    - the sandbox entry point.
- **Time against ticket 02's figures:** ticket 02 recorded no seconds, so the times above are set against pictures-inside-scans 05, the last time the samples were timed.
- **Deleted:** the samples' outputs, the cache of readings, the crops and the scripts.

**2026-12-01, after code review (two axes)**

- **Fixed:**
  - **Rows joined only when ink is looked for:** the guard had moved `join_on_baselines` out to every page (Spec).
  - **Names:** `SIGNED_OVER` is `PRINT_OVER_SIGNATURE`, and `row_to_sign_on` says the gap its 45 spaces make, 175 points (Standards).
  - **The print over the blue signature** now has an assertion of its own in the real-OCR test (Spec). It reads at CER 0.03 between the signature and its row. With any one row lost it would be 0.31 or more, over the bound of 0.1.
- **Checked, not a fault:**
  - **Ink judged once skips no safeguard:** `_placeholder` calls `stands_in` before it looks at `signing_ink`.
  - **The blank row is checked whole:** `signing_order` compares the whole order of placeholders and rows, so an extra placeholder anywhere fails it.
- **Left:**
  - **The witness's name at CER under 0.2:** OCR loses a tone mark of it at times. Lost, it would be near 1.
  - **The label kept as print for pictures the layout model finds too:** the same rule, and the samples and the harness passed with it.
  - **`SIGNATURE_LINE` searched in two places in `ocr.py`,** on a box and on rows.
  - **`signing_ink`'s second meaning,** which its comment gives.
  - **"A blank line above its row":** the black signature's ink ends about 20 points above its row, against the corpus's line pitch of 22.
  - **No automatic guard that the harness's rows stay the same:** the check is a run recorded here, as in earlier tickets.

**2026-12-01, after the review of PR #35 (built-in `/code-review` and `/scrutinize`)**

- **Fixed, the user's choice:** a signature in a ruled signing table got no placeholder at all, where `main` gave `[รูปภาพ]`. There were two causes.
  - **Rows in tables:** since ticket 02, ink was judged beside page layout's rows, which leave out tables' cells. `_LaidOut.in_tables` now holds the rows of the lines in cells, whole tables' and incomplete ones', and the ink search judges beside them too.
  - **Rules:** black ink and coloured ink are joined into marks together, so a signature crossing a table's rules was joined with them into one mark too long to be anything but a rule, and went. Black ink in a straight line half an inch long or more (`pictures._RULE`, 36 points, a guess) is now no ink. This also covers what ticket 02 left for this ticket: a printed underline OCR did not read, joined to a black signature.
- **Fast tests,** each red before its fix:
  - a blue signature over long rules beside its row;
  - a signature over a row to sign on in a ruled table's cell.
- **Fixed too:** `Unsure`'s import is in order. The review said ruff would fail on it, but the repo runs no ruff.
- **Left, with reasons:**
  - **Coloured print just under a row to sign on can be taken:** the user's choice in ticket 02.
  - **Junk that reads "ลงชื่อ" is kept:** it is unlikely, and it stays marked uncertain.
  - **Large marks beside a row to sign on:** tickets 51 and 52.
- **Measured again:**
  - **The samples:** byte for byte the same as at df24821. Against `main` the figures are as above. The ink search still takes 1.1 s over the 110-page contract.
  - **The harness:** every existing row is the same as on `main`.
  - **pytest:** 855 passed, 1 skipped. mypy clean.
