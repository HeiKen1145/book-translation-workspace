# 翻译与编辑决定

## 2026-08-27：底本与项目定位

- 权威底本为用户提供的392页可检索PDF，SHA-256为`dffeb92a937f6df84c4a9b68cd9316b0e33509ad7e6523c1755b39ecd3407ccd`。
- PDF由Word经Acrobat PDFMaker生成，不按出版社原生PDF认定；但文本层完整、32编齐全、目录和357个内部链接可用，故作为单一权威底本接受，并执行加强结构核验。
- 官方书目信息显示该书定位为奇幻规则书与官僚讽刺，而非社科学术专著；本项目沿用出版工具链，但改用大陆法规范式。
- 中文工作书名定为《魔法监管法典》，作者名暂定“克里斯托弗·弗里戈”。

## 2026-08-27：结构与图像

- PDF正文没有脚注、参考文献或索引，不新增这些装置。
- 原书只有一幅嵌入栅格图像，即第一页的完整扉页设计；该图像已原样抽取并纳入媒体清单，中文版将保留徽章构图并本地化文字。
- 源目录页4—8不进入翻译正文，由最终DOCX目录域重建；其片段保留并明确标为`excluded`。
- 源第224页及书签将第十二编误写为“Part VIII: Magical Object Regulation”。依据目录、第1201条编号、前后编序，规范层订正为“Part XII: Negligent Spellcasting Regulations”；源文本字段保持不变。

## 2026-08-27：翻译质量门

- 不调用或下载本地翻译模型；译文由Codex直接完成。
- 法律规范强度、否定、例外、条件、裁量与交叉引用逐条复核。
- 故意冗复、突兀笑点、虚构表格、公报日期和官僚措辞均视为作品内容，不擅自润色掉。

- Authority source: `source/The+Magical+Code+of+Regulat_+(z-library.sk,+1lib.sk,+z-lib.sk).pdf` (single supplied source; pending ingestion validation).
- Pilot: Chapter 1.
- Register: mainland academic Chinese.
- Term display: Chinese plus source form at first occurrence.
- Layout profile: pending user-provided Chinese reference book.
