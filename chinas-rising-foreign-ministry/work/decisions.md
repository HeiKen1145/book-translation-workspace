# Translation decisions

- Authority source: `source/Chinas Rising Foreign Minis_ (Z-Library).docx`, accepted as the single supplied source. No duplicate PDF or EPUB is required.
- Authority QA: preserve the original hash; use `work/source-repaired.docx` only as a repaired working copy; reconcile conversion noise through reading order, grammar, quotations, citations, endnotes, and bibliography evidence. Log unresolved readings instead of guessing.
- Chinese note placement: retain the source endnote mapping in review data, but typeset the Chinese proof with true, continuously numbered per-page footnotes (OOXML `footnotes.xml`) rather than a manual chapter-end notes section.
- Footnote pagination: keep every footnote paragraph together (`w:keepLines`, with `w:keepNext` between multi-paragraph note blocks) so one note is not split across two pages when it fits on a page.
- Chapter 1 note 20: add a fixed page break before “此外，我曾在智库中为一位外交官工作”, keeping its reference and the complete note together on page 27 under LibreOffice pagination while leaving pages 1–25 unchanged.
- Pilot layout freeze: all Chapter 1 layout tokens other than the approved footnote no-split correction are frozen for subsequent chapters; change them only on explicit user instruction or publisher specification.
- Rendering toolchain: use bundled Codex Python and native Poppler with system LibreOffice through the translation-skill wrapper; do not use global Python packages, managed-runtime wrapper edits, or Word COM as the default exporter.
- Pilot: Chapter 1.
- Register: mainland academic Chinese.
- Term display: Chinese plus source form at first occurrence.
- Layout references: *The Cambridge History of China: The People's Republic* Chinese edition (two volumes) and Rudolf Hilferding's *Finance Capital* Chinese edition.
- Layout profile: use `work/style-profile.md`; combine the restrained black-and-white body typography of *Finance Capital* with the multi-level scholarly structure of the Cambridge history. Freeze after the Chapter 1 proof is approved.
- Chapter 1 approval: the user approved the bilingual review and Chinese proof on 2026-08-07. All 130 translatable Chapter 1 segments are frozen as `approved`; the 12 running-head segments remain `excluded`.
- Glossary freeze: terminology decisions already used in the approved Chapter 1 proof form the frozen baseline. New terms may be added for later chapters, but an approved existing Chinese equivalent may change only to resolve documented evidence or an explicit user/publisher instruction.
