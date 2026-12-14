async page => {
 const wait=()=>page.waitForFunction(()=>window.nightmapDebug?.regionId==='demo'&&document.body.dataset.calculating==='false',null,{timeout:30000});const state=()=>page.evaluate(()=>structuredClone(window.nightmapDebug));
 await page.reload();await wait();await page.locator('#resetState').click();await wait();await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');
 await page.locator('#powerNumber').fill('50.5');await wait();await page.locator('#setReference').click();await wait();await page.locator('#powerNumber').fill('125.5');await wait();
 const original=await state(),id=original.selectedId,name='검증용 대조안 동반 저장';await page.locator('#scenarioName').fill(name);await page.locator('#saveScenario').click();await page.locator('#resetState').click();await wait();await page.locator('#savedScenarios').selectOption({label:name});await page.locator('#loadScenario').click();await wait();
 const restored=await state();if(restored.controls[id].powerPercent!==125.5||Math.abs(restored.referenceStats.mean-original.referenceStats.mean)>1e-9)throw Error('named restore lost chosen reference');
 await page.reload();await wait();if(Math.abs((await state()).referenceStats.mean-original.referenceStats.mean)>1e-9)throw Error('reload lost chosen reference');
 const event=page.waitForEvent('download');await page.locator('#exportScenario').click();const file=await event;await file.saveAs('/Users/ss020/Dev/한두리/output/lighting_controls_20261029/scenario-with-reference.json');
 await page.locator('#resetState').click();await wait();await page.locator('#scenarioFile').setInputFiles('/Users/ss020/Dev/한두리/output/lighting_controls_20261029/scenario-with-reference.json');await wait();if(Math.abs((await state()).referenceStats.mean-original.referenceStats.mean)>1e-9)throw Error('file restore lost chosen reference');
 await page.locator('#resetState').click();await wait();await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});
 return {test:'named scenario, reload and portable file preserve custom comparison reference',referenceMean:original.referenceStats.mean,currentMean:original.stats.mean,passed:true};
}
