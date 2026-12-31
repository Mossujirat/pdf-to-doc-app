# 04: Marks on pages read with OCR

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** A highlight, underline or strikeout laid over a scan shows on the words that OCR read there, in both outputs, as on a text page. It covers whole words, not the whole line. A word that is also uncertain keeps its warning.

**Blocked by:** 02, 03

**Status:** ready-for-agent

- [ ] A mark over part of a scanned line covers the words it lies on, rounded outwards to whole words, found the way ticket 03 settled.
- [ ] If the OCR engine gives word places, they are an optional part of what the existing OCR interface returns, and an engine without them still works.
- [ ] A word both highlighted and uncertain is yellow in the DOCX, with the rest of the passage green. The Markdown shows both markings, nested.
- [ ] Marks show in the cells of a scanned table, and in the printed rows of an incomplete table.
- [ ] Marks show on every kind of OCR page: a scan, a page drawn as shapes, and a page whose text layer cannot be trusted; and on pages turned, sideways or upside down.
- [ ] Text from the text layer on an OCR page, such as text typed over a scan, is marked by character, as on a text page.
- [ ] A mark where OCR read nothing is reported in the summary with its page.
- [ ] The count of uncertain text is the same with and without marks.
- [ ] With real PaddleOCR (`pytest -m ocr`), a highlight over part of a Thai line marks the right words.
- [ ] The time per OCR page is given in the Comments, before and after.
