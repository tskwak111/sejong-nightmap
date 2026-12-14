async page => {
 const wait=()=>page.waitForFunction(()=>window.nightmapDebug&&document.querySelector('#loading').hidden&&document.body.dataset.calculating==='false',null,{timeout:30000});
 await page.reload();await wait();await page.locator('#lightSearch').fill('서창리062');
 const options=await page.locator('#lightSelect option').count();if(options!==1)throw Error('location search ambiguous '+options);
 if(!(await page.locator('#lightEvidence').textContent()).includes('서창리062'))throw Error('search selection differs from controlled light');
 await page.locator('#lightSearch').fill('no-such-facility-zz');if(!await page.locator('#powerNumber').isDisabled())throw Error('empty results leave old controls active');
 await page.locator('#lightSearch').fill('');if(!await page.locator('#powerNumber').isEnabled())throw Error('clearing search does not restore controls');
 await page.locator('#powerNumber').focus();await page.locator('#powerNumber').press('Meta+A');await page.locator('#powerNumber').press('Backspace');await page.locator('#powerNumber').pressSequentially('50.5');await page.locator('#powerNumber').press('Tab');await wait();
 const typed=await page.evaluate(()=>window.nightmapDebug.controls[window.nightmapDebug.selectedId].powerPercent);if(typed!==50.5)throw Error('ordinary decimal typing changed '+typed);
 await page.locator('#addCandidate').click();await wait();
 const downloadEvent=page.waitForEvent('download');await page.locator('#exportScenario').click();const download=await downloadEvent;await download.saveAs('/Users/ss020/Dev/한두리/output/lighting_controls_20261029/dashboard-virtual.json');
 await page.locator('#resetState').click();await wait();await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});
 return {test:'facility search, empty-result guard, virtual scenario export',passed:true};
}
