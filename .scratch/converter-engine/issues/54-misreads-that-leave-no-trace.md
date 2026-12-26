# 54: Misreads that still look right are not marked

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On OCR pages, some misreads still reach the output unmarked, because nothing about them looks wrong. The reader and the AI are not warned.

**Blocked by:** none

**Status:** needs-triage

**Split from:** tickets 35 and 40, on 2026-12-26. The user chose to close both and keep what they leave here, so that one known limitation on the what's-new page stands for it. Some of it can never be caught, so the limitation stays for good: readers must always check against the original.

**Left from ticket 35, Thai words**
- a misread that fits the words around it as well as the word printed does;
- a misread more than one lost mark or look-alike letter away from the word printed;
- a misread inside a person's name.

**Left from ticket 40, numbers**
- a day misread as another valid day, a count, or an amount with no words beside it;
- a footnote marker joined to the number before it, "x/y" read as one number, a range that lost its dash.

**Signals left to try**
- **A total that does not add up,** or a 7% VAT that does not match its amount. This needs a pass over a whole table, and a way to tell which row is the total.
- **A number unlike its neighbours** in the same column, or a column empty where other rows hold numbers. Likely to mark many correct numbers.
- **The engine's confidence per character:** precise below about 0.3, but ticket 37 found it adds only 2 marks beyond the rules on the 110-page contract.
- **Word pairs** counted in contracts or Thai law rather than general Thai, so that contract words such as "ชดใช้" are marked less and their misreads more.
