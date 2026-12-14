// Manual field records are deliberately separate from simulation scenarios.
export function validateObservations(value,allowedIds,datasetId){
 if(value?.type!=='nightmap.manual-observations'||value.version!==1||value.datasetId!==datasetId||!Array.isArray(value.records)||value.records.length>10000)throw Error('This observation file does not match the current dataset.');
 return value.records.map(row=>{
  if(!row||!allowedIds.has(row.id)||row.id.startsWith('candidate/')||!['on','off','unknown'].includes(row.state)||
   typeof row.note!=='string'||row.note.length>300||!Number.isFinite(Date.parse(row.observedAt))||!Number.isFinite(Date.parse(row.recordedAt)))throw Error('Check the fixture ID, observation time, and notes.');
  return {id:row.id,state:row.state,note:row.note,observedAt:new Date(row.observedAt).toISOString(),recordedAt:new Date(row.recordedAt).toISOString(),basis:'manual_user_confirmation'};
 });
}
export function latestObservation(records,id){
 return records.filter(r=>r.id===id).sort((a,b)=>Date.parse(b.observedAt)-Date.parse(a.observedAt)||Date.parse(b.recordedAt)-Date.parse(a.recordedAt))[0];
}
export function observationFile(records,datasetId){return {type:'nightmap.manual-observations',version:1,datasetId,records};}
