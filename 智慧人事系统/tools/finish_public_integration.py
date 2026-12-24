from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
for file in ['js/main.js','js/executive.js','js/workspace.js']:
 p=ROOT/file;s=p.read_text(encoding='utf8')
 s=s.replace("p.retireInfo.isRetired?'是':'否'","p.retireInfo.isRetired===null?'未公开':p.retireInfo.isRetired?'是':'否'")
 s=s.replace("p.retireInfo.isRetired?'离退休':'在职'","p.retireInfo.isRetired===null?'状态未核实':p.retireInfo.isRetired?'离退休':'在职'")
 s=s.replace("(p.retireInfo.isRetired ? 'retired' : 'active')","(p.retireInfo.isRetired === null ? 'unknown' : p.retireInfo.isRetired ? 'retired' : 'active')")
 p.write_text(s,encoding='utf8')
import json
p=ROOT/'package.json';j=json.loads(p.read_text());j['scripts']['check']+=' && node --check js/official.js';p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
