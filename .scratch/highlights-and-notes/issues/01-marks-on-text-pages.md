# 01: Marks on text pages show in both outputs

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** Someone highlights, underlines or strikes out text in a PDF program, on a page whose text comes from its text layer. The DOCX and the Markdown show each mark on the same text, in paragraphs, headings and list items. The summary says how many marks there are, what the markings mean, and whether a mark lies over no text in the output. The web's results page notes the same counts beside each page.

**Blocked by:** None (can start immediately)

**Status:** done

Marks
- [x] Highlight, Underline, Squiggly (as an underline) and StrikeOut annotations count, and so does an Ink annotation whose intent is `InkHighlight`.
- [x] Ordinary pen strokes, circles and filled rectangles mark nothing, and neither do hidden annotations.
- [x] In the DOCX, highlights are bright green, and underline and strikethrough are Word's own. In the Markdown they are `==…==`, `<u>…</u>` and `~~…~~`.
- [x] A mark over part of a line covers just its characters. A Thai vowel or tone mark goes with its consonant, and spaces at the ends are left out.
- [x] A mark over several lines or paragraphs shows on all of them, and still counts as one.
- [x] Two kinds on the same text both show. In Markdown the markings always nest, also where they overlap in part.
- [x] A highlighter stroke that slants marks the line it was drawn over, and one that grazes the next line does not mark that line.

Summary and plumbing
- [x] The headline counts each kind with its pages, explains the markings in the outputs themselves, and reports marks over no text, such as one over a picture or over page furniture that was left out.
- [x] The sandbox sends the new counts only when they are not zero. The web app takes them only as whole numbers of zero or more.
- [x] The results page notes the counts. Only a mark over no text tags the page to check.
- [x] The quality harness reads the visible text without `==` and `~~` where they wrap text.

Nothing else changes
- [x] The same document with and without marks gives the same text once the markings are taken out.
- [x] A file without marks gives the same outputs and summary as before, and every existing test passes unchanged.
- [x] Until tickets 02 and 04, marks in tables and on OCR pages are neither shown nor reported as lying over no text.

## Comments

Built 2026-12-31 on `feat/marks-on-text-pages`.

- **When a mark covers a character:** when it covers half of the letter's height or more, taken as 0.6 of the font size up from the baseline, at the character's middle. Set on synthetic pages; the check on the samples' 8 highlights comes with ticket 04, as they lie on scans.
- **Marks are hidden while a page is read.** Their lines and colour are among what the page draws, so a highlighter stroke over a short page made it an OCR page, and marks drawn as boxes could make a table of the text under them.
- **For ticket 02:**
  - `text_rows` leaves marks that lie in a table's box out of `PageRows.marks`, so that they are not reported as lying over no text.
  - The harness's `_tables` does not take `==` and `~~` out of cells yet.
- **Order of the markings in Markdown:** underline outside highlight outside strikeout. A viewer following CommonMark opens no `~~` between a letter and a `<`, and Thai has no space there. For the same reason, ticket 04 has to settle where `<mark>` goes: it is innermost now, so a struck-out word that is also uncertain would read `~~<mark>…`.
- **For tickets 04 and 06:** `read_pdf` drops the marks of every page that is not a text page.
