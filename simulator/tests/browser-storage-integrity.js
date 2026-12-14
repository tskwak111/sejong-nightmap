async page => {
 const assert=(ok,message)=>{if(!ok)throw Error(message)};
 const ready=p=>p.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false'&&document.querySelector('#loading').hidden,null,{timeout:60000});
 const p=await page.context().newPage();
 try{
  await p.goto('http://127.0.0.1:8765/');await ready(p);
  const id=await p.evaluate(async()=>(await(await fetch('/data/manifest.json')).json()).datasetId);
  const makeScenario=(name,datasetId)=>({version:1,name,datasetId,regionId:'demo',settings:{ambient:2,threshold:10,occlusion:true},lights:[]});
  const legacy=makeScenario('이전 버전 보존','old-dataset'),valid=makeScenario('현재 버전 유지',id);
  const oldWorkspace=JSON.stringify({version:1,regionId:'demo',scenario:makeScenario('이전 임시 상태','old-dataset'),reference:makeScenario('이전 대조안','old-dataset'),selectedByRegion:{}});
  const obs=(note)=>({type:'nightmap.manual-observations',version:1,datasetId:'old-dataset',records:[{id:'public-security-39/modeled-head-1',state:'on',note,observedAt:'2026-10-20T00:00:00Z',recordedAt:'2026-10-20T00:00:01Z'}]});
  const first=JSON.stringify(obs('첫 번째 이전 관측')),second=JSON.stringify(obs('두 번째 이전 관측'));
  await p.evaluate(({legacy,valid,oldWorkspace,first,second})=>{localStorage.clear();localStorage.setItem('nightmap.saved.v1',JSON.stringify([legacy,valid]));localStorage.setItem('nightmap.workspace.v1',oldWorkspace);localStorage.setItem('nightmap.observed.v1.archive.old-dataset',JSON.stringify({savedAt:'2026-10-20T00:01:00Z',originalRaw:first}));localStorage.setItem('nightmap.observed.v1',second);},{legacy,valid,oldWorkspace,first,second});
  await p.reload();await ready(p);
  assert(await p.locator('#exportArchivedScenarios').isVisible(),'legacy scenarios cannot be exported');
  let snapshot=await p.evaluate(()=>Object.fromEntries(Object.keys(localStorage).map(k=>[k,localStorage.getItem(k)])));
  const oldArchives=Object.entries(snapshot).filter(([k])=>k.startsWith('nightmap.observed.v1.archive.')).map(([,v])=>JSON.parse(v).originalRaw);
  assert(oldArchives.includes(first)&&oldArchives.includes(second),'old observations overwritten');
  assert(Object.entries(snapshot).some(([k,v])=>k.startsWith('nightmap.workspace.v1.archive.')&&JSON.parse(v).originalRaw===oldWorkspace),'old autosave not archived before persist');
  const archiveCount=oldArchives.length;await p.reload();await ready(p);
  snapshot=await p.evaluate(()=>Object.fromEntries(Object.keys(localStorage).map(k=>[k,localStorage.getItem(k)])));
  assert(Object.keys(snapshot).filter(k=>k.startsWith('nightmap.observed.v1.archive.')).length===archiveCount,'identical observation archive was duplicated');
  await p.locator('#scenarioName').fill('새 시나리오');await p.locator('#saveScenario').click();
  const names=await p.evaluate(()=>JSON.parse(localStorage.getItem('nightmap.saved.v1')).map(s=>s.name));assert(names.includes(legacy.name)&&names.includes(valid.name)&&names.includes('새 시나리오'),'saving deleted incompatible scenario');
  const scenarioDownload=p.waitForEvent('download');await p.locator('#exportArchivedScenarios').click();await (await scenarioDownload).saveAs('/private/tmp/nightmap-archived-scenarios-test.json');
  await p.locator('#observationDetails').evaluate(e=>e.open=true);assert(await p.locator('#exportArchivedObservations').isVisible(),'previous observation export hidden');const observationDownload=p.waitForEvent('download');await p.locator('#exportArchivedObservations').click();await (await observationDownload).saveAs('/private/tmp/nightmap-archived-observations-test.json');
  const malformedSaved='{malformed scenario',quotaWorkspace=oldWorkspace,quotaObs=second;
  await p.evaluate(({malformedSaved,quotaWorkspace,quotaObs})=>{localStorage.clear();localStorage.setItem('nightmap.saved.v1',malformedSaved);localStorage.setItem('nightmap.workspace.v1',quotaWorkspace);localStorage.setItem('nightmap.observed.v1',quotaObs);},{malformedSaved,quotaWorkspace,quotaObs});
  await p.addInitScript(()=>{const original=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k.includes('.archive.'))throw new DOMException('audit quota','QuotaExceededError');return original.call(this,k,v);};});
  await p.reload();await ready(p);
  assert(await p.locator('#exportArchivedScenarios').isVisible(),'quota blocks scenario fallback download');await p.locator('#observationDetails').evaluate(e=>e.open=true);assert(await p.locator('#exportArchivedObservations').isVisible(),'quota blocks observation fallback download');
  const text=await p.locator('#saveStatus').textContent();assert(text.includes('자동 임시 저장을 중지')&&text.includes('기록 저장을 중지')&&text.includes('이름 저장을 중지'),'quota warning missing');
  await p.locator('#scenarioName').fill('저장되면 안 됨');await p.locator('#saveScenario').click();await p.locator('#recordObservation').click();
  const raws=await p.evaluate(()=>({saved:localStorage.getItem('nightmap.saved.v1'),workspace:localStorage.getItem('nightmap.workspace.v1'),observed:localStorage.getItem('nightmap.observed.v1')}));
  assert(raws.saved===malformedSaved&&raws.workspace===quotaWorkspace&&raws.observed===quotaObs,'quota failure overwrote raw user data');
  const fallbackScenario=p.waitForEvent('download');await p.locator('#exportArchivedScenarios').click();await (await fallbackScenario).saveAs('/private/tmp/nightmap-fallback-scenarios-test.json');
  const fallbackObservation=p.waitForEvent('download');await p.locator('#exportArchivedObservations').click();await (await fallbackObservation).saveAs('/private/tmp/nightmap-fallback-observations-test.json');
  return {legacyScenarioPreserved:true,workspaceArchived:true,distinctSameDatasetObservationsPreserved:true,duplicateArchiveAvoided:true,quotaBlocksOverwrites:true,fallbackExports:true};
 } finally {await p.evaluate(()=>localStorage.clear()).catch(()=>{});await p.close();}
}
