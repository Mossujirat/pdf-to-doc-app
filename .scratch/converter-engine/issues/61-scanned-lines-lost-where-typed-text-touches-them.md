# 61: Scanned lines lost where typed text only touches them

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On a scan with text typed over it, such as a remark in the margin or a date in a form, a whole line that OCR read is dropped when its box so much as touches the typed text. Nothing in the output or its summary says so.

For example, a table's cell holds a scanned amount, "50,000", which OCR reads surely. Someone typed a remark in the cell above. The two boxes overlap by about a point, so the cell comes out empty.

**Blocked by:** none

**Status:** ready-for-agent

**Found by:** the final checks of highlights-and-notes, ticket 07, on 2026-12-31. The rule is older than that work: it is the same on `main`, and in production.

## Cause

`_overlaps` in `ocr.py` asks only whether an engine box and a text-layer row share any area. `_ocr_page` drops every engine box that overlaps a row it keeps, as the text layer holds that text exactly. That is right for a box over the typed text itself, and wrong for one beside it.

`_reads_better` uses the same test, so a neighbouring line also counts as the engine's reading of the typed text.

## Measured on the local samples

Boxes that touch typed text, by how much of the box the typed text covers:

| Sample | Boxes | Covered 7% or less | Covered 54% or more |
| --- | --- | --- | --- |
| 5 pages | 5 | 2 | 3 |
| 34 pages, scanned | 15 | 6 | 9 |
| 10 pages | 0 | 0 | 0 |

- **The first group, 8 lines, is scanned text of its own, and lost.** The second is the typed text read again. Nothing lies between them, so a share of the box's area would tell them apart.
- **Which lines are lost hangs on chance:** a box that the engine draws a point lower on another reading is dropped, or kept.
- **One of the 8 is harder:** the engine read a typed remark and the scanned line beside it as one box. Kept, it would give the remark twice; dropped, it loses the line.

A highlight on a lost line is counted as lying over no text, so there the summary does point at the page. That is how this was found.

## Comments

**2026-12-31, triage**

The user chose to fix this before highlights-and-notes ticket 07 is closed, and so before that work's pull request. Grilled with the user the same day.

What was found:
- **Forms lose their labels.** On a made-up scanned form with typed answers, PaddleOCR read "ชื่อผู้รับทุน" and the typed "สมชาย ใจดี" beside it as one box. The whole box was dropped, so the output gave the answers without their labels. A test on how much of the box is covered cannot tell this case: the typed text covers much of it.
- **The characters' places are known now.** Since ticket 04 of highlights-and-notes, a box says where along its line each character lies, so it can be cut where the typed text starts and ends.

Decided by the user:
- **A scanned line that typed text only touches** stays whole.
- **A box that holds both** is cut: the typed part goes, as the file holds it exactly, and the scanned rest stays, on the same line and in the page's order: "ชื่อผู้รับทุน สมชาย ใจดี ตำแหน่ง นักวิจัย".
- **Where it cannot be told** which characters are whose, the scanned text is kept and marked as uncertain. Text given twice is better than text lost.
- **Print that typed text covers,** such as "60,000" typed over "50,000", gives way to the typed text, as now, without a warning.
- **The four local samples** may be used for this ticket and for the last check of highlights-and-notes ticket 07, on this machine, never by a sub-agent. Only numbers are kept, and the outputs are deleted afterwards.

To check while building:
- Every line now lost on the samples comes out, none comes out twice, and all 8 highlights land.
- Which lines count as the engine's reading of a typed row (`_reads_better`) follows the same rule, so that a line beside it does not.
- The corpus scores as before, and a scanned form with typed answers joins it.
