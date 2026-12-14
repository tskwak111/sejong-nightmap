async page => {
 const wait=()=>page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false',null,{timeout:30000});
 const state=()=>page.evaluate(()=>structuredClone(window.nightmapDebug));await page.reload();await wait();await page.locator('#resetState').click();await wait();
 await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');const before=await state(),id=before.selectedId;
 await page.locator('#singleFailure').click();await wait();const off=await state();if(off.controls[id].enabled)throw Error('failure did not apply');
 await page.locator('#undoChange').click();await wait();let restored=await state();if(!restored.controls[id].enabled||Math.abs(restored.stats.mean-before.stats.mean)>1e-9)throw Error('undo did not restore field');
 await page.locator('#redoChange').click();await wait();if((await state()).controls[id].enabled)throw Error('redo failed');
 await page.locator('#resetState').click();await wait();await page.locator('#undoChange').click();await wait();if((await state()).controls[id].enabled)throw Error('reset cannot be undone');
 await page.locator('#undoChange').click();await wait();
 await page.locator('#powerNumber').fill('50.5');await wait();await page.locator('#undoChange').click();await wait();if((await state()).controls[id].powerPercent!==100)throw Error('power undo failed');
 await page.locator('#setReference').click();await wait();await page.locator('#undoChange').click();await wait();
 await page.locator('#resetState').click();await wait();await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});
 return {test:'undo/redo restores on/off, numeric field, reset and fractional-output edits',passed:true};
}
