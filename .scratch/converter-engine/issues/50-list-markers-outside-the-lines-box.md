# 50: List markers that OCR leaves outside the line's box

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On OCR pages, ticket 45 puts back a bullet or dash that PaddleOCR boxed with its line but read no text for. It finds the marker's ink at the left end of the line's box, looking up to 0.6 font sizes before the box. Sometimes the detector's box starts at the word itself, well after the marker, so the marker's ink lies outside where ticket 45 looks. The row is then not a list item:
- The item's text runs on from the item or paragraph above it.
- Nothing marks the place, so a reader cannot tell an item was there.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 45, on 2026-11-29.

**Seen on:** the 110-page sample contract, converted on 2026-11-29 with the user's permission, numbers only. On one page, a list of 9 items has bullets set a full space from their word:
- 6 items were list items with ticket 45: 4 whose bullet OCR read joined to the word, and 2 whose bullet it lost inside the box.
- 3 items lost their bullet outside the box. Each line's box started 40 pixels at 300 dpi, about 1.2 font sizes, right of where its siblings' boxes started, at the first letter of the word.

**To decide at triage**
- Whether looking further left than 0.6 font sizes is safe: ink of a column to the left, a logo or a figure's lines can lie there too.
- Whether a line whose box starts right of its siblings' boxes, at a read list item's text column, says enough with the ink.
