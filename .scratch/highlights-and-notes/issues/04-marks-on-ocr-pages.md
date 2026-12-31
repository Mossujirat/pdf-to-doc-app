# 04: Marks on pages read with OCR

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** A highlight, underline or strikeout laid over a scan shows on the words that OCR read there, in both outputs, as on a text page. It covers whole words, not the whole line. A word that is also uncertain keeps its warning.

**Blocked by:** 02, 03

**Status:** done

- [x] A mark over part of a scanned line covers the words it lies on, rounded outwards to whole words, found the way ticket 03 settled.
- [x] If the OCR engine gives word places, they are an optional part of what the existing OCR interface returns, and an engine without them still works.
- [x] A word both highlighted and uncertain is yellow in the DOCX, with the rest of the passage green. The Markdown shows both markings, nested.
- [x] Marks show in the cells of a scanned table, and in the printed rows of an incomplete table.
- [x] Marks show on every kind of OCR page: a scan, a page drawn as shapes, and a page whose text layer cannot be trusted; and on pages turned, sideways or upside down.
- [x] Text from the text layer on an OCR page, such as text typed over a scan, is marked by character, as on a text page.
- [x] A mark where OCR read nothing is reported in the summary with its page.
- [x] The count of uncertain text is the same with and without marks.
- [x] With real PaddleOCR (`pytest -m ocr`), a highlight over part of a Thai line marks the right words.
- [x] The time per OCR page is given in the Comments, before and after.

## Comments

Built 2026-12-31 on `feat/marks-on-text-pages`.

- **Where words lie:** a `TextBox` can carry a `LinePlace` (`word_places.py`), which says how far along its line each character lies. PaddleOCR gives it. For an engine that does not, it is estimated from how wide each character usually is.
- **The page is rendered without its marks** before OCR reads it, so the engine sees the same image with and without them, and the text read cannot change.
- **The Markdown's nesting order changed:** `<mark>` now goes outside `==` and `~~`. Between a Thai letter and the `<` of a tag, `~~` opens nothing by CommonMark's rules. The spec has the order.
- **The harness** takes `==` and `~~` out before it takes the tags out, since a highlight can close and open again at one.

### How often a mark covers the right words

Per cent of highlights that mark exactly their words / one or more too many / one or more too few. Highlights over one to three words in a row, on synthetic scans in 14-point Sarabun with evenly spaced words, read by PaddleOCR. "By hand" has each end up to a quarter of a font size off.

| Page | Character places | Estimated from widths |
| --- | --- | --- |
| Thai, 200 dpi, exact | 100 / 0 / 0 | 100 / 0 / 0 |
| Thai, 200 dpi, by hand | 95.3 / 4.0 / 0.6 | 96.4 / 3.1 / 0.5 |
| Thai, 200 dpi, 1.5° askew, exact | 97.5 / 2.5 / 0 | 82.7 / 11.4 / 6.8 |
| Thai, 200 dpi, 3° askew, exact | 98.1 / 1.9 / 0 | 37.5 / 28.2 / 45.1 |
| Thai, 100 dpi, 0.4° askew, exact | 100 / 0 / 0 | 100 / 0 / 0 |
| Thai, English and numbers mixed, the same pages | 100 / 0 / 0 | 16.1 to 100 exactly right |

- **The estimate suits these scans,** as its widths are Sarabun's. Ticket 03 has other fonts and stretched spaces, where it does worse.
- **On an askew page the estimate goes wrong,** because the engine's boxes are straightened and no longer lie where the text is printed. Only an engine that gives no places needs it, and there is none today.

### Time per OCR page

For the engine to read a page of 18 lines at 200 dpi, the median of 9 readings each, taken in turns:

| Run | Before | After |
| --- | --- | --- |
| By itself | 1.29 s | 1.35 s |
| With other work running | 1.59 s | 1.57 s |

The text, its confidence and the boxes were the same, and the harness scores every page of `corpus/synthetic` as before. Placing 18 marks on the page took 0.03 s more.

### Limits

- **A mark that covers less than a third of every word it touches** shows nowhere, and the summary counts it as lying over no text. That can happen with a few digits of a long code. The advice to check the original still holds.
- **Kept pages** still drop their marks (`PageRows.without_marks`), until ticket 06.

### For ticket 05

`PlacedMark.shapes` lie on the page as it is shown, while the rows of an OCR page read sideways or upside down lie on the page as it was turned to be read. A note's icon needs the same turn before it is compared with the rows.
