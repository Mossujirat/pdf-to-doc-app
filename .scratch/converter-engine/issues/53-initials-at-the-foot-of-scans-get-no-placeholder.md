# 53: Initials at the foot of scans get no placeholder

**Parent:** Converter engine and CLI (v1) spec, in this feature folder.

**What goes wrong:** Initials signed at the foot of each page of a scanned contract are taken for page furniture, as a page number is, and dropped. The Markdown gives no sign that the pages were initialled. The user counts initials as signatures and wants them to get `[ลายเซ็น]`.

**Blocked by:** none

**Status:** needs-triage

**Split from:** ticket 47's last ticket (`.scratch/signatures-missed-on-scans/issues/04`), on 2026-12-01, when the user looked at the samples' crops.

**Why it is so today:** the pictures-inside-scans feature (its ticket 04) made initials at the foot page furniture. Before that, OCR read them as junk at the foot of nearly every page, which garbled the text there. Ticket 47's grilling recorded that the user counts them as signatures, and left them as they were.

**Seen on the samples,** on this machine, numbers only (2026-12-01):
- **The 10-page contract:** two marks of blue ink at the foot, in the same place on pages 2 to 10, about 370 to 545 points across and 760 to 800 points down. The layout model finds them as one picture on 7 of those 9 pages.
- **The signing page (page 10):** they lie beside ordinary rows, not a row to sign on, so ticket 47's ink rule does not take them either.

**To decide at triage**
- **What stands in:**
  - one `[ลายเซ็น]` on each initialled page;
  - or one note for the whole document, such as "initialled on every page".
- **Where it goes on the page:** at the foot, after the page's text.
- **Keeping the junk out:** whatever OCR reads in the initials must still go, as page furniture does today.
