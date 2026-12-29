# The deploys of December 2026

**Status:** both deployed. Production runs `d12116a` since 29 December. The rounds before are in `.scratch/next-deploy-2026-11.md`.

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

Production runs `d12116a`.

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

## The next deploy

- **Converter-engine 56,** content near the edge still removed as page furniture, waits for the next piece of work, by the user's decision of 2026-12-29: it was never seen in a real file, and a deploy clears the counters. Its release entry is still to be written.
- **Read the counters first,** for web-service ticket 17's question: do visitors' browsers send uploads that are refused, such as `upload: null origin`? They have been counting since 29 December.
- **Still open from the launch:** a file near 50 MB through Funnel, and Funnel on IPv6.
