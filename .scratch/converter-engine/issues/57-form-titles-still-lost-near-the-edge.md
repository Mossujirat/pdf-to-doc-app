# 57: Titles still lost from copies of one form after ticket 56

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** A form filled in several times in one file can still lose its title, or another line it repeats near the edge, from every copy. The copies are not told as such, so the line is taken for page furniture. Nothing in the output or its summary says so.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 56, on 2026-12-29. Each case was shown with made-up pages. None was seen on the samples.

In all but the last two, the copies share less than half the lines of either's body:
- **Printed lines that move from copy to copy,** as answers of different lengths push them down the page. Ticket 56's rule needs them at the same height.
- **Fewer than 3 printed lines of 8 characters or more** in the body.
- **Printed lines that are less than a third of the longer copy's body,** such as 3 printed lines beside 8 answers. Without this limit, a contract signed at the same place on every page kept its header everywhere.
- **Copies OCR misread so badly** that most lines are less than 0.9 alike (`_ALIKE`). This took about 1 letter in 8 misread, in different places on each copy; the worst page of `corpus/degraded` has a CER of 3.4%.
- **Two copies with one line left after removal,** such as two cards with a second line further in than the edge band: the page is not left bare, so the first line still goes.
- **Signed cards when OCR reads a stray mark on one of them,** such as "1ก" in a stain: that card is not left bare, so its lines count as another page's, and no card gets them back. Lost on `main` before ticket 56 too.

**What is known so far** (ticket 56)
- **Asking for 2 printed lines, not 3,** changed nothing on the samples. With 1, a row came back on one page of the 110-page contract.
- **A lower `_ALIKE` for copies** was decided against: pages that are no copies could be taken for some, and keep their header.
- **Another OCR model** was decided against for this: see ticket 15's comment of 2026-12-26.

**To decide at triage**
- Whether a real file shows any of this. Without one, more rules may cost more than they give.
- Whether printed lines in the same order, at any height, are enough to tell copies.
- Which stray rows a card may hold and still count as left bare.
