# 07: The explanation page, the corpus and the final checks

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** Visitors can look up what the markings mean, the quality gate watches marks and notes, and the whole feature is checked in real Word and on real files.

**Blocked by:** 06, and converter-engine ticket 61

**Status:** done

- [x] The explanation page describes the markings in the DOCX and the Markdown, and says that a kept scan's notes come after it. Its sentence that a kept scan's image shows notes is put right: that is true only of text typed onto the page. The user approves the wording.
- [x] A synthetic document joins the corpus, with a text page and a scan, both with marks and notes. The harness scores it, and every other document scores as before.
- [x] Real Word opens a synthetic DOCX with green, yellow, underline and strikethrough on Thai text, notes in and out of tables, and a kept scan followed by its notes, with no blank page.
- [x] The checks pass: pytest, mypy, `pytest -m ocr`, `pytest -m slow`, the harness, and the checks in the Linux container.
- [x] **On the local samples, only after asking the user:**
  - the 8 highlights on the scanned supplement land on the right words, checked against the page images;
  - the text of all four files is the same as before;
  - the time per OCR page, before and after.

  They are converted on this machine, never by a sub-agent. Only numbers go in the Comments, and the outputs are deleted afterwards.
- [x] Tickets 20 and 36 of converter-engine are marked done. The known limitation on the what's-new page is left to the release, which points it to ticket 59.

## Comments

Built 2026-12-31 on `feat/marks-on-text-pages`.

- **The explanation page** has a row of its own for marks and notes, whose wording the user approved. It also says what still does not come out: highlights that are part of the page (ticket 59), and those in a DOCX source (ticket 60).
- **`corpus/synthetic/marks-and-notes`** holds a text page and a scan. Both score without an error. Read with the converter of `main`, each page lacks two notes and the gate fails, so the harness does watch this feature. The harness looks past the marks themselves, so two tests in `test_corpus.py` check that each lies on the right words.
- **Every other page of the corpus,** 80 of them, scores exactly as on `main`.

### The checks

All passed on 2026-12-31, on Windows and in the Linux image: mypy, the fast tests (1,323 on Windows; 1,315 in the image, which skips 9 that need the issue tracker), 55 tests with real PaddleOCR, the slow test, and the harness with its gate. In the image, so did the conversion of a mounted file and the one through the sandbox entry point. They are run again after ticket 61, which changes the converter.

### In real Word

A synthetic file of four pages (text, an OCR page with a word both highlighted and uncertain, a kept scan with notes, text) came to 5 Word pages: the kept scan's notes have one of their own, and none is blank. Green, yellow, underline and strikethrough show on the Thai text, and a table cell's note lies in its cell.

### On the local samples

Allowed by the user on 2026-12-31. Converted on this machine, and the outputs deleted afterwards.

- **The 8 highlights:** 7 lie on the right words, checked against the page images. The 8th lies on a line that is in neither output, before this feature or after: a scanned line is dropped when text typed on the page touches it. The summary says that a mark on that page lies over no text, as it should. The lost line is converter-engine ticket 61.
- **The text of three files,** of 5, 10 and 110 pages, is the same to the last character in both outputs.
- **The scanned supplement:** 31 of its 34 pages are the same. The 3 pages with highlights are read a little differently, since OCR now sees them without the highlights:
  - Better: 5 missing spaces and 2 misread characters came right, and a line of small print that was junk is read.
  - Worse: 3 spaces are now missing, one digit is misread, one list number is not read, and one table cell is empty. OCR read that cell surely; it is lost to ticket 61's rule, as its box now lies a point closer to typed text.
- **Time per OCR page,** the median of 6 scanned pages, each version run by itself: 7.46 and 7.63 s before, 7.35 s after. A first run after took 9.28 s, while another program was running.

### Still open

- **Replies hidden by the file** (ticket 05): whether Acrobat writes the replies it shows with the Hidden flag needs a file saved by Acrobat, and there was none.

### After ticket 61, on 2027-01-01

- **All 8 highlights on the scanned supplement land.** The eighth was checked against the page's image, and no mark lies over no text any more. The other 7 are as they were. The emptied table cell is filled again.
- **The text of the other files** is the same, but for one line in the 5-page file and one in the 110-page file, which typed text had taken with it.
- **The checks were run again** on the final code; ticket 61 has the details.
- **Tickets 20 and 36 stay open until the release,** though their work is built. A known limitation may point only to open tickets, and its new wording, which the user approves, belongs to the release.

**2027-01-01, with the release:** tickets 20 and 36 are marked done, and the known limitation now points to tickets 59 and 60.
