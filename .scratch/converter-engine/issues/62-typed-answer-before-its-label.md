# 62: A typed answer can come out before the label it answers

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** On a scanned form filled in by typing, an answer at the end of its line can come out as a line of its own before its label: "สมชาย ใจดี", and then "ชื่อผู้รับทุน". Nothing is lost, but the two no longer read as one line.

**Blocked by:** none

**Status:** ready-for-agent

**Found by:** ticket 61, on 2027-01-01, on made-up forms. The rule is older than that work.

**What is known so far**
- **It takes an answer that OCR boxed apart from its label,** with no print after it on the line. Where OCR reads the two as one box, or the answer lies between two pieces of print, ticket 61 puts it in its place.
- **The cause:** `_ocr_page` sorts a page's rows by their tops, and page layout then joins neighbours on one baseline only from left to right. Typed text in larger type, or a little higher, has the higher top, so it comes first and is not joined.
- **With the tests' engine,** an answer of 14, 16 or 18 points beside a label of 16 came first, and one of 12 points did not.

**To decide at triage**
- Whether any text typed on a printed line joins it. That would also join a header stamped beside a scanned one, and page furniture is told from stamped headers exactly, so their removal must not get worse.
- No local sample shows it.

## Comments

**2027-01-01, grilled with the user**

Every number below comes from made-up forms, converted with the tests' engine. No code was changed.

What was found:
- **It is more common than described above.** Beside a label of 16 points, an answer came first at 16 points or more, and at any size from 10 to 20 points when typed 6 points higher than the label.
- **The two can run together,** as in "สมชาย ใจดีชื่อผู้รับทุน", where page layout takes the label for the next line of one paragraph.
- **Remarks in the margin do it too.** "แก้แล้ว", typed at the right end of a contract's second line, came out at that line's start, in the middle of the paragraph.
- **Headers leak today, by chance.** A printed header that OCR reads a little differently on each page, with the same stamp typed beside it, is removed or kept depending on how high the stamp sits, by a few points. Joined into one row, the two are matched exactly, and the misreads make each page's row differ.
- **Cells of a ruled table are right already,** at every size and height tried.

Decided by the user:
- **Typed text on a printed line always joins it,** from left to right, whatever its size and however far along the line it lies. Remarks in the margin are no exception.
- **Page furniture is told first, and lines are joined after.** The printed part and the typed part of a line near an edge are each judged on their own:

| Printed part | Typed part | Example | Output |
| --- | --- | --- | --- |
| Furniture | Furniture | A letterhead, and "เอกสารปกปิด" on every page | Neither |
| Furniture | Differs from page to page | "เลขที่รับ", and "101/2569" | The whole line |
| Differs from page to page | Furniture | "วันที่ 5 มกราคม 2570", and "เอกสารปกปิด" | The printed part alone |

- **The cost accepted:** a printed header stays on pages where a remark that differs from page to page is typed beside it.
- **The four local samples** may be used to check this ticket, on this machine, never by a sub-agent. Only numbers are kept, and the outputs are deleted afterwards.

Hints for building:
- **Four rules were tried.** Joining every typed row in `_lines_with_typed` mends the forms and makes more headers leak. Only changing the order leaves answers typed 6 points off the line apart from it. Joining in the body but not in the edge bands leaves the headers to chance.
- **The fourth is the one decided on:** `join_on_baselines` joins the engine's rows and the typed rows each among themselves, `remove_page_furniture` runs, and typed rows then join the nearest printed row whose middle lies within half a box height of theirs. It mended every form and every leaking header, and the 465 tests on OCR pages that were run with it passed. It removed "เลขที่รับ" from beside its number, so the second row of the table above is still to be built.
- **A typed number alone can pass for a page number.** "101/2569" at the top of a page, apart from its label, was removed today and with the fourth rule. Beside a printed label it is the label's value, and stays; "หน้า" beside a typed "2" is still a page counter.
- **Junk read in initials** must still make no line with text typed over them: `test_a_note_typed_over_initials_on_scans_stays` fails when every typed row joins.
- **Signing rows** are looked for with `join_on_baselines` in `_ocr_page`, before page furniture is removed, and need the whole line.

To check while building:
- Forms with answers of 10 to 20 points, from 6 points above the label to 6 below it.
- One form filled in for several people, which are copies of one page: labels and titles stay.
- Real PaddleOCR on such a form, which joins the corpus.
- The corpus and the four samples, before and after.

Found on the way, as ticket 64: a scanned form with much typed on it is not read with OCR at all, and loses its print. The user chose to do it next, and to deploy the two together.
