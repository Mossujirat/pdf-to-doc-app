# 45: List markers that OCR does not read at all

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On OCR pages, PaddleOCR sometimes reads a list item's line without its bullet or dash. With no marker, the row is not a list item:
- The item's text runs on from the item or paragraph above it, when the line before is close enough to carry on.
- Nothing marks the place, so a reader cannot tell an item was there.

**Blocked by:** none

**Status:** done

**Split from:** ticket 43, on 2026-11-11. Ticket 43 puts back the space OCR drops after a marker it did read. It cannot bring back a marker OCR never read.

**Seen on:**
- The 10-page scanned contract of ticket 42, converted on 2026-11-10 with the user's permission: one dash of a dash list was lost, while the dashes around it were read.
- A synthetic scan, Sarabun at 16 pt, 200 dpi, on 2026-11-11: a line starting "• " with a full space lost its bullet, on three seeds, and its text ran on from the item above, which started with "– ". The probe's script was not kept: draw a list of dash and bullet items with `Scan` in `corpus/pdf_builder.py` and convert it with PaddleOCR.

**To decide at triage**
- Whether the row's indent, beside list items whose markers were read, is enough to tell that an item starts there.
- Whether the gap where the marker was can be found on the image, as the detector's box starting further right than its neighbours.

## Comments

### 2026-11-29: triage, decided with the user

**Probe on a synthetic scan:** a page drawn with `Scan(angle=0.4, noise=6, dpi=200)` on seeds 1 to 3, in Sarabun at 16 pt and 12 pt. It held a dash list, a bullet list under it, a bullet list indented from the margin, a "(1)" list and a "1." list. Every marker was set a full space from its word.
- **Lost markers:**
  - "•" was lost on 8 of 12 items at both sizes, and on 8 of 9 and 9 of 9 in the indented list. Short items lost theirs most often.
  - "–" was lost on 2 of 12 items at 12 pt, and on none at 16 pt.
  - "(1)" and "1." were never lost.
- **The loss is the recogniser's:** the detector's box covers the marker every time, but no text comes back for it.
  - A row that lost its marker starts at the same x0 as its siblings whose marker was read.
  - A line wrapped under a hanging indent starts 9 to 13 pt further right.
  - So the box never starts further right than its neighbours, as this ticket guessed it might.
- **Ink:** in the strip where the marker was, a lost bullet left as many dark pixels as a bullet that was read, 243 to 249 at 300 dpi. On all 12 wrapped lines the same strip was blank.
- **What came out:** nearly every row that lost its marker ran on from the item above it, whether that item's last row stopped short or ran full.
- **The answer to "To decide at triage":** the row's indent alone is not enough.
  - It matches its siblings' indent, so it looks like a paragraph at the same margin.
  - Only a hanging indent tells it apart, and only when the item above wraps.

**The fix: find the lost marker's ink on the image** (option B of the three discussed).
- **Where:** where `ocr.py` builds a row from the engine's boxes, at the same place as ticket 43's `with_marker_spaced`. If the first box's text starts with no marker, look at the left end of that box on the page image:
  - Look for a small blob of ink the size of a bullet or dash that floats clear of the baseline. Thai letters rest on the baseline, and a bullet or dash sits mid-line.
  - After it there must be a gap of at least a space before the next ink.
- **When found:** put "• " back in front of the row's text. `layout.py` keeps its rules, since a bullet always starts an item. The item comes out as `- ` like the items around it.
- **No mark in the output:** the item is not marked uncertain and has no placeholder. Its text is as OCR read it, and uncertain text is about text, not where an item starts.
- **Rows it applies to:** rows the engine read, on the body and in incomplete tables, as in ticket 43. Text-layer rows, ruled tables' cells and text pages stay as they are. Check boxes found on the image are split off before the check runs, so a check box at the start of a row is not taken for a bullet.
- **Markers covered:** bullets and dashes only. A lost number such as "(3)" cannot be put back without guessing it, and the probe never lost one.
- **Rejected:**
  - **Option A, the row's place alone:** it misses an item after a short one-row item, which is the commonest case in the probe. It also misses lists wrapped flush left, and it cannot tell a paragraph straight after a list.
  - **Option C, B plus a read bullet item nearby at the same x0:** it misses a short list that lost every marker, which the probe shows can happen. It is the fallback if measurement finds a false positive.

**Done when:**
1. **A new page in `corpus/synthetic`** holds a bullet list and a dash list, with their markers a full space from the word. The existing `list-markers-scans` page stays as it is.
   - With the rule off, PaddleOCR loses markers on it, and those items run on.
   - With the rule on, every item is a list item of its own, matching the reference.
2. **Unit tests on drawn images:**
   - A lost bullet and a lost dash are found.
   - None of these is taken for a lost marker: a one-letter Thai word and a space, such as "ณ ที่"; a line wrapped under a hanging indent; a line wrapped flush left; a speck of noise; a check box at the start of a row.
3. **All four samples,** converted once with the user's permission, on this machine only. The rule is tried on their boxes and images, and every row it changes is listed and checked. Record numbers only.
   - **No false positive.** If one turns up, fall back to option C.
   - **The 10-page contract's lost dash** should become an item of its own.
4. **`corpus/synthetic` through the harness:** no other page's text changes, and text pages stay at a CER of 0. `uv run pytest` and `uv run mypy` pass.

**If a lost marker stays missed,** such as the contract's dash, open a ticket for what is left. Add a known limitation in `releases.py` that points to it, in the release that waits for 38, 44, 47 and 48. If the rule catches every case seen, close this ticket with no known limitation.

**Split off:** ticket 49, for "1." read joined to its word on a scan even when it is set a full space away.

### 2026-11-29: done

**Where:** `lost_marker` in `markers.py` reads the ink. `ocr.py` asks it about the first box of each printed line the engine read, and `with_bullet` in `layout.py` puts the bullet back.

**The rule:** the first mark in the line's box, looked for from 0.6 font sizes before the box, is a lost marker when all of these hold:
- **Its height:** its foot floats at least 0.12 of the letters' x-height over their baseline, and its top is no higher than 1.1 of it.
- **Its width and gap:** it is 0.3 to 1.2 of the x-height wide, and a gap of 0.3 sets it apart from the next mark.
- **Its ink:** it is solid, its ink filling at least 0.65 of its box.
- **Not cut off:** the strip looked into does not cut it off.

**What happens to the row:** a bullet is put back in front of it. A bullet OCR read joined to a word that is not Thai, as in "•Word", gets its space instead. A row that starts a list item already stays as it is.

**Changed while measuring,** without falling back to option C, as the comment above had planned to on a false positive. On the first run over the samples, 4 rows were taken wrongly. Each had a cause of its own, now ruled out with a test:
- **A logo's stroke** cut off by the strip: so a mark the strip cuts off is no marker.
- **Footnote numbers set high, and a faint letterhead's letters:** both broke into strokes under the ink threshold, 0.36 to 0.59 full, where a bullet is about 0.8 full and a dash 1.0. So a marker must be solid, which leaves hollow bullets out too.
- **"•Word":** the bullet came out twice, so the space is put back after it instead.

Option C, needing a read bullet item nearby at the same x0, would have kept only a few of the rows below: on the samples, most lists had lost or joined markers on every item.

**The user agreed** at code review (2026-11-29) to keep this rule rather than fall back to option C.

**A caveat on the samples:** the rules above were tuned on the same four samples that then showed no false positive, so that check is weaker than one on files the rules never saw.

The strip first started 0.2 font sizes before the box. On one sample list, the detector's boxes started half way across 2 bullets, and the strip cut those bullets off, so it now starts 0.6 before.

**Measured** on the four samples, converted once with the user's permission, numbers only. Every changed row was looked at in a crop of the scan, and each is a list marker as printed. No false positive is left.
- **The 10-page contract:** 3 rows changed.
  - 2 are dashes read joined to Thai, already items under ticket 43, now spaced by this rule too.
  - The third is **the dash this ticket was opened for,** now an item of its own.
  - List items rose from 11 to 14, and paragraphs fell from 72 to 68.
- **The 110-page contract:** 24 rows changed, on 6 pages, all bullets or dashes as printed. Some sit in a figure's labels and some in a business canvas. List items rose from 294 to 310, and paragraphs fell from 832 to 818.
- **The 34-page supplement:** 19 bullets put back, on 5 pages. List items rose from 112 to 131, and paragraphs fell from 375 to 367.
- **The English agreement:** 3 bullets put back. List items rose from 15 to 18.
- **On all four:** text pages are unchanged.

**Left:** on one page of the 110-page contract, 3 bullets of a 9-item list are still lost. The detector's box of each of those lines started at the word, about 1.2 font sizes after the bullet, so the bullet's ink lies outside the strip. That goes to **ticket 50**, with a known limitation in `releases.py` that points to it.

**The fixture, `list-markers-lost-scans`:** a dash list and a bullet list, every marker a full space from its word.
- **With the rule off,** PaddleOCR lost all four bullets, and the bullet list ran on from its intro line as one paragraph, at a CER of 0.028.
- **With it on,** each block matches the reference, at a CER of 0.012. What is left is two lost mai ek, which make real words (ticket 35).

**`corpus/synthetic` and `corpus/degraded`:** the rule changed only the 4 rows of the new page. Through the harness, text pages read at a CER of 0 with no broken text, and OCR pages at 0.0091 in all.
