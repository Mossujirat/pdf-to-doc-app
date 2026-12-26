# 40: Number misreads that ticket 37's rules cannot catch

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On OCR pages, a number misread as another number that still looks like a number reaches the output unmarked. Ticket 37 marks the ones a rule can see, such as a date that cannot be or comma groups of the wrong size. The rest are left: an amount with an extra digit, a day misread as another valid day, a range that lost its dash. In a contract these are amounts, dates and counts, so the reader and the AI are not warned.

**Blocked by:** 37

**Status:** done

**Branch:** `fix/misreads-that-look-right`

**Split from:** ticket 37, on 2026-11-03, in triage. The user chose to keep this gap as a known limitation on the what's-new page for good: some misreads leave no trace any check can find, so readers must always check amounts and dates against the original. This ticket stands for that limitation.

**Signals left to try**
- **A total that does not add up,** or a 7% VAT that does not match its amount. This needs a pass over a whole table, and a way to tell which row is the total.
- **A number unlike its neighbours** in the same column, or a column empty where other rows hold numbers.
- **The engine's confidence per character,** if ticket 37's measurement shows it separates misread digits from correct ones.

**Known to be out of reach:** a misread that leaves a valid value, such as a day read as another day, and a dash lost from a range.

## Comments

**2026-11-04, from ticket 37's measurement**

- **Per-character confidence:** precise below about 0.3, but on the 110-page contract it adds only 2 marks beyond the rules, both on junk text; any threshold that catches more marks correct amounts and the contract number. The numbers and the labelled sample are in ticket 37's 2026-11-04 comment. Using it means patching PaddleX's decoder, which `uv.lock` pins, and carrying a score per character through the boxes.
- **A lead from the same run:** a document number's year lost a digit in "ที่ ๑๕๖/๒๕๒" (for ๑๔๖/๒๕๖๒). A rule for the year after "ที่ N/" would catch it.

**2026-12-26, what was measured (grilling)**

A signal this ticket did not name: Thai contracts often write an amount twice, in digits and then in words, as in "235,400.00 บาท (สองแสนสามหมื่นห้าพันสี่ร้อยบาทถ้วน)". On the four samples, 159 pages:
- **Amounts written twice:** 5. OCR read the digits of all 5 correctly. In one, the original itself disagrees: the digits and the words are different amounts on the page.
- **A year after a document number that lost a digit:** 1, a real misread.

**2026-12-26, decided with the user**

- **An amount and its words that differ are both marked,** since nothing says which is wrong. The user chose to build it though the samples hold no misread it would catch: it is small, and a wrong amount costs the most.
- **A year of the wrong length after a document number is marked,** as in "ที่ ๑๕๖/๒๕๒".
- **Not in this ticket:** totals and VAT in tables, and numbers unlike their column. They go to a new ticket, 54, with what ticket 35 leaves. One known limitation stands for both.
- **Delivery:** with ticket 35, on its branch.

**2026-12-26, built**

Both rules are in `misreads.py`.
- **An amount and its words** are compared only when the words read as a number up to "บาท", with any satang after it. "2.5 ล้านบาท" is not compared.
- **The year** must start with 25 and have three digits, or five or more. A house's number, "เลขที่ 99/256", and a ministry's letter's, "ที่ ศธ 0512/256", have the same shape and are left, so this is narrower than the plan. The spec lists what may stand before it.

**Checked:**
- **Public Thai law text,** 540,000 characters: 14 amounts written twice, none marked, and no year marked.
- **The four samples:** the rules mark the one amount whose words disagree on the page itself, and the one year that lost a digit. No other mark is new.

**2026-12-26, after code review of tickets 35 and 40**

**Fixed:**
- the year is also checked after "คำสั่งที่" and "ฉบับที่", and left before an address, "ที่ 99/255 หมู่ 5";
- names after คุณ and ดร. are left out of ticket 35's new signal too;
- names and docstrings that did not say what the code does.

**Not changed:** a review asked for the year in "ที่ ศธ 0512/256" to be marked. The number after the slash of a ministry's letter counts its letters and is no year.

**Run on the final code:** pytest, 903 passed and 1 skipped; `ocr` and `slow`, 35 passed; mypy clean.
