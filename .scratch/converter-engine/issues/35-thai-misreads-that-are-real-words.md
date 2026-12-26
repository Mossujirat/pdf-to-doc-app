# 35: Thai misreads that leave real words are not marked

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On OCR pages, a Thai misread that leaves a word the word list holds is not marked as uncertain text. Examples:
- a dropped tone mark or vowel, as in "ที" for "ที่" and "เล็ก" for "เลิก";
- ช read as ซ;
- text that splits into real words.

The reader and the AI are not warned. These are the spec's known gap of "a misread that is itself a word". On the Thai contract among the local samples, five reviewers found them unmarked (ticket 27).

**Blocked by:** none

**Status:** done

**Branch:** `fix/misreads-that-look-right`

**Split from:** ticket 27, on 2026-10-31. Ticket 27 cuts marks on correct text first, so that the marks a reader sees can be trusted before more are added.

**To decide at triage**
- **The signal:** a word that is rare, beside a look-alike that is far more common, such as one with ช for ซ or with a tone mark added. PyThaiNLP ships word frequencies from the Thai National Corpus under CC0. The question is how many marks on correct text such a check adds.
- **Measuring it:** the labelled sample of marks from ticket 27 counts only marks. This also needs misreads that went unmarked, so it needs real Thai scans with reference text (tickets 16 and 17).

**Also left from ticket 27.** Both need a table of Thai letters that look alike, such as ก/ค, ข/ค/ย and ช/ซ, which this ticket needs anyway:
- **An abbreviation misread as another goes unmarked.**
  - The case: "บพย." for "บพข.", since up to 4 consonants before a full stop are taken for an abbreviation.
  - On the Thai contract, "บพข." appears 19 times, "บพย." twice and "บพค." once.
  - The idea: mark an abbreviation that differs by one look-alike letter from one far more frequent in the same document.
  - The risk: "บพค." may be a real agency of its own. A mark only asks the reader to check, so the harm is small.
- **A misread is marked on its unknown piece only.**
  - The case: "กุณภาพ" for "คุณภาพ" is marked as "กุณ", since "ภาพ" is a syllable of two consonants and is not pulled in.
  - The idea: swap look-alike letters in the stretch around the unknown piece; if that makes a word the list holds, such as "คุณภาพ", mark that whole stretch.
  - Pulling in syllables of two consonants instead would also mark correct words, such as "หก" in "ทุกหกเคือน".

## Comments

**2026-11-10, from a 10-page scanned contract**

The 10-page scanned Thai contract of ticket 42 was converted on 2026-11-10 with the user's permission. On this file, the converter marked 38 stretches as uncertain. These misreads were left unmarked, or marked only in part:

- **A dropped vowel or tone mark that leaves a word:** "ทน" for "ทุน", and "ที" for "ที่" before a number. Both are cases this ticket already names.
- **Not yet checked why it passed:** "ผกพัน" for "ผูกพัน". It may be in the word list, or it may be segmented into words the list holds.
- **ช read as ซ, with only part of it marked:** "ซอบ" for "ชอบ", marked on "บ" alone. Swapping look-alike letters in the stretch around the marked piece, this ticket's idea, would give "ชอบ" and mark the whole word.
- **A Latin word read with Thai look-alikes, not caught by ticket 23:** "E-mail" came out as "E" and a hyphen followed by two Thai letters. Ticket 23 marks a single Thai letter inside or joined to a Latin word. Here there are two, after a hyphen. The same table of look-alike letters could catch it.
- **Out of reach, as decided in ticket 23:** in the contract number, the letters "IO" were read as the digits "10" on every page. Ticket 23 left a digit read in place of a letter as a known gap, since codes such as "B10" have the same shape.

**2026-12-26, what was measured (grilling)**

**Two signals, tried on public Thai law text** (PyThaiNLP's `thailaw-v1.0`, CC0; two halves of about 73 pages that share no line). One misread was put into a line at a time: a lost tone mark or vowel, or a look-alike letter. The shares are of the misreads today's rules leave unmarked.

| Signal | Misreads found | New marks on the text as printed |
|---|---|---|
| the word is 100 times rarer than a look-alike | 42-44% | 0.2-0.3 a page |
| a look-alike fits the words before and after far better | 82-83% | 0.3-0.4 a page |

- The second also judges "ที" for "ที่", which the first cannot, since "ที" is common itself.
- The misreads were made from the same table of look-alikes that finds them, so real scans give less.
- It needs counts of word pairs. PyThaiNLP's corpus has them from the Thai National Corpus, under CC0, as a 42 MB download.

**On the four samples,** 159 pages, converted on this machine with the user's permission. The second signal, at the level above, adds 176 marks. All were read in context, and 40 were checked against the page images:

| New marks | About |
|---|---|
| misreads | 144 |
| read as printed, where the original itself has a typo | 13 |
| correct text | 19 |

- On the clean 10-page contract, only 2 of the 7 new marks are misreads.
- A stricter level gives 127 marks, about 4 of them on correct text, but loses about 30 misreads.

**2026-12-26, decided with the user**

- **The signal:** a word is marked when a look-alike fits its neighbours far better, at the level that gives the 176 marks.
- **A misread is marked whole:** where swapping a look-alike in the stretch around an unknown piece makes a word the list holds, the whole stretch is marked, such as "กุณภาพ" and "ซอบ".
- **An abbreviation** is marked when it differs by one look-alike letter from another in the same document that appears at least 5 times, and at least 5 times as often.
- **Latin words joined to 2 or 3 Thai consonants** are marked, as those joined to one letter are, with or without a hyphen between. Thai words that carry a vowel or a mark, such as "ไม้MDF", are left.
- **Never changed:** the text is only marked, and only text OCR read.
- **The word pairs are kept in the repo,** cut down to the smallest table that does no worse, so that a conversion still needs no network.
- **What is left goes to a new ticket, 54,** with ticket 40's, and one known limitation stands for both.
- **Delivery:** tickets 35 and 40 on one branch, a commit each, in one PR, deployed with web-service ticket 17.

**2026-12-26, built**

- **Where:** `look_alikes.py` holds the look-alike letters and the words a misread may stand for; `word_pairs.py` reads the counts; the rules are in `words.py` and `misreads.py`.
- **The table:** pairs seen 3 times or more, 2.2 MB, about 30 MB in memory. Cut at 5 it is a third smaller, but began to mark codes such as "บร" in a patent's number.
- **The level** is 5.5, as a natural logarithm, against 6 when it was decided. On law text it adds 0.02 marks a page. On the samples it adds 15 marks, about 11 of them misreads, and it catches "เงินทนวิจัย" where "เงิน" is a word of its own. Where the tokenizer joins it to the word before, as in "รับเงินทนวิจัย", the misread still goes unmarked.

**Changed from the plan, each from measuring:**
- **People's names are left out** of the new signal, after นาย, นาง, นางสาว, คุณ or ดร. Of 1,500 made-up names, over 40 were newly marked, such as "สมใจ" for "สนใจ"; now 3 are.
- **An abbreviation must have three or four consonants.** With two, the "ตร." of "ตร.ม." was marked beside "ดร.".
- **Latin words:** the Thai consonants must be ones OCR reads in place of Latin letters (ร ท ก น อ ล ฐ ย พ), so that "ของABC" and "รวมIn" are left. A Thai word spelt only with those letters is still marked, as in "IPนอก".

**Measured on the four samples,** 159 pages, with the OCR readings recorded once:

| | Before | After |
|---|---|---|
| Marks on the 110-page contract | 1,135 | 1,280 |
| Marks on the clean 10-page contract | 18 | 26 |
| Marks on the two English samples | 133 | 133 |
| Marks from before that are gone | | none |
| Marks from before that now cover the whole word | | 184 |

Of the 176 new marks read during the grilling, 2 are no longer made. The 16 others that were added were read, not checked against the images.

**The harness, real PaddleOCR, against `main`:**

| Corpus | Errors left unmarked, before | After |
|---|---|---|
| `corpus/synthetic`, OCR pages | 70% | 26% |
| `corpus/degraded`, the Thai page at its three lighter levels | 10 of 19 | 6 of 19 |

CER is the same on every page, as the text is only marked. The stretches marked on the OCR pages of `corpus/synthetic` went from 56 to 89. The two heaviest levels of both damaged documents come out empty on `main` too. OCR reads them, and one converted alone is whole: the page-furniture rules seem to drop pages that repeat others. That is work of its own.

**2026-12-26, after the review of PR #38**

**Fixed, with ticket 40's rules:**
- **Text-layer table cells are no longer judged.** Their marks were always thrown away, but the new signal made it slow: 1,000 cells went from 0.32 to 3.6 seconds.
- **Very long runs of digits or letters** no longer make the new rules search again from each character.
- **Names after น.ส., ด.ช., ด.ญ., ผศ., รศ. and ม.ล.** are left out as well. Not after อาจารย์, a common noun too: misreads in the words after it would go unmarked.
- **Thai letters joined to a Latin word by a hyphen** are marked in front of it too, as in "ทล-mail".
- **An amount with a space after its comma,** "235, 400.00 บาท", is not compared with its words. One with a bare space, "1 500 บาท", still is, since leaving it would miss "ข้อ 5 126,500.00 บาท".

**Not changed:** "PDFออก" is still marked, as "IPนอก" is; and a house's number after "ที่" alone and before "อำเภอ" or "อาคาร" is still taken for a year.
