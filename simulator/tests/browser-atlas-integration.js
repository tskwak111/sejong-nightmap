async page => {
 const turnAllOff=async()=>{
  const value=await page.evaluate(async()=>{const m=await(await fetch('data/manifest.json')).json(),d=window.nightmapDebug;return {version:1,datasetId:m.datasetId,name:'검증용 전체 소등',regionId:d.regionId,settings:{ambient:2,threshold:10,occlusion:true},lights:Object.entries(d.controls).map(([id,c])=>({id,...c,enabled:false}))};});
  await page.locator('#scenarioFile').setInputFiles({name:'all-off.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
 };
 const results=[],assert=(ok,m)=>{if(!ok)throw Error(m);};
 const ready=id=>page.waitForFunction(id=>window.nightmapDebug?.regionId===id&&document.body.dataset.calculating==='false'&&window.nightmapDebug.shadowCoverage?.mode==='all-source-atlas'&&window.nightmapDebug.shadowCoverage.baked>=window.nightmapDebug.lightCount,id,{timeout:45000});
 const state=()=>page.evaluate(()=>structuredClone(window.nightmapDebug));
 await page.reload();await page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false',null,{timeout:45000});if((await state()).regionId!=='demo')await page.locator('#regions button[data-id="demo"]').click();await ready('demo');await page.locator('#resetState').click();await ready('demo');await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');
 let before=await state(),bakes=before.shadowCoverage.baked;
 await page.locator('#powerNumber').fill('50.5');await ready('demo');let half=await state();assert(half.shadowCoverage.baked===bakes,'power rebuilt static visibility');assert(Math.abs(half.stats.mean-5.097879348244096)<1e-8,'render change altered numeric model');
 await page.locator('#tilt').fill('20');await page.locator('#tilt').press('Tab');await page.waitForFunction(b=>window.nightmapDebug?.shadowCoverage?.baked===b+1&&document.body.dataset.calculating==='false',bakes,{timeout:30000});
 results.push({test:'power reuses depth; one aimed light rebuilds one slot; numeric model unchanged',passed:true});
 await page.locator('#resetState').click();await ready('demo');await turnAllOff();await ready('demo');assert(Math.abs((await state()).stats.mean-2)<1e-9,'all-off no longer equals ambient');
 await page.locator('#resetState').click();await ready('demo');await page.locator('#addCandidate').click();await ready('demo');assert((await state()).stats.mean>5.208622139868992,'virtual candidate does not contribute');await page.locator('#resetState').click();await ready('demo');
 for(const id of ['ku','hongik','nongshim','suki','seochang','demo']){
  await page.locator(`#regions button[data-id="${id}"]`).click();await ready(id);const data=await state();
  const expected=await page.evaluate(async id=>{const [data,manifest]=await Promise.all([fetch('data/'+id+'.json').then(r=>r.json()),fetch('data/manifest.json').then(r=>r.json())]);return data.baselineRaw.reduce((a,b)=>a+b,0)/data.points.length*100/manifest.reference+2;},id);
  assert(Math.abs(data.stats.mean-expected)<1e-7,'baseline numeric mismatch '+id);
  results.push({region:id,sources:data.lightCount,shadowed:data.shadowCoverage.sources,baked:data.shadowCoverage.baked,bakeMs:data.shadowCoverage.lastBakeMs,mean:data.stats.mean});
  if(id==='seochang'){
   const timing=await page.evaluate(()=>new Promise(resolve=>{const samples=[];let last;function step(t){if(last)samples.push(t-last);last=t;if(samples.length===30){samples.sort((a,b)=>a-b);resolve({median:samples[15],p95:samples[28]});}else requestAnimationFrame(step);}requestAnimationFrame(step);}));results.push({test:'largest detailed tile frame spacing',...timing});
  }
 }
 await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});return results;
}
