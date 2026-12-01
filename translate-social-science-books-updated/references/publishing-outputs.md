# Publishing outputs

Generate all outputs from approved semantic segments, never by converting the final PDF back into another format.

## DOCX master

- Use true paragraph styles for title, chapter title, headings, body, block quote, caption, notes, bibliography, and index.
- Use chapter-level sections, mirrored margins when the layout reference requires them, and real page fields.
- Preserve the source's endnote chapter as semantic notes with bidirectional links unless the project explicitly chooses Word endnotes.
- When the project chooses page footnotes, emit real OOXML footnotes and keep each complete footnote together on one page; do not accept a split footnote as publication-ready.
- Keep editorial review comments out of the clean master.
- Export through Microsoft Word or the approved renderer, then inspect all page images.
- Ship a per-title `QA-REPORT.md`; its absence is a delivery-gate failure even when the DOCX and PDF open successfully.

## PDF

- Export from the approved DOCX master for this personal-research workflow.
- Require selectable text, correct metadata, bookmarks, functional links, stable page numbers, and embedded fonts where licensing allows.
- Render with Poppler and inspect every page. Do not claim PDF/X compliance unless a publisher supplies exact prepress requirements and the file passes a dedicated preflight.

## EPUB

- Produce reflowable EPUB 3 from semantic XHTML.
- Include package metadata, navigation, landmarks, chapter files, CSS, images, alt text, language attributes, noteref links, backlinks, bibliography anchors, and index anchors.
- Do not include print running heads or page furniture as body text.
- Do not embed commercial fonts without permission. Use a Chinese serif/sans fallback stack in CSS.
- Validate with the current EPUBCheck release and inspect the unpacked XHTML in a browser.

## Layout profile

Distill the user-provided Chinese reference book into explicit tokens: trim size, margins, body and display fonts, type scale, line spacing, paragraph indentation, heading rhythm, note treatment, tables, captions, running heads, folios, and chapter openings. When a reference PDF is a scan, image wrapper, or Calibre export, treat its media box and embedded font sizes as container measurements; infer proportions visually rather than copying those numbers as print specifications. Freeze the tokens only after the pilot chapter is approved.
