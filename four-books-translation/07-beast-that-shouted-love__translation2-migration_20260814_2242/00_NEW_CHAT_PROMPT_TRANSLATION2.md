请接管“翻译2”的二次迁移项目，并直接从最终断点继续工作。

唯一工作目录：
`F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love__translation2-migration_20260814_2242`

上一工作目录 `F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love__new-chat-migration_20260814_1954` 只作回滚证据，禁止写入。

请使用 `translate-social-science-books` 技能。开始前依次阅读：

1. `00_START_HERE_TRANSLATION2.md`
2. `00_CURRENT_STATE_TRANSLATION2.json`
3. `00_ROADMAP_TRANSLATION2.json`
4. `checkpoint-v2/segments.current-through-story05-s0276.jsonl`
5. `checkpoint-v2/story05-final-batch-source_s0277-s0303.jsonl`
6. `work/translations-story05-part09.jsonl`
7. `work/translations-story05-part10.jsonl`
8. `work/translations-story05-part11.jsonl`

注意：目录中的 `CURRENT_STATE.json`、`START_HERE-新对话接续.md` 和 `NEW_CHAT_PROMPT.md` 是上一代迁移留下的历史文件，状态停留在 `s0026`，已经过时，不能作为当前断点。

当前真实断点：
- 故事1—4已完成并验证。
- 故事5的 `part01`—`part11` 已连续覆盖 `story_05-s0002`—`story_05-s0276`。
- 下一段是 `story_05-s0277`。
- 故事5仅剩 `s0277`—`s0303` 共27段。

请立即完成以下任务：

1. 由Codex直接翻译 `story_05-s0277`—`story_05-s0303`，不得调用本地翻译模型。
2. 延续最近分片的大陆简体中文文学风格、人物译名、黑色幽默、粗口强度和段落格式。
3. 保存到 `work/translations-story05-part12.jsonl`。
4. 每行一个JSON对象，只包含 `id`、`target_text`、`status`，状态统一为 `reviewed`。
5. 不得修改 `story_05-s0001`—`story_05-s0276`，不得重译故事1—4。
6. 写入后检查：恰好27条、ID从 `s0277` 连续到 `s0303`、JSON合法、译文非空、无重复或未知ID。
7. 随后从 `work/segments.story04-complete.jsonl` 出发，合并故事5的 `part01`—`part12`，生成 `work/segments.story05-complete.jsonl`。
8. 对 `story_05` 执行章节验证。只有验证通过后，才汇报故事5完成，并说明下一章从 `story_06-s0002` 开始。

不要只给计划或样例，请实际写入文件、完成合并和验证，然后汇报结果。
