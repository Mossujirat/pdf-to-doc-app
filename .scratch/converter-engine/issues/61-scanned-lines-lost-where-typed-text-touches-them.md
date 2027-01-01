# 61: Scanned lines lost where typed text only touches them

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On a scan with text typed over it, such as a remark in the margin or a date in a form, a whole line that OCR read is dropped when its box so much as touches the typed text. Nothing in the output or its summary says so.

For example, a table's cell holds a scanned amount, "50,000", which OCR reads surely. Someone typed a remark in the cell above. The two boxes overlap by about a point, so the cell comes out empty.

**Blocked by:** none

**Status:** done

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

**2027-01-01, built** on `feat/marks-on-text-pages`

How it works (`typed_text.py`, and `_without_typed` in `ocr.py`):
- **Typed text lies on a scanned line** when the two share half the height of the less tall one. A line over or under it is left alone.
- **A box that holds both is cut** where its text reads as the typed text does, give or take a quarter of the characters, and lies where it does. So Thai words that OCR read as one are cut in the right place, misread or not.
- **Where no such reading is found,** the typed text lies over print, and whole words give way to it. A word that is only partly covered stays with the print beside it, and that print is marked as uncertain.
- **Numbers are not cut in two:** "50,000" typed over "150,000" does not leave a "1" before it. Where spaces set the thousands apart, a "1" left of text typed over "1 250 000" is marked as uncertain, as it may be a number of its own.
- **The dots of a blank** give way one by one, where the typed text lies on them.
- **The typed text is set on the printed line** it was cut from, or whose words it lies between.
- **Spaces typed across a label** do not cover it: a typed line is taken in the stretches that wide spaces set apart.
- **In a picture found in the scan,** such as initials, what is left unsure beside typed text makes no line with it. So page layout still removes junk read in the ink, and print there stays.
- **`_reads_better` asks first whether what the engine read is alike.** It used to compare a typed row with whatever lay under it, so a name that the word list lacks, typed over a blank's dots or a printed prompt, was dropped without a warning.

On the four local samples, read once with PaddleOCR and converted with the old code and the new:

| Sample | Lines that come back | Lines given twice |
| --- | --- | --- |
| 5 pages | 1 | 0 |
| 34 pages, scanned | 4 | 0 |
| 10 pages | 0 | 0 |
| 110 pages | 1 | 0 |

- **Nothing else in their text changed.** All 20 boxes that touch typed text in the first three were looked at one by one: 5 hold print, which comes out, and 15 are the typed text read again.
- **The "8 lines" measured above** could not be found again: these readings hold 5. The same 20 boxes touch typed text, so the earlier count took some of them for print.
- **All 8 highlights land,** the eighth checked against the page's image, and the emptied table cell is filled.

`corpus/synthetic/filled-form-scans` joins the corpus. The old code loses its four labels, a clause and an amount. Every other document comes out the same, to the byte in Markdown.

Left out, as ticket 62: an answer that OCR boxed apart from its label can come out before it.

**2027-01-01, reviewed**

The review against this ticket found the typed name lost over print (the last point above, older than this work), a wrong number left where spaces set thousands apart, the wrong order beside a dotted blank, and print in a picture lost. All are fixed, each with a test. The samples and the corpus came out the same after the fixes as before them.

All checks passed on the final code, on Windows and in the Linux image: mypy, the fast tests, 56 tests with real PaddleOCR and the slow test; and in the image the harness with its gate, the conversion of a mounted file, and the one through the sandbox entry point. The readings and outputs of the local samples were deleted.

**2027-01-01, after the reviews of pull request #48**

Two faults in the order of typed text were found, both seen with real PaddleOCR, and fixed with tests:
- **A typed line with wide spaces could come out back to front,** as "12345 Ref No.", where its parts are in two fonts or sizes. It is now taken in stretches only where print lies between them, and is one row again elsewhere. Rows typed apart on one baseline are read from left to right too, which was wrong before this work.
- **An answer of one character left its line,** as "2" in "จัดทำสัญญาจำนวน 2 ฉบับ". Its box is twice as tall as wide, so it was taken for sideways text. A row is now sideways only when it is also twice as tall as its font.

Also, a mark whose file does not say what it covers is now counted as lying over no text. It was left out without a word.

On 330 made-up forms with the fake engine, every line came out in order and nothing was lost; 10 gave some text twice, marked as uncertain, as decided. All 44 files of `corpus/synthetic` and `corpus/degraded` came out the same, to the byte in Markdown. The local samples were not converted again.
