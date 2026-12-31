# 60: Highlights and comments in a DOCX source are lost

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Someone highlights a passage in Word, or adds a comment to it, and the file is converted to Markdown. The text comes out, but neither the highlight nor the comment does, and nothing in the output says so. `docx_reading.py` reads neither.

**Blocked by:** tickets 20 and 36, which settle how highlights and notes show in Markdown.

**Status:** needs-triage

**Split from:** ticket 20, on 2026-12-31. The user kept that work to PDF sources, as DOCX sources are read by other code and raise questions of their own.

**To decide at triage**
- What a yellow highlight means in a DOCX that this converter wrote: there it marks uncertain text, and green a highlight from the original.
- Whether underline and strikethrough count: in Word they are often plain formatting, not a reader's mark.
- Whether comments come out as `[โน้ต: …]`, as a PDF's notes do, and whether resolved ones do.
