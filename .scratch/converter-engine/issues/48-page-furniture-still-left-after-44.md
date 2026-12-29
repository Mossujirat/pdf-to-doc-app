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

**Risks ticket 44 left, from PR #33's review (2026-11-28)**
- **Rule d can take lone numbers that are content.** A row near an edge that is only a number, with numbers following the pages on 3 OCR pages in a row, goes at any height within the reach. A clause or figure number on a row of its own could match by chance.
  - It has no type-size check, unlike rule a. Page numbers and such numbers are often set alike, so a size check would help little.
  - Thai contracts mostly write a clause as "ข้อ 5", which is not a lone number. None was seen on the samples.
  - The user accepted it at ticket 44's grilling, with 3 pages in a row, not 2.
- **Rule a's size share, 0.2, rests on 2 samples.** A title near that share of a header's size may go one way or the other, as OCR reads its boxes' height.

**Left as they are, by ticket 44's decisions**
- **Furniture on one page only stays,** such as a cover's contract number or a form name printed once. Nothing tells it from content.
- **`_ALIKE` stays 0.9.** At 0.8 everywhere, a certificate's list heading, which is content, went on 2 pages. At 0.8 at the bottom only, nothing but the certificate's footer went, 4 rows, but 4 samples cannot show that body lines a word apart at a page's foot are safe.

**To decide at triage**
- Whether a garbled footer can be matched by more than its text, such as its place and size on pages in a row, without taking a repeated heading for furniture.
- Whether this is worth more rules at all: what is left is a few rows in one certificate and one order.

## Comments

**2026-12-26, put off by the user**

- **Put off, and left open:** the next deploy no longer waits for this ticket, as the user had chosen on 2026-11-28. Nothing here has been built. The status stays `needs-triage`.
- **Why:** the user puts the file's content first. What is left is mostly extra text, not lost text, and the looser match tried for ticket 44 lost content on 2 pages.
- **The known limitation** on page furniture points here from the next release, with its wording kept.
- **Take it up again** when a real file shows leftover furniture getting in the way of reading.

**2026-12-29, what ticket 55 leaves**

Ticket 55 keeps a row that repeats only on copies of one page. Its second review on PR #39 found pages taken for copies that are none, each shown by a reproduction with made-up pages. None was seen on the samples.
- **A table with few rows a page and values that repeat,** such as scores from 1 to 5: with 3 to 5 rows a page, the header and footer stay on every page; with 10 they go. Leaving short cells out of the comparison removes them, but then a form in a table with short labels, such as "ชื่อ" and "วันที่", loses its title. Content comes first, so it was left.
- **A long table with two rows of column headings** whose last page has one row of data: the header and footer stay on that page.
- **A narrow strip down the whole page,** such as a binding's shadow, should the layout model take it for a picture: it gets a placeholder on every page, as a picture in a scan taller than 20% of the page is no furniture, however narrow.

The known limitation's wording changed in the release of 29 December: it covers text pages and the header of a form filled in several times in one file as well.

**2026-12-29, after ticket 56**

- **The table with two rows of column headings stays here.** Ticket 56 had a rule for it, dropped in the review of PR #41: headings two rows deep cannot be told from a form with a label merged down its side, which then lost its title.
- **The other two stay here as well,** by the user's decision: the table with few rows a page, as its fix would lose the titles of some forms, and the narrow strip, which only adds a placeholder.
- **New here:** pages keep their header and footer when at least 3 lines of 8 characters or more, each said once a page, lie at the same height on both, at 3 heights or more, and are a third of the longer body. Ticket 56 takes such pages for copies of one form. It can happen to short pages with three rows to sign on at the same place, above the bottom 20%, and to tables with few rows. Shown with made-up pages; none was seen on the samples.
- **Possible, not reproduced:** a long table on scans that holds little but a repeated label and amounts OCR is unsure of. Ticket 56 leaves what OCR is unsure of out of the comparison, so little is left to tell its pages apart.
