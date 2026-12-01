const fs = require('fs');
const rows = fs.readFileSync('F:/学习资料/待翻译文件/i-want-to-believe-posadism/work/ocr/ocr-pages.jsonl', 'utf8').trim().split(/\r?\n/).map(JSON.parse);
for (const r of rows) {
  if (/chapter|contents|introduction|conclusion|bibliography|notes|index|acknowledg|preface/i.test(r.text)) {
    console.log(`PAGE ${r.page} CONF ${r.confidence}`);
    console.log(r.text.slice(0, 1200));
    console.log('---');
  }
}
