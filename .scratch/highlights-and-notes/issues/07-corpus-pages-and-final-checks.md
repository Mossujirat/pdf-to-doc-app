# 07: The explanation page, the corpus and the final checks

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** Visitors can look up what the markings mean, the quality gate watches marks and notes, and the whole feature is checked in real Word and on real files.

**Blocked by:** 06

**Status:** ready-for-agent

- [ ] The explanation page describes the markings in the DOCX and the Markdown, and says that a kept scan's notes come after it. Its sentence that a kept scan's image shows notes is put right: that is true only of text typed onto the page. The user approves the wording.
- [ ] A synthetic document joins the corpus, with a text page and a scan, both with marks and notes. The harness scores it, and every other document scores as before.
- [ ] Real Word opens a synthetic DOCX with green, yellow, underline and strikethrough on Thai text, notes in and out of tables, and a kept scan followed by its notes, with no blank page.
- [ ] The checks pass: pytest, mypy, `pytest -m ocr`, `pytest -m slow`, the harness, and the checks in the Linux container.
- [ ] **On the local samples, only after asking the user:**
  - the 8 highlights on the scanned supplement land on the right words, checked against the page images;
  - the text of all four files is the same as before;
  - the time per OCR page, before and after.

  They are converted on this machine, never by a sub-agent. Only numbers go in the Comments, and the outputs are deleted afterwards.
- [ ] Tickets 20 and 36 of converter-engine are marked done. The known limitation on the what's-new page is left to the release, which points it to ticket 59.
