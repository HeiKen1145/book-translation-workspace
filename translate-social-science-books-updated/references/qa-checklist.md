# Quality gates

## Source gate

- Source files exist under `source/` and hashes match the recorded values.
- The authority source is declared.
- Reading order, chapters, notes, bibliography, tables, figures, appendices, and index are inventoried.
- Conversion or OCR warnings are recorded, not silently corrected.

## Chapter gate

- Every in-scope segment has a status and target disposition.
- No unresolved `blocker` or `high` issue remains.
- Numbers, dates, names, citations, quotations, and note markers are compared with the source.
- Every quotation and documentary formula has been screened for an existing target-language original.
- Verified target-language originals replace back-translations and retain provenance; traditional-to-simplified conversion, punctuation, omissions, and textual variants are documented.
- Paraphrases are not presented as verbatim classical, legal, policy, or official text; unresolved matches appear in the issue workbook.
- Preferred terminology is applied consistently; provisional terms remain visible in the issue workbook.
- Chinese prose passes a separate readability review after the fidelity pass.
- The bilingual review document preserves stable segment IDs.

## Full-book gate

- Chapter headings, contents, notes, bibliography, tables, figures, appendices, and index reconcile with the source inventory.
- Cross-references and note backlinks resolve.
- Index entries point to final Chinese PDF pages and EPUB anchors.
- Front matter and metadata are internally consistent.
- Target-language-original records reconcile with the final quotation text, cited work, locator, and evidence source.
- The final `QA-REPORT.md` records the source hash, segment disposition, media disposition (including an explicit zero-body-image result where applicable), note/index reconciliation, and the exact render/visual evidence used.

## Format gate

- DOCX opens without a repair prompt and uses real styles, lists, fields, and links.
- Render every DOCX/PDF page and inspect at 100% for missing glyphs, overlap, clipping, blank pages, widows/orphans, table breaks, and header/footer drift.
- Verify that no single footnote appears on two pages. If a single footnote exceeds a full readable page, leave the title at the layout gate and report the blocker rather than splitting or reducing it invisibly.
- PDF text is selectable; bookmarks and internal links work; intended fonts are embedded.
- EPUB passes current EPUBCheck and is inspected at narrow and wide viewport sizes. Navigation, notes, images, and language metadata work.

## Completion rule

Do not call a deliverable publication-ready if the authority source, reference layout, required render review, or EPUB validation is missing. State the precise gate that remains open.
