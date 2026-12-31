# 06: Notes and marks on scans kept as images

**Spec:** `.scratch/highlights-and-notes/spec.md`

**What to build:** With images kept, a scan's image shows its marks, but its notes only as icons. The notes now follow the image in the DOCX, and the `[หน้าสแกน]` placeholder in the Markdown.

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] In the DOCX, a kept scan's notes follow its image on an A4 page of their own.
- [ ] A kept scan without notes adds no page. There is no blank page either way: with a kept page before, a kept page after, a text page after, and as the last page.
- [ ] In the Markdown, the notes follow the placeholder and any trustworthy text on that page, and marks over that text show on it.
- [ ] A kept page whose text layer cannot be trusted still gives its notes.
- [ ] A mark on a kept page is counted, and never reported as lying over no text.
- [ ] Lowering kept images to fit the output limit works as before.
