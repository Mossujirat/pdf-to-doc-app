# 48: Page furniture still left on scans after ticket 44

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Tickets 22 and 44 remove most headers, footers and page numbers on OCR pages. Some still come out as lines of the body:
- **Furniture OCR garbles,** less than 0.9 alike from page to page (`_ALIKE` in `layout.py`), or read as one row on some pages and two on others.
- **Page numbers at different heights on only 2 pages in a row,** too few for ticket 44's rule.
- **Page numbers OCR misreads,** such as a digit read as a letter, which no longer follow the pages.

They waste AI tokens, and a line left at the top of a page can join the paragraph that runs on from the page before.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 44, on 2026-11-28. Its comment of that day holds the measurements and what was decided against.

**Seen on:** the samples in `docs/example_pdf/`, on this machine, numbers only (2026-11-28):
- **The 110-page contract:**
  - a company certificate's footer, read garbled, in about 13 rows over its 7 pages;
  - the page numbers of an order on 2 pages in a row;
  - its page number on the page before them, read as a letter.
- **The 34-page supplement:**
  - its issuer's letterhead where OCR read it as one row with the line beside it;
  - a short logo word under `_ALIKE_LENGTH`;
  - a logo's word on its price schedule, set larger than the letterhead it says, beyond ticket 44's size check (`_SAME_ROW_SIZE`).
- **A title close in size to a header that says the same** is still taken for it by ticket 44's rule a: one less than about a quarter larger. None was seen on the samples.

**Left as they are, by ticket 44's decisions**
- **Furniture on one page only stays,** such as a cover's contract number or a form name printed once. Nothing tells it from content.
- **`_ALIKE` stays 0.9.** At 0.8 everywhere, a certificate's list heading, which is content, went on 2 pages. At 0.8 at the bottom only, nothing but the certificate's footer went, 4 rows, but 4 samples cannot show that body lines a word apart at a page's foot are safe.

**To decide at triage**
- Whether a garbled footer can be matched by more than its text, such as its place and size on pages in a row, without taking a repeated heading for furniture.
- Whether this is worth more rules at all: what is left is a few rows in one certificate and one order.
