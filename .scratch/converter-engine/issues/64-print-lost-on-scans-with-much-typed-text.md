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

**2027-01-01, built**

On `fix/print-lost-under-typed-text`. The ticket stays `ready-for-agent` until the release that takes it and ticket 62 out.

How it works:
- **`_leaves_print_out` in `reading.py`** asks whether a picture of a page lies behind the text layer and shows print that the layer leaves out. `_kind` reads such a page with OCR, and `_is_scan` counts it as a scan, so its image is read, or kept with images kept.
- **`print_left_out.py` looks for the print,** by the rule in the hints, with these changes:
  - Three letter-like pieces side by side are enough, and they may be 48 points tall. With four pieces and 24 points, "เพศ", "อายุ" and a title of 48 points were lost.
  - Two letters are enough where a mark lies over or under one of them, as in "ชื่อ".
  - Print is looked for down the page too, for sideways labels.
  - All the page's images count as one picture, for scans stored in strips.
  - Print that only the wide spaces within a typed row lie on counts as left out.

What was to be checked:
- **Handwriting on a searchable scan:** letters written apart count as print, so the page is read with OCR, as any scan with handwriting is. Joined-up writing does not count. Tried with drawn strokes only, and not with real handwriting.
- **Large print, sideways and upside-down scans, and strips** are all found.
- **Real PaddleOCR:** `print-left-out-scans` is new in the corpus, a form with long answers and a searchable scan whose hidden text misses two of seven clauses. Every line came out, with a CER of 0.3% on each page. The old code read both pages from the text layer, and lost the print it leaves out.
- **Time:** under 1 ms on a plain text page, and about 40 to 60 ms on a page with an image behind its text.
- **The four local samples and the corpus:** no page is read another way than before, but for the new file's.

Left as they are:
- **A page whose only print is two letters without a mark,** such as "No" or "ID", or a word like "ที่" or "ปี", still loses it.
- **Some signatures and stamps count as print:** of those tried, a signature 90 points square, a stamp of 40 points and a squashed one. Such a searchable scan is read with OCR, which costs time and not text.

**2027-01-01, reviewed**

The review against this ticket found that "ชื่อ" alone was lost, and print under the wide spaces of typed text. Both are fixed, with tests. The review of the code's standards found no breach; it led to less repeated code, and to clearer names and comments. On the way, the page's render was given the limit that others have, so that a huge page cannot fill the memory.

On the final code, on Windows: mypy, the fast tests, 58 tests with real PaddleOCR, the slow test and the corpus gate passed, and the samples and the corpus came out as listed above. The checks in the Linux image are left to CI. Nothing of the local samples was kept but these numbers.

**2027-01-01, after the reviews of pull request #51**

Three faults were found, each new with this work and seen on made-up pages before it was fixed:
- **A page drawn as shapes, with a picture of words in it,** such as a screenshot, was taken for a scan. With images kept, it came out as an image without its text. A page without a text layer now leaves nothing out, and is read as it was before.
- **Small boxes drawn on a slide over its background image** counted as print, so the slide was read with OCR, or became an image with images kept. Small shapes that the page draws itself no longer count.
- **Thousands of scattered specks** could take 1.9 seconds to look through. It now takes 0.1 seconds on the same page.

Left as it is: a background image with a dark, strong pattern behind the text still counts as print, so such a slide is read with OCR, or becomes an image with images kept. A plain or shaded background does not.

Every check listed above was run again on this code and passed, and no page of the samples is read another way than before this ticket.
