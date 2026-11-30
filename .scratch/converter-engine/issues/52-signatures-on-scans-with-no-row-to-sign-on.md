# 52: Signatures on scans with no row to sign on are labelled as images

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On a scan, the layout model finds a signature, but no row OCR read on the page matches `SIGNATURE_LINE` ("ลงชื่อ", "ลายมือชื่อ", "Signature"). Ticket 24's rules then give `[รูปภาพ]`, not `[ลายเซ็น]`. A reader sees that a picture is there, but not that the page was signed. Such pages include signed attachments and forms, where a name in brackets or a title stands under the signature instead.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 47, on 2026-11-30, at grilling.

**Seen on the samples,** on this machine, numbers only (2026-11-30). The user judged each region the model found on the three files' scans:
- **Signatures labelled `[รูปภาพ]`:**
  - 8 in the 110-page contract, on 7 nearby scans in its second half;
  - 2 side by side in the 34-page supplement.

  None lies across a row to sign on, so a wider distance would not help.
- **A rule tried from the text beside them,** a bracket or a title such as นาย, นาง or ดร.: it caught 7 of the 10, and 3 regions that are not signatures.
- **A wrong `[ลายเซ็น]`:** one region in the 110-page contract is small and beside a row to sign on, but it is not a signature, the user says.

**To decide at triage**
- **What tells a signature from another picture when no row to sign on is near:**
  - its ink, such as strokes against a filled picture;
  - its shape;
  - the text beside it.
- **Whether a wrong `[ลายเซ็น]` matters more than a missed one** when the converter cannot tell.
