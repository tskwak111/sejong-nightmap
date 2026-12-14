async page => {
 const turnAllOff=async()=>{
  const value=await page.evaluate(async()=>{const m=await(await fetch('data/manifest.json')).json(),d=window.nightmapDebug;return {version:1,datasetId:m.datasetId,name:'검증용 전체 소등',regionId:d.regionId,settings:{ambient:2,threshold:10,occlusion:true},lights:Object.entries(d.controls).map(([id,c])=>({id,...c,enabled:false}))};});
  await page.locator('#scenarioFile').setInputFiles({name:'all-off.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))});
 };
 await page.reload();await page.waitForFunction(()=>window.nightmapDebug&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 await page.locator('#regions button[data-id="all"]').click();await page.waitForFunction(()=>window.nightmapDebug?.regionId==='all'&&document.body.dataset.calculating==='false',null,{timeout:30000});
 const baseline=await page.evaluate(()=>window.nightmapDebug.areaSummaries);
 if(baseline.length!==5||await page.locator('#areaComparison, #ranking, #allOff').count()!==0)throw Error('missing five-area summaries');
 if(baseline.map(a=>a.radiusM).join(',')!=='750,750,450,300,300')throw Error('requested scope radii changed');
 await turnAllOff();await page.waitForFunction(()=>document.body.dataset.calculating==='false',null,{timeout:30000});
 const off=await page.evaluate(()=>window.nightmapDebug.areaSummaries);if(!off.every(a=>Math.abs(a.stats.mean-2)<1e-9))throw Error('district all-off not equal to ambient');
 await page.locator('#resetState').click();await page.waitForFunction(()=>document.body.dataset.calculating==='false',null,{timeout:30000});
 const event=page.waitForEvent('download');await page.locator('#exportAnalysis').click();const file=await event;await file.saveAs('/Users/ss020/Dev/한두리/output/lighting_controls_20261029/analysis-five-areas.json');
 await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});
 return {test:'all five source-radius areas compared; all-off ambient; removed summary panels and retained JSON export',areas:baseline.map(a=>({name:a.name,radius:a.radiusM,samples:a.stats.samples,mean:a.stats.mean,darkLength:a.stats.darkLength})),passed:true};
}
