# 13: A table whose scanned rules have gaps comes out without some of its cells

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong:** On some scans a table's rules are broken into pieces, with gaps between them. The spaces beside a gap are not closed off, so the grid lacks those cells, or no whole grid is found.

**Blocked by:** 12, which finds more of these rules, though not all

**Status:** needs-triage

**Split from:** ticket 12, on 2026-12-30, while grilling it.

**Seen on:** 4 pages of the 110-page contract, 106 to 109.

**What is known so far**
- **Only the rules were looked at,** not the outputs. Whether these pages carry the label of an incomplete table today is not known.
- **The rules are broken even when light ones count.** With ticket 12's search, 3 of the pages still have spaces that no cell covers, and the fourth has only part rules.
- **Why they are broken is not known.** Faint print, a page that lay curved in the scanner, and rules that slant more than the page does are all possible.

**To decide at triage**
- What the outputs of these pages are after ticket 12, and whether that is wrong or only labelled as incomplete.
- Whether to join the pieces of a rule across a gap, and how wide a gap. A rule left out on purpose, to merge cells, must not be joined.
