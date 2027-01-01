# 63: Lines drawn through text, and replies the file hides, are left out without a word

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Tickets 20 and 36 show marks made with a PDF program's text tools, and the text of notes. Two things that a reader of the PDF may see are still left out, and nothing in the output or its summary says so:
- **A line drawn through text** with a pen, line or shape tool. Someone who strikes out a sentence that way leaves it reading as still agreed.
- **A reply to a note that the file marks as hidden.** PDF programs may list such a reply beside the page all the same.

**Blocked by:** none

**Status:** needs-triage

**Found by:** the reviews of pull request #49, on 2027-01-01.

**What is known so far**
- **The first was decided, not missed.** The spec of highlights-and-notes counts no other ink, lines or shapes as marks, so that colour and width are never used to guess. What someone wrote with the shape does come out, as a note. Tried on made-up files: a line from the line tool and one from the pen both leave the text as it was, and the summary says nothing.
- **Whether Acrobat hides the replies it writes is not confirmed.** A reply with the flags 30, which include Hidden, is left out, and one with 4 or 28 comes out. A search on 2027-01-01 found no public source that settles which Acrobat writes. A file saved by Acrobat, with a reply to a note, would.

**To decide at triage**
- Whether the summary should count what is drawn on a page, as it counts marks over no text, so that the reader is told to look at the original.
- Whether a straight line along the middle of a printed line is a strikeout.
- Whether a hidden reply to a note that is shown should come out.
