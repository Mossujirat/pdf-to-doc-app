# 59: Highlights that are part of the page are lost

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Tickets 20 and 36 show the marks that someone put on in a PDF program. Two other kinds of highlight are part of the page itself, and both outputs drop them without saying so:
- **Highlighted in Word, then exported to PDF:** the highlight becomes a coloured band drawn behind the text.
- **Marked with a highlighter on paper, then scanned:** the highlight is colour in the scan's image.

**Blocked by:** tickets 20 and 36, which settle how a highlight shows in each output.

**Status:** needs-triage

**Split from:** ticket 20, on 2026-12-31. The user chose to support only marks put on in a PDF program first, since the file itself says what those are.

**What is known so far**
- **No sample shows the first kind.** A search of the four local samples for small, strongly coloured bands drawn on the page found none.
- **The samples were not checked for the second kind.**
- **The picture finder already tells bright marker colour from ink** (`_HIGHLIGHT` in `pictures.py`), so that a highlight is not taken for a picture.

**To decide at triage**
- Whether a real file shows either kind.
- How to tell a highlight from other coloured bands, such as the shading of a heading or a table's row.
- Whether the two kinds are one ticket: the first is read from the PDF's drawings, the second from pixels.
