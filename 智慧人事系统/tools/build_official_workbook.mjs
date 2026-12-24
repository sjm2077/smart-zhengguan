import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook, SpreadsheetFile, FileBlob} from '@oai/artifact-tool';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const fieldMode=process.argv.includes('--field-policy');
const output=path.join(root,'outputs',fieldMode?'field-policy-20261120':'official-20261120');
await fs.mkdir(output,{recursive:true});
if(process.argv.includes('--inspect')) {
 const original=await SpreadsheetFile.importXlsx(await FileBlob.load(path.join(root,'人事平台虚拟数据.xlsx')));
 console.log((await original.inspect({kind:'sheet',include:'id,name',maxChars:2500})).ndjson);
 const preview=await original.render({sheetName:'教职工主表',range:'A1:F8',scale:1,format:'png'});
 await fs.writeFile(path.join(output,'original-preview.png'),new Uint8Array(await preview.arrayBuffer()));
} else {
 const data=JSON.parse(await fs.readFile(path.join(root,'data',fieldMode?'field-policy':'official','workbook-data.json'),'utf8'));
 const wb=Workbook.create();
 for(const [name,rows] of Object.entries(data.sheets)) {
   const sheet=wb.worksheets.add(name);sheet.showGridLines=false;
   sheet.getRangeByIndexes(0,0,rows.length,rows[0].length).values=rows;
   const used=sheet.getRangeByIndexes(0,0,rows.length,rows[0].length);
   used.format.font={name:'Microsoft YaHei',size:10};used.format.rowHeight=24;
   used.format.columnWidth=20;used.format.verticalAlignment='center';
   if(fieldMode){used.format.wrapText=true;used.format.rowHeight=64;}
   const header=sheet.getRangeByIndexes(0,0,1,rows[0].length);
   header.format.fill='#0A2463';header.format.font={name:'Microsoft YaHei',size:10,bold:true,color:'#FFFFFF'};
   header.format.rowHeight=30;sheet.freezePanes.freezeRows(1);
   rows[0].forEach((h,i)=>{if(/来源|说明|标记|字段|依据|范围/.test(h))sheet.getRangeByIndexes(0,i,rows.length,1).format.columnWidth=58;});
   if(fieldMode&&name==='数据说明')sheet.getRangeByIndexes(0,1,rows.length,1).format.columnWidth=100;
   if(fieldMode&&name==='字段分类')sheet.getRangeByIndexes(0,3,rows.length,1).format.columnWidth=70;
 }
 wb.recalculate();
 const book=await SpreadsheetFile.exportXlsx(wb);await book.save(path.join(output,fieldMode?'山东大学政管学院字段统一数据.xlsx':'山东大学政管学院公开人员数据.xlsx'));
 for(const name of Object.keys(data.sheets)) {
   const preview=await wb.render({sheetName:name,range:'A1:F6',scale:1,format:'png'});
   await fs.writeFile(path.join(output,'preview-'+name+'.png'),new Uint8Array(await preview.arrayBuffer()));
 }
 console.log('Exported',Object.keys(data.sheets).length,'sheets');
}
