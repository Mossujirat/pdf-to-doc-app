# 05: Notes come out as text

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** The text of a sticky note, or of a comment on a mark, comes out in both outputs as `[โน้ต: …]`, a paragraph of its own after the text it is beside. It works on text pages and on pages read with OCR. The summary and the results page count the notes.

**Blocked by:** 04

**Status:** done

Which notes
- [x] Comments count on sticky notes, on marks, and on anything else drawn, such as a circle, a pen line or an inserted-text caret. The drawing itself is not shown.
- [x] Left out: empty comments, hidden ones, review states such as "Accepted", and a comment that says only what its passage says.
- [x] Typed text comes out as before, without a label and only once.
- [x] No author or date shows in either output.

Where they go
- [x] A comment on a mark follows the block that holds the end of the passage.
- [x] Any other note follows the block level with its icon, in the same column; else the nearest one above; else it comes first on the page. A page without text still gives its notes.
- [x] A note never splits a paragraph, list item or heading, and does not change how the text around it is joined.
- [x] In a table, a note goes at the end of its cell, on a new line. In an incomplete table, it follows the whole table.
- [x] Replies follow the note they answer, oldest first, each as a note of its own.
- [x] A note beside text left out as page furniture still comes out.

Text and counts
- [x] A note's text goes through the Thai repair, and its line breaks become spaces. A `|` in a note inside a table is escaped.
- [x] In the DOCX, notes are text, not Word comments.
- [x] The headline and the results page count notes, and the sandbox sends the count only when it is not zero.
- [x] No text of a note reaches the logs, the counters or the sandbox's events.
- [x] A file without notes gives the same outputs as before.

## Comments

Built 2026-12-31 on `feat/marks-on-text-pages`.

- **`notes.py`** reads the notes from the PDF and places them. It works on the page's finished blocks and where they lie, so a note cannot change how text is joined.
- **The icons of notes are hidden** while a page is read, like marks, so neither the text layer's reading nor OCR sees them.
- **Which column a note lies in** comes from the parts of the page that are read one after the other (`Row.part`), on text pages and OCR pages alike.
- **A comment that repeats its passage** is compared once the whole passage is known. On an OCR page that is after OCR, since a passage can lie on typed text and on the scan's own. On a page whose text layer cannot be trusted, it is also compared with that layer, which is what a program copies.

### Decided while building

- **A shape drawn round rows of a table** puts its note after the table. By its middle alone it landed in some cell halfway down, and read as a remark on that row. A ring round one cell, or along one row, still goes in a cell.
- **A hidden note takes the replies to it with it.** A review state does not: a reply to it stays.
- **An annotation grouped with another** gives no note. PDF programs show only the text of the one it is grouped with.

### Limits

- **Replies hidden by the file:** they are left out, as the spec says of anything hidden. Whether Acrobat itself writes the replies it shows with the Hidden flag was not confirmed. If it does, those replies are lost here. Ticket 07 should check this with a file saved by Acrobat.
- **Rich text:** a note is read from its plain text (`Contents`), not from its rich text (`RC`).
- **Sideways text** drawn right after a paragraph on a text page still joins that paragraph, as before, and a note beside it can then land one paragraph off.

### For ticket 06

- `PageRows.without_markup` drops the marks and the notes of kept pages. `reading.py` calls it for them.
- An untrusted text layer is dropped from a kept page after that, so its notes have to be kept apart from its rows.
- The DOCX renderer goes on to the next page right after a kept page's image, so its blocks are not written there yet.
