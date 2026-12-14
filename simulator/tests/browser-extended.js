async page => {
 const turnAllOff=async()=>{
  const value=await page.evaluate(async()=>{const m=await(await fetch('data/manifest.json')).json(),d=window.nightmapDebug;return {version:1,datasetId:m.datasetId,name:'검증용 전체 소등',regionId:d.regionId,settings:{ambient:2,threshold:10,occlusion:true},lights:Object.entries(d.controls).map(([id,c])=>({id,...c,enabled:false}))};});
  await page.locator('#scenarioFile').setInputFiles({name:'all-off.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
 };
 const results=[],assert=(ok,message)=>{if(!ok)throw Error(message);};
 const state=()=>page.evaluate(()=>structuredClone(window.nightmapDebug));
 const ready=async id=>page.waitForFunction(id=>window.nightmapDebug?.regionId===id&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',id,{timeout:45000});
 const settle=()=>page.waitForFunction(()=>document.body.dataset.calculating==='false'&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 await page.locator('#regions button[data-id="all"]').click();await ready('all');
 let initial=await state();assert(initial.lightCount===338,'not all335+3 sources');const expected=await page.evaluate(async()=>{const m=await(await fetch('data/manifest.json')).json();return m.regions.find(r=>r.id==='all').samples;});assert(initial.stats.samples===expected,'full map sample count');
 assert(await page.locator('#analysisMap').isVisible(),'global analysis map hidden');
 results.push({test:'all335registered sources connected',sources:initial.lightCount,samples:initial.stats.samples,calculationMs:initial.calculationMs});
 await page.locator('#resetState').click();await settle();await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');initial=await state();let id=initial.selectedId;
 await page.locator('#singleFailure').click();await settle();let off=await state();assert(off.stats.mean<initial.stats.mean,'global source off no effect');
 results.push({test:'whole-area source failure changes numeric field',id,meanBefore:initial.stats.mean,meanAfter:off.stats.mean,calculationMs:off.calculationMs});
 await page.locator('#resetState').click();await settle();await turnAllOff();await settle();
 assert(Math.abs((await state()).stats.mean-2)<1e-9,'global all-off differs from ambient');
 await page.locator('#resetState').click();await settle();
 const previousRecords=await page.evaluate(()=>localStorage.getItem('nightmap.observed.v1'));
 try{
  await page.locator('#observationDetails summary').click();
  await page.locator('#observedState').selectOption('off');await page.locator('#observedAt').fill('2026-10-28T21:35');await page.locator('#observationNote').fill('자동 검증용 가상 기록 · 현장 확인 아님');
  const before=await state();await page.locator('#recordObservation').click();await settle();let after=await state();
  assert(after.controls[after.selectedId].enabled===before.controls[before.selectedId].enabled,'manual record silently changed simulation');
  assert((await page.locator('#observedSummary').textContent()).includes('꺼짐'),'record not shown');
  await page.locator('#applyObservation').click();await settle();assert((await state()).controls[before.selectedId].enabled===false,'explicit apply did not work');
  await page.locator('#resetState').click();await settle();assert((await page.locator('#observedSummary').textContent()).includes('꺼짐'),'scenario reset erased manual record');
  await page.reload();await ready('all');assert((await page.locator('#observedSummary').textContent()).includes('꺼짐'),'reload lost record');
  await page.locator('#lightSelect').selectOption('candidate/all/1');assert(await page.locator('#recordObservation').isDisabled(),'virtual source accepted real observation');
  results.push({test:'manual records saved separately; explicit apply; reset/reload persistence; virtual excluded',passed:true});
 }finally{
  await page.evaluate(raw=>{if(raw===null)localStorage.removeItem('nightmap.observed.v1');else localStorage.setItem('nightmap.observed.v1',raw);},previousRecords);await page.reload();await ready('all');
 }
 // Exercise an unavailable asset and retry, then race navigation requests.
 await page.route('**/ku.glb',async route=>{await new Promise(r=>setTimeout(r,700));await route.continue();});
 await page.locator('#regions button[data-id="ku"]').click();
 assert(await page.locator('#singleFailure').isDisabled(),'old-region actions active while loading');assert(await page.locator('#powerNumber').isDisabled(),'old inspector active while loading');
 await page.locator('#regions button[data-id="demo"]').click();await ready('demo');await page.waitForTimeout(900);assert((await state()).regionId==='demo','stale request replaced current region');await page.unroute('**/ku.glb');
 await page.route('**/hongik.glb',route=>route.abort());await page.locator('#regions button[data-id="hongik"]').click();await page.locator('#retryLoad').waitFor({state:'visible'});
 assert(await page.locator('#powerNumber').isDisabled(),'failed region allows stale controls');await page.unroute('**/hongik.glb');await page.locator('#retryLoad').click();await ready('hongik');
 assert(await page.locator('#powerNumber').isEnabled(),'retry did not enable controls');results.push({test:'loading controls, stale navigation cancellation, failed asset retry',passed:true});
 await page.setViewportSize({width:390,height:844});assert(await page.locator('#mobileRegion').isVisible(),'mobile has no region switch');await page.locator('#mobileRegion').selectOption('all');await ready('all');
 const dimensions=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth}));assert(dimensions.document<=dimensions.viewport+1,'mobile horizontal overflow');results.push({test:'mobile whole-area navigation and layout',...dimensions});
 await page.setViewportSize({width:1600,height:1000});await page.locator('#regions button[data-id="demo"]').click();await ready('demo');await page.locator('#resetState').click();await settle();
 return results;
}
