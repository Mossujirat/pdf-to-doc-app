# 14: Schedule charts whose filled cells still do not show, after ticket 13

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong:** Ticket 13 marks the filled cells of a schedule chart with `■`. Three kinds of chart still come out without marks, the first two on OCR pages only.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 13, on 2026-12-31.

- **A chart that is an incomplete table.** On page 29 of the 110-page contract, OCR read two month numbers side by side as one text, which runs through the rule between them. So the chart comes out as lines under the label of an incomplete table, and lines have no cells to mark. All 30 of its filled cells are found by ticket 13's rule. The label tells the reader to check the page, but not that months are missing.
- **A chart whose black cells touch from one row to the next,** as where one task ends in the month the next one starts. Shown with a made-up page, not seen on the samples. The black takes the rules that touch it with it, so no part of the table is found. It comes out as lines with no label.
- **A chart whose task names are shaded too.** Its marks are left out, by ticket 13's rule: shading in a row whose text is shaded only sets the row off. Shown with a made-up page in the review of PR #47, on OCR pages and text pages alike, and not seen on the samples. It comes out as before ticket 13, with empty cells and nothing to say so.

**To decide at triage**
- Whether a row whose name is shaded in one grey and whose other cells are filled in another, darker one is a chart's.
- Whether a text that runs through a rule could be split at it, when it is only figures with a gap there, or when the rule down the rest of the table is whole.
- Whether to cut blocks of ink out before the table is searched for, and not only when its rules are joined. That can make new tables, which ticket 13 ruled out for joined rules.
