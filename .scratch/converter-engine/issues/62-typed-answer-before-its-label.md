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

**2027-01-01, built**

On `fix/typed-answer-on-its-line`. The ticket stays `ready-for-agent` until the release, as a known limitation on the what's-new page points to it, and a test lets one point only to open tickets. The release drops that limitation.

How it works:
- **`_lines_with_typed` in `ocr.py` sets every typed row on the nearest printed line** whose middle lies within half a box height of its own, from left to right. Text that reads another way than the print is left out: sideways text, and upright text on a page that was turned round to be read. Text typed upside down on such a page reads with the print, and joins it (`Row.upside_down`).
- **The row remembers what it was made of** (`Row.joined_from` in `layout.py`): the print, and each typed text. `remove_page_furniture` looks at each on its own, and puts what is left of them back on one line. So signing rows are whole from the start, and the fourth rule's order, furniture first and lines after, holds for what is removed.
- **`_with_their_lines` applies the table above.** A typed number beside print is looked at as text and not as a page number, unless the print ends in "หน้า".
- **Copies of one form** are told by the print and the answers apart, so answers that differ do not hide that the print is the same.
- **Junk read in initials** is looked at on its own too, and goes without the text typed over it. The rule in `_without_typed` that kept the two apart is gone.

Two rules were added to what was decided:
- **Typed text between two pieces of print stays** when the print does, though it repeats near the edge of another page. Left out, it would leave a hole in the sentence, as in "ข้าพเจ้า สมชาย ใจดี ตกลงรับทุน". It stayed before this work too.
- **Typed text that repeats beside print that is furniture goes with it at any height.** Typed text alone is found only in the edge band, and print further in, so a letterhead just below the band would have stayed for the sake of its stamp.

What follows from the decisions:
- A page number typed beside a printed footer, with no word for "page" in the print, now stays on every page, and the footer with it: it cannot be told from a received number.
- A remark typed more than two characters from its line makes that line a paragraph of its own, as a wide gap does on any page. The words are in order.

Checked:
- **Forms** with answers of 10 to 20 points, from 6 points above the label to 6 below it; a stamp at the same heights beside a header misread on each page; and one form filled in for three people. All are tests now.
- **300 made-up forms at random,** old code against new: no letter was lost or added.
- **The four local samples,** read once with PaddleOCR and converted with both: every letter is the same in all four. Three places changed, all in the 34-page one, where translations typed beside headings now come after them.
- **The corpus:** `answers-apart-scans` is new. The old code put its answers before their labels, and lost the line "เลขที่รับ 101/2569" on all three pages. The other 44 PDF files came out the same, to the byte in Markdown.

**2027-01-01, reviewed**

The review against this ticket found one fault, fixed with a test: an answer typed upside down on an upside-down scan, to read with its print, left its line. The old code had it right. The review of the code's standards led to clearer names and to docstrings brought up to date.

Left as they are, each found on made-up forms:
- **Page numbers typed beside a printed footer** stay with it on every page, where the old code removed both. This follows from the decision on "101/2569", and the two cannot be told apart surely: "เลขที่รับ 1/2570" can be on page 1. Content kept was put before furniture removed.
- **Several texts typed on one baseline are looked at as one,** however far apart. A stamp beside a typed number that differs stays with the number, as it did before this work, and "หน้า 1 เอกสารปกปิด" stays too. Told apart, a label typed on every page would go from beside the value typed after it.

On the final code, on Windows: mypy, the fast tests, 57 tests with real PaddleOCR and the slow test passed, and the samples, the corpus and the 300 forms came out as listed under "Checked". The checks in the Linux image are left to CI. The readings and outputs of the local samples were deleted.

**2027-01-01, after the reviews of pull request #50**

Five faults were found, each fixed with a test. The first three were new with this work, and seen on made-up forms before they were fixed:
- **An answer typed in two lines beside one label,** as an address, came out with its lines the wrong way round where the lower one starts further left. It is now read from the top line down.
- **Typed text joined print that runs up the page beside it,** such as a label in the margin, though it lay on other lines. Such print now takes no typed text.
- **A list marker after typed text was not looked for,** as in "ตรวจแล้ว (1)ขอบเขตของงาน". It is now, where the print starts; but not in what is left of a box that typed text was cut out of.
- **On a sideways page,** text typed to be read the other way round from the print joined it. A text-layer row now says how far a reader turns the page to read it (`Row.turn`, in place of `Row.upside_down`), which also replaces the test on a row's shape.
- **A printed line with typed text between its words** took the height of its tallest box as its own, so a header could stay at another height. It takes the median.

Split off, as ticket 65: the same answer typed near the edge of two pages, beside labels that differ, is taken for a stamp and lost. This follows from the third row of the table above, and the old code mostly lost it too.

The local samples were not converted again.
