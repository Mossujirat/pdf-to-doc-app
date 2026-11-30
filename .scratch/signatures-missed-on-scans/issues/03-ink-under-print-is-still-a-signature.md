# 03: Ink under print is still a signature

**Parent:** ticket 47 of the converter work (`.scratch/converter-engine/issues/47-pictures-the-layout-model-misses-on-scans.md`), decision 3 of its comment of 2026-11-30.

**What to build:** A signature with three rows of print or more over it gets a placeholder, when its ink lies beside a row to sign on. Today it is taken for the page behind the text, as a whole scan is, and gets nothing. One signing scan of the 110-page sample has a blue signature under 3 rows of print. That rule was made for a region the layout model finds round a whole page, while ink found beside a row to sign on is pen strokes.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

**Branch:** `fix/signatures-missed-on-scans`

**The rule**
- [ ] **Ink found beside a row to sign on stands in** however many rows of print lie over it, as a stamp does. Its kind comes from ticket 24's rules: a small one is `[ลายเซ็น]`.
- [ ] **No text is dropped from it** when 3 rows or more lie over it: those rows are print, and their text stays, sure or not.
- [ ] **Unchanged:**
  - a region the layout model finds with 3 rows or more over it is still the page behind the text;
  - ink in such a region still counts, as in ticket 03.

**Tests**
- [ ] Fast tests through the conversion function, with a fake finder that finds nothing:
  - a blue signature beside a row to sign on with three rows of print over it gives `[ลายเซ็น]`, and the text of all three rows stays, including a row read unsurely;
  - a region the fake finder finds round the whole page still gets no placeholder.
- [ ] **Checked by breaking the code on purpose:** without the rule, the first test fails. Without the kept text, the unsure row is lost.
- [ ] Run pytest and mypy.
