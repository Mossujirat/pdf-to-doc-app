# 36: Highlights and notes on scans read with OCR are lost

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** People highlight or draw over a scan before passing it on, as on the 34-page scanned supplement among the local samples in `docs/example_pdf/`, whose 8 ink annotations sit on 3 pages. When scans are read with OCR, the default, the text under a highlight comes out like any other text, in both outputs. The reader of the output never learns which passages someone marked. Only kept images show the marks, because the whole page becomes an image.

**Blocked by:** none

**Status:** ready-for-agent

**Why it is a ticket of its own:** ticket 20 covers text pages only. Grilling the what's-new page on 2026-11-02 found that scans read with OCR had no ticket. It is one of the page's known limitations (`.scratch/web-service/issues/16-whats-new-page.md`), and the release that closes it drops the limitation.

**To decide at triage**
- Whether this and ticket 20 are one piece of work: both need the same way to show a highlight in each output.
- Which marks count on a scan: annotations laid over it (as on the supplement), or also highlighter ink printed into the scan itself.
- How a highlight shows: in DOCX, yellow already marks uncertain text; in Markdown, `<mark>` already marks it too.

## Comments

**2026-11-03, triage**

- **One piece of work with ticket 20,** done together in a later round: both need the same way to show a highlight in each output.
- **Not in this round** (37, 24, 26, 32). Status stays `needs-triage` until then.

**2026-12-31, triage**

Grilled with the user, together with ticket 20, whose Comments hold what both tickets share: which marks count, how each shows in each output, and how notes come out. Only what concerns scans is here.

Decided by the user:
- **Only marks laid over the scan** in a PDF program count. Highlighter used on the paper before scanning is ticket 59.
- **A highlight over part of a line** covers whole words, rounded outwards. Its edge may be off by a word or so, which the user prefers to marking the whole line.
- **A word both highlighted and uncertain** is yellow in DOCX, as the warning matters more; the words around it stay green. Markdown shows both markings.
- **With images kept,** a scan's notes follow its image in the DOCX, on a page of their own, and only where the scan has notes, since the image shows their icons alone. In Markdown they follow the `[หน้าสแกน]` placeholder.
- **A mark over a line OCR did not read** is counted in the summary with its page, as ticket 20 says. It also hints at a lost line.

To measure while building:
- **Where each word lies in a line.** The converter takes only the box of each piece of text from OCR. PaddleOCR has an option for word boxes, `return_word_box`, not tried on Thai here. Otherwise the place is estimated along the box.
- **The 8 highlights on the scanned supplement** are the real case to check against. That file's pages are stored turned (`/Rotate 270`), so a mark's box must be turned to the page as shown.

**2026-12-31, spec**

The spec for tickets 20 and 36 together is `.scratch/highlights-and-notes/spec.md`. Work starts from it, not from this file.

**2027-01-01, built**

Built as tickets 01 to 07 of highlights-and-notes, and ticket 61 here. Only the release is left: it points the known limitation on the what's-new page to ticket 59, and marks this ticket done. Until then the status stays as it is, since a test keeps a known limitation from pointing to a ticket that is done.
