# 10: Row labels beside a ruled table

**Parent:** Tables on OCR pages spec, in this feature folder.

**Status:** ready-for-human

**Blocked by:** none

**Found by:** ticket 09, the final check on the real samples.

**What is wrong:** Budget sheets made in a spreadsheet often rule only the cells of their numbers. Each row's label, such as an item's name, lies level with its row but to the left of the rules. Only the ruled part becomes a table, and the labels are read apart from it:
- **On OCR pages and text pages alike.** The same made-up sheet gave the same wrong output on both.
- **The labels can be joined into one run of text,** with the line above the table in it too, so a reader cannot even count them off against the rows. Numbered labels come out as a list instead.

Nothing in the output warns of it. No text is lost, and every cell of the ruled part holds the right number.

**What to build:** The row labels come out as the table's first column, each in its own row, in Markdown and DOCX.

## Decided with the user, 2026-12-29

- **Row labels** are the table's first column. A row with none gets an empty cell.
- **Text to the right,** such as a percentage beside a total, is the table's last column, but only when the table has row labels on its left. It must be level with its row, as a label is. A row with none gets an empty cell.
- **Ruled tables side by side on the same rows** become one table, when the lines of their rows meet. Text above or below the shorter one's rules, such as its headings, goes to the column it lies in.
- **Text pages and OCR pages** follow the same rule.
- **When it is not sure,** the text stays outside the table, as today, with no label: a wrong guess would mix a paragraph with the numbers.
- **Rows with no rules at all,** such as a row of percentages under the table, stay lines of their own. Their label and numbers already share a line.
- **Unchanged:** incomplete tables, and headings above a table.

## Telling row labels from a paragraph beside a table

All of these must hold:
- [x] **Level:** in each row that has text beside it, the first line of that text is level with text in the row. A label's further lines stay in its row, as a wrapped cell's do. A row whose ruled cells are all empty, such as a heading within the sheet, has nothing to be level with: its text needs only to fit in the row.
- [x] **Enough rows:** at least 2 rows have such text, and at least half of the table's rows.
- [x] **Not a paragraph:** the text is not running text, whose lines nearly all fill their width and which runs on above or below the table. Set by measuring: at least 70% of its lines wrap, and it runs on into the line above or below. See the comments.

Right-hand text needs only to be level and to fit in its row, once the left side has passed. A stamp or a sideways header beside a table, taller than its row, is not such text.

## Tests

- [x] **Fast tests through the conversion function,** each on a scan, a page with an untrusted text layer and a text page:
  - labels with a heading, without one, and with a row that has none;
  - a label of two lines;
  - a percentage column on the right with only some rows filled;
  - two ruled tables side by side, the shorter one with its headings above its rules.
- [x] **These stay as they are:**
  - a paragraph beside a table, on each side, whose lines are level with its rows. Tables of 2 and 3 rows are the hard ones;
  - text beside one row only;
  - right-hand text with no labels on the left;
  - side-by-side tables whose rows do not meet;
  - an incomplete table with text beside it.
- [x] **DOCX** read back with the label column, and uncertain text in a label marked and counted.
- [x] **A synthetic corpus document** of such a budget sheet, with reference text, on a scan and on a text page. The text-page gate still holds.
- [x] Checked by breaking the code on purpose: each condition above has a test that fails without it.
- [x] Run pytest, mypy, `pytest -m ocr`, the harness, and the checks in the Linux container.

## Final check on the samples

- [x] The user allowed converting the four samples on this machine for this ticket, once more at the end included. The terms: no sub-agent; nothing committed or sent; counts only here; outputs and captured rows deleted after.
- [x] The 16 tables below have their labels, checked against the page images. Every other table is unchanged.

## At the release

The work is done. The status stays `ready-for-human` until then, as the known limitation still points here.

- [ ] Drop the known limitation that points to this ticket in `releases.py`, and write the entry together with converter-engine ticket 56's.

## Comments

**2026-10-30, triage**

- **After the next deploy:** the user chose to leave it for a later version. See `.scratch/next-deploy.md`.
- Status stays `needs-triage` until then.

**2026-12-29, grilled and measured on the four samples (counts only)**

- **65 ruled tables hold text.** 16 have their labels set apart, on 4 pages of the 110-page contract. Ticket 09 counted 15 on 3 pages, and missed one on a page before them. Two of the 16 are small tables that lie between the labels and the table of amounts, on one page.
- **Labels are level with their rows:** the first line of each is within 0.21 font sizes of text in its row. Second lines of wrapped labels lie about 1.8 away. On the most broken scan, text beside the grid is up to 12 away.
- **The first two conditions, tried as a draft** at a third of a font size, took all 16 and none of the other 49. Of the 16, two have a row with no label (3 of 4 rows and 4 of 5 filled).
- **Distance from the rules says nothing:** labels end from 0 to 32 font sizes left of them.
- **Right-hand text** lies beside 8 of the 16, 1 or 2 rows each. Beside other tables, only a sideways page header, on 4 pages, and marks on the broken scan.
- **The side-by-side tables' row lines meet** within 0.15 font sizes, 2 pairs. The gap between them is 6 font sizes and holds no text.
- **Two things the samples do not hold:** a ruled table on a text page, and a paragraph beside a ruled table. Both rest on made-up pages.
- **By chance alone,** in a geometry-only simulation, a paragraph beside a table passes the level test on 20% of tables of 2 rows, 10% of 3 rows and 5% of 5 rows. Hence the third condition.
- **How label lines end:** on 14 of the 16, at most half reach the longest one's end. On the other 2, the labels end nearly level: 3 of 3 lines, and 3 of 4. So level ends alone do not tell a paragraph.
- **The existing tests** hold two tables of 2 rows beside a paragraph (`test_ocr_tables.py`); the draft took neither for labels, but 1 of their 2 rows was level.

**2026-12-29, built**

- **Where:** `row_labels.py`, one rule for both page kinds, called on OCR pages after incomplete tables are set aside. Text pages now keep their tables in the same `Grid` type.
- **The four samples (counts only):** all 16 tables have their labels in the right rows, checked against the page images: 2 pairs are joined, and shares are in the last column. The other 49 are unchanged. Three of the four files come out byte for byte the same; in the 110-page contract only the 4 pages with these tables changed, and each holds the same characters as before.
- **A real paragraph beside a table,** the samples' columns of text with a made-up table beside them at random, is still taken for labels sometimes:

  | Pages | Rows of the table | Without the paragraph rule | With it |
  | --- | --- | --- | --- |
  | Set in columns | 2 | 15.0% | 3.7% |
  | Set in columns | 3 | 10.2% | 2.5% |
  | Set in columns | 5 | 4.1% | 1.5% |
  | One column, lists and forms included | 2 | 10.9% | 8.3% |
  | One column, lists and forms included | 3 | 9.2% | 7.2% |
  | One column, lists and forms included | 5 | 4.5% | 3.5% |

  No such table is in the samples.
- **Text to the right** passes the paragraph rule too: the tests above ask for a paragraph on each side.
- **Found by the review and fixed:** on text pages, a paragraph across the page above a sheet was cut at the table's edge and hid its labels; two tables were joined across a third that lay between them; and labels beside the 2 filled rows of a mostly empty table were taken.
- **Known limits:**
  - A wrapped label keeps a line break where its first line ends well short of the rules, as in any cell. 3 labels on the samples do.
  - On text pages, PyMuPDF finds no ruled table of a single column, so one stays as lines, as before.

**2026-12-30, fixed after the review of PR #42**

- **A paragraph under the shorter of two tables side by side** went into their cells, and on text pages was split among them. Such text must now fit in its column, be no part of a line that runs on past the shorter table's sides, and be no paragraph; or else the tables stay apart.
- **Across an incomplete table,** a table took labels, or joined another. Neither happens now.
- **A header printed down the page** beside a table kept all its labels, or all its shares, outside. Only the header stays outside now.
- **A cell merged down several rows** could keep every label outside, when a heading within the sheet lay beside its first row.
- **Two shares in one row** were run together. The right-hand column now keeps every line break.
- **Found by the second review:** text printed down the page under the shorter of two tables stopped the conversion with an error, and a label on a scan lost a dash or bullet that OCR did not read, which a line of the page gets back.
- **Found by the third review:** a heading midway over two columns was printed in both; on text pages, short words printed down the page could join the labels, and labels padded with spaces up to the rules stayed outside; on scans, a number read joined to its label lost the space it gets back on a line of the page.
- **Left as it is:** a note of two lines under the shorter of two tables, each as narrow as one column and level with a row, is taken into its cells. Nothing tells it from two rows of a column without rules, and no text is lost.
- **The four samples again,** on the user's word: on every page the fixed rule gave the same tables, cell by cell, as the one checked against the page images. Nothing of them was kept.
- **Random made-up pages,** 163,196 of them: the rule never failed, and no text was lost or doubled. The same run failed on 31 of 18,123 pages with the code that had the error.
