# Project schema

## Directory layout

```text
<project>/
  source/              immutable inputs
  work/
    book.yaml
    source-report.json
    segments.jsonl
    terminology.xlsx
    issues.xlsx
    decisions.md
    assets/
  review/
  output/
  qa/
```

## `book.yaml`

Required keys:

- `project_id`, `source_title`, `source_author`, `source_language`, `target_language`
- `authority_source`, `authority_basis`, `authority_status`, `source_format`, `supporting_sources`, `pilot_chapter`
- `translation_register`, `term_display`, `scholarly_apparatus`
- `layout_reference`, `layout_reference_sources`, `style_profile_status`, `glossary_status`

## `segments.jsonl`

One UTF-8 JSON object per semantic unit:

```json
{"id":"ch01-p0001","chapter":"1","kind":"paragraph","source_locator":{"file":"source.docx","paragraph":366,"page":"14"},"source_text":"...","normalized_text":"...","target_text":"","status":"untranslated","term_refs":[],"target_language_original":null,"notes":[]}
```

Allowed `kind` values: `chapter_title`, `heading`, `paragraph`, `quotation`, `caption`, `table_cell`, `endnote`, `bibliography`, `index_entry`, `running_head`, `page_number`, `front_matter`.

Allowed `status` values: `untranslated`, `draft`, `reviewed`, `approved`, `retain_source`, `excluded`.

IDs are immutable. Splits use suffixes such as `ch01-p0001a`; merges list all source IDs in `notes`.

For material that may already exist originally in the target language, set `target_language_original` to an object:

```json
{"language":"zh-Hans","text":"夫物多则贱，寡则贵；散则轻，聚则重。","work":"《管子·国蓄》","locator":"第七十三篇","evidence":"https://...","status":"verified","normalization":"traditional_to_simplified; modern_punctuation","notes":"Matched by the full surrounding passage."}
```

Allowed original-text statuses: `candidate`, `verified`, `paraphrase`, `unresolved`, `not_applicable`. A `verified` record requires `text`, `work`, and `evidence`. Do not approve a segment with `candidate` restoration evidence. Log unresolved or materially variant readings in the issue workbook.

## Terminology workbook

Columns: `source_term`, `preferred_zh`, `variants`, `category`, `evidence`, `source_url`, `first_segment`, `status`, `notes`.

Statuses: `candidate`, `verified`, `approved`, `deprecated`, `blocked`.

## Issue workbook

Columns: `issue_id`, `segment_id`, `severity`, `category`, `source_excerpt`, `question`, `recommendation`, `decision`, `status`.

Use category `target-language original` for unresolved attribution, edition, textual-variant, or back-translation risks.

Severities: `blocker`, `high`, `medium`, `low`. Statuses: `open`, `resolved`, `accepted_risk`.
