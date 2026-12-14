// Keep raw bytes of incompatible or unreadable browser records. Backups with
// the same dataset ID can hold different records, so the ID is not a key.
export function readArchives(storage,namespace){
 const prefix=namespace+'.archive.',entries=[];
 for(let i=0;i<storage.length;i++){
  const key=storage.key(i);if(!key?.startsWith(prefix))continue;
  const raw=storage.getItem(key);if(raw===null)continue;
  try{
   const data=JSON.parse(raw);
   if(data&&typeof data.originalRaw==='string'){entries.push({...data,key});continue;}
  }catch{}
  // An unreadable backup is itself retained verbatim for manual recovery.
  entries.push({key,savedAt:null,originalRaw:raw,unreadableArchive:true});
 }
 return entries;
}

export function archiveRaw(storage,namespace,raw,datasetId){
 const fallback={key:null,savedAt:new Date().toISOString(),originalRaw:raw,storage:'memory_only'};
 try{
  const old=readArchives(storage,namespace).find(item=>item.originalRaw===raw);
  if(old)return {persisted:true,entry:old,existing:true};
  const label=typeof datasetId==='string'?datasetId.slice(0,80).replace(/[^a-zA-Z0-9_-]/g,'_'):'unreadable';
  let key;
  do{
   const nonce=globalThis.crypto?.randomUUID?.()??`${Date.now()}-${Math.random().toString(36).slice(2)}`;
   key=`${namespace}.archive.${label}.${nonce}`;
  }while(storage.getItem(key)!==null);
  const backup={savedAt:fallback.savedAt,originalRaw:raw};
  storage.setItem(key,JSON.stringify(backup));
  return {persisted:true,entry:{key,...backup},existing:false};
 }catch(error){return {persisted:false,entry:fallback,error:error?.name??'storage_error'};}
}
