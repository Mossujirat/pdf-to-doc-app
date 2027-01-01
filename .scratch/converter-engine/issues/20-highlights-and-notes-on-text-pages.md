# 20: Highlights and notes on text pages are lost

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** People mark up PDFs before passing them on. They highlight passages, draw over them, or add a typed or sticky note, for example in Acrobat on a file exported from Word. On a text page these marks are annotations, and the converter drops them in both outputs. The reader of the output never learns which passages someone marked.

**Blocked by:** none

**Status:** ready-for-agent

**Why it is a ticket of its own:** grilling the kept-images feature on 2026-10-22 found it. Kept images show highlights and notes on scans, because the whole page becomes an image. On text pages, the text stays text, so kept images cannot help. The user put this out of that feature's scope.

**To decide at triage**
- Which annotations count: highlights, drawn ink, typed notes, sticky notes.
- How a highlight shows:
  - In DOCX, yellow already marks uncertain text, so a highlight needs another colour, or a Word comment.
  - In Markdown, it needs a marking that AI chats read, and that differs from `<mark>`.
- Where a note's text goes, in reading order or at the end of its page.

## Comments

**2026-10-30, triage**

- **After the next deploy:** the user chose to leave it for a later version. See `.scratch/next-deploy.md`.
- Status stays `needs-triage` until then.

**2026-11-03, triage**

- **One piece of work with ticket 36,** highlights on scans, done together in a later round: both need the same way to show a highlight in each output.
- **Not in this round** (37, 24, 26, 32).

**2026-12-31, triage**

Grilled with the user, together with ticket 36. This section holds what both tickets share, and ticket 36 holds what concerns scans. The terms *marked passage* and *note* are in `GLOSSARY.md`.

What was found:
- **The local samples hold no Highlight annotation.** Their highlights are 8 Ink annotations on one scanned file, with the subject "Highlight", strokes 14 points wide and the Multiply blend mode: 7 yellow and 1 red. Support for the Highlight type alone would miss them all.
- **Typed text (FreeText) already comes out,** through the text layer, as ordinary text. The samples hold one, of 10 characters, made with the Typewriter tool.
- **The text of sticky notes and of comments on highlights is lost.** Confirmed on a synthetic page.

Decided by the user:
- **Which marks count:** highlights, underlines and strikeouts put on in a PDF program, and highlighter strokes stored as Ink. Freehand pen lines, such as circles and arrows, do not count.
- **A highlight in DOCX** is bright green, whatever its colour was, since yellow marks uncertain text.
- **A highlight in Markdown** is `==text==`, since `<mark>` marks uncertain text.
- **A note** is a line of its own, `[โน้ต: …]`, after the paragraph it is beside, in both outputs. It is not a Word comment, which some programs that read DOCX skip.
- **A note gives its text only,** without its author or date.
- **Typed text stays as it is,** without a label: it is often what fills in a form.
- **A mark over no text in the output,** such as one over a picture, is counted in the summary with its page, so that it is not lost without a word.

Proposed in the closing summary, and accepted by the user:
- **Underline and strikeout** are Word's own in DOCX, and `<u>…</u>` and `~~…~~` in Markdown. Struck-out text stays in the output.
- **A note beside a table's cell** goes at the end of that cell.
- **Replies to a note** are notes of their own, in order.
- **Marks and notes the file hides** are left out, as a reader does not see them.
- **The summary** counts highlights, underlines, strikeouts and notes, and explains their marking, only when the file has some.
- **What must not change:** the text itself, and any output of a file without marks or notes.

Left out, as tickets of their own:
- colour that is part of the page, exported from Word or put on the paper: ticket 59;
- highlights and comments in a DOCX source: ticket 60.

At the release that ships this, the known limitation in `releases.py` that points to tickets 20 and 36 is reworded and points to ticket 59.

**2026-12-31, spec**

The spec for tickets 20 and 36 together is `.scratch/highlights-and-notes/spec.md`. Work starts from it, not from this file.

**2027-01-01, built**

Built as tickets 01 to 07 of highlights-and-notes, and ticket 61 here. Only the release is left: it points the known limitation on the what's-new page to ticket 59, and marks this ticket done. Until then the status stays as it is, since a test keeps a known limitation from pointing to a ticket that is done.
