import fs from "node:fs/promises";
import {PresentationFile,FileBlob} from 'file:///C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1218-836-0_26.1218.836.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs'
let a=await PresentationFile.importPptx(await FileBlob.load('template.pptx'))
let p=a.toProto()
console.log(Object.keys(p),Object.keys(p.slides[0]))
let ins=await a.inspect({select:'$.slides[*]',include:['layout','id','elements.id','elements.name','elements.kind','elements.text','elements.position']})
console.log(ins.records.map(s=>s.layout.name))
for(let i of [0,2])console.log(ins.records[i].elements.slice(0,i?9:17).map(r=>[r.name,r.text?.slice(0,12),Object.values(r.position??{}).map(Math.round).slice(0,4)]))
await fs.writeFile('template.json',JSON.stringify(p,(k,v)=>v instanceof Uint8Array?{base64:Buffer.from(v).toString('base64')}:v))
await fs.writeFile('source.webp',new Uint8Array(await (await a.export({format:'webp',montage:true,scale:.21})).arrayBuffer()))

