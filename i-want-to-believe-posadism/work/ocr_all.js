const fs = require('fs');
const path = require('path');
const { createWorker } = require('tesseract.js');

const root = 'F:/学习资料/待翻译文件/i-want-to-believe-posadism';
const pagesDir = path.join(root, 'work/pages-160dpi');
const outDir = path.join(root, 'work/ocr');
fs.mkdirSync(outDir, { recursive: true });
const outPath = path.join(outDir, 'ocr-pages.jsonl');
const progressPath = path.join(outDir, 'ocr-progress.json');

const names = fs.readdirSync(pagesDir)
  .filter(n => /^page-\d+\.png$/i.test(n))
  .sort((a, b) => Number(a.match(/\d+/)[0]) - Number(b.match(/\d+/)[0]));

const existing = fs.existsSync(outPath)
  ? new Set(fs.readFileSync(outPath, 'utf8').split(/\r?\n/).filter(Boolean).map(line => {
      try { return JSON.parse(line).page; } catch { return -1; }
    }))
  : new Set();

(async () => {
  const dataPath = path.join(root, 'work/ocr-data');
  const worker = await createWorker('eng', 1, {
    langPath: dataPath,
    cachePath: dataPath,
    gzip: false,
  });
  const stream = fs.createWriteStream(outPath, { flags: 'a', encoding: 'utf8' });
  let done = existing.size;
  for (const name of names) {
    const page = Number(name.match(/\d+/)[0]);
    if (existing.has(page)) continue;
    const started = Date.now();
    const { data } = await worker.recognize(path.join(pagesDir, name));
    const text = (data.text || '').replace(/\r\n/g, '\n').trim();
    const record = {
      page,
      file: name,
      confidence: Number(data.confidence || 0),
      characters: text.length,
      low_confidence: Number(data.confidence || 0) < 85,
      short_or_empty: text.length < 80,
      text,
      elapsed_ms: Date.now() - started,
    };
    stream.write(JSON.stringify(record) + '\n');
    done += 1;
    fs.writeFileSync(progressPath, JSON.stringify({ done, total: names.length, last_page: page }, null, 2));
    console.log(`OCR ${done}/${names.length} page=${page} conf=${record.confidence.toFixed(1)} chars=${text.length}`);
  }
  stream.end();
  await worker.terminate();
  console.log(`OCR_COMPLETE=${done}`);
})().catch(err => { console.error(err); process.exitCode = 1; });
