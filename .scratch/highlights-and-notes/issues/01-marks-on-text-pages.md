# 01: Marks on text pages show in both outputs

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** Someone highlights, underlines or strikes out text in a PDF program, on a page whose text comes from its text layer. The DOCX and the Markdown show each mark on the same text, in paragraphs, headings and list items. The summary says how many marks there are, what the markings mean, and whether a mark lies over no text in the output. The web's results page notes the same counts beside each page.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

Marks
- [ ] Highlight, Underline, Squiggly (as an underline) and StrikeOut annotations count, and so does an Ink annotation whose intent is `InkHighlight`.
- [ ] Ordinary pen strokes, circles and filled rectangles mark nothing, and neither do hidden annotations.
- [ ] In the DOCX, highlights are bright green, and underline and strikethrough are Word's own. In the Markdown they are `==…==`, `<u>…</u>` and `~~…~~`.
- [ ] A mark over part of a line covers just its characters. A Thai vowel or tone mark goes with its consonant, and spaces at the ends are left out.
- [ ] A mark over several lines or paragraphs shows on all of them, and still counts as one.
- [ ] Two kinds on the same text both show. In Markdown the markings always nest, also where they overlap in part.
- [ ] A highlighter stroke that slants marks the line it was drawn over, and one that grazes the next line does not mark that line.

Summary and plumbing
- [ ] The headline counts each kind with its pages, explains the markings in the outputs themselves, and reports marks over no text, such as one over a picture or over page furniture that was left out.
- [ ] The sandbox sends the new counts only when they are not zero. The web app takes them only as whole numbers of zero or more.
- [ ] The results page notes the counts. Only a mark over no text tags the page to check.
- [ ] The quality harness reads the visible text without `==` and `~~` where they wrap text.

Nothing else changes
- [ ] The same document with and without marks gives the same text once the markings are taken out.
- [ ] A file without marks gives the same outputs and summary as before, and every existing test passes unchanged.
- [ ] Until tickets 02 and 04, marks in tables and on OCR pages are neither shown nor reported as lying over no text.
