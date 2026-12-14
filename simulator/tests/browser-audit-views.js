async page => {
 const ready=id=>page.waitForFunction(id=>window.nightmapDebug?.regionId===id&&document.body.dataset.calculating==='false'&&document.querySelector('#loading').hidden,id,{timeout:60000});
 await page.setViewportSize({width:1700,height:1150});await page.reload();await page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false');
 const records=[];
 for(const id of ['demo','ku','hongik','nongshim','suki','seochang']){
  await page.locator(`#regions button[data-id="${id}"]`).click();await ready(id);await page.waitForFunction(()=>nightmapDebug.continuousContext?.ready,null,{timeout:60000});
  if(await page.locator('#heatToggle').getAttribute('aria-pressed')==='true')await page.locator('#heatToggle').click();
  for(const [view,button] of [['orbit','#orbitView'],['top','#topView'],['walk','#walkView']]){
   await page.locator(button).click();await page.waitForTimeout(250);await page.locator('.viewport').screenshot({path:`/Users/ss020/Dev/한두리/output/comprehensive_audit_20261029/${id}-${view}.png`});
  }
  records.push(await page.evaluate(()=>({id:nightmapDebug.regionId,stats:nightmapDebug.stats,context:nightmapDebug.continuousContext,shadows:nightmapDebug.shadowCoverage})));
 }
 await page.locator('#regions button[data-id="all"]').click();await ready('all');await page.locator('.viewport').screenshot({path:'/Users/ss020/Dev/한두리/output/comprehensive_audit_20261029/all-map.png'});await page.locator('#overview3DView').click();await ready('all');await page.locator('#topView').click();await page.waitForTimeout(250);await page.locator('.viewport').screenshot({path:'/Users/ss020/Dev/한두리/output/comprehensive_audit_20261029/all-3d.png'});
 await page.locator('#regions button[data-id="demo"]').click();await ready('demo');return records;
}
