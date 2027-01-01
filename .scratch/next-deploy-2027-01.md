# The deploys of January 2027

**Status:** deployed twice on 1 January. Production runs `98e5701`. The rounds before are in `.scratch/next-deploy-2026-12.md`.

## Deployed 2027-01-01

Production ran `ee25e29` before it, since 30 December.

| Ticket | PR | What it fixed |
| --- | --- | --- |
| converter-engine 29 | #45 | sideways text inside upright pages is read |
| tables-on-ocr-pages 12 | #46 | tables whose rules scan light are found |
| tables-on-ocr-pages 13 | #47 | tables with gaps in their rules stay whole, and filled cells are marked |
| converter-engine 20 and 36 | #48 | highlights, underlines, strikeouts and notes from PDF programs come out |
| converter-engine 61 | #48 | printed lines of a scan are no longer lost where typed text touches them |

- **The release,** PR #49, worded and approved by the user, twice: the review found that strikeouts drawn with a line tool or pen, and replies the file hides, are left out without a word. The known limitations now warn of both, and point to the new ticket 63. Others point to tickets 58, 59, 60 and 62, and to tables ticket 14.
- **Staging** passed its smoke test at `a42d72d` and was stopped. Six synthetic files of this round went through it too: `marks-and-notes`, `filled-form-scans`, `schedule-chart`, `light-rule-table-scans`, `broken-rule-table-scans` and `sideways-headers`. All finished, each with the same Markdown as on the developer's machine. The smoke test's own two files hold no highlight, note or typed answer.
- **The counters before it** held no conversion since 30 December, and 4 refusals as "other address: no origin", all within two seconds on 31 December. No upload was refused.
- **Afterwards:** `/health` answers `ok`, `/source-code` opens `a42d72d`, and the what's-new page shows the release.
- **`gmt`'s disk** has 16 GB free, 84% used. Docker's build cache holds 29.8 GB of it, 13.2 GB reclaimable. Other services on `gmt` use the same cache, so clear it only with the user's word.

## Deployed 2027-01-01, late in the evening

Production ran `a42d72d` before it, since that afternoon. The release is dated 2 January: the user chose not to wait for midnight, so the what's-new page showed that date about half an hour early.

| Ticket | PR | What it fixed |
| --- | --- | --- |
| converter-engine 62 | #50 | an answer typed on a scan comes out after its label |
| converter-engine 64 | #51 | print that a scan's text layer leaves out is read |

- **The release,** PR #52, worded and approved by the user. The known limitation of ticket 62 is gone, and the first one now also warns of ticket 65.
- **Staging** passed its smoke test at `98e5701` and was stopped. The smoke test's two files hold no typed answer on a scan. No other file went through staging this time: the test suite and the corpus had checked both tickets before their merge.
- **The counters before it** held nothing since the deploy of the afternoon: no conversion and no refusal.
- **Afterwards:** `/health` answers `ok`, `/source-code` opens `98e5701`, and the what's-new page shows the release.
- **How long it took:** about 4 and a half minutes for staging, smoke test included, and 15 seconds for production, whose image came almost whole from the build cache.
- **`gmt`'s disk** has 17 GB free, 83% used. Docker's build cache holds 28.8 GB of it, 12.2 GB reclaimable. Other services on `gmt` use the same cache, so clear it only with the user's word.

## The next deploy

- **Read the counters first,** for web-service ticket 17's question: do visitors' browsers send uploads that are refused, such as `upload: null origin`? They have been counting since 23:31 on 1 January, as each deploy starts them again. None was seen from 30 December until then, but nobody converted a file either.
- **Check `gmt`'s disk** before the next image build.
- **Still open from the launch:** a file near 50 MB through Funnel, and Funnel on IPv6.
