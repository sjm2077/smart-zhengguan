import {ref} from 'vue'
import {ElMessage} from 'element-plus'

export const entries=ref([])
export const showing=ref(false)
export const workRole=ref(0)
export const drafting=ref(false)
export function clearBrief(){
  drafting.value=false
  workRole.value=0
  entries.value=[]
  showing.value=false
}
export function addBrief(item){
  if(!item) return ElMessage.warning('仅支持有完整可比值的群体汇总或已核实编号的公告')
  const index=entries.value.findIndex(entry=>entry.key===item.key)
  item={...item,done:{}}
  item.dates=entries.value[index]?.dates ?? Array(3).fill(item.due||'')
  if(index<0) entries.value.push(item)
  else if(JSON.stringify(entries.value[index].lines)!==JSON.stringify(item.lines) ||
    JSON.stringify(entries.value[index].revisions)!==JSON.stringify(item.revisions)){
    const existing=entries.value[index]
    entries.value.splice(index,1,{...item,dates:existing.dates,done:{}})
  }
  ElMessage.success(index<0?'已加入顶部简报':'已更新同一条简报')
}
export function move(index,step){
  const list=entries.value
  if(index+step>=0 && index+step<list.length) list.splice(index+step,0,list.splice(index,1)[0])
}



