# Target-language original restoration

Use this gate whenever an English source quotes, translates, or paraphrases material that may originally exist in the target language.

## Candidate screening

Flag passages attributed to target-language classical works, laws, regulations, policies, treaties, speeches, institutions, slogans, archival documents, and named historical figures. Also flag passages whose source citation says “translated from,” “as in,” or cites a translation of a target-language work.

## Evidence order

1. Primary official text, critical edition, facsimile, or authoritative corpus.
2. Authoritative scholarly edition or institutionally maintained transcription.
3. Reliable secondary transcription, explicitly marked as such.

Do not treat search snippets, quotation aggregators, or an AI translation as final evidence. Use them only to locate a stronger source.

## Matching rule

Confirm the work, chapter or section, surrounding context, and proposition. Prefer the edition underlying the author's cited translation when identifiable. When editions differ materially, preserve the reading best aligned with the cited source and record the variant; do not splice attractive wording from several editions.

## Rendering rule

- Insert the verified target-language original instead of back-translating the English rendering.
- For Simplified Chinese output, convert character forms mechanically and add modern punctuation according to the project style. Preserve wording, syntax, omissions, brackets, and uncertainty.
- Retain the author's own citation and page locator. Store the restoration evidence separately; do not replace the author's bibliography with a newly found website.
- If the English compresses or paraphrases several original passages, write a paraphrase without quotation marks and record `status: paraphrase`.
- If no unique wording can be verified, keep the passage unresolved in the issue workbook. Never fabricate a classical, legal, or official quotation.

## Segment record

Populate `target_language_original` with `language`, `text`, `work`, `locator`, `evidence`, `status`, `normalization`, and `notes`. Use `verified` only after opening the evidence and checking surrounding context.

## Gate checks

- No verified original remains as a back-translation.
- No paraphrase is formatted as a verbatim quotation.
- Every restored quotation has work, locator, and evidence metadata.
- Character conversion and punctuation are the only unlogged normalizations.
- Textual variants and unresolved matches are represented in the issue workbook.
