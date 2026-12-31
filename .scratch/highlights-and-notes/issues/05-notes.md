# 05: Notes come out as text

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** The text of a sticky note, or of a comment on a mark, comes out in both outputs as `[โน้ต: …]`, a paragraph of its own after the text it is beside. It works on text pages and on pages read with OCR. The summary and the results page count the notes.

**Blocked by:** 04

**Status:** ready-for-agent

Which notes
- [ ] Comments count on sticky notes, on marks, and on anything else drawn, such as a circle, a pen line or an inserted-text caret. The drawing itself is not shown.
- [ ] Left out: empty comments, hidden ones, review states such as "Accepted", and a comment that says only what its passage says.
- [ ] Typed text comes out as before, without a label and only once.
- [ ] No author or date shows in either output.

Where they go
- [ ] A comment on a mark follows the block that holds the end of the passage.
- [ ] Any other note follows the block level with its icon, in the same column; else the nearest one above; else it comes first on the page. A page without text still gives its notes.
- [ ] A note never splits a paragraph, list item or heading, and does not change how the text around it is joined.
- [ ] In a table, a note goes at the end of its cell, on a new line. In an incomplete table, it follows the whole table.
- [ ] Replies follow the note they answer, oldest first, each as a note of its own.
- [ ] A note beside text left out as page furniture still comes out.

Text and counts
- [ ] A note's text goes through the Thai repair, and its line breaks become spaces. A `|` in a note inside a table is escaped.
- [ ] In the DOCX, notes are text, not Word comments.
- [ ] The headline and the results page count notes, and the sandbox sends the count only when it is not zero.
- [ ] No text of a note reaches the logs, the counters or the sandbox's events.
- [ ] A file without notes gives the same outputs as before.
