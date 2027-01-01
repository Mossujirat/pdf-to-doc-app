# 65: An answer typed near the edge of two pages is lost as page furniture

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** When the same answer is typed near the top or bottom edge of two scans, beside labels that differ, it is taken for a stamp and left out of both. "ชื่อผู้รับทุน สมชาย ใจดี" on one page and "ผู้ลงนาม สมชาย ใจดี" on another come out as the labels alone, and neither the outputs nor the summary says so.

**Blocked by:** none

**Status:** needs-triage

**Found by:** the review of pull request #50 (ticket 62), on 2027-01-01, on made-up forms.

**What is known so far**
- **The cause:** text from the text layer that repeats in the edge band of two pages is page furniture (`_furniture_rows` in `layout.py`). Ticket 62 looks at typed text on its own beside the print on its line, as the user decided for a date with "เอกสารปกปิด" beside it. An answer and a stamp look the same there.
- **It is mostly older than ticket 62.** Of five forms tried, the old code lost the answer on four: at the top and at the foot of the page, at 16 points, level with the label and 6 points above it. At 12 points and level with the label, the old code took the two for one row and kept them; ticket 62 loses the answer there too.
- **Typed text between two pieces of print stays,** and so does text typed beside print that is furniture itself, when it differs from page to page.
- **The what's-new page warns of it** since the release of 2 January 2027, in its first known limitation. The release that fixes this ticket takes the warning out.

**To decide at triage**
- How to tell an answer from a stamp. Some ways, none of them tried: the print beside it reads as a label; it repeats on more than two pages, or at about the same place; it lies close to the print.
- No local sample is known to show it.
