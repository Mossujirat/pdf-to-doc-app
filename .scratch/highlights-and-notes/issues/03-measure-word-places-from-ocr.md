# 03: Measure how well PaddleOCR tells where Thai words lie

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** Numbers that settle how ticket 04 finds which words of a scanned line a highlight covers. The converter takes only the box of each piece of text from OCR today. PaddleOCR can also give word boxes (`return_word_box`), which has not been tried on Thai here. The other way is to estimate each word's place along the box from the widths of its characters. Users see no change from this ticket.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] Both ways are measured on synthetic scans, where the true place of each word is known: Thai, English, numbers, and lines that mix them, at the corpus's scan qualities.
- [x] The Comments give, for each way, how far off word edges are, and how often a highlight over known words would mark exactly those words, or one too many or too few.
- [x] They give the time a page takes with and without word boxes, and whether the text read stays the same with them on.
- [x] They say which way ticket 04 should use, and why. If the numbers do not settle it, the user is asked.
- [x] The measuring script finishes in about a minute, or says why it needs longer. It is not committed, unless ticket 04 needs it.
- [x] The local samples are not used here; ticket 07 checks them.

## Comments

Measured 2026-12-31 on `feat/marks-on-text-pages`, with PaddleOCR 3.7.0 and the converter's own engine settings.

**Ticket 04 should use the engine's own places, but one for each character, not its word boxes, and mark a word when a mark covers a third of its width.** The numbers settle it.

### The ways

- **Word boxes** (`return_word_box=True`), as they come. PaddleX groups only Chinese, and English letters with digits. Thai is "symbol" to it, spaces and punctuation too, so a whole Thai line comes back as one box. Our words inside a box then have to be estimated from character widths.
- **Estimated from widths.** The box's length is shared out by the widths of the characters in Sarabun, with nothing from the engine.
- **Character places,** a third way, found while reading how PaddleX makes its word boxes. The recogniser knows in which of its columns, about a quarter of a font size wide, it read each character. PaddleX has these places up to its last step, `cal_ocr_word_box`, which keeps only the first and last of each group. A word's edge is taken half way between the middle of the column of its last letter and that of the next word's first letter, a space being a letter of its own here.

### How it was measured

- **Scans:** 33 synthetic ones, 357 boxes, 3,964 words. They hold Thai, English, and lines that mix them with numbers and codes, at the corpus's own scan quality (200 dpi) and the four worse ones of `corpus/degraded` (150 to 75 dpi). Some are in Niramit, Tahoma and Leelawadee. At 200 and 150 dpi, some have their spaces stretched, as justified text has.
- **True places:** from the same lines drawn as text. Words are cut as the uncertain text rules cut them.
- **Highlights:** over one, two or three words in a row, either exactly, or "by hand", with each end up to a quarter of a font size off.

### How far off word edges are

In font sizes, a font size taken as the box's height over 1.5: median / 90% / 99%.

| | Word boxes | Widths | Character places |
| --- | --- | --- | --- |
| 200 dpi | 0.14 / 0.34 / 0.83 | 0.08 / 0.44 / 1.22 | 0.10 / 0.22 / 0.35 |
| 150 dpi | 0.13 / 0.31 / 0.49 | 0.08 / 0.40 / 1.11 | 0.09 / 0.22 / 0.33 |
| 75 to 110 dpi, no stretched spaces | 0.14 / 0.30 / 0.43 | 0.06 / 0.16 / 0.34 | 0.10 / 0.22 / 0.32 |
| Words with digits, all scans | 0.20 / 0.34 / 0.45 | 0.09 / 0.45 / 1.18 | 0.10 / 0.22 / 0.32 |

### How often a highlight marks the right words

Per cent of highlights that mark exactly their words / one or more too many / one or more too few. One highlight can do both. Here a word counts as marked when half of its width is covered.

| | Word boxes | Widths | Character places |
| --- | --- | --- | --- |
| 200 dpi, exact | 98.0 / 1.0 / 1.5 | 96.7 / 0.9 / 3.0 | 99.9 / 0.0 / 0.1 |
| 200 dpi, by hand | 96.4 / 1.8 / 2.3 | 96.1 / 1.1 / 3.4 | 99.0 / 0.2 / 0.8 |
| 150 dpi, exact | 99.4 / 0.2 / 0.3 | 98.0 / 0.3 / 1.8 | 100 / 0.0 / 0.0 |
| 75 to 110 dpi, exact | 99.6 / 0.2 / 0.2 | 99.6 / 0.2 / 0.2 | 100 / 0.0 / 0.0 |
| Thai, stretched spaces, exact | 92.4 / 4.5 / 5.7 | 91.8 / 3.2 / 7.0 | 99.4 / 0.0 / 0.6 |
| Mixed, stretched spaces, exact | 98.4 / 0.0 / 1.6 | 88.2 / 3.0 / 10.6 | 100 / 0.0 / 0.0 |

Where spaces are even, all three get exact highlights right 98.7 times in 100 or more. Stretched spaces part them: a widths estimate cannot see where the room went.

### Why a third of a word's width

The spec rounds a mark outwards to whole words. With character places:

| A word is marked when covered by | By hand, 200 dpi | A word covered 20% / 30% / 40% / 50% is marked |
| --- | --- | --- |
| half | 99.0 / 0.2 / 0.8 | 0 / 1 / 5 / 50 times in 100 |
| a third | 98.4 / 1.6 / 0.0 | 4 / 25 / 88 / 99 |
| a quarter | 96.4 / 3.6 / 0.0 | 16 / 80 / 98 / 99 |

Half drops words that a mark covers almost half of. A third loses next to none, for a word too many in 1.6 highlights of 100.

### Time and text

- **A page took** 0.93 s without word boxes, 0.95 s with them and 0.94 s with character places: the median of 18 readings each, of 3 pages at 200 dpi, taken in turns. One page read again the same way took 0.89 to 1.16 s, but for one reading of 3 s, so the difference is lost in that.
- **The step that finds the character places** took 11 to 20 ms a page, timed by itself.
- **The text and its confidence are the same** with word boxes or character places on, on all 33 pages.

### For ticket 04

- **How to get them:** have the decoder's `get_word_info` (`text_rec_model.post_op`) give each character as a word of its own, of the "en&num" kind, and read with `return_word_box=True`. `text_word` then holds the characters and `text_word_region` a box for each. It reaches into PaddleX as `_keep_every_region` does.
- **Take only how far along its line each of those boxes lies.** It is one column wide, not as wide as its character, and stands upright even where the line slants, so it cannot go through `_straightened` as a line's box does.
- **An engine without places** can fall back on widths: right where spaces are even, and wrong in about one highlight in ten where they are stretched.
- **PaddleOCR's boxes** reached 0.07 of a font size past their text here, at the median, and not the 0.3 of `_BOX_PADDING`, which was measured in table cells. The widths estimate was given the smaller one, which suits it better.
- **Not measured:** boxes the engine turns before it reads them, sideways text among them.

Reading the pages took 75 s, in three processes side by side, as each page was read three times over to compare the text. The timing took another minute, by itself so that nothing slowed it. The scripts are not committed; ticket 04 needs only the numbers.
