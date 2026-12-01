---
name: translate-social-science-books
description: Translate English social-science monographs from PDF, EPUB, DOCX, or another recoverable book format into publication-quality Simplified Chinese. Use for single-source or multi-source ingestion, source inspection and repair, structure-preserving extraction, terminology research, restoration of existing target-language originals, chapter-by-chapter bilingual review, scholarly apparatus preservation, and production of editable DOCX, searchable PDF, and reflowable EPUB deliverables.
---

# Translate Social Science Books

Build every book from an immutable source, a structured segment store, and explicit terminology decisions. Treat fidelity, scholarly apparatus, and layout as separate quality gates.

## Route the task

- Read `references/source-ingestion.md` before inspecting or extracting a new source.
- Read `references/translation-policy.md` before translating or revising prose.
- Read `references/original-text-restoration.md` whenever the source quotes, translates, or paraphrases material that may already exist originally in the target language.
- Read `references/project-schema.md` before creating or modifying project data.
- Read `references/qa-checklist.md` before a chapter gate or final delivery.
- Read `references/publishing-outputs.md` before generating DOCX, PDF, or EPUB.
- Use the PDF skill for PDF extraction/rendering, the Documents skill for DOCX creation and visual QA, and the Spreadsheets skill for terminology or issue workbooks.
- On Windows, run `scripts/check_book_toolchain.ps1 -Json` before production rendering and use `scripts/render_book_docx.ps1` for DOCX-to-PNG/PDF QA. These scripts resolve the bundled Codex Python and native Poppler directly, then locate LibreOffice without changing global PATH.

## Workflow

1. Inspect the source with `scripts/inspect_book.py`. Record format, SHA-256, text availability, structural parts, images, tables, notes, and warnings.
2. Initialize one project per title with `scripts/init_book_project.py`. Never edit a file under `source/`.
3. If a DOCX has invalid internal hyperlink relationships, create a repaired copy with `scripts/repair_docx.py`; never repair in place.
4. Extract into stable JSONL segments. For the current converter-style DOCX, use `scripts/extract_docx.py` and keep paragraph indices and source page markers.
5. Build the terminology workbook before translating a pilot chapter. Copy `assets/build_project_workbooks.mjs` into a task-local tools directory, connect that directory to the bundled Node modules as required by the Spreadsheets skill, and render both sheets for visual QA. Verify official institutions, policies, established Chinese editions, personal names, and theoretical concepts. Do not guess unresolved proper nouns.
6. Attach terminology references to segments with `scripts/annotate_terms.py`.
7. Screen quotations, laws, policies, speeches, treaties, classical texts, and other documentary language for an existing target-language original. Restore the verified original instead of back-translating it; record provenance and textual variants as specified in `references/original-text-restoration.md`.
8. Translate by complete semantic unit while preserving segment IDs, citations, note markers, quoted material, emphasis, and argument strength. Set segment status explicitly.
9. Run five passes: coverage, fidelity, target-language original restoration, Chinese academic style, and terminology consistency. Put material uncertainty in the issue workbook.
10. Produce a bilingual chapter-review DOCX, terminology workbook, issue workbook, and Chinese proof PDF. Freeze the glossary and style profile only after user approval.
11. Generate the full editable DOCX, searchable PDF, reflowable EPUB, and rebuilt Chinese index from the same approved segment store.

## Source gate

- Accept one complete source file as the authority; do not require a duplicate PDF, EPUB, or DOCX solely for cross-format confirmation.
- Rank sources by recoverability and provenance, not extension alone. Record whether the authority is publisher-native, author-supplied, converted, scanned, or otherwise derived.
- When the only source is converted or structurally noisy, apply heightened internal QA: preserve the original, render representative pages, reconcile headings and scholarly apparatus, cross-check quotations and bibliographic data internally, and log every unresolved ambiguity.
- If only a scan is available, require OCR plus page-image verification. Do not silently translate low-confidence OCR.
- If the supplied file is incomplete or cannot support reliable reading-order recovery, proceed only with inspection and repair; label translation provisional until the source gate is satisfied.

## Translation gate

- Use mainland Simplified Chinese academic prose unless the project configuration says otherwise.
- Localize terminology, not the author's position. Preserve claims, qualifications, uncertainty, criticism, and rhetorical force.
- Show the English, pinyin, or abbreviation at first occurrence for core concepts and proper nouns; use the approved Chinese form thereafter.
- When quoted or documentary material originally exists in Chinese, use the verified Chinese original rather than a Chinese back-translation of its English rendering. If no unique original wording can be established, do not fabricate a classical or official quotation; label it as a paraphrase or log it as unresolved.
- Translate discursive notes. Preserve author-year citations, locators, and original-language bibliography entries.
- Record every omission, non-translated element, correction, and editorial interpolation explicitly.

## Delivery gate

- Require 100% segment disposition: translated, intentionally retained, or excluded with a reason.
- Require note, citation, table, figure, appendix, and index reconciliation.
- Require DOCX structural checks and full-page render inspection, searchable PDF checks, and current EPUBCheck validation.
- Represent publisher-facing footnotes/endnotes as true OOXML note parts, not footer text or a manually appended notes section. Render them in LibreOffice and verify their placement in Microsoft Word when the deliverable is high stakes.
- Do not claim publication-ready status when the declared authority is incomplete, the reference layout is unresolved, or required visual QA is missing.

## Script quick start

```powershell
python scripts/inspect_book.py <source-file> --json <report.json>
python scripts/init_book_project.py <source-file> --project-root <directory>
python scripts/repair_docx.py <source.docx> <repaired.docx>
python scripts/extract_docx.py <repaired.docx> --output <segments.jsonl> --chapter 1
python scripts/annotate_terms.py <segments.jsonl> <terminology-seed.json> --output <segments.jsonl>
python scripts/validate_project.py <project-directory>
pwsh -File scripts/check_book_toolchain.ps1 -Json
pwsh -File scripts/render_book_docx.ps1 -InputPath <proof.docx> -OutputDir <render-dir> -EmitPdf
```

Use the bundled Codex Python runtime for these scripts. Do not install project-global Python packages or edit managed runtime wrappers. Keep book-specific data out of this skill.
