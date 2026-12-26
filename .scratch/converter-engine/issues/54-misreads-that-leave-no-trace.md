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

**Signal left to try:** counts from contracts or Thai law rather than general Thai, so that contract words such as "ชดใช้" are marked less and their misreads more.
