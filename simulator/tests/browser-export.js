async page => {
 const root='/Users/ss020/Dev/한두리/output/lighting_controls_20261029';
 const wait=()=>page.waitForFunction(()=>window.nightmapDebug?.regionId==='demo'&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 const download=async(button,name)=>{const event=page.waitForEvent('download');await page.locator(button).click();const file=await event;await file.saveAs(root+'/'+name);return {suggested:file.suggestedFilename(),saved:name};};
 await page.reload();await wait();await page.locator('#resetState').click();await wait();
 await page.locator('#scenarioName').fill('대표 구간 기준 가정');const files=[];
 files.push(await download('#exportScenario','dashboard-baseline.json'));
 await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.locator('#singleFailure').click();await wait();
 await page.locator('#scenarioName').fill('대표 구간 선택등 소등');
 files.push(await download('#exportScenario','dashboard-one-off.json'));
 files.push(await download('#exportAnalysis','analysis-one-off.json'));
 files.push(await download('#exportCSV','samples-one-off.csv'));
 files.push(await download('#exportFigure','comparison-one-off.png'));
 await page.locator('#resetState').click();await wait();files.push(await download('#exportFigure','comparison-baseline.png'));
 return {files,verifiedExports:true};
}
