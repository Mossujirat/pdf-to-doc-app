# Test corpus

A **corpus** is a set of source files with **reference text**: the known-correct text of each page, which outputs are judged against for **broken text** (see `GLOSSARY.md`).

## Layout

```
<folder>/
  <name>.pdf          (or <name>.docx)
  <name>/
    page-001.reference.md
    page-002.reference.md
```

- Every source file, a PDF or a DOCX, sits beside a folder of the same name.
- A DOCX's pages are those Word laid out when it last saved the file.
- That folder holds one reference file per page, numbered from 001.
- A page without a reference file is not scored.
- A source file without a reference folder is not converted.

The quality harness accepts any folder in this layout. Confidential documents can be measured from a local, git-ignored folder (for example under `docs/example_pdf/`) without entering the repo.

**Errors that stop an evaluation** (exit code 2):
- the folder does not exist
- no page has reference text
- a file ending in `.reference.md` is not named `page-NNN.reference.md`
- a reference file refers to a page the source file does not have

## Writing reference text

A reference file holds what a reader sees on the page, written as Markdown:

- Type the text exactly as printed. Keep Thai digits as Thai digits, and do not fix the original's typos.
- Headings may be written with `#` and list items with `- `, keeping each item's own number (`- 1. …`, `- (ก) …`). This markup is ignored when pages are compared, so plain text works too.
- Write tables as GFM pipe tables, or as HTML `<table>` elements. HTML is required where cells are merged, using `rowspan` and `colspan`.
- Replace content that is not transcribed with a placeholder:
  - `[รูปภาพ]` for an image
  - `[ลายเซ็น]` for a signature
  - `[ตราประทับ]` for a stamp
  - `[ลายมือ]` for handwriting
- Write a **filled cell** of a table (see `GLOSSARY.md`) as `■`, whatever its shade. A cell shaded only to set off a heading, a total or an unused part of the table gets no mark.
- Write an **incomplete table** (see `GLOSSARY.md`) as its label, `[ตารางอาจไม่สมบูรณ์]`, on a line of its own, then its printed lines one by one. The label is not a placeholder: the table's text is transcribed. A table with no rules at all gets no label; write its rows one per line.
- Write a **marked passage** (see `GLOSSARY.md`) as the Markdown output does, `==so==`, `<u>so</u>` or `~~so~~`. This markup is ignored when pages are compared.
- Write a **note** (see `GLOSSARY.md`) with its label, `[โน้ต: …]`, where the converter puts it: a paragraph of its own after the text it is beside, or after a `<br>` at the end of its table cell. The label and the note's text are compared like any other text.
- Leave out page furniture: headers, footers and page numbers that repeat at the same edge on two or more pages, and rows that are only a page counter. The converter drops them. On a scan, also leave out furniture that is printed a little differently on some page, and lines a little further from the edge that repeat on two other pages or more, one of them next to their own. Leave out furniture set at another height on some page too, near the same edge: a line in type about as large as three other pages or more have it as furniture, and page numbers that follow the pages on three pages in a row. Keep a line that repeats only on copies of one page, such as the title of a form filled in for several people, and every line but the page number of a page that would be left empty.
- Line breaks and spacing between paragraphs do not matter.
- Saving with or without a byte order mark makes no difference.

## How pages are compared

Both the output page and its reference are reduced to visible text before comparison:
- HTML comments are removed.
- Inline tags such as `<mark>` (uncertain text) are removed without leaving a gap, and so are the `==` and `~~` that wrap a marked passage. Other tags, such as table cells, leave a space.
- HTML entities such as `&amp;` become the characters they stand for.
- Markdown heading, quote, list bullet, table and `**`/`__` emphasis markup is removed.
- The text is put into Unicode NFC. NFKC is never applied: it would split sara am into two characters and hide that damage.
- Every run of whitespace becomes one space.

The harness then reports, per page and in total:

- **CER**: edits needed to turn the output into the reference, per reference character. The total is all edits over all reference characters. Output on a page whose reference is empty counts as error. CER is also computed over Thai characters only.
- **Broken text**, by kind. Each count is how much more the output has than the reference:
  - **orphan marks**: a Thai mark or sara am with no Thai letter before it
  - **spaces inside words**: a space the output puts between two Thai letters that the reference writes together. The letters are aligned without spaces, so a space that moved is found where it landed.
  - **PUA characters**: Private Use Area characters, from legacy Thai fonts
  - **decomposed sara am**: sara am stored as two characters, in either order
  - **missing text**: a run of 10 or more reference characters that the output lacks altogether. This does not depend on how the reference is wrapped into lines.
- **Page kind**: text page or OCR page.
- **OCR engine**: the engine that read an OCR page, `-` for a text page.
- **Uncertain text**: how many stretches the output marks as uncertain text, as its summary counts them.
- **Cells**: on a page whose reference text holds tables, how many of their cells the output holds in the same place, out of all of them, such as `38/44`, and `cells_right` and `cells` in the JSON report; `-` on a page whose reference holds no table.
  - The comparison above ignores table structure, so a table flattened into paragraphs scores the same CER as one kept whole. This measure does not.
  - A cell is in place when the output's matching table has a cell at the same row and column, with merged cells spread over the positions they cover, holding the same text after NFC and with its spaces collapsed.
  - Each reference table is matched with the output table that shares most of its cells' text. A table the output lacks has none of its cells in place.
  - `<mark>` is dropped, and a `<br>` inside a cell counts as a space on both sides.
- **Unmarked**: the share of edits that fall outside uncertain text, where a reader is not told to check. An edit counts as marked when the output character it changes or deletes is inside a `<mark>`, or, for text the output lacks, when a marked character stands next to the gap. The JSON report also gives each page's `unmarked_edits` and `marked_characters`, which show how much correct text is marked too.

Totals are given for all pages, and separately for text pages and for OCR pages. `--max-cer` and `--max-broken` apply to text pages only: the quality gate is zero broken text on text pages. OCR pages are measured, and their gate comes with the OCR baseline.

## Commands

```sh
uv run pdf-to-doc-eval corpus/synthetic                       # print the table
uv run pdf-to-doc-eval corpus/synthetic --json report.json    # also write JSON
uv run pdf-to-doc-eval corpus/synthetic --max-broken 0 --max-cer 0   # exit 1 when text pages exceed it
uv run python corpus/generate.py                              # regenerate corpus/synthetic
```

## Synthetic documents

`generate.py` describes each page twice:
- the lines to draw, which may carry damage such as sara am stored as two characters or letters set apart for justification
- the reference text a reader sees

It draws the PDFs with `pdf_builder.py`, using the fonts in `fonts/`.
- A scanned page is drawn, rendered as a grey image at 200 dpi, turned 0.4° and given mild grain, then saved as a JPEG inside the PDF. A header can be stamped over it as text, as PDF tools do.
- A document can have its fonts' ToUnicode maps rewritten, so the page looks right but its text layer says something else: `legacy-font` reports shifted marks as Private Use Area characters, as legacy Windows Thai fonts do, and `wrong-unicode-map` reports sara aa as sara am, so "การ" reads "กำร".
- `coarse-table` holds a ruled table whose cells hold several printed lines, as some budgets are drawn:
  - items stacked beside their amounts, which are sub-rows;
  - items beside one total, which keep their line breaks;
  - a wrapped description, which is one sentence.

  Text in a table cell wraps as Word wraps it: the first line fills the cell, and the next word would not fit after it.
- `clause-references` holds a contract's numbered clauses on a text page, each a list item:
  - a cross-reference whose clause number wraps onto the next line, which starts no list item;
  - a clause ending on a full line, before the next;
  - a clause ending in "ล่วงหน้า", which is no reference.

  The comparison drops list markup, so a false list item scores no worse here; `test_corpus.py` compares this page whole.
- A page can draw its text as shapes, with no text layer, as some PDF printers write it: `text-drawn-as-shapes`. It holds the same clauses as the second page of `wrong-unicode-map`, with a line marked over its first and last words. Both are OCR pages that are not scans, which the converter renders from the PDF and softens before reading; read crisp, they lose their fifth line.
- A page can hold pictures, drawn from numbers: a photo, a signature in blue ink and a red stamp, the last two on a transparent ground. `placeholders` puts each on a signing page. `pictures-on-drawn-pages` holds a signing page drawn as shapes, its pictures kept as images, as a PDF printer writes it, and two pages initialled at the foot, whose initials are page furniture.
- `signing-scans` holds a signing page scanned in colour with three rows to sign on, each with its signer's name in brackets below it. Its signatures are ones the layout model can miss:
  - a small signature in black ink, a blank line above its row. The layout model misses it, so only its ink beside the row finds it.
  - a blue signature with three rows of print over it, whose text stays.
  - a row left blank, which gets no placeholder.

  Its rows leave the place to sign blank rather than dotted, since PaddleOCR reads a line of dots as a dot or two. `test_corpus.py` checks that each placeholder stands at its row.
- A page can be stored landscape and turned upright by a page rotation, as some scanners save pages: `rotated-text-pages`, and `rotated-scans`, whose typed notes sit where their position on the stored page would fall over the scan's lines.
- A sideways page has its content printed on a landscape sheet set a quarter turn on the page, so a reader turns the page to read it: `sideways-scans` holds a price schedule turned each way.
- Sideways text is set a quarter turn on a page that otherwise reads upright: `sideways-headers` holds a table whose column headers, some in two lines, and a label beside three rows are set sideways. It comes on two text pages and two scans, the sideways text read by turning the page clockwise on the first of each two, and counter-clockwise on the second. Each header comes out in its cell.
- An upside-down page has its content printed a half turn round, as when a sheet is fed into a scanner the wrong way round: `upside-down-scans` holds a ruled payment schedule and a page of clauses.
- `two-column-scans` holds pages set in two columns of body text, read one column after the other: a Thai page and an English page of terms. Its third page is a cover sheet whose labels are set apart from their values, read row by row. `two-column-drawn-across` holds its first page as a text page, drawn line by line across the columns, as some PDF writers draw them. `short-line-columns-scans` holds lines as short as labels' beside other text that are columns all the same: signature blocks two rows deep, signers beside their witnesses, read a block at a time; and a letter with a panel of addresses set in smaller type, read after the letter. `headed-blocks-scans` holds blocks of details under their headings, two by two in the body's own type, each block starting on a row of its own, read one column after the other; and, as a control, a table of the same type set apart without rules, whose rows start together on both sides, read row by row. Its reference follows the printed lines, as a table without rules is read.
- `check-box-scans` holds check boxes on scans, ticked or not, which OCR reads no text in: a form of choices, each after its box, and a ruled table that shares out rights by ticks in its cells. They come out as ☒ and ☐.
- `budget-sheet` holds a budget sheet that rules only its numbers, on a text page and on a scan. The items' names lie to the left of the rules, one of them on two lines, and the total's share to their right; the numbers are ruled in two blocks side by side on the same rows. It comes out as one table, each name in its row.
- `ruled-table-scans` holds ruled tables on scans, one a page, with text around each: a payment schedule with wrapped cells, a budget with merged cells, a table of dates two rows deep, and the coarse table of `coarse-table`. The rules are found in the scan's image, so each comes out as a table. `ruled-tables-wrong-unicode-map` and `ruled-tables-drawn-as-shapes` hold the same pages on OCR pages that are not scans, whose rules are found in the image rendered from the PDF. `light-rule-table-scans` holds the first two on scans again, their rules scanned light grey, and the budget's header shaded; they come out as tables too. `broken-rule-table-scans` holds the first once more, with gaps in its frame and in the rules between its cells, as a scan leaves them; it comes out whole.
- `schedule-chart` holds a schedule chart on a text page and on a scan: its filled cells, in two greys and black, say which task runs in which month. Each comes out as `■`.
- `furniture-on-scans` holds five scans of a form with page furniture: a header printed a little differently on page 3, as OCR reads a header differently from page to page; a second header line just below the top edge band; and a footer just above the bottom band, numbered at its end with no word for "page". All of it is left out. A label heads every other page, as a researcher's résumé is headed: it is content, so it stays.
- `list-markers-scans` holds a scan with a numbered list and a dash list. In each, some markers are set a full space from their word and some a point from it, which PaddleOCR reads joined to the word. Each still starts a list item, and the numbered item that wraps under a hanging indent stays one item. The comparison drops list markup, so `test_corpus.py` checks each block of the page.
- `list-markers-lost-scans` holds a scan with a dash list and a bullet list, every marker a full space from its word. PaddleOCR boxes some of the markers with their line but reads no text for them, short items' bullets most often. The marker's ink on the scan still starts a list item, and `test_corpus.py` checks each block of the page.
- `marks-and-notes` holds what people add to a page in a PDF program, on a text page and on a scan: highlights, an underline and a strikeout on each, a highlighter stroke drawn by hand on the scan, comments on highlights, one with a reply, and sticky notes, one of them beside a table's cell and one hidden, which is left out. The comparison looks past the marks, so `test_corpus.py` checks that each lies on the right words.
- `filled-form-scans` holds a scanned form that someone filled in by typing over it: answers beside their labels, which PaddleOCR reads as one box; a remark that touches the clause under it; and a remark in a table's cell that touches the amount in the cell below. The typed text comes from the file and the print beside it from OCR, each once and in its place.
- `answers-apart-scans` holds three scans under one letterhead, with text typed far along their printed lines, which PaddleOCR boxes apart from the print: answers of 12 to 20 points, some higher or lower than their labels, and a remark in the margin. Each comes at the end of its line. In the top edge band, the letterhead and the stamp typed beside it are left out of every page, and the label "เลขที่รับ" stays with the number typed beside it, which differs from page to page.
- `print-left-out-scans` holds two scans whose text layer holds much of the page but not all of its print: a form whose typed answers cover more of the page than its print does, and a scan made searchable whose hidden text misses two of its seven clauses. Both are read with OCR, which adds the title, the labels and the two clauses; the rest comes from the file.
- The same inputs always give the same bytes.
- A test fails when the committed files in `synthetic/` or `degraded/` differ from what the generator makes.

## Damaged scans

`degraded/` holds two documents, each of five pages scanned at rising damage: from the corpus's own 200 dpi with mild grain down to 75 dpi with heavy grain and 1.8° of skew. Each line is a paragraph of its own.
- `damaged-scans`: the same twelve Thai contract lines on every page.
- `damaged-english-scans`: the same ten English contract lines on every page, with amounts, percentages, codes, abbreviations, names and a Roman numeral, where a misread letter or digit changes the meaning.

OCR is expected to get these pages wrong, so they sit outside the quality gate and outside CI. One test, marked `ocr`, checks that none of their lines is lost. They are there to measure uncertain-text marking with the harness:

```sh
uv run pdf-to-doc-eval corpus/degraded
```

The **unmarked** column shows how much of what OCR got wrong was left unmarked. The JSON report's `marked_characters` shows how much was marked in all, including correct text.

The fonts are Sarabun and Niramit. Both are under the SIL Open Font License, and their licence files sit beside them.
