# The deploys of December 2026

**Status:** all three deployed. Production runs `ee25e29` since 30 December. The rounds before are in `.scratch/next-deploy-2026-11.md`.

## Deployed 2026-12-26

Production ran `24b8cf0` before it, since 11 November, and `3051620` after it.

| Ticket | PR | What it fixed |
| --- | --- | --- |
| converter-engine 38 | #32 | signatures, stamps and pictures inside scans get placeholders |
| converter-engine 44 | #33 | page furniture left on scans, at another height on some pages |
| converter-engine 45 | #34 | bullets and dashes before list items that OCR does not read |
| converter-engine 47 | #35 | signatures the layout model misses, in coloured and black ink |

- **The release,** PR #36, worded and approved by the user. The known limitation on pictures in scans points to tickets 51 and 52, and the one on page furniture to 48.
- **Ticket 48 was put off** by the user on the same day, so that the deploy waited for nothing.
- **What came with it:** ticket 38 brought a fault that emptied some damaged scans. It was live until the next deploy (ticket 55).
- **The counters before it** held 21 refusals as "another site" and no conversion since 14 December, which led to web-service ticket 17.
- **`gmt`'s disk** had 17 GB free afterwards, 83% used. Check it before the next image build, which takes several GB.

## Deployed 2026-12-29

Production ran `d12116a` until the next day.

| Ticket | PR | What it fixed |
| --- | --- | --- |
| web-service 17 | #37 | the counters tell refused uploads from scanners; visitors see no difference |
| converter-engine 35 and 40 | #38 | misreads that look right, in Thai words and in numbers, are marked more often |
| converter-engine 55 | #39 | damaged scans no longer come out empty; copies of one form keep their title more often |

- **The release,** PR #40, worded and approved by the user. It tells visitors to convert damaged scans again if they did so from 26 December on.
- **Staging** passed its smoke test at `d12116a` and was stopped.
- **The counters before it** held 1 conversion, of 5 text pages, and no refusal since 26 December, so no visitor met ticket 55's fault.
- **Branches:** the four merged branches were deleted locally and on GitHub.
- **Checked again later that day:** `/health` answers `ok`, `/source-code` opens `d12116a`, and the what's-new page shows both releases.

## Deployed 2026-12-30

Production runs `ee25e29`.

| Ticket | PR | What it fixed |
| --- | --- | --- |
| converter-engine 56 | #41 | lines near the edge of signed cards, and titles of forms, are removed as page furniture less often |
| tables-on-ocr-pages 10 | #42 | row labels beside a ruled table are in the table, as are shares to its right and tables side by side |

- **The release,** PR #43, worded and approved by the user, twice: the review found that the first wording promised more than the code does. The known limitation on tables that rule only their numbers is reworded, and points to the new tables ticket 11.
- **Staging** passed its smoke test at `ee25e29` and was stopped. The synthetic `budget-sheet` went through it too, with a CER of 0.000 on the text page and 0.008 on the scan, in Markdown and DOCX.
- **The smoke test's check "DOCX as written"** reads only the text outside tables, so it counts missing text in any file with a table. The two files it uses have none. Keep that in mind before adding a file to it.
- **The counters before it** were empty: no conversion and no refusal since 29 December.
- **Afterwards:** `/health` answers `ok`, `/source-code` opens `ee25e29`, and the what's-new page shows the release. `gmt`'s disk has 18 GB free, 81% used.

## The next deploy

- **Read the counters first,** for web-service ticket 17's question: do visitors' browsers send uploads that are refused, such as `upload: null origin`? They have been counting since 30 December, as each deploy starts them again.
- **Still open from the launch:** a file near 50 MB through Funnel, and Funnel on IPv6.
