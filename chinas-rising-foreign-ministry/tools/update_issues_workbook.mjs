import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const projectRoot = process.argv[2];
if (!projectRoot) throw new Error("usage: node update_issues_workbook.mjs <project-root>");

const workDir = path.join(projectRoot, "work");
const qaDir = path.join(projectRoot, "qa");
const workbookPath = path.join(workDir, "issues.xlsx");
const issues = JSON.parse(await fs.readFile(path.join(workDir, "issues-seed.json"), "utf8"));
if (issues.length < 1) throw new Error("issues seed must contain at least one row");

const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(workbookPath));
const sheet = workbook.worksheets.getItem("问题单");
const lastRow = 4 + issues.length;

const before = await workbook.render({
  sheetName: "问题单",
  range: `A1:I${lastRow}`,
  scale: 1.25,
  format: "png",
});
await fs.writeFile(path.join(qaDir, "issues-before-update.png"), new Uint8Array(await before.arrayBuffer()));

const rows = issues.map((item) => [
  item.issue_id,
  item.segment_id,
  item.severity,
  item.category,
  item.source_excerpt,
  item.question,
  item.recommendation,
  item.decision,
  item.status,
]);
sheet.getRange(`A5:I${lastRow}`).values = rows;
sheet.getRange(`A5:I${lastRow}`).format.autofitRows();
if (lastRow >= 12) sheet.getRange(`A12:I${lastRow}`).format.rowHeight = 84;

const statusRange = sheet.getRange("I5:I204");
statusRange.conditionalFormats.add("containsText", {
  text: "resolved",
  format: { fill: "#DDEFE3", font: { color: "#215C36" } },
});

const inspect = await workbook.inspect({
  kind: "table",
  range: `问题单!A1:I${lastRow}`,
  include: "values,formulas",
  tableMaxRows: lastRow,
  tableMaxCols: 9,
  maxChars: 5000,
});
console.log(inspect.ndjson);

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);

const preview = await workbook.render({
  sheetName: "问题单",
  range: `A1:I${lastRow}`,
  scale: 1.25,
  format: "png",
});
await fs.writeFile(path.join(qaDir, "issues-preview.png"), new Uint8Array(await preview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(workbookPath);
