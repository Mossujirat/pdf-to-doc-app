# 62: A typed answer can come out before the label it answers

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On a scanned form filled in by typing, an answer at the end of its line can come out as a line of its own before its label: "สมชาย ใจดี", and then "ชื่อผู้รับทุน". Nothing is lost, but the two no longer read as one line.

**Blocked by:** none

**Status:** needs-triage

**Found by:** ticket 61, on 2027-01-01, on made-up forms. The rule is older than that work.

**What is known so far**
- **It takes an answer that OCR boxed apart from its label,** with no print after it on the line. Where OCR reads the two as one box, or the answer lies between two pieces of print, ticket 61 puts it in its place.
- **The cause:** `_ocr_page` sorts a page's rows by their tops, and page layout then joins neighbours on one baseline only from left to right. Typed text in larger type, or a little higher, has the higher top, so it comes first and is not joined.
- **With the tests' engine,** an answer of 14, 16 or 18 points beside a label of 16 came first, and one of 12 points did not.

**To decide at triage**
- Whether any text typed on a printed line joins it. That would also join a header stamped beside a scanned one, and page furniture is told from stamped headers exactly, so their removal must not get worse.
- No local sample shows it.
