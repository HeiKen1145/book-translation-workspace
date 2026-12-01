# Source ingestion

## Authority selection

A single complete file may be the authority. Never block a project merely because the same edition is unavailable in a second format.

Prefer, in order of recoverability rather than as a hard requirement: semantic publisher EPUB; publisher text PDF; publisher or author DOCX; converted DOCX or extracted text; scanned PDF after OCR. Override this order when provenance, completeness, or visible page evidence makes another source safer.

Record the chosen source, its format, provenance, authority basis, and QA status in `book.yaml`. Keep every input immutable and compute SHA-256 before work begins. Treat additional files as supporting sources only when they actually exist.

For a converted or otherwise noisy sole source:

- repair only a working copy and retain the original hash;
- verify package integrity and reading order;
- render representative front matter, chapter openings, body pages, notes, bibliography, and index pages when present;
- reconcile headings, note markers, citations, quotations, names, dates, and bibliography entries internally;
- use grammar and cross-reference evidence to correct conversion artifacts one by one; never apply blind global substitutions;
- mark unresolved readings in the issue workbook and lower the confidence status instead of inventing text.

## PDF

- Detect whether representative pages contain selectable text.
- Preserve page numbers and coordinates or block order so citations and index entries remain traceable.
- Remove running headers, footers, and page numbers only in the normalized layer.
- Keep images at source resolution and retain captions and source notes.
- For scans, retain OCR confidence and flag low-confidence names, numbers, and non-Latin text.

## EPUB

- Parse the package manifest, spine, navigation document, XHTML, notes, images, and metadata.
- Preserve semantic order, element type, anchors, links, emphasis, and language attributes.
- Ignore display CSS when it conflicts with semantic reading order; retain it only as a visual reference.
- Produce a media manifest with item ID, path, MIME type, dimensions, SHA-256, reference locations, role, and disposition. Classify each item as body figure, cover, title art, logo, advertisement, inline glyph, or unresolved. Confirm the body-figure count against rendered spine pages before declaring the source gate passed.

## DOCX

- Test the ZIP package before using a high-level library.
- Inventory paragraphs, styles, section breaks, tables, drawings, media, footnotes, endnotes, comments, hyperlinks, and tracked changes.
- Treat thousands of unstyled paragraphs, page-by-page sections, repeated running heads, and split words as conversion warnings.
- For relationships targeting `#bookmark`, replace relationship-based links with `w:anchor` links in a repaired copy and remove the invalid relationships.
- Verify the repaired package with ZIP validation and a fresh `python-docx` open.

## Other formats

- Preserve the original file and inspect its container, metadata, text availability, embedded media, and navigation before conversion.
- For HTML, Markdown, plain text, RTF, ODT, MOBI, AZW3, or another format, choose a format-specific parser or create an explicit normalized EPUB, HTML, or DOCX working copy. Record the tool, version, command, and output hash.
- Do not claim semantic preservation merely because conversion succeeds. Verify reading order, notes, tables, figures, emphasis, and links against the original representation.
- If no trustworthy parser or visual representation is available, stop at inspection and record the source-gate limitation.

## Normalization

- Never alter the source layer.
- Normalize layout-driven word breaks only when visible layout, grammar, dictionary evidence, quotation matching, or scholarly-apparatus cross-checking confirms the join.
- Do not perform global `I` to `1`, punctuation, name, or capitalization replacement.
- Preserve exact source text in each segment and put normalized text in a separate field.
