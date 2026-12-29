# 47: Signatures and pictures the layout model misses on scans

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Since ticket 38, a scan read with OCR gets placeholders for the pictures inside it. PP-DocLayout_plus-L finds them, helped by coloured ink beside a row to sign on. Some are still missed, and a missed signature leaves the Markdown with no sign that the page was signed:
- **Signatures in black ink** that the model misses. The coloured-ink rule cannot find them, because black ink looks the same as print.
- **Coloured ink with print over it.** A signature under three rows of print or more is taken for the page behind the text, as a whole scan is.
- **Logos, pictures and QR codes** that the model misses.
- **Signatures labelled `[รูปภาพ]`.** The model finds them, but its box hugs the ink, so ticket 24's rules find it too far from its row to be a signature (ticket 02's comment of 2026-11-12).

**Blocked by:** none

**Status:** done

**Split from:** ticket 38, on 2026-11-13, by its last ticket (`.scratch/pictures-inside-scans/issues/05`).

**Seen on the samples,** on this machine, numbers only (2026-11-13):

| File | Signing scans | With `[ลายเซ็น]` | Left without one |
| --- | --- | --- | --- |
| The 10-page contract | 1, with 5 rows that match a row to sign on | 1, with one signature, found by its blue ink | 3 of those rows still hold text marked uncertain, as they did before ticket 38: junk read in a signature joins a party's label |
| The 110-page contract | 4 | 3, with 4 signatures | 1, whose only coloured ink lies under 3 rows of print |
| The 34-page supplement | 1, with 3 rows to sign on | 0 | the page holds no coloured ink, and the model found nothing on it |

- **The 10-page contract's signing page:** the model took the whole signature block for one image, rows of print and all, and the page held one mark of coloured ink. Whether its other rows were signed in black, or not at all, is for the user's look at the page.
- **`[รูปภาพ]` from scans:**
  - 33 in the 110-page contract;
  - 2 in the 10-page contract;
  - 3 in the supplement.

  The user checked the contact sheets of ticket 05: every region is a picture, a signature or a logo, none text. Some are signatures labelled `[รูปภาพ]`, not counted. Logos, pictures and QR codes the model missed were not on the sheets, so they are not counted either.

**To decide at triage**
- Whether to find signatures in black ink beside a row to sign on, and how to tell them from print: by stroke width, by OCR reading nothing surely there, or by a second model.
- Whether coloured ink under rows of print is a signature when the rows are what OCR read in it.
- How far a signature found by the model may lie from its row, since its box is tighter than a picture drawn in a PDF. Count the signatures labelled `[รูปภาพ]` on the samples first.
- Whether a smaller or second layout model finds the logos and QR codes that plus-L misses, and at what cost per page.

## Comments

**2026-11-30, grilled**

Measured on the three samples with scans, on this machine, numbers only. OCR, the layout model and the ink finder ran once on each file (10, 91 and 34 OCR pages: 86 s, 844 s and 346 s), and every rule below was tried on what they gave. The user judged every crop. The captures and crops are deleted.

- **Scope:** this ticket keeps the signatures. Two tickets are split off:
  - **51:** logos, pictures and QR codes the layout model misses, and signatures that this ticket's rules still miss.
  - **52:** signatures on pages with no row to sign on, which get `[รูปภาพ]`.

**What the samples showed**

- **Rows to sign on:** 13 on the three files' scans. The user found 9 of them signed. Of the other 4, 2 are blank, and 2 are short label rows whose signature the layout model already finds.
  - **Found before this ticket:**
    - **coloured ink:** 1 row, the 10-page contract's;
    - **the layout model:** 1 row, the 110-page contract's;
    - **ink under 3 rows of print:** 1 row, which got nothing, as the ticket says.
  - **Missed:** 6 rows, for three reasons:
    - **black ink;**
    - **coloured marks too small:** two marks of about 700 and 400 coloured pixels at 150 dpi, under ticket 03's floor of 1,500;
    - **a mark just too far:** after its box is drawn tight round the ink, its gap from the row is a little over one row's height.
- **`[รูปภาพ]` that are signatures:** the user named 10 among the model's regions that stand in:
  - 8 in the 110-page contract;
  - 2 in the supplement.

  None lies across a row to sign on: each is on a page where OCR read no row that `SIGNATURE_LINE` matches. So the cause is not the distance the ticket guessed. Widening the distance changes none of them.
  - **A rule from the text beside them,** a bracket or a title such as นาย, นาง or ดร.: it caught 7 of the 10, but also 3 regions that are not signatures. That is too many wrong for a label readers trust, so ticket 52 takes them.
- **A wrong `[ลายเซ็น]` today:** one region the model found in the 110-page contract, small and beside a row to sign on, is not a signature, the user says. Ticket 52 records it.
- **Initials at the foot** of the 10-page contract's pages: the user counts them as signatures, but ticket 04 makes them page furniture. They are left as they are.

**Decisions**

1. **Ink beside a row to sign on, black or coloured:** ticket 03's rule widened to any ink.
   - **Ink:** coloured as in ticket 03, or dark: tried as a brightest channel under 0.6 of white.
   - **Not read surely:** ink inside a box the engine read surely, padded by 0.3 font sizes, is print, and is left out.
   - **Not a speck:** 300 ink pixels or more at 150 dpi, for coloured ink too. Ticket 03's floor of 1,500 missed a small blue signature.
   - **Not a rule, a scan's edge or a block:** marks over 8 times as long as they are wide, marks at the page's edge (within 2% of it), and solid marks (ink over 0.35 of the box) are left out.
   - **Above the row's foot:** the mark must begin above the bottom of the row to sign on. All 9 signatures do, on the dotted line or above it. A name printed in brackets on the row below is never taken.
   - Its kind comes from ticket 24's rules, as in ticket 03.
2. **Distance:** a picture found in a scan, by the model or by its ink, is beside a row when it lies within 1.5 rows' height of it. A picture drawn in a PDF still gets 1 row. A box found in a scan hugs the ink, while a drawn picture has its own margin (ticket 02's synthetic scan: 16.4 points against a row of 14.7).
3. **Ink under print:** ink beside a row to sign on stands in however many rows of print lie over it, as a stamp does. When 3 rows or more lie over it, no text in it is dropped: the rows are print.
4. **Text in the ink:**
   - **coloured ink:** junk in it goes, as in ticket 03;
   - **black ink:** gets its placeholder, but no text is dropped.

   The user first chose to drop junk in black ink too, then changed it once the crops below showed that most unread ink is print. Text lost without a sign is worse than junk that is marked uncertain. The 10-page contract's junk beside a party's label therefore stays, but its signing page now says it was signed.
5. **Scans only,** as in ticket 03.

**Results, tried offline on the samples' captures with these rules**

| | Rows found | Signed rows missed | Blank rows given ink |
| --- | --- | --- | --- |
| Ticket 03's coloured ink, 1 row's height | 1 of 9 | 8 | 0 of 2 |
| Decision 1, 1.5 rows' height | 9 of 9 | 0 | 0 of 2 |

- **Each of the 9 rows** got exactly one mark per signature. No signature was split into marks.
- **A dark limit of 0.5** missed one faint signature, and a floor of 600 pixels missed the same one.

**The risk that is left: print read unsurely**
- **On pages with no row to sign on,** the same rule found 145 marks of ink beside ordinary rows, about one a page.
- **The user looked at 40 chosen at random:**
  - 25 were print that OCR did not read, or did not read surely;
  - 4 were table rules or a table's last column;
  - 1 was a highlight in a table;
  - 10 were pictures of ID cards.

  So a blank row to sign on with unsurely read print just above it could get a wrong `[ลายเซ็น]`.
- **Decisions 1 (above the row's foot) and 4 (no text dropped from black ink)** keep that to a wrong placeholder, with no text lost.
- **Tried and not taken:**
  - a minimum mark height of 1.5 font sizes left 1,169 of 4,563 rows with ink beside them, against 1,224;
  - leaving out ink in every box the engine read left 1,112;
  - requiring junk read in the ink left 592, but missed a signature.
- **Known as well:** a black rubber stamp beside a row to sign on gets `[ลายเซ็น]`, since only a ring in colour is a stamp.

**Release:** the known limitation now pointing to ticket 38 is reworded at the release to say that some logos, pictures and QR codes on scans, and signatures set far from a row to sign on, have no placeholder. It points to ticket 51.

**Tests**
- **A new synthetic document in the corpus:** a signing page scanned in colour, with reference text. It has three rows to sign on:
  - a signature in black ink a blank line above its row;
  - a blue signature with three rows of print over it;
  - a blank row with a name printed in brackets below it.

  The corpus's existing files do not change.
- **Real-OCR tests (`pytest -m ocr`):**
  - `[ลายเซ็น]` where the reference has it, and none at the blank row;
  - the name below the blank row kept;
  - the corpus's CER bound for OCR pages passed.
- **Fast tests,** with a fake finder that finds nothing, one for each rule:
  - black ink beside a row;
  - a small coloured mark;
  - a mark at 1.5 rows' height;
  - ink under three rows of print, with its text kept;
  - black ink keeps its junk;
  - ink wholly below the row is not taken;
  - a table rule beside a row is not taken.

  Each rule is checked by breaking the code on purpose.
- **Measured again on the samples** at the end, numbers only, with the outputs deleted.

**2026-12-26, at the release**

The user approved the release's wording, which lists signatures in coloured and black ink. The known limitation now points to tickets 51 and 52: placeholders on scans may be missing or of the wrong kind, such as a signature with no row to sign on near it as `[รูปภาพ]`, or a stamp as `[ลายเซ็น]`, so they do not tell whether a document is signed. The home page names very faint signatures as what may be missed, no longer signatures in black ink. This ticket is closed. It was deployed the same day (`3051620`).
