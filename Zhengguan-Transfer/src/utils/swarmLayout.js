import {observe} from './cohortPair.js'

// Horizontal position is quantitative. Vertical offsets only prevent overlap.
export function swarmLayout(rows,metric,width){
  const points=rows.map(row=>({row,...observe(row,metric)})).filter(p=>p.value!=null)
  for(const p of points) p.value=Math.round(p.value*10)/10
  points.sort((a,b)=>a.value-b.value)
  if(!points.length) return {points,ticks:[],height:0,median:null}
  const min=points[0].value,max=points.at(-1).value
  const step=Math.max(1,Math.ceil((max-min)*10/4))
  const center=Math.floor((Math.round(min*10)+Math.round(max*10))/2)
  const start=Math.max(0,Math.min(center-2*step,1000-4*step))
  const ticks=Array.from({length:5},(_,i)=>(start+i*step)/10)
  const span=Math.max(1,width-40)
  const lanes=[]
  for(const p of points){
    p.x=20+(Math.round(p.value*10)-start)/(4*step)*span
    let lane=lanes.findIndex(x=>p.x-x>=36)
    if(lane<0) lane=lanes.length
    lanes[lane]=p.x
    p.offset=(lane%2?1:-1)*Math.ceil(lane/2)*36
  }
  const top=Math.min(...points.map(p=>p.offset))
  for(const p of points) p.y=32+p.offset-top
  const height=Math.max(116,64+(lanes.length-1)*36)
  for(const p of points) p.y+=(height-64-(lanes.length-1)*36)/2
  const left=points[Math.floor((points.length-1)/2)]
  const right=points[Math.floor(points.length/2)]
  // Average the displayed tenths without rounding a half-step back to a dot.
  const median=(Math.round(left.value*10)+Math.round(right.value*10))/20
  return {points,ticks,height,median,medianX:(left.x+right.x)/2}
}
