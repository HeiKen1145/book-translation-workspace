# Translation decisions

- Authority source: `source/Revolution.epub`, supplied by the user; full Chinese translation authorization confirmed by the user on 2026-10-28.
- Bibliographic identity: *Revolution in the Air: Sixties Radicals Turn to Lenin, Mao and Che*, Max Elbaum, Verso, 2018 edition; original first published in 2002.
- Working Chinese title: [provisional title pending review].
- Source authority status: EPUB package, 35-item spine, 36 XHTML documents, 23 image resources, 2,992 internal links, and XHTML parsing passed structural checks. SHA-256 is recorded in `source-manifest.json`.
- Extraction: stable IDs are stored in `segments.jsonl`. The extraction yielded 3,109 segments, including 852 endnotes, 233 bibliography entries, and 555 index entries.
- Open source issue: extraction found 873 endnote targets but 852 referenced notes; retain all and reconcile the 21 unreferenced targets before final production.
- Pilot: Chapter 1, with the Introduction and Foreword used to establish register and terminology.
- Register: restrained mainland academic Chinese, preserving the author's movement history and political framing.
- Term display: Chinese form plus source form at first occurrence for key organizations, concepts, and people.
- Scholarly apparatus: translate discursive notes; retain original-language bibliographic entries and data; rebuild the index from approved translated entries.
- Images: preserve the 23 EPUB image assets and their spine placement; the current segment extractor does not attach standalone XHTML image elements to paragraph records, so a separate media manifest and placement map are required.
- Layout reference: the two supplied Chinese social-science reference PDFs; adapt the frozen 170 x 240 mm profile used in prior book projects after the pilot review.
