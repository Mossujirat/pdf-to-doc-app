# 64: A scan with much text typed over it loses all its print

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** A scanned form with long typed answers is taken for a text page, so OCR never reads it. The outputs give the answers alone. The form's title, its labels and its conditions are all missing, and neither the outputs nor the summary says so.

**Blocked by:** none. The user chose to do it after ticket 62, and to deploy the two together.

**Status:** ready-for-agent

**Found by:** the grilling of ticket 62, on 2027-01-01, on made-up forms. The rule is older than that work.

**What is known so far**
- **The cause:** `_ink_needing_ocr` in `reading.py` takes a page for a text page in either of two cases:
  - Its text layer covers 5% of the page or more (`_OCR_MAX_TEXT_SHARE`). The rule is meant for a scan made searchable, whose text layer repeats the print.
  - Its text layer covers more of the body than the ink outside it does. Rows are measured by their whole boxes and ink by its pixels, so a few typed lines outweigh many printed ones.
- **When it happens,** on a form with a title, 2 to 16 lines of print and labels with or without dotted blanks. "Lost" means that all the print was missing:

| Answers | About 10 characters, 12 or 16 points | About 45 characters, 12 points | About 45 characters, 16 points |
| --- | --- | --- | --- |
| 2 | Read | Read | Read |
| 4 | Read | Read | Lost |
| 8 | Read | Lost | Lost |

- **A sparse page needs less.** On a page with one label and nothing else, one short answer was enough. Its scan came out as "[รูปภาพ]", so there the outputs do say that something is left out. A page of eight labels with eight short answers was taken for a text page too.
- **With images kept,** `_is_scan` asks the same question, so such a form is probably not kept as an image either. Not tried.

**To decide at triage**
- How to tell typed text beside print from a text layer that repeats the print, as on a searchable scan, where reading the page with OCR would only add misreads and time.
- What to do where the two cannot be told apart.
- Whether the what's-new page needs a known limitation, should a release go out before this is fixed.
- No local sample is known to show it.

## Comments

**2027-01-01, grilled with the user**

The numbers below come from made-up pages, unless they say otherwise. No code was changed.

What was found:
- **Print left uncovered tells the two kinds of page apart.** On a scan made searchable, the text layer lies over nearly all the print. On a form with typed answers, lines of print lie outside it.
- **The share of ink left is not enough.** It was 35% to 84% on the forms that lost their print, but 2% to 4% on pages with one to three labels and many typed lines, and 49% and 72% on searchable scans with a line or two of text beside signatures or a big stamp. Looking for lines of print did tell them apart.
- **`_is_scan` must change too.** With only `_kind` changed, the page went to OCR, but was taken for one that is not a scan. Its image was then hidden from the engine, and the print was still lost.
- **Read as scans with real PaddleOCR,** three forms gave all their print, each answer beside its label. A few words came out misread or marked as uncertain.
- **Scans with gaps in their hidden text lose print the same way.** With 3 of 8 lines missing from the hidden text, the outputs left those 3 out without a word. Read with OCR, all 8 came out, none twice, also with the hidden text 4 points too low. The one misread word was marked.
- **The four local samples** (159 pages) and the 45 PDF files of the corpus: no page read from its text layer today would change. None of the samples shows the fault, so the proof that it is mended rests on made-up files.

Decided by the user:
- **One line of print left uncovered is enough** to read the page with OCR. An unneeded reading costs seconds, and a missing one loses text without a word.
- **Scans with gaps in their hidden text are part of this ticket,** under the same rule.
- **Print in the top and bottom tenth of the page does not count,** so a letter typed on a page-size letterhead image stays a text page, as today, also with images kept. The cost accepted: where the only print left uncovered lies there, it is still lost.
- **The four local samples** may be used to check this ticket, on this machine, never by a sub-agent. Only numbers are kept, and the outputs are deleted afterwards.

What follows:
- The text layer still holds what it holds, and OCR adds what is missing, by the rules `_ocr_page` has already (`_without_typed`, `_reads_better`).
- With images kept, a form with much typed text is a kept page, like any other scan.
- No known limitation is needed, as tickets 62 and 64 go out in one release.

Hints for building:
- **The rule is added to today's,** and takes no page away from OCR.
- **The rule tried:**
  - An image covers at least a quarter of the body, and at least half of the text layer, by area, lies on it. So a picture beside the text of a Word page changes nothing.
  - On a render of 100 dpi, ink is what is more than 60 grey levels darker than the paper round it. Straight runs longer than 36 points are rules, and are left out, as are the edge bands (`EDGE_BAND`) and the text layer's rows with 2 points round them.
  - Four letter-like pieces of ink or more, 3 to 24 points tall and side by side, are a line of print.
- **It found no line** on searchable scans with their hidden text whole, grainy, or up to 6 points off; nor in signatures, a stamp, a chart or a photo on them. It found the one label above ten typed lines, and the one line that hidden text missed of twenty.

To check while building:
- Handwriting on a searchable scan, which may look like a line of print and add junk to the outputs. Not tried.
- Print taller than 24 points, sideways and upside-down scans, and a scan stored as several strips, each smaller than a quarter of the body. Not tried.
- A searchable scan with gaps, and a form with long typed answers, with real PaddleOCR; both join the corpus.
- The time the rule adds to a long file of text pages.
- The corpus and the four samples, before and after.
