import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const projectRoot = process.argv[2];
if (!projectRoot) throw new Error("usage: node build_project_workbooks.mjs <project-root>");

const workDir = path.join(projectRoot, "work");
const qaDir = path.join(projectRoot, "qa");
await fs.mkdir(qaDir, { recursive: true });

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

function setColumnWidths(sheet, lastRow, widths) {
  for (let index = 0; index < widths.length; index += 1) {
    sheet.getRangeByIndexes(0, index, lastRow, 1).format.columnWidth = widths[index];
  }
}

async function buildWorkbook({
  title,
  subtitle,
  sheetName,
  headers,
  rows,
  widths,
  filename,
  previewName,
  validations,
  tableName,
}) {
  const workbook = Workbook.create();
  const sheet = workbook.worksheets.add(sheetName);
  sheet.showGridLines = false;

  const lastColumn = String.fromCharCode(64 + headers.length);
  const lastRow = Math.max(5, 4 + rows.length);
  sheet.getRange(`A1:${lastColumn}1`).merge();
  sheet.getRange("A1").values = [[title]];
  sheet.getRange(`A2:${lastColumn}2`).merge();
  sheet.getRange("A2").values = [[subtitle]];
  sheet.getRange(`A4:${lastColumn}4`).values = [headers];
  if (rows.length) {
    sheet.getRange(`A5:${lastColumn}${4 + rows.length}`).values = rows;
  }

  sheet.getRange(`A1:${lastColumn}1`).format = {
    fill: palette.navy,
    font: { bold: true, color: "#FFFFFF" },
    rowHeight: 30,
    verticalAlignment: "center",
  };
  sheet.getRange(`A2:${lastColumn}2`).format = {
    fill: palette.pale,
    font: { color: palette.text },
    rowHeight: 28,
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
    const body = sheet.getRange(`A5:${lastColumn}${4 + rows.length}`);
    body.format = {
      font: { color: palette.text },
      borders: { preset: "inside", style: "thin", color: palette.line },
      verticalAlignment: "top",
      wrapText: true,
    };
    sheet.tables.add(`A4:${lastColumn}${4 + rows.length}`, true, tableName).style = "TableStyleMedium2";
  }
  sheet.freezePanes.freezeRows(4);
  setColumnWidths(sheet, lastRow, widths);

  for (const validation of validations) {
    sheet.getRange(`${validation.column}5:${validation.column}204`).dataValidation = {
      rule: { type: "list", values: validation.values },
    };
  }

  if (headers.includes("status")) {
    const statusColumn = String.fromCharCode(65 + headers.indexOf("status"));
    const statusRange = sheet.getRange(`${statusColumn}5:${statusColumn}204`);
    statusRange.conditionalFormats.add("containsText", {
      text: "approved",
      format: { fill: palette.green, font: { color: "#215C36" } },
    });
    statusRange.conditionalFormats.add("containsText", {
      text: "blocked",
      format: { fill: palette.red, font: { color: "#842029" } },
    });
    statusRange.conditionalFormats.add("containsText", {
      text: "open",
      format: { fill: palette.amber, font: { color: "#664D03" } },
    });
  }

  const inspect = await workbook.inspect({
    kind: "table",
    range: `${sheetName}!A1:${lastColumn}${Math.min(lastRow, 12)}`,
    include: "values,formulas",
    tableMaxRows: 12,
    tableMaxCols: headers.length,
    maxChars: 4000,
  });
  console.log(inspect.ndjson);

  const preview = await workbook.render({
    sheetName,
    range: `A1:${lastColumn}${lastRow}`,
    scale: 1.25,
    format: "png",
  });
  await fs.writeFile(path.join(qaDir, previewName), new Uint8Array(await preview.arrayBuffer()));
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(path.join(workDir, filename));
}

const terms = await loadJson("terminology-seed.json");
await buildWorkbook({
  title: "《China’s Rising Foreign Ministry》术语表",
  subtitle: "首章候选术语。verified 表示已有可靠用法依据，approved 仅在章节门禁后设置；blocked 项不得擅自定稿。",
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
  title: "《China’s Rising Foreign Ministry》问题与决策单",
  subtitle: "blocker/high 问题未解决前不得通过忠实性或出版级门禁。",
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
