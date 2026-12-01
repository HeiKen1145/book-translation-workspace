# 翻译进度与QA记录

日期：2026-10-28

## 书源状态

- 权威书源：`source/Revolution.epub`
- SHA-256：`631ac0575008663b95820ff1fe5ff96c70128339b7fe59fafff389264de0055b`
- EPUB结构检查：通过。35项spine文档；36个XHTML均可解析；23个图像文件均被引用；2,992个内部链接无缺失目标、失效锚点或重复ID。
- 抽取统计：3,109个稳定片段；约176,852个英文词；852个注释标记；233条书目；555条索引记录。

## 已完成批次

- `06_foreword`：32/32片段已翻译并通过覆盖检查。这是Alicia Garza撰写的独立前言，不是作者序言。
- `07_preface`：26/26片段已翻译并通过覆盖检查。
- `introduction`：正文55段及注释结构共69条记录，均已处置；覆盖检查通过。正文7个注号与7条原书书目注释对应，顺序一致。
- `1`：正文101段、章标题1项和小标题1项，共103个正文结构单元，现均为`reviewed`。本章146条尾注现已全部处置：73条正文实际引用书目保留原文；72条与实际注释相同的EPUB回链副本及1条误抽取的章标题副本明确标记排除。因此本章的翻译覆盖与注释映射完整，但仍须完成独立的语义复核和出版质量门，不能仅凭状态标记宣布通过。
- 当前合并进度快照：`work/segments.progress-v11.jsonl`（376条记录已合并）；源层`work/segments.jsonl`保持不变。
- `2`：正文62项（含章标题和小标题）均为`reviewed`；40条尾注均已处置，其中20条实际引用注释保留或翻译说明性文字，20条重复回链副本标记为`excluded`。`validate_segments.py --chapter 2`通过，20个正文注号与20条实际注释按序对应。当前综合快照已更新为`work/segments.progress-v16.jsonl`（478条记录已合并）。
- 另行核对结构：`acknowledgements`下的5条记录是独立致谢前置内容，不是附录或索引；`31_appendix`下的21条记录是附录《新共产主义运动组织词汇表》，尚未翻译。索引为单独的555条记录，尚未重建。

## 注释映射问题

EPUB尾注文件的回链导致抽取器为导言生成了重复、未被正文引用的目标。`fn-0001`是“Introduction”结构标题而非注释；`fn-0003/5/7/9/11/13`分别重复其前一条偶数编号引文。导言正文实际引用`fn-0002/4/6/8/10/12/14`。因此保留7条实际书目注释原文，排除标题及7条重复回链记录，并保留稳定ID及本处置记录。全书其余未引用注释目标仍待逐章对账，不作批量删除。

第一章注释结构已逐项核验：正文引用锚点`ch1fn…`对应的书目条目均保留原文；`reverse-note…`目标逐项与相应原注比较，完全重复者标记`excluded`。`fn-0015`是第一章标题的结构性回链副本，已单独排除；`fn-0160`是第一章最后一条实际引用书目，后续`fn-0161`属于第二章标题，没有误判为重复。处置明细位于`translations-ch01-notes-part01.jsonl`和`translations-ch01-notes-part02.jsonl`。第一章73个正文注号均按序对应73条保留书目注释。

## 文本审计

- 已译中文目标中未发现与英文源段落完全相同的复制内容。
- 完全保留源文的记录仅为明确标记为`retain_source`的书目型注释，符合保留书目信息的要求。
- 已译目标之间未发现整段完全重复。
- 以上检查是机械性筛查，不代替逐句语义审校。

## 未通过/未完成门槛

- 第一章及其尾注尚未完成；其余章节、附录、全书尾注和索引尚未翻译或重建。
- 23幅图片已确认存在并被引用，但抽取脚本未生成逐项位置映射；仍需将spine位置、图片锚点、标题及替代文本对回源书。
- 21个全书未引用注释目标需在注释库中逐项复核。
- 尚未生成DOCX、PDF或中文EPUB；尚未执行成品渲染、视觉审计或最终EPUBCheck。
- 因此本项目当前状态为“分章节翻译进行中”，不是完整译本或出版就绪状态。

## 本轮更新：第三章完成（progress-v22）

- 第三章正文结构单元 `3-s0001` 至 `3-s0124` 已全部处置：124项中，标题/正文共124项为 `reviewed`。
- 第三章尾注 `fn-0201` 至 `fn-0300` 已全部处置：`fn-0201` 为章标题回链并排除；其余49个奇数编号为与前一偶数编号完全重复的 EPUB 回链副本并排除；49个偶数编号实际注释中，说明性引导语已译为中文，书目数据和引文信息按原文保留。
- `tools/validate_segments.py segments.progress-v22.jsonl --chapter 3` 通过：无重复ID、无缺字段、无未处理片段、无空译文；正文注号与尾注目标数量均为50，顺序一致。
- 本章仍未进入出版级语义复核、成品排版或视觉QA；当前快照只表示翻译结构完成。
- 源文异常记录：`3-s0077` 的 `Brown Beretsm– adid`、`3-s0084` 的 `Wounded Kneeh`、`3-s0106` 的 `revolutionit`、`3-s0121` 的 `beyonLd` 为源书结构/拼写噪声；译文按上下文恢复含义，源文件未修改，后续QA须保留问题记录。

下一工作单元为第四章 `4-s0001` 起，沿用相同的正文—尾注分离与回链排除流程。

## 本轮更新：第四章完成（progress-v24）

- 第四章正文 `4-s0001` 至 `4-s0072` 已全部处置：72项均为 `reviewed`。
- 第四章尾注 `fn-0301` 至 `fn-0342` 已全部处置：`fn-0301` 为章标题回链并排除；其余20个奇数编号为重复回链副本并排除；20个偶数编号实际注释中，说明性引导语已译为中文，书目和引文数据按原文保留。
- `tools/validate_segments.py segments.progress-v24.jsonl --chapter 4` 通过：无重复ID、无缺字段、无未处理片段、无空译文；正文注号与尾注目标数量均为21，顺序一致。
- 当前仍未生成正式DOCX、PDF或中文EPUB；第四章通过的是翻译结构门，不是出版级成品门。

下一工作单元为第五章，先读取其正文和尾注边界后继续。

## 本轮更新：第五章完成（progress-v29）

- 第五章正文 `5-s0001` 至 `5-s0074` 共74项，全部为 `reviewed`。
- 第五章尾注 `fn-0343` 至 `fn-0392` 共50项全部处置：`fn-0343` 为章标题回链并排除；其余24个奇数编号为与前一偶数编号完全重复的EPUB回链副本并排除；25个偶数编号实际注释中，说明性引导语已译为中文，书目数据和引文信息保留原文。
- `tools/validate_segments.py segments.progress-v29.jsonl --chapter 5` 通过：无重复ID、无缺字段、无未处理片段、无空译文；正文注号与尾注目标数量均为25，顺序一致。
- 当前仍处于分章节翻译阶段；未生成正式DOCX、PDF或中文EPUB，且本章尚未完成独立语义复核与排版视觉QA。

下一工作单元为第六章。

## 本轮继续：第六章进行中（progress-v30）

- 第六章已完成正文 `6-s0001` 至 `6-s0020`，共20项，全部为 `reviewed`。
- 第六章当前仍有 `6-s0021` 之后的正文以及 `fn-0393` 至 `fn-0432` 尾注未处置；不得将本章标记为完成。
- 当前最新可恢复快照：`work/segments.progress-v30.jsonl`。
- 下一断点：第六章正文 `6-s0021`；完成正文后再按偶数实际尾注、奇数重复回链和章标题回链的规则处理该章尾注。

## Chapter 6 complete (progress-v32)

- Chapter 6 body and endnotes are fully disposed: 62 reviewed body segments, 20 retained bibliographic endnotes, and 20 structural/reverse-link endnote rows excluded.
- `tools/validate_segments.py segments.progress-v32.jsonl --chapter 6` passed; note-marker sequence matches the source (20/20).

## Chapter 7 complete (progress-v40)

- Chapter 7 body segments `7-s0001` through `7-s0076` are reviewed.
- Chapter 7 endnote range `fn-0433` through `fn-0468` is fully disposed: chapter-title/reverse-link rows excluded; bibliographic notes retained in source language; explanatory note `fn-0434` translated.
- `tools/validate_segments.py segments.progress-v40.jsonl --chapter 7` passed; note-marker sequence matches the source (18/18).
- No formal DOCX, PDF, EPUB, or publication-ready status is claimed yet. The next work unit is Chapter 8.
## Chapter 8 complete (progress-v46)

- Chapter 8 body segments `8-s0001` through `8-s0076` are reviewed.
- Image captions `8-s0077` through `8-s0096` are translated and retained as caption records.
- Chapter 8 endnote range `fn-0469` through `fn-0482` is fully disposed: the chapter-title row and odd reverse-link rows are excluded; actual bibliographic or explanatory notes are retained/translated.
- `tools/validate_segments.py segments.progress-v46.jsonl --chapter 8` passed: no unresolved segments, no empty targets, and source/target note-marker sequences match (7/7).
- This is a translation-structure gate only. Publication-level semantic review, image-to-source audit, full-book layout, DOCX/PDF/EPUB generation, and final visual QA remain open.

## Chapter 9 in progress (progress-v46)

- Chapter 9 contains 174 source records, including 78 endnote records; all remain untranslated in the current snapshot.
- The next work unit is `9-s0001` onward, with chapter body, captions if present, and endnotes processed separately.

## Full translation disposition update (2026-10-28, progress-v84)

- Processed the remaining Chapter 13-16 body text, 66 Chapter 14/16 endnote rows, front matter, contents, acknowledgements, the appendix, and 555 source index rows.
- Full segment validation on `work/segments.progress-v84.jsonl`: 3,109 segments, no duplicate IDs, missing fields, unresolved statuses, empty targets, or missing note rows. The 426 source and target note markers match in sequence. This is a structural coverage result, not a semantic or publication-quality pass.
- Applied documented corrections to `13-s0049` (reversed Boston-base meaning), `13-s0059` (restored omitted Marx attribution), and `14-s0015` (rendered “a mere dozen words” as “寥寥数语”). Correction source: `work/translations-corrections-v84.jsonl`.
- Source EPUB hash remains `631ac0575008663b95820ff1fe5ff96c70128339b7fe59fafff389264de0055b`.

## Open blockers before delivery

- Translation statuses in batch-generated segments were assigned `reviewed` by the batch script; this label is not evidence of independent semantic review. All body prose, notes, headings, and index entries still require bilingual editorial review against the EPUB.
- Known high-priority review items include `13-s0019` (the “Line of March” name and Communist Manifesto quotation require verified Chinese-source restoration), `13-s0025` (source inconsistency Local 27/Local 37), `13-s0049` (organizational names/terminology), and Chinese political quotation attribution in Chapter 14.
- Endnote rows must be reconciled to actual note references and duplicate EPUB reverse-link targets. The full segment validator confirms marker order, but does not prove the final note set is unique or suitable for the native-footnote builder.
- The EPUB inventory contains 23 image assets. Visual inspection of `qa/media-contact-sheet.jpg` identifies 20 Chapter 8 historical photographs, two title-page ornaments/logos, and one source cover. The extraction manifest currently labels all 22 non-cover assets as decorative by default; this disposition is wrong for the 20 historical photographs and must be corrected. Source EPUB has no useful photo captions (the alt text is only “images”), so add concise descriptive alt text without inventing identities or event details, preserve image order and placement, and do not invent captions.
- No final DOCX, searchable PDF, or reader EPUB has been generated in this continuation. No full-page rendering, visual inspection, PDF font/link audit, or EPUBCheck run has been performed. The deliverables folder must not be presented as complete.
- Current authoritative translation snapshot: `work/segments.progress-v84.jsonl`. Earlier snapshots remain intact as recovery points; the immutable source EPUB is unchanged.
