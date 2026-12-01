# 51: Pictures and signatures still missed on scans

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On a scan read with OCR, some pictures get no placeholder, so the Markdown gives no sign that they are there:
- **Logos, pictures and QR codes** that PP-DocLayout_plus-L misses. A logo drawn as a gradient box on a synthetic scan was missed in ticket 02.
- **Signatures that ticket 47's rules still miss:**
  - ink that lies wholly below its row to sign on;
  - ink more than 1.5 rows' height from the row;
  - ink too faint to count as dark.

**Blocked by:** 47, whose rules set what is still missed

**Status:** needs-triage

**Split from:** ticket 47, on 2026-11-30, at grilling.

**Seen on the samples:**
- **Logos, pictures and QR codes:** none counted yet. Ticket 05's contact sheets showed only what the model found.
- **Signatures:** none left on the samples once ticket 47's rules are tried offline. All 9 signed rows to sign on get one.

**Known limitation:** the release that ships ticket 47 points the known limitation on pictures in scans here.

**To decide at triage**
- Whether a smaller or second layout model finds the logos and QR codes that plus-L misses, and at what cost per page and in memory. The sandbox is already at 3 GiB.
- How to count the logos and QR codes missed on the samples. The user has to look at pages, since nothing finds them yet.

## Comments

**2026-12-01, from ticket 47's check on the samples** (`.scratch/signatures-missed-on-scans/issues/04`)

- **A stamp labelled `[ลายเซ็น]`:** on the 110-page contract's signing scan, where the ink rule found 5 marks, the user saw a stamp among them. It got `[ลายเซ็น]`, not `[ตราประทับ]`, since only a ring in colour is taken for a stamp. Which of the 5 marks holds it, and whether it lies over a signature, was not recorded.
- **What it costs:** no text is lost, and the page still says it was signed. The placeholder names the wrong kind.
- **To decide at triage:** how to tell a stamp that is no clean ring, or one pressed over a signature, from the signature.
- **A blue rule under a blue signature** (from the second review of PR #35): black ink in a straight line half an inch long is taken for a rule and is no ink (`pictures._RULE`), but coloured ink is not. A blue underline or table rule that a blue signature crosses joins it into one mark, which can be long enough to go as a rule. None was seen on the samples.
