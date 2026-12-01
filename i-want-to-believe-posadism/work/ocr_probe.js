const { createWorker } = require('tesseract.js');
const path = require('path');
(async()=>{
 const dataPath='F:/学习资料/待翻译文件/i-want-to-believe-posadism/work/ocr-data';
 const worker=await createWorker('eng', 1, { langPath:dataPath, cachePath:dataPath, gzip:false });
 for (const name of ['page-001.png','page-003.png','page-005.png']) {
   const p=path.join('F:/学习资料/待翻译文件/i-want-to-believe-posadism/work/pages',name);
   const {data}=await worker.recognize(p);
   console.log('\n---'+name+' conf='+data.confidence+'\n'+data.text.slice(0,3000));
 }
 await worker.terminate();
})();
