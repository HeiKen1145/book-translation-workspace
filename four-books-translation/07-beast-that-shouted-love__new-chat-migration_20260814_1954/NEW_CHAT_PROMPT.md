请接管下面这个已经迁移完成的翻译项目，并继续实际工作：

工作目录：`F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love__new-chat-migration_20260814_1954`

请使用 `translate-social-science-books` 技能。开始前依次阅读：
1. `START_HERE-新对话接续.md`
2. `CURRENT_STATE.json`
3. `checkpoint/segments.current-checkpoint.jsonl`
4. `checkpoint/story05-next-batch-source_s0027-s0051.jsonl`
5. `work/translations-story05-part01.jsonl`

重要边界：
- 只在上述迁移目录中工作；不要写入原项目 `F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love`。
- 不要重译故事 1—4，也不要覆盖故事 5 的 `s0001`—`s0026`。
- 当前下一段是 `story_05-s0027`。
- 请从 `s0027` 开始，延续现有译名、语气和 JSONL 格式，把 `s0027`—`s0051` 翻译到 `work/translations-story05-part02.jsonl`；完成后检查 JSON、ID 连续性、重复 ID 和空译文，并汇报结果。
- 禁止调用本地翻译模型；由 Codex 直接完成翻译。
