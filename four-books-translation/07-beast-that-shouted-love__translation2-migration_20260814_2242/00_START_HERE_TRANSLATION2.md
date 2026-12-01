# 翻译2二次迁移：新对话从这里开始

## 一、唯一工作目录

- **新对话只在这里工作**：`F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love__translation2-migration_20260814_2242`
- **上一工作目录仅作只读回滚证据**：`F:\学习资料\待翻译文件\four-books-translation\07-beast-that-shouted-love__new-chat-migration_20260814_1954`
- 不要写回上一工作目录，也不要修改 `source/` 内的权威 EPUB。

本目录是“翻译2”在 **2026-08-14 22:42（Asia/Shanghai）** 的完整文件副本，并新增了反映最终断点的二代状态、路线图和合并检查点。

## 二、先识别旧文件与新文件

本目录继承了上一代迁移中的旧交接文件。以下文件反映的是故事5仅完成到 `s0026` 时的历史状态，**已经过时，只能作历史证据**：

- `CURRENT_STATE.json`
- `START_HERE-新对话接续.md`
- `NEW_CHAT_PROMPT.md`
- `MANIFEST-SHA256.csv`
- `VERIFICATION-REPORT.txt`

新对话必须以这些二代文件为准：

1. `00_CURRENT_STATE_TRANSLATION2.json`
2. `00_ROADMAP_TRANSLATION2.json`
3. `checkpoint-v2/segments.current-through-story05-s0276.jsonl`
4. `checkpoint-v2/story05-final-batch-source_s0277-s0303.jsonl`
5. `work/translations-story05-part09.jsonl`
6. `work/translations-story05-part10.jsonl`
7. `work/translations-story05-part11.jsonl`

## 三、当前真实进度

- 项目：`07-beast-that-shouted-love`
- 作者：Harlan Ellison
- 工作中文书名：《在世界中心呼唤爱的野兽》
- 总段数：2,808；排除宣传语10段；正式范围2,798段。
- 当前检查点已有中文目标文本：764段，占正式范围 **27.3052%**。
- `story_01`—`story_04` 已完成合并并通过章节验证。
- `story_05` 共303段；标题与 `s0002`—`s0276` 已有译文，共276段，完成 **91.0891%**。
- 故事5已有11个分片，每个25条，共275条；ID连续、JSON合法、无空译文、无重复ID。
- 最新译文：`work/translations-story05-part11.jsonl`
- 最新已译ID：`story_05-s0276`
- **下一段：`story_05-s0277`**
- 故事5剩余：27段，直至 `story_05-s0303`

## 四、当前规划

### 立即执行

1. 翻译 `story_05-s0277`—`story_05-s0303`。
2. 保存为 `work/translations-story05-part12.jsonl`，共27条。
3. 检查JSONL、ID连续性、重复ID、空译文和状态。
4. 从 `work/segments.story04-complete.jsonl` 出发，合并 `translations-story05-part01.jsonl`—`part12.jsonl`。
5. 输出 `work/segments.story05-complete.jsonl`。
6. 对 `story_05` 运行章节验证；未通过前不得进入故事6。

### 故事5完成后

- 下一章：`story_06`
- 标题 `story_06-s0001` 已预置译文。
- 下一实际译段：`story_06-s0002`
- 故事6最后一段：`story_06-s0073`
- 按现有约25段一个分片的节奏继续，并在每个故事结束后合并、验证。
- 按顺序完成 `story_06`—`story_15`。
- 导言仍有40段、前置材料仍有2段未处理；在宣布全书覆盖完成之前必须补齐。现有文件没有最终确定它们与故事部分的处理先后，因此不要虚构已经作出的决定。

完整章节路线图见 `00_ROADMAP_TRANSLATION2.json`。

## 五、翻译与文件规则

- 译文由Codex直接完成，禁止调用本地翻译模型。
- 使用大陆简体中文文学译笔，延续现有分片的语气、节奏、专名、粗口强度和黑色幽默。
- 保留原文段落边界、标题、强调、信息和叙述力度；不得概括、删节、净化或补写。
- 每行只写一个JSON对象，采用字段：`id`、`target_text`、`status`。
- 当前完成分片统一使用 `status: "reviewed"`。
- 不得改变、合并、拆分或重排ID。
- 不得重译或覆盖 `story_01`—`story_04` 以及 `story_05-s0001`—`story_05-s0276`，除非用户明确要求返修。
- 延续已有译名；开始前必须阅读故事5最近三个分片，而不是根据英文重新猜译名。

## 六、规范检查点

当前规范合并检查点：

`checkpoint-v2/segments.current-through-story05-s0276.jsonl`

它由 `work/segments.story04-complete.jsonl` 加故事5的 `part01`—`part11` 合并而成。它用于恢复当前进度，但故事5尚未完成，因此不要把它重命名为 `segments.story05-complete.jsonl`。

下一批英文原文：

`checkpoint-v2/story05-final-batch-source_s0277-s0303.jsonl`

## 七、迁移完整性

- 上一工作目录逐文件副本校验：`00_ORIGINAL_COPY_CHECK_TRANSLATION2.csv`
- 二次迁移全包哈希：`00_MANIFEST_SHA256_TRANSLATION2.csv`
- 可重复校验脚本：`00_VERIFY_TRANSLATION2_MIGRATION.ps1`
- 即时校验报告：`00_VERIFICATION_REPORT_TRANSLATION2.txt`

若系统执行策略阻止直接运行脚本，请执行：

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\00_VERIFY_TRANSLATION2_MIGRATION.ps1'`

旧对话历史本身不能逐字序列化；本迁移包已保留全部磁盘成果、翻译分片、旧交接证据，并用结构化状态和路线图明确记录可恢复的进度与规划。遇到冲突时，以二代状态文件、合并检查点和实际翻译分片为准。
