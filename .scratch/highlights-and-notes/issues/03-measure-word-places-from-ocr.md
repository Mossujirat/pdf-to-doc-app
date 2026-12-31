# 03: Measure how well PaddleOCR tells where Thai words lie

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** Numbers that settle how ticket 04 finds which words of a scanned line a highlight covers. The converter takes only the box of each piece of text from OCR today. PaddleOCR can also give word boxes (`return_word_box`), which has not been tried on Thai here. The other way is to estimate each word's place along the box from the widths of its characters. Users see no change from this ticket.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Both ways are measured on synthetic scans, where the true place of each word is known: Thai, English, numbers, and lines that mix them, at the corpus's scan qualities.
- [ ] The Comments give, for each way, how far off word edges are, and how often a highlight over known words would mark exactly those words, or one too many or too few.
- [ ] They give the time a page takes with and without word boxes, and whether the text read stays the same with them on.
- [ ] They say which way ticket 04 should use, and why. If the numbers do not settle it, the user is asked.
- [ ] The measuring script finishes in about a minute, or says why it needs longer. It is not committed, unless ticket 04 needs it.
- [ ] The local samples are not used here; ticket 07 checks them.
