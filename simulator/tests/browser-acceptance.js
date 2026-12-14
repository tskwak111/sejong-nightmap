async page => {
 const turnAllOff=async()=>{
  const value=await page.evaluate(async()=>{const m=await(await fetch('data/manifest.json')).json(),d=window.nightmapDebug;return {version:1,datasetId:m.datasetId,name:'검증용 전체 소등',regionId:d.regionId,settings:{ambient:2,threshold:10,occlusion:true},lights:Object.entries(d.controls).map(([id,c])=>({id,...c,enabled:false}))};});
  await page.locator('#scenarioFile').setInputFiles({name:'all-off.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
 };
 const results=[];
 const ready=async()=>page.waitForFunction(()=>window.nightmapDebug&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 const state=()=>page.evaluate(()=>structuredClone(window.nightmapDebug));
 const settle=()=>page.waitForFunction(()=>document.body.dataset.calculating==='false'&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 const assert=(condition,message)=>{if(!condition)throw Error(message);};
 await ready();
 await page.locator('#resetState').click();await settle();
 await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');
 let before=await state(),id=before.selectedId;
 await page.locator('.switch').click();await settle();let off=await state();
 assert(off.controls[id].enabled===false,'switch did not turn off');
 assert(off.stats.mean<before.stats.mean,'off did not reduce mean');
 assert(off.emission.find(e=>e.id===id)?.intensity===0,'emitter still glowing');
 results.push({test:'off synchronizes source/emission/analysis',before:before.stats.mean,after:off.stats.mean,id});
 await page.locator('.switch').click();await settle();
 await page.locator('#powerNumber').fill('50.5');await settle();let dim=await state();
 const expected=off.stats.mean+(before.stats.mean-off.stats.mean)*.505;
 assert(Math.abs(dim.stats.mean-expected)<1e-7,'fractional power/analysis ratio mismatch');
 assert(Math.abs(dim.emission.find(e=>e.id===id).intensity-1.01)<1e-9,'fractional glow mismatch');
 results.push({test:'50.5% fractional power is linear with fixed ambient/reference',expected,actual:dim.stats.mean});
 await page.locator('#setReference').click();await settle();let reference=await state();assert(Math.abs(reference.stats.mean-reference.referenceStats.mean)<1e-9,'reference not set');
 const name='검증용 소수점 출력 시나리오';await page.locator('#scenarioName').fill(name);await page.locator('#saveScenario').click();
 await page.locator('#resetState').click();await settle();
 await page.locator('#savedScenarios').selectOption({label:name});await page.locator('#loadScenario').click();await settle();
 assert((await state()).controls[id].powerPercent===50.5,'saved power not restored');
 await page.reload();await ready();assert((await state()).controls[id].powerPercent===50.5,'reload lost autosave');
 results.push({test:'named save/load and page-reload persistence',passed:true});
 await page.locator('#resetState').click();await settle();before=await state();
 await page.locator('#addCandidate').click();await settle();let added=await state();
 assert(added.selectedId.startsWith('candidate/'),'candidate not selected');assert(added.controls[added.selectedId].enabled,'candidate not enabled');
 assert(added.stats.mean>before.stats.mean,'virtual candidate adds no light');
 results.push({test:'virtual candidate contributes and is separately identified',meanBefore:before.stats.mean,meanAfter:added.stats.mean});
 await page.locator('#resetState').click();await settle();await turnAllOff();await settle();let allOff=await state();
 assert(Math.abs(allOff.stats.mean-2)<1e-9,'all-off not equal to ambient');assert(allOff.emission.every(e=>e.intensity===0),'some emitters stayed on');
 results.push({test:'all-off leaves only explicit ambient',mean:allOff.stats.mean});
 await page.locator('#resetState').click();await settle();
 for(const region of ['ku','hongik','nongshim','suki','seochang','demo']){
  await page.locator(`#regions button[data-id="${region}"]`).click();
  await page.waitForFunction(id=>window.nightmapDebug?.regionId===id&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',region,{timeout:45000});
  const data=await state();assert(data.stats.samples>0,'empty region '+region);assert(Number.isFinite(data.stats.mean),'invalid metric '+region);
  results.push({test:'region '+region,samples:data.stats.samples,lights:data.lightCount,calculationMs:data.calculationMs});
 }
 await page.locator('#resetState').click();await settle();
 const beforeImport=await state();
 const invalid={version:1,datasetId:'not-this-dataset',name:'invalid',lights:[],settings:{ambient:2,threshold:10,occlusion:true}};
 await page.locator('#scenarioFile').setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(invalid))});await settle();
 const afterImport=await state();assert(Math.abs(beforeImport.stats.mean-afterImport.stats.mean)<1e-9,'invalid import mutated state');
 results.push({test:'invalid/mismatched-dataset import rejected atomically',passed:true});
 return results;
}
