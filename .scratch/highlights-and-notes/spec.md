# Highlights and notes from PDF programs

**Status:** ready-for-agent

**Covers:** converter-engine tickets 20 (text pages) and 36 (scans read with OCR), decided with the user on 2026-12-31. *Marked passage*, *note* and the other terms are used as `GLOSSARY.md` defines them.

## Problem Statement

People mark up a PDF before passing it on. They highlight the clause that matters, underline an amount, strike out a sentence they do not accept, or attach a note asking for a change.

When the next person converts that PDF, the text comes out but the marks do not. The DOCX and the Markdown never say which passages someone marked, and the text of the notes is gone. A struck-out sentence reads like any other, so an AI chat takes it as part of the agreement. Nothing in the output says that anything was left out.

Only typed text put straight onto the page comes out today, as ordinary text. With images kept, a scan's image shows its marks, but its notes are only icons there.

## Solution

Both outputs show each marked passage on the same text, and give the text of each note:

| In the PDF | DOCX | Markdown |
| --- | --- | --- |
| highlight, of any colour | bright green highlight | `==text==` |
| underline | underline | `<u>text</u>` |
| strikeout | strikethrough | `~~text~~` |
| note | `[โน้ต: …]`, a paragraph of its own | `[โน้ต: …]`, a paragraph of its own |

Yellow in the DOCX and `<mark>` in the Markdown still mean uncertain text, and nothing else.

For example, a clause with a highlight and a comment on it comes out in Markdown as:

```
ผู้รับจ้างต้อง ==ส่งงานภายในเจ็ดวัน== นับจากวันลงนาม

[โน้ต: ขอเพิ่มเป็นสิบห้าวันได้ไหม]
```

It works on text pages and on OCR pages. The summary at the top says how many marks and notes there are, what the markings mean, and whether any mark lies over no text in the output.

The text itself does not change, and a file without marks or notes converts exactly as before.

## User Stories

Marked passages
1. As a document user, I want highlighted text to be highlighted in the DOCX, so that I see what someone pointed out.
2. As a document user, I want those highlights in green, so that I do not take them for uncertain text.
3. As a document user, I want highlights of every colour to come out the same way, so that I have one colour to learn.
4. As a document user, I want highlighted text marked in the Markdown, so that an AI chat knows which passages someone marked.
5. As an AI chat reading the Markdown, I want highlights and uncertain text marked differently, so that I do not mistake one for the other.
6. As a document user, I want struck-out text shown as struck out, so that nobody reads it as still agreed.
7. As a document user, I want struck-out text kept in the output, so that I can see what was crossed out.
8. As a document user, I want underlined passages underlined in both outputs, so that this mark is not lost either.
9. As a document user, I want highlighter strokes drawn by hand in a PDF program to count as highlights, so that it does not matter which tool was used.
10. As a document user, I want only the marked words shown as marked on a text page, so that the mark is exact.
11. As a document user, I want a mark that runs over several lines or paragraphs shown on all of them, so that the passage is whole.
12. As a document user, I want marks shown in headings, list items and table cells, so that no kind of text loses them.
13. As a document user, I want text that is both highlighted and struck out to show both, so that neither is lost.
14. As a document user, I want marks on sideways text and rotated pages to land on the right words, so that I can trust them.

Scans and other OCR pages
15. As a document user, I want highlights laid over a scan shown on the text that OCR read, so that scanned contracts keep them too.
16. As a document user, I want a highlight over part of a scanned line to cover whole words there, not the whole line, so that it points at the right place.
17. As a document user, I want a word that is both highlighted and uncertain to stay yellow in the DOCX, so that I still check it.
18. As a document user, I want such a word to carry both markings in the Markdown, so that nothing is lost there.
19. As a document user, I want marks on pages whose text layer cannot be trusted, so that reading them with OCR does not drop the marks.

Notes
20. As a document user, I want the text of a sticky note in both outputs, so that I read what the reviewer wrote.
21. As a document user, I want a comment on a highlight in both outputs, so that I know why the passage was marked.
22. As a document user, I want a note right after the paragraph it is beside, so that I know what it is about.
23. As a document user, I want notes never to break into a sentence, so that the text still reads as the original does.
24. As a document user, I want each note labelled as a note, so that I do not take it for the document's own text.
25. As a document user, I want a note beside a table's cell at the end of that cell, so that I know which cell it is about.
26. As a document user, I want replies to a note given too, in order, so that I can follow the exchange.
27. As a document user, I want the DOCX to hold notes as text, not as Word comments, so that an AI chat given the DOCX sees them.
28. As the sender of a file, I want note authors and dates left out, so that account names I did not notice are not passed on.
29. As a document user, I want text typed onto the page, such as a date on a form, to stay in its place without a label, so that filled-in forms still read as forms.
30. As a document user, I want a comment that only repeats the passage it marks left out, so that I do not read the same text twice.

Kept images
31. As a document user keeping scans as images, I want a scan's notes after its image in the DOCX, so that I can read what the image shows only as an icon.
32. As a document user keeping scans as images, I want no extra page where a scan has no notes, so that the DOCX keeps the original's pages.
33. As a document user keeping scans as images, I want a scan's notes after its placeholder in the Markdown, so that the AI gets them too.

Summary and warnings
34. As a document user, I want the summary to count highlights, underlines, strikeouts and notes, with their pages, so that I can check that all are there.
35. As a document user, I want the summary to say how each is marked, so that I and the AI read the markings right.
36. As a document user, I want to be told of a mark that lies over no text in the output, with its page, so that I can look at the original.
37. As a document user, I want the summary of a file without marks or notes to stay as it is, so that it is not longer for nothing.
38. As a web visitor, I want the results page to say which pages have marks and notes, so that I know before I open the files.
39. As a web visitor, I want the explanation page to describe the markings, so that I can look up what they mean.
40. As a command-line user, I want the last line to give the same counts, so that I see them without opening the output.

Safety and quality
41. As a document user, I want marks and notes that the file hides left out, so that the output shows what a reader of the PDF sees.
42. As a visitor, I want the text of notes treated like the rest of my document, never logged or put in the counters, so that my file stays private.
43. As the operator, I want the web app to accept only counts of marks and notes from the sandbox, so that a sandbox cannot pass document text through the summary.
44. As a developer, I want the quality harness to look past the new markings, so that marks do not count as broken text.
45. As a developer, I want a synthetic document with marks and notes in the corpus, so that the gate watches this feature.
46. As a document user, I want the converted text to be the same with and without marks, so that this feature cannot break text.

## Implementation Decisions

### What counts

- **Marks:** the PDF annotation types Highlight, Underline, Squiggly (as an underline) and StrikeOut, and an Ink annotation whose intent is `InkHighlight`. All 8 highlights in the local samples are of that last kind. The file says what each is, so colour and width are never used to guess.
- **Not marks:** other Ink, shapes such as rectangles and circles, lines, arrows and stamps. A yellow filled rectangle is a shape, so it does not count.
- **Notes:** the written comment of a sticky note, of a mark, or of any other mark-up annotation, such as a circle, a pen line or an inserted-text caret. The shape is not shown, but what was written with it is.
- **Not notes:**
  - typed text (FreeText), whose text is on the page and already comes out;
  - links, form fields and pop-up windows;
  - a reply that only records a review state, such as "Accepted", whose text a program writes and often holds an account name;
  - an empty comment;
  - a comment that says only what its passage says, spaces aside: some programs copy the marked text into the comment.
- **Hidden** annotations, by the Hidden or NoView flag, give neither marks nor notes.
- **Author, date, subject and colour** are not read into the document model.

### Reading marks and notes

- **One reader for every PDF page,** whatever its kind, takes the annotations from the PDF and gives marks and notes placed on the page as shown, rotation applied. The rest of the converter does not see PDF annotations.
- **Marks do not depend on the text layer,** so a page whose text layer cannot be trusted keeps its marks and notes.
- **Where a mark lies:**
  - A text mark has one quadrilateral per line, and each is used by itself, not the box around them all.
  - A highlighter stroke is its path at its width. Its bounding box is not used, since a stroke may wander or cover several lines.
- **A mark covers text when it covers enough of the text's height,** so that one that only grazes the next line does not mark it. For an underline, which some programs draw at the foot of the line, the quadrilateral is what counts. The share is set on synthetic pages and checked on the samples' 8 highlights.

### Placing marks on text

- **Text pages:** by character, whose places the text layer gives. A Thai vowel or tone mark goes with the consonant it belongs to. Spaces at the ends of a marked stretch are left out.
- **OCR pages:** by whole words, rounded outwards. Words are found as the uncertain text rules find them.
  - The converter now takes from OCR only the box of each piece of text. **Measure first** whether PaddleOCR's word boxes (`return_word_box`) are good enough on Thai, and what they cost in time. If they are not, estimate each word's place along the box from the widths of its characters.
  - **Settled by ticket 03:** PaddleOCR's word boxes take a whole Thai line for one word, but the recogniser knows where along the line it read each character. Those places are used, and a word is marked when a mark covers a third of its width. The widths are for an engine that gives no places.
  - If the engine gives word places, they are an optional part of what the existing OCR interface returns. An engine without them still works.
  - Text from the text layer on an OCR page, such as typed text, is placed as on a text page.
- **Marks travel with the text,** the way uncertain text does: from printed line or cell, through joining lines and repairing Thai, to positions in the block's text. They must never change how rows are grouped, joined, ordered or removed.

### Document model

- **Every block that holds text can hold marks:** paragraphs, headings, list items, table cells and the rows of an incomplete table. A mark is a stretch of the block's text and its kind: highlight, underline or strikeout. Headings hold no uncertain text today, but they do need marks.
- **A note is a block of its own.** A table cell carries its own notes.
- **The page carries the counts** that the outputs' text cannot give: how many marks of each kind were matched to text, and how many were not.

### Where a note goes

- **A comment on a mark** follows the block that holds the end of the passage.
- **Any other note** follows the block it is beside: the one its icon is level with, in the same column. With none level with it, it follows the nearest one above, or comes first on the page if there is none.
- **In a table,** it goes at the end of the cell it lies in or whose text it marks. In an incomplete table, it follows the whole table, and so does a comment on a shape drawn round several rows of any table.
- **Replies** follow the note they answer, oldest first, each as a note of its own.
- **When the text it is beside is left out as page furniture,** the note still comes out, where that text would have been.
- **Its text** goes through the same Thai repair as other text. Its line breaks become spaces, so that the label holds one line.

### Renderers

- **Markdown:**
  - Highlight, strikeout, underline and `<mark>` always nest, never cross. Where stretches overlap in part, the inner one is closed and opened again.
  - From the outside in: `<u>`, `<mark>`, `==`, `~~`. By CommonMark's rules, `~~` between a Thai letter and the `<` of a tag opens nothing, and viewers that know `==` read it alike, so the tags go outside both (ticket 04).
  - Text escaping in tables is as it is today. A note in a cell comes after a `<br>`.
  - A literal `==` or `~~` in the original is not escaped, as no other Markdown is today.
- **DOCX:**
  - A highlight is Word's bright green. Uncertain text stays yellow, also inside a highlight; the rest of the passage stays green.
  - Underline and strikethrough are Word's own, and combine with either colour.
  - A note is a paragraph in body type, and in a cell it starts a new line.
- **Kept pages:**
  - DOCX: the notes follow the image, on an A4 page of their own, only when there are notes. No blank page may come of it.
  - Markdown: the notes follow the placeholder and any trustworthy text. Marks show on that text.
  - A mark on a kept page is never reported as lying over no text, since the image shows it.

### Summary

- **The headline adds,** only for what the file has:
  - the number of highlights, underlines, strikeouts and notes, with their pages;
  - how the output marks each, in the outputs themselves, as it does for uncertain text;
  - the kept pages that have marks, saying that those over the scan itself are not shown as text (ticket 06);
  - the number of marks that lie over no text in the output, with their pages, and advice to check the original. A picture may be under the mark, or a line that OCR missed.
- **It counts marks as people made them:** a highlight over three lines is one.
- **The sandbox sends the new counts only when they are not zero,** so that every other summary goes out as before. The web app checks them as whole numbers of zero or more, and takes no text.

### Web and command line

- **The results page** notes the counts beside each page. Marks and notes alone do not tag a page to check; a mark over no text does.
- **The explanation page** describes the markings, and that a kept scan's notes come after it. It now says that a kept page shows its notes, which is true only of typed ones; that is put right.
- **The command line** prints the same headline as before. No new option is added: marks and notes always come out.
- **What's new:** the release that ships this gets its item, and the known limitation that points to tickets 20 and 36 is reworded and points to ticket 59. Both are worded at release time and approved by the user.

### Quality harness

- **The visible text leaves out `==` and `~~`** where they wrap text, as it leaves out other emphasis. `<u>` is left out already.
- **A synthetic document** joins the corpus, with a text page and a scan, both with marks and notes. The reference text includes the notes with their label.

## Testing Decisions

- **Seams: only existing ones,** confirmed with the user on 2026-12-31:
  - the conversion function, with synthetic PDFs and the fake OCR engine, for the feature's behaviour;
  - the existing outer seams for the plumbing: real PaddleOCR (`pytest -m ocr`), the quality harness, the sandbox's run function, and the web app with a fake sandbox.
- **A good test** converts a real synthetic PDF and asserts only on what a user sees: the Markdown's text, the DOCX read back, and the summary. It never asserts on annotations read, boxes or which helper ran.
- **The PDF builder needs** highlights, underlines, strikeouts, highlighter strokes and ordinary pen strokes, comments on them, sticky notes, replies, hidden annotations, and a comment that repeats its passage. Today's `highlighted` helper draws a filled rectangle, which stays a shape.
- **The DOCX test reader** already reads the highlight colour. It needs underline and strikethrough.
- **Fast tests, marks:**
  - each kind on a text page, in both outputs;
  - part of a line; several lines; across two paragraphs;
  - in a heading, a list item, a plain table's cell and a merged table's cell;
  - Thai text with vowels and tone marks at the mark's edges;
  - two kinds on the same text, and overlapping in part;
  - a highlighter stroke that slants, and one that grazes the next line;
  - a pen circle and a filled rectangle, which mark nothing;
  - a page stored turned, and a sideways table header;
  - two columns.
- **Fast tests, OCR pages:**
  - part of a line, rounded to whole words;
  - highlighted and uncertain text together, in both outputs;
  - a page whose text layer cannot be trusted;
  - a mark where OCR read nothing: the summary says so.
- **Fast tests, notes:**
  - a sticky note beside a paragraph, above all text, on an empty page, in the second column, and in a table's cell;
  - a comment on a mark; one that repeats its passage; replies in order; a review state;
  - a note of several lines, and one with a `|` inside a table;
  - no author or date anywhere in either output;
  - typed text unchanged, and not given twice;
  - hidden marks and notes.
- **Fast tests, kept images:** a scan with a note, one with a mark alone, and one with neither. Check the DOCX's sections and page count.
- **Fast tests, plumbing:** the summary's wording; a summary without marks unchanged; the sandbox's event with and without counts; the web app refusing counts that are not whole numbers; the results and explanation pages.
- **The text does not change:** the same synthetic document, with and without its marks, gives the same text once the markings are taken out.
- **The default is unchanged:** every existing test passes unchanged, and the corpus scores as before.
- **Real OCR:** a scan with a highlight over part of a Thai line marks the right words.
- **Each rule is checked by breaking the code on purpose,** as in earlier tickets, so that some test fails without it.
- **Real Word, once,** on a synthetic DOCX: green, yellow, underline and strikethrough on Thai text, and a kept scan followed by its notes, with no blank page.
- **The local samples,** only with the user's permission, asked for at /implement:
  - the 8 highlights on the scanned supplement land on the right words, checked against the page images;
  - the four files' text is the same as before;
  - how long OCR pages take, before and after.

  They are converted on this machine, never by a sub-agent. Tickets get numbers only, and the outputs are deleted afterwards.
- **Prior art:** the uncertain-text tests, the kept-images tests, the table tests, the DOCX output tests, the sideways-text tests, the PaddleOCR tests, the harness tests, and the sandbox and web results tests.

## Out of Scope

- **Highlights that are part of the page,** exported from Word or put on paper before scanning: ticket 59.
- **Highlights and comments in a DOCX source:** ticket 60.
- **Pen drawings, shapes and stamps,** as marks. Only comments written on them come out.
- **The original colour of a highlight,** and the author and date of a note.
- **Word's own comments** in the DOCX output.
- **A setting** to leave marks or notes out.
- **Finding the lines OCR missed** under a mark. The summary only points at them.

## Further Notes

- **No sample holds a sticky note, a comment, an underline or a strikeout.** Those parts are built and checked on synthetic files alone, so the first real file may show something new.
- **Decided while writing this spec, not asked in the grilling:** comments on pen lines and shapes come out as notes; comments that repeat their passage, and review states, do not; a squiggly line is an underline; a note's line breaks become spaces.
- **No ADR:** none of these choices is hard to reverse.
- **A first ticket** could be highlights on text pages through both outputs and the summary, since the rest builds on it. The word-place measurement comes before the work on scans.
