async page => {
 const wait=()=>page.waitForFunction(()=>window.nightmapDebug&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 const prefix='nightmap.observed.v1';const prior=await page.evaluate(prefix=>Object.fromEntries(Object.keys(localStorage).filter(k=>k.startsWith(prefix)).map(k=>[k,localStorage.getItem(k)])),prefix);
 const fixture={type:'nightmap.manual-observations',version:1,datasetId:'old-test-dataset',records:[{id:'old-facility',state:'on',observedAt:'2026-10-28T00:00:00Z',recordedAt:'2026-10-28T00:01:00Z',note:'자동 검증용 · 실제 관측 아님'}]};
 try{
  await page.evaluate(value=>localStorage.setItem('nightmap.observed.v1',JSON.stringify(value)),fixture);await page.reload();await wait();
  const entry=await page.evaluate(()=>Object.entries(localStorage).find(([key,value])=>key.startsWith('nightmap.observed.v1.archive.old-test-dataset')&&JSON.parse(value).originalRaw.includes('old-facility')));
  if(!entry)throw Error('old records not retained');const [backupKey,backupRaw]=entry,kept=JSON.parse(backupRaw);
  if(JSON.parse(kept.originalRaw).records[0].id!=='old-facility')throw Error('old records not retained');
  await page.locator('#observationDetails summary').click();if(!await page.locator('#exportArchivedObservations').isVisible())throw Error('backup cannot be exported');
  await page.locator('#observedState').selectOption('off');await page.locator('#observationNote').fill('자동 저장 검증');await page.locator('#recordObservation').click();
  const next=await page.evaluate(key=>({current:JSON.parse(localStorage.getItem('nightmap.observed.v1')),backup:JSON.parse(localStorage.getItem(key))}),backupKey);
  if(next.current.datasetId==='old-test-dataset'||JSON.parse(next.backup.originalRaw).records[0].id!=='old-facility')throw Error('new record destroyed old dataset backup');
  await page.locator('#walkView').click();await page.waitForTimeout(150);
  return {test:'dataset update preserves old manual records and permits separate new records',passed:true};
 }finally{
  await page.evaluate(({prefix,prior})=>{for(const k of Object.keys(localStorage))if(k.startsWith(prefix)&&!Object.hasOwn(prior,k))localStorage.removeItem(k);for(const [k,v]of Object.entries(prior))localStorage.setItem(k,v);},{prefix,prior});await page.reload();await wait();
 }
}
