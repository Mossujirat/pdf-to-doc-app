# 64: A scan with much text typed over it loses all its print

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** A scanned form with long typed answers is taken for a text page, so OCR never reads it. The outputs give the answers alone. The form's title, its labels and its conditions are all missing, and neither the outputs nor the summary says so.

**Blocked by:** none. The user chose to do it after ticket 62, and to deploy the two together.

**Status:** needs-triage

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
