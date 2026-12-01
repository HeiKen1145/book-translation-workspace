import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const projectRoot = process.argv[2];
if (!projectRoot) throw new Error("usage: node update_terminology_workbook.mjs <project-root>");

const workDir = path.join(projectRoot, "work");
const qaDir = path.join(projectRoot, "qa");
const workbookPath = path.join(workDir, "terminology.xlsx");
const terms = JSON.parse(await fs.readFile(path.join(workDir, "terminology-seed.json"), "utf8"));

const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(workbookPath));
const sheet = workbook.worksheets.getItem("术语表");
const lastRow = 4 + terms.length;
sheet.getRange("A2").values = [["全书冻结与核定术语。approved 表示经用户审校或项目决策冻结，verified 表示已有可靠来源支持；不得擅自改动。"]];
const rows = terms.map((item) => [
  item.source_term,
  item.preferred_zh,
  item.variants,
  item.category,
  item.evidence,
  item.source_url,
  item.first_segment,
  item.status,
  item.notes,
]);
sheet.getRange(`A5:I${lastRow}`).values = rows;
sheet.getRange(`A5:I${lastRow}`).format.autofitRows();
if (lastRow >= 35) sheet.getRange(`A35:I${lastRow}`).format.rowHeight = 42;

const statusRange = sheet.getRange("H5:H204");
statusRange.conditionalFormats.add("containsText", {
  text: "verified",
  format: { fill: "#DDEFE3", font: { color: "#215C36" } },
});
statusRange.conditionalFormats.add("containsText", {
  text: "approved",
  format: { fill: "#C6E0B4", font: { color: "#1F4E2C", bold: true } },
});

const inspect = await workbook.inspect({
  kind: "table",
  range: `术语表!A1:I${Math.min(lastRow, 34)}`,
  include: "values,formulas",
  tableMaxRows: 34,
  tableMaxCols: 9,
  maxChars: 7000,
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
  sheetName: "术语表",
  range: `A1:I${lastRow}`,
  scale: 1.1,
  format: "png",
});
await fs.writeFile(path.join(qaDir, "terminology-preview.png"), new Uint8Array(await preview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(workbookPath);
