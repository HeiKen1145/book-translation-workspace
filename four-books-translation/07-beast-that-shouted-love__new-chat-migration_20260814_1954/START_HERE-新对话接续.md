# 新对话迁移包：从这里开始

## 1. 工作位置与安全边界

- **新对话唯一工作目录**：`F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love__new-chat-migration_20260814_1954`
- **原项目只作回滚备份，禁止继续写入**：`F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love`
- 权威源文件仍位于本迁移目录的 `source/`，不得修改、覆盖或原地修复。
- 本目录是原项目在 **2026-08-14 19:54（Asia/Shanghai）** 的逐文件副本，另附合并检查点、上下文说明和校验清单。

## 2. 当前进度（精确到段落）

- 项目：`07-beast-that-shouted-love`
- 书名：Harlan Ellison, *The Beast That Shouted Love at the Heart of the World*
- 工作中文书名：《在世界中心呼唤爱的野兽》
- 总段数：2,808；排除宣传语 10 段；正式范围 2,798 段。
- 当前检查点已有中文目标文本：514 段，占正式范围 **18.3703%**。
- `story_01`—`story_04` 已全部合并，且逐章结构验证通过。
- `story_05` 共 303 段；标题和 `s0002`—`s0026` 已有译文，共 26 段，完成 **8.5809%**。
- 最新翻译分片：`work/translations-story05-part01.jsonl`（25 条，`s0002`—`s0026`）。
- **下一段：`story_05-s0027`**。
- 建议下一分片：`work/translations-story05-part02.jsonl`，先处理 `s0027`—`s0051`。

## 3. 新对话必须先读

1. `CURRENT_STATE.json`：机器可读的精确状态。
2. `checkpoint/segments.current-checkpoint.jsonl`：已把故事 5 第一分片合并进去的当前规范检查点。
3. `checkpoint/story05-next-batch-source_s0027-s0051.jsonl`：下一批英文原文。
4. `work/translations-story05-part01.jsonl`：故事 5 已采用的译名、语气和格式。
5. `work/segments.story04-complete.jsonl`：故事 5 完整合并时应使用的前一正式基线。
6. `_migration_support/skill-snapshot/`：迁移时适用的翻译项目规则快照。
7. `_migration_support/tools/`：迁移时共享工具脚本的版本快照。

## 4. 继续工作的硬性规则

- 直接由 Codex 翻译，**不得调用本地翻译模型**。
- 使用大陆简体中文文学译笔；忠实保留段落、标题、叙事力度、粗口强度、专名和格式。
- 不得重译或覆盖 `story_01`—`story_04`，也不得覆盖 `story_05-s0001`—`story_05-s0026`，除非用户明确要求返修。
- 每个翻译分片保持 JSONL：每行一个对象，只写 `id`、`target_text`、`status`；当前采用 `status: "reviewed"`。
- ID 不得改变、拆换或重复。完成一个分片后，先检查 JSON 合法性、ID 连续性、空译文和重复 ID。
- 故事 5 未到 `story_05-s0303` 前，不得生成或声称 `segments.story05-complete.jsonl` 已完成。
- 故事 5 全部译完后，从 `work/segments.story04-complete.jsonl` 出发，一次性合并全部 `translations-story05-part*.jsonl`，输出 `work/segments.story05-complete.jsonl`，再运行章节验证。

## 5. 当前采用的故事 5 译名/写法

- Kris → 克里斯
- PoPo → 波波
- Belly Button → 肚脐眼
- Hilltop → 山顶基地
- S.P.I.D.E.R. → 保留英文缩写和句点
- 第一、第二节标题 → `一`、`二`
- 故事标题 → `圣诞老人对决S.P.I.D.E.R.`
- PoPo 的虚构语言采用音译，不擅自解释；例：`Kib-kib?` → `基布基布？`

## 6. 已确认的迁移前不一致项

这些问题在迁移前已经存在，迁移时没有擅自改动：

1. `work/book.yaml` 指向 `work/style-profile.md`，但原项目中没有该文件。迁移支持目录仅放入了项目 03 的版式文件作为“只读参考”，并未把它冒充为本项目已批准文件。
2. `work/decisions.md` 中的 pilot/register/layout 文字早于 `book.yaml`，部分内容已经过时。
3. `work/book.yaml` 与 `batch-queue.yaml` 仍标为 `queued`，但实际翻译显然正在进行。
4. 根 `README.md` 的旧批次范围排除项目 07，而较新的 `batch-queue.yaml` 已把项目 07 列为第 4 项。
5. 工作中文书名使用“呼唤”，故事 1 的预置标题使用“呐喊”；这是迁移前已有差异，未擅自统一。

## 7. 校验与回滚

- 全包文件哈希：`MANIFEST-SHA256.csv`
- 原项目与迁移副本逐文件比对：`ORIGINAL_COPY_CHECK.csv`
- 可重复校验脚本：`VERIFY-MIGRATION.ps1`。若系统执行策略阻止直接运行，请在本目录执行：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\VERIFY-MIGRATION.ps1'`
- 本次立即校验结果：`VERIFICATION-REPORT.txt`

如新对话对状态有疑问，以 `CURRENT_STATE.json`、检查点 JSONL、原始翻译分片和哈希清单为准，不依赖旧对话记忆。

