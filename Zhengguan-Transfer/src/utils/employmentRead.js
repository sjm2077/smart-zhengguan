export async function readOpportunities(ids,load){
  const results=await Promise.all(ids.map(async id=>{
    try{return {id,row:await load(id)}}catch(error){return {id,error}}
  }))
  return {rows:results.filter(result=>result.row).map(result=>result.row),failed:results.filter(result=>result.error).map(result=>result.id)}
}
