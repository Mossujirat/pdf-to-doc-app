# 49: Numbered markers with a dot that OCR reads joined to their word

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On OCR pages, PaddleOCR can read a "1." marker joined to the Thai word after it, even when the marker is set a full space from the word. Ticket 43 puts the space back after "(1)", "(ก)" and the bullets, but it leaves "n." and "n.n" out on purpose: running text such as an amount, "2.5ล้าน", or a wrapped reference, "4.2ของ", starts a row the same way. Such a row is not a list item:
- The list runs on from the line before it, and the whole list can become one paragraph.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 45, on 2026-11-29.

**Seen on:** a synthetic scan probed for ticket 45, `Scan(angle=0.4, noise=6, dpi=200)` on seeds 1 to 3, Sarabun at 16 pt and 12 pt. A "1. 2. 3." list set a full space from the word was read joined, as "1.คำ", and ran on from its intro line into one paragraph. The probe's script was not kept: draw a short "1." list after an intro line with `Scan` in `corpus/pdf_builder.py`, and convert it with PaddleOCR.

**To decide at triage**
- Whether the image can tell a marker's space from running text, such as a gap after "1." that "2.5ล้าน" does not have, or whether the row's place among the list's other items is enough.
- How often this happens on the samples, where ticket 43 found clause numbers read as "ข้อ n." joined to their text.
