# 56: Content still removed as page furniture after ticket 55

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Ticket 55 keeps what repeats only on copies of one page, and keeps the rows of a page that would be left empty. In a few cases content near the edge still goes, with nothing in the output to say so. All of these were lost before ticket 55 too.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 55, on 2026-12-29. Its second review on PR #39 found the first two, each shown by a reproduction with made-up pages. None was seen on the samples.

- **A short page left with only a signature or a picture.** `_emptied` counts an image as something to show, so the rows are not given back: two cards, each with its lines near the edges and a signature, come out as `[ลายเซ็น]` alone. Take this one first, as a page loses all its text.
- **A form set in a table on scans, with junk OCR read beside its cells.** `_body_lines` takes a cell's whole text, where a row outside a table goes through `_sure_text`, which leaves out what OCR is unsure of. The cells then differ from copy to copy, and the form's title goes.
- **A form whose printed lines are less than half of every copy's body,** as long answers outnumber them.
- **Copies OCR misread so badly** that most lines are less than 0.9 alike (`_ALIKE`).

**To decide at triage**
- Whether a page left with only placeholders should get its rows back. A blank page with a stamp would then keep its printed header.
