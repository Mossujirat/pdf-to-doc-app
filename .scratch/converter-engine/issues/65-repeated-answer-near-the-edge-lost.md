# 65: An answer typed near the edge of two pages is lost as page furniture

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** When the same answer is typed near the top or bottom edge of two scans, beside labels that differ, it is taken for a stamp and left out of both. "ชื่อผู้รับทุน สมชาย ใจดี" on one page and "ผู้ลงนาม สมชาย ใจดี" on another come out as the labels alone, and neither the outputs nor the summary says so.

**Blocked by:** none

**Status:** ready-for-agent

**Found by:** the review of pull request #50 (ticket 62), on 2027-01-01, on made-up forms.

**What is known so far**
- **The cause:** text from the text layer that repeats in the edge band of two pages is page furniture (`_furniture_rows` in `layout.py`). Ticket 62 looks at typed text on its own beside the print on its line, as the user decided for a date with "เอกสารปกปิด" beside it. An answer and a stamp look the same there.
- **It is mostly older than ticket 62.** Of five forms tried, the old code lost the answer on four: at the top and at the foot of the page, at 16 points, level with the label and 6 points above it. At 12 points and level with the label, the old code took the two for one row and kept them; ticket 62 loses the answer there too.
- **Typed text between two pieces of print stays,** and so does text typed beside print that is furniture itself, when it differs from page to page.
- **The what's-new page warns of it** since the release of 2 January 2027, in its first known limitation. The release that fixes this ticket takes the warning out.

**To decide at triage**
- How to tell an answer from a stamp. Some ways, none of them tried: the print beside it reads as a label; it repeats on more than two pages, or at about the same place; it lies close to the print.
- No local sample is known to show it.

## Comments

**2027-01-02, grilled with the user**

The outputs below come from made-up forms, converted with the tests' engine. No code was changed.

What was found:
- **The fault is as described,** at the top and at the foot of the page, and on three pages as on two.
- **Answers are lost in two more ways,** and the user chose to mend them in this ticket:
  - The label and the answer are the same on two different forms, such as "วันที่ 5 มกราคม 2570". The whole line is lost.
  - The answer has no print on its line, such as "( สมชาย ใจดี )" under a signing line.
- **One form filled in twice is right already.** Its pages are copies of one page, and keep their answers.
- **Real stamps move a little.** In one local sample, two texts stamped on 87 scans lie at the same place across the page on all of them. One also keeps its height, and the other moves by up to 6.8 points.

Decided by the user: typed text on a scan is told from a stamp by its place. It is page furniture, and removed, as follows:

| Where the typed text is | Removed when |
| --- | --- |
| Beside print that is not furniture, such as labels that differ | It is in the same place on three pages or more |
| Beside print that is furniture, such as a letterhead or a repeated label | It is in the same place on two pages or more; or the print lies at one height on three pages or more, with the same text beside it |
| Alone on its line | It is in the same place on two pages or more |

Costs accepted:
- **Stamps placed by hand** at a different place on each page stay, unless they are beside a letterhead as in the table.
- **A stamp on only two pages,** beside print that differs, such as dates, stays.
- **An answer in the same place** on as many pages as the table says is still lost, on forms that are not copies of one page.

What does not change: page numbers, furniture that is print alone, text pages, and copies of one page.

Three pages were tried for every row of the table too. That left the typed header in scans of two pages, and failed 7 tests or more.

Hints for building:
- **The rule was tried around `_furniture_rows`,** giving back typed rows it had found, and the print beside them. Only typed rows (no `pieces`) on pages that are not text pages were looked at, and no page counters. Pages count as `_enough_non_copies` counts them.
- **"The same place"** was tried as 6 points across the page, and `_SAME_HEIGHT` of its height between middles.
- **Once a letterhead and its stamp** are found on three pages at one height, they go from a page where they lie lower too. Without that, `test_a_header_read_in_boxes_of_two_heights_around_typed_text_is_as_tall_as_their_median` fails.
- **Sideways pages are still to be built.** `test_a_header_stamped_over_scans_is_removed_from_a_sideways_page_too` failed both ways, as the stamp stayed. The likely cause, not confirmed: rows of such a page are placed on the page turned to be read, so places must be compared on the page as shown.
- **The other tests** on OCR furniture, OCR pages, OCR tables, kept images, notes and typed text passed with two pages for the second and third rows. They were run with the same text on three pages beside furniture print at any height. The limit to print at one height was tried on made-up forms only.

To check while building:
- Every row of the table, at the top and at the foot, on two, three and four pages.
- Kept pages and scans with hidden text, whose headers may lie a little differently on each page.
- Pages of different sizes, and sideways and upside-down scans.
- Made-up forms at random, old code against new: nothing is lost that was kept.
- The corpus and the four local samples, before and after. The user allowed the samples for this ticket, on this machine, never by a sub-agent. Only numbers are kept, and the outputs are deleted afterwards.

The release that takes this out drops typed answers from the what's-new page's first known limitation. The warning about text near the edge stays, for the other tickets behind it.

**2027-01-02, built**

On `fix/repeated-answers-near-the-edge`. The ticket stays `ready-for-agent` until the release, as a known limitation on the what's-new page points to it, and a test lets one point only to open tickets.

How it works:
- **`_typed_answers` in `layout.py` applies the table above.** It finds the typed text that its place tells from a stamp, and `_with_their_lines` leaves that out of the furniture, with the print beside it.
- **"The same place"** is within 1.5% of the page's width and of its height, on the page as shown (`Row.shown_at`, and `PageRows.turn`, which says how far a page was turned to be read). On pages of other sizes, the same distance from an edge counts, and so does the same share of the page.
- **The letterhead rule** looks at the upper and the lower half of the page apart, so a stamp beside a footer says nothing of a label at the head.

What was added to the decisions:
- **Hidden text is print.** What a searchable scan hides is matched as before this ticket, wherever it lies (`Row.hidden`), as its headers lie a little differently on each scan.
- **Typed page numbers** are removed wherever they lie, as before.
- **A page with nothing but lines near its edges** still gets them back. A typed answer that stays does not make it count as a page with content. Without this, other lines of such a page were lost.

Checked:
- **Every row of the table** has tests, at the top and at the foot, on two, three and four pages where the row allows.
- **900 made-up forms at random,** old code against new, 300 of them on the final code: no text was lost.
- **The four local samples,** read with PaddleOCR and also with images kept: the same output in all of them. So were the 46 PDF files of the synthetic and degraded corpora, both ways.
- **Time:** on a file of 400 pages with a value typed 20 times on each, no longer than before, after the reviews of pull request #53. A file holds 150 pages at most.

The corpus has no new file: real OCR has no part in the rule, which looks at the text layer alone.

**2027-01-02, reviewed**

The review against this ticket found three faults, each fixed with tests:
- A stamp the same distance from the corner stayed on a landscape page and a sideways one.
- Headers in the hidden text of searchable scans stayed where they moved a little.
- Only one print per page was remembered for each typed text, so a stamp beside both a letterhead and a footer kept the letterhead in the outputs.

The review of the code's standards found no breach. It led to the place rule standing on its own, to clearer names, and to docstrings brought up to date. `GLOSSARY.md` now names the letterhead too.

Nothing of the local samples was kept but these numbers.

**2027-01-02, after the reviews of pull request #53**

Two faults were found, each confirmed on made-up pages and fixed with tests:
- **On sideways scans, an answer typed to read with the print** was looked at where it lies on the turned image, which lost the line it is on. So answers on other lines counted as one place, and were lost, as they were before this ticket. Each row of the text layer now remembers where it lies on the page as shown.
- **A value typed many times on every page,** such as "ใช่" 20 times on each of 100 pages, took 7 seconds to look through. Only rows that may be furniture are looked at now, and it takes as long as before this ticket.

One finding was not changed. Hidden print and typed text that are one row of the text layer are told as one kind. That was seen only where they touch, or nearly, in 9 of 108 distances tried, and telling their stretches apart would not help there, as such a row has none. Where the hidden part is the longer one, the line is matched as before this ticket.

Checked again on this code: 250 made-up forms at random, sideways scans among them, lost no text. The 46 PDF files of the corpora came out the same as with the old rule, both ways. The local samples were not read again.
