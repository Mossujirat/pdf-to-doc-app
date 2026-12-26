# 15: Accurate mode (Typhoon)

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What to build:** For an important document, a user can choose Accurate mode and get much better OCR, in exchange for a far slower conversion: about 4 minutes per OCR page on CPU. OCR pages are then read by Typhoon OCR 1.5 2B through the OCR engine interface. Its HTML tables become real tables, and its image descriptions are replaced by placeholders, so no invented text reaches the output.

**Blocked by:** 04, 08, 09

**Status:** ready-for-agent

**Branch:** `feat/ocr`

**Choosing Accurate mode**
- [ ] The conversion function accepts Accurate mode, and the CLI exposes it as a flag.
- [ ] The summary names the engine used.

**Typhoon adapter**
- [ ] Use the GGUF Q8 build with its vision projector, through llama-cpp-python, with flash attention on.
- [ ] Use the prompt from the model card.
- [ ] Generation settings: temperature 0.1, top_p 0.6, repeat_penalty 1.1.
- [ ] Resize the input image so its longest side is 1800 px.
- [ ] Models are downloaded by an explicit setup step, never on first use.

**Turning Typhoon output into the document model**
- [ ] HTML tables become table blocks with spans.
- [ ] `<figure>` image descriptions are dropped and become placeholders.
- [ ] Page-number tags are dropped.
- [ ] Checkbox characters are kept.
- [ ] Typhoon gives no per-word confidence. Choose a rule for uncertain text in this mode (for example, words that fail a dictionary check) and record it.

**Progress and reporting**
- [ ] Progress reports each OCR page, because pages take minutes.
- [ ] Measure Typhoon's English output quality on simulated English scans, and record the result.

**Tests**
- [ ] These tests are excluded from CI and run on demand.
- [ ] Fast tests feed recorded Typhoon outputs through the fake engine to cover the table, figure and page-number handling.

## Comments

**2026-10-25, from grilling ticket 14 (scanned tables)**

- **Default mode will not rebuild unruled tables.** It gives them one line per row, and gives ruled tables their grid from the page image. PaddleOCR's table models were measured and rejected: too much memory for the sandbox, and unreliable on unruled tables. The user chose Accurate mode as the way to get unruled tables' structure, so Typhoon's HTML tables carry more weight here.
- **Uncertain text in table cells** is added by ticket 14: cells are marked, and the summary counts them, through the same accessor as paragraphs. Typhoon's tables can use it for this mode's rule on uncertain text.
- **Ticket 14 finds ruled grids where OCR pages are read, through the `OcrEngine` interface.** It needs the engine's text boxes. Typhoon gives none, so in this mode the tables come from Typhoon's HTML alone.

**2026-11-12, a candidate to measure against Typhoon**

The user found `iapp/OpenThai2.0-OCR-Markdown` on Hugging Face, released on 2026-11-09. Its card was read on 2026-11-12; the model was not downloaded or run.
- **What it is:** iApp Technology's Thai fine-tune of NVIDIA Nemotron 3.5 Parse, 0.63B parameters, 2.5 GB of float32 weights. A page image goes in, and Markdown comes out, with tables as HTML and a box and a class for every block, pictures included.
- **Its own figures:** a little ahead of Typhoon OCR V2 2B on Thai text and tables (an average of 88.3 against 85.8), and 1.6 s per page against 15.8 on an H100. The test sets are mostly government documents and the Royal Gazette. Nobody has measured it on contracts.
- **Why it could serve this ticket:** it is about a third of Typhoon's size, and its picture blocks would give this mode signatures and pictures without ticket 38's finder.
- **Before choosing it:**
  - **Speed:** it is built for an NVIDIA GPU through vLLM. Neither this machine nor the web server has one, so its speed on CPU has to be measured.
  - **Uncertain text:** like Typhoon, it gives no confidence for each character, so this mode still needs its own rule for uncertain text.
  - **The licence:** OpenMDW-1.1. Read the full terms before shipping it beside the AGPL code (ADR 0002).
  - **Its hosted API is out:** iApp's API sends the file to their server, against ADR 0001.

**2026-12-26, OpenThai measured on this machine**

The user asked to try OpenThai alone; Typhoon was not run again. The model's name now redirects to `iapp/OpenThai2.2-OCR-Markdown-20261127`, and commit `015aebd216f6cf3c5afd74121e252ef12042569b` was used. It ran offline through transformers on the CPU (Ryzen AI 7 350), on 13 pages of two sample contracts at 200 dpi. PaddleOCR, the default engine, read the same images.

- **Conclusion:** do not build Accurate mode on OpenThai alone. It misreads far fewer characters, but it drops or invents whole pieces of a page and marks nothing.
- **Errors against the text layer,** on the 3 pages that have a correct one. They are clean digital pages, so real scans will do worse:

  | Engine | CER | Thai-only CER | Edits |
  |---|---|---|---|
  | PaddleOCR (default) | 2.51% | 1.03% | 212, of which 205 unmarked |
  | OpenThai | 0.53% | 0.01% | 45, nearly all spaces |

- **Speed and memory:** 230 s per page on average (102-332 s), and 3.46 GB at its peak in float32. In bf16 the peak was 1.96 GB, but it ran slower. The web sandbox's limit is 3 GiB.
- **What it got wrong with no sign,** checked against the page images:
  - **A budget page:** all 20 item names, their heading and total label, and one amount were missing, while the other numbers stayed.
  - **A signing page:** 2 of the 4 signing blocks, and the stamps, were missing.
  - **Sideways column headers:** 3 came out as real words that are not on the page.
  - **ID card copies:** the card's text was missing on one page and partly wrong on the other.
- **What it did better than the default:** an unruled table's structure, all 9 bullets of a list where the default found 6, text under a watermark, and most of a line written at a slant.
- **Other tickets it would touch:**
  - Better: 35 and 50.
  - In part: 34 and 48.
  - No help, or worse: 29, 46, 51, 52, 53, and ticket 10 of tables on OCR pages.
  - Unclear from one page: 40.
  - Not tested: 41 and 49.
- **The licence,** OpenMDW-1.1, allows free use and distribution if its text and notices are kept.
- **If this is taken up again:** run both engines on a page, and mark where they disagree or where one has a line the other lacks. That could help 35, 40 and 46. It needs a GPU, or about 4 minutes a page. A GGUF build exists, but needs iApp's fork of llama.cpp; it was not tried.

The model, the page images and the outputs were deleted after this note.
