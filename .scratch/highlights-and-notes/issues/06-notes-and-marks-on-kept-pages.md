# 06: Notes and marks on scans kept as images

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** With images kept, a scan's image shows its marks, but its notes only as icons. The notes now follow the image in the DOCX, and the `[หน้าสแกน]` placeholder in the Markdown.

**Blocked by:** 05

**Status:** done

- [x] In the DOCX, a kept scan's notes follow its image on an A4 page of their own.
- [x] A kept scan without notes adds no page. There is no blank page either way: with a kept page before, a kept page after, a text page after, and as the last page.
- [x] In the Markdown, the notes follow the placeholder and any trustworthy text on that page, and marks over that text show on it.
- [x] A kept page whose text layer cannot be trusted still gives its notes.
- [x] A mark on a kept page is counted, and never reported as lying over no text.
- [x] Lowering kept images to fit the output limit works as before.

## Comments

Built 2026-12-31 on `feat/marks-on-text-pages`.

- **All of a kept page's notes come last,** from the top of the page down, after any text the file holds on it. A comment on typed words, or a note over a typed table's cell, is not set among that text as it is on other pages: the DOCX gives the notes alone, so both outputs list them alike.
- **In the DOCX,** a kept page's notes are a Word page like any other after an image: a section back on A4. Nothing else in the page's text goes there, since the image shows it.
- **Every mark on a kept page is counted** by its kind, and none as lying over no text.
- **The summary says one thing more** when a kept page has marks: "เครื่องหมายบนภาพของหน้า 1 ที่เก็บเป็นภาพ ไม่ได้แสดงเป็นข้อความ". A mark over the scan itself has no `==` or green in either output, so the words before it, which say how the output shows each kind, would be wrong for that mark. The spec did not ask for this sentence.

### Checked in real Word

A synthetic file of four pages (kept with notes, kept with notes, text, kept with notes) came to 8 Word pages with the summary's, none of them blank. A kept page with a note of about 9,000 characters ran over 5 pages, none blank. Ticket 07 still has its own check in Word, with every marking.

### Limits

- **A comment that copies a passage on the scan itself** comes out as a note, since a kept page is not read and the passage is not known.

### For ticket 07

- The explanation page still says that a kept scan's image shows notes, and calls typed words "โน้ตที่พิมพ์ไว้" (`web/pages.py`).
- Whether Acrobat's replies are hidden in the file is still open (ticket 05).
