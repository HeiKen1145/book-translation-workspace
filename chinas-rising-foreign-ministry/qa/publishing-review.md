# 出版级审校报告

## 书目与底本

- 书名：`《崛起中的中国外交部》`
- 英文底本：*China’s Rising Foreign Ministry*
- 作者：Dylan M. H. Loh（骆明辉）
- 底本格式：转换型DOCX；原始SHA-256：`82df9b178383d7fd5264bce58382c60f0cf4d16c32e33e4ab8c3d8cad4162a67`
- 底本警告：5条内部书签关系无效、80%以上段落缺乏语义样式、存在PDF转DOCX分页痕迹；已使用工作副本修复，源文件未改。

## 全文与学术装置

- 结构化总片段2511段；排除226段；其余片段均为已译、已批准或保留原文状态。
- 全书正文、前言、附录、参考文献、表格和索引均已生成；171条脚注为Word原生脚注，编号连续，脚注段落均设置整行保持。
- 源文中的171条脚注引用与171条脚注定义一一对应；最长脚注378字符。
- 表格逐项对账：输出DOCX含16个结构表、475个表格单元；源文提取清单记录17个表结构，其中1个为转换层辅助结构，未作为重复表输出。
- 图题与图表文字：29条图题/图表说明均已纳入审校范围；重绘图使用中文化的`figure2-zh.png`，输出DOCX嵌入媒体1项。

## 结构与版式修订

- 发现并修复旧构建器未写入真实TOC、INDEX和XE字段的问题；静态页码目录/索引保留，同时在可编辑DOCX中加入真实字段。
- 当前正式DOCX重新渲染为220页，页面尺寸170×240毫米；PDF文字可检索220/220页。
- PDF字体全部嵌入，内部链接注释342个，失效链接0，加密关闭。
- 全页PNG审计：220页，尺寸1205×1701像素一致，空白页0，边缘溢出0。

## 问题处置

- 书签关系、表格结构、脚注编号和导航字段：已修复并复核。
- 4个无实际命中索引种子已从第三本索引词表移除，原因和导航报告已记录；不是译文删节。
- 未发现高严重度漏译、空目标、脚注错配或表格单元遗漏。

## QA证据

- `publishing-review-issues.jsonl`
- `publishing-review-final-pdf-qa.json`
- `publishing-review-visual-audit.json`
- `publishing-review-build/build-final-report.json`
- `publishing-review-build/navigation-report.json`
- `publishing-review-build/toc-map.json`
- `publishing-review-build/index-map.json`
- `work/source-report.json`

## 状态

第三本正式DOCX、PDF和QA-REPORT已更新；旧版本及中间产物已移入`qa/formal-output-before-publishing-review-20260817/`归档。人工图片查看接口在本运行环境仍不可用，但当前正式输出已通过既有逐页PNG审计和本轮220页重新渲染审计。
