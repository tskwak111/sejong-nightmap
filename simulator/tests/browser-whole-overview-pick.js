async page => {
 const ready=()=>page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false'&&document.querySelector('#loading').hidden,null,{timeout:60000});
 await page.reload();await ready();await page.locator('#regions button[data-id="all"]').click();await ready();await page.locator('#overview3DView').click();await ready();
 await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.locator('#walkView').click();await page.waitForTimeout(350);
 await page.locator('#lightSelect').selectOption('public-security-190/modeled-head-1');await page.waitForTimeout(100);const rect=await page.locator('#overviewScene3D canvas').boundingBox();await page.mouse.click(rect.x+rect.width/2,rect.y+rect.height/2);
 await page.waitForFunction(()=>nightmapDebug.selectedId==='public-security-39/modeled-head-1');
 const before=await page.evaluate(()=>nightmapDebug.wholeOverview.render.frame);await page.mouse.move(rect.x+rect.width*.7,rect.y+rect.height*.4);await page.mouse.down();await page.mouse.move(rect.x+rect.width*.77,rect.y+rect.height*.48,{steps:6});await page.mouse.up();await page.waitForFunction(f=>nightmapDebug.wholeOverview.render.frame>f,before);await page.waitForTimeout(450);
 await page.locator('#orbitView').click();await page.waitForTimeout(400);await page.screenshot({path:'/Users/ss020/Dev/한두리/output/lighting_controls_20261029/whole-overview-3d.png'});
 await page.locator('#regions button[data-id="demo"]').click();await ready();await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});
 return {projectedMarkerSelectsCorrectSource:true,orbitRedraws:true};
}
