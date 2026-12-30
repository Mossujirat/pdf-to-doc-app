# 11: Row labels still outside, or text taken for them, after ticket 10

**Parent:** Tables on OCR pages spec, in this feature folder.

**What goes wrong:** Ticket 10 puts the row labels beside a ruled table in the table. A few cases it leaves can still give a wrong table, with nothing in the output to say so.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 10, on 2026-12-30, at the release. Each was measured or shown with made-up pages. None was seen on the samples, where all 16 such tables come out right.

**Text taken into a table that is not its own:**
- **A paragraph beside a table,** when its lines happen to be level with the rows. With the samples' own text and a made-up table set beside it at random, 1.5% to 3.7% of the tables took it on pages set in columns, and 3.5% to 8.3% on pages of one column, lists and forms included. Tables of 2 rows are the worst.
- **A note of two lines under the shorter of two tables side by side,** each line as narrow as one column and level with a row. Nothing tells it from two rows of a column without rules.

**Labels left outside, as before ticket 10:**
- **When the table is not sure of them:** they are not level with the rows, stand beside fewer than half of them, or one is boxed together with its amount.
- **A ruled table of a single column on a text page:** PyMuPDF's table finder does not find it, so it stays as lines.
- **Two tables side by side whose row lines are more than a third of a font size apart** stay two tables.

**Not a fault, but noticed:** a wrapped label keeps a line break where its first line ends well short of the rules, as in any cell. 3 labels on the samples do.

**To decide at triage**
- Whether a real file shows any of this. Without one, more rules may cost more than they give.
- Whether text taken in with little to go by, such as beside a table of 2 rows, should be marked as uncertain.
