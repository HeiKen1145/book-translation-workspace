import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const projectRoot = process.argv[2];
if (!projectRoot) throw new Error("usage: node build_project_workbooks.mjs <project-root>");

const workDir = path.join(projectRoot, "work");
const qaDir = path.join(projectRoot, "qa");
await fs.mkdir(qaDir, { recursive: true });

const projectTitles = {
  "06-new-cold-war-niblett": "《新冷战：中美竞逐将如何塑造本世纪》",
  "01-how-china-escaped-shock-therapy": "《中国如何摆脱休克疗法：市场改革论争》",
  "02-chinas-two-identities": "《中国的双重身份：领土帝国与后现代全球力量》",
  "03-new-cold-wars-sanger": "《新冷战：中国崛起、俄罗斯入侵与美国捍卫西方的斗争》",
  "04-haunted-by-chaos": "《混沌之魇：中国从毛泽东到习近平的大战略》",
  "07-beast-that-shouted-love": "《在世界中心呼唤爱的野兽》",
  "08-magical-code-regulations": "《魔法监管法典》",
};
const projectTitle = projectTitles[path.basename(projectRoot)] ?? path.basename(projectRoot);

const palette = {
  navy: "#17324D",
  blue: "#315D7D",
  pale: "#EAF0F4",
  line: "#C7D2DA",
  text: "#1F2933",
  green: "#DDEFE3",
  amber: "#FFF1CC",
  red: "#F8D7DA",
};

async function loadJson(name) {
  return JSON.parse(await fs.readFile(path.join(workDir, name), "utf8"));
}

function columnName(index) {
  let value = index + 1;
  let result = "";
  while (value > 0) {
    value -= 1;
    result = String.fromCharCode(65 + (value % 26)) + result;
    value = Math.floor(value / 26);
  }
  return result;
}

async function buildWorkbook(config) {
  const { title, subtitle, sheetName, headers, rows, widths, filename, previewName, validations, tableName } = config;
  const workbook = Workbook.create();
  const sheet = workbook.worksheets.add(sheetName);
  sheet.showGridLines = false;
  const lastColumn = columnName(headers.length - 1);
  const dataEndRow = 4 + rows.length;
  const visualEndRow = Math.max(8, dataEndRow);

  sheet.getRange(`A1:${lastColumn}1`).merge();
  sheet.getRange("A1").values = [[title]];
  sheet.getRange(`A2:${lastColumn}2`).merge();
  sheet.getRange("A2").values = [[subtitle]];
  sheet.getRange(`A4:${lastColumn}4`).values = [headers];
  if (rows.length) sheet.getRange(`A5:${lastColumn}${dataEndRow}`).values = rows;

  sheet.getRange(`A1:${lastColumn}1`).format = {
    fill: palette.navy,
    font: { bold: true, color: "#FFFFFF", size: 15 },
    rowHeight: 32,
    verticalAlignment: "center",
  };
  sheet.getRange(`A2:${lastColumn}2`).format = {
    fill: palette.pale,
    font: { color: palette.text },
    rowHeight: 34,
    wrapText: true,
    verticalAlignment: "center",
  };
  sheet.getRange(`A4:${lastColumn}4`).format = {
    fill: palette.blue,
    font: { bold: true, color: "#FFFFFF" },
    borders: { preset: "outside", style: "thin", color: palette.navy },
    rowHeight: 24,
    verticalAlignment: "center",
    wrapText: true,
  };
  if (rows.length) {
    const body = sheet.getRange(`A5:${lastColumn}${dataEndRow}`);
    body.format = {
      font: { color: palette.text },
      borders: { preset: "inside", style: "thin", color: palette.line },
      verticalAlignment: "top",
      wrapText: true,
    };
    sheet.tables.add(`A4:${lastColumn}${dataEndRow}`, true, tableName).style = "TableStyleMedium2";
  }
  sheet.freezePanes.freezeRows(4);
  widths.forEach((width, index) => {
    sheet.getRangeByIndexes(0, index, visualEndRow, 1).format.columnWidth = width;
  });
  for (const validation of validations) {
    sheet.getRange(`${validation.column}5:${validation.column}${Math.max(dataEndRow, 204)}`).dataValidation = {
      rule: { type: "list", values: validation.values },
    };
  }
  const statusIndex = headers.indexOf("status");
  if (statusIndex >= 0) {
    const statusColumn = columnName(statusIndex);
    const statusRange = sheet.getRange(`${statusColumn}5:${statusColumn}${Math.max(dataEndRow, 204)}`);
    statusRange.conditionalFormats.add("containsText", { text: "approved", format: { fill: palette.green, font: { color: "#215C36" } } });
    statusRange.conditionalFormats.add("containsText", { text: "resolved", format: { fill: palette.green, font: { color: "#215C36" } } });
    statusRange.conditionalFormats.add("containsText", { text: "blocked", format: { fill: palette.red, font: { color: "#842029" } } });
    statusRange.conditionalFormats.add("containsText", { text: "open", format: { fill: palette.amber, font: { color: "#664D03" } } });
  }

  const preview = await workbook.render({ sheetName, range: `A1:${lastColumn}${visualEndRow}`, scale: 1.15, format: "png" });
  await fs.writeFile(path.join(qaDir, previewName), new Uint8Array(await preview.arrayBuffer()));
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(path.join(workDir, filename));

  const inspection = await workbook.inspect({ kind: "table", range: `${sheetName}!A1:${lastColumn}${Math.min(visualEndRow, 12)}`, include: "values,formulas", tableMaxRows: 12, tableMaxCols: headers.length, maxChars: 4000 });
  const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 100 }, maxChars: 2000 });
  console.log(inspection.ndjson);
  console.log(errors.ndjson);
}

const terms = await loadJson("terminology-seed.json");
await buildWorkbook({
  title: `${projectTitle}术语表`,
  subtitle: "verified 表示已有可靠用法依据；approved 表示已冻结。专名与核心概念首次出现时保留英文或缩写。",
  sheetName: "术语表",
  headers: ["source_term", "preferred_zh", "variants", "category", "evidence", "source_url", "first_segment", "status", "notes"],
  rows: terms.map((item) => [item.source_term, item.preferred_zh, item.variants, item.category, item.evidence, item.source_url, item.first_segment, item.status, item.notes]),
  widths: [24, 22, 24, 16, 36, 38, 16, 14, 40],
  filename: "terminology.xlsx",
  previewName: "terminology-preview.png",
  validations: [{ column: "H", values: ["candidate", "verified", "approved", "deprecated", "blocked"] }],
  tableName: "TerminologyTable",
});

const issues = await loadJson("issues-seed.json");
await buildWorkbook({
  title: `${projectTitle}问题与决策单`,
  subtitle: "blocker/high 问题未解决前不得通过忠实性或出版质量门；所有保留风险必须有明确决定。",
  sheetName: "问题单",
  headers: ["issue_id", "segment_id", "severity", "category", "source_excerpt", "question", "recommendation", "decision", "status"],
  rows: issues.map((item) => [item.issue_id, item.segment_id, item.severity, item.category, item.source_excerpt, item.question, item.recommendation, item.decision, item.status]),
  widths: [14, 16, 12, 18, 34, 42, 42, 34, 14],
  filename: "issues.xlsx",
  previewName: "issues-preview.png",
  validations: [
    { column: "C", values: ["blocker", "high", "medium", "low"] },
    { column: "I", values: ["open", "resolved", "accepted_risk"] },
  ],
  tableName: "IssuesTable",
});
