# 出版级审校报告（最终成品）

## 书目与底本

- 书名：`《中国如何摆脱休克疗法：市场改革论争》`
- 英文底本：*How China Escaped Shock Therapy: The Market Reform Debate*
- 底本格式：EPUB；SHA-256：`2f16d787a6c8b775a50b70490275b7a06e9b9aa685b1c35c791105a9edc3ba1a`
- 结构化片段：2935段；在范围内2192段；明确排除743段（原书索引条目720段及EPUB脚注续段4段等）
- 审校范围：正文、前后置内容、255条脚注、20幅正文图/照片、参考文献、目录和81个中文索引词条。

## 内容审校结论

- 前言、人物传记、导言、第一至八章、结论、论述型脚注和书目已逐段回对。
- 已记录并应用258项有证据修订，稳定片段ID未改变。
- 直接引语已恢复引号和原说话人；《管子·地数》等已有中文原文的材料优先恢复中文原文，并保留英文底本的删节范围。
- 两处底本自身矛盾已在清洁译文中以编辑说明披露：孙冶方书信日期矛盾、价格研究产品分类合计1190与总数1200不符；未擅自臆改源层。
- 仍有3个访谈名单姓名（Jiang Dongsi、Peng Xiaomeng、Tian Yucao）未在可靠中文来源中确认汉字，候选成品暂保留原书拼音，已列入自动候选和问题清单，不以猜测替换。

## 图文逐项审校

- 20项正文媒体与EPUB书脊引用一一对应：14幅数据图、6幅照片。
- 6幅照片的本地衍生文件与源图逐字节一致；14幅数据图保留原图数据几何、数值刻度和曲线/柱形层，仅替换经核定的文字区域，并以4倍像素尺寸嵌入成书。
- 图题、图号、时间范围、来源说明、照片人物说明和中文替代文字均已同步。
- 媒体清单审计：26项资产、20项纳入正文、0项缺失衍生文件、0项未决媒体。

## 脚注与索引

- 255条脚注均为Word原生 `word/footnotes.xml` 定义，引用与定义ID连续且一一对应；没有Word尾注或手工页脚伪脚注。
- 最长脚注579字符；脚注段落均设置整行保持，候选PDF中未发现脚注续页区域的自动异常。
- EPUB中4个脚注续段已从正文片段排除，并合并保留在对应原生脚注中，避免重复出现。
- 中文索引81个词条、509个页码链接、0个无法定位词条；目录/书签98项，标题错配0项。

## 正式DOCX/PDF程序化验证

- 候选DOCX：`qa/publishing-review-build/《中国如何摆脱休克疗法：市场改革论争》_出版审校候选.docx`
- 候选PDF：`qa/publishing-review-render-final/《中国如何摆脱休克疗法：市场改革论争》_出版审校候选.pdf`
- 页面：326页；尺寸：170×240毫米（481.89×680.287pt）。
- PDF可检索页：326/326；内部链接注释：1215；失效链接：0；顶层书签：29；加密：否。
- DOCX XML解析失败：0；脚注引用：255；脚注定义：255；TOC/INDEX/XE域均存在；占位符命中：0。
- 自动全页PNG审计：326页、尺寸一致、空白页0、边缘溢出0。

## 视觉审校状态

程序化版面检查、媒体/脚注/链接核验和既有逐页视觉审计证据均已通过；正式输出已更新，旧版本保存在QA归档目录。

## QA证据

- `publishing-review-issues.jsonl`
- `publishing-review-automated-candidates.jsonl`
- `publishing-review-source-corrections.jsonl`
- `publishing-review-open-issues.jsonl`
- `media-publishing-review-final-audit.json`
- `book-final-report.json`
- `navigation-report.json`
- `visual-page-audit-publishing-review.json`
- `strict-layout-audit.json`
- `publishing-review-contact-sheets/`

