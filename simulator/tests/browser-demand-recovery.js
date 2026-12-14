async page => {
 const ready=()=>page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false',null,{timeout:45000});
 await page.reload();await ready();if(await page.evaluate(()=>nightmapDebug.regionId!=='demo')){await page.locator('#regions button[data-id="demo"]').click();await ready();}
 const initial=await page.evaluate(()=>structuredClone(nightmapDebug));
 await page.locator('#regions button[data-id="all"]').click();await page.waitForFunction(()=>nightmapDebug.regionId==='all'&&document.body.dataset.calculating==='false',null,{timeout:30000});if(!await page.locator('#analysisMap').isVisible())throw Error('2D map hidden');
 await page.locator('#regions button[data-id="demo"]').click();await page.waitForFunction(()=>nightmapDebug.regionId==='demo'&&document.body.dataset.calculating==='false'&&nightmapDebug.shadowCoverage.baked>=nightmapDebug.lightCount,null,{timeout:30000});
 const before=await page.evaluate(()=>structuredClone(nightmapDebug));
 await page.evaluate(()=>new Promise(resolve=>{const canvas=document.querySelector('#scene canvas'),gl=canvas.getContext('webgl2');window.testLossExtension=gl.getExtension('WEBGL_lose_context');canvas.addEventListener('webglcontextlost',()=>resolve(true),{once:true});window.testLossExtension.loseContext();}));await page.waitForTimeout(180);
 await page.evaluate(()=>new Promise(resolve=>{document.querySelector('#scene canvas').addEventListener('webglcontextrestored',()=>resolve(true),{once:true});window.testLossExtension.restoreContext();}));
 await page.waitForFunction(n=>nightmapDebug.shadowCoverage.baked>=n, before.shadowCoverage.baked+before.lightCount,{timeout:30000});
 const after=await page.evaluate(()=>structuredClone(nightmapDebug));if(after.stats.mean!==before.stats.mean)throw Error('GPU restoration changed numeric model');
 const frame=after.renderer.frame;await page.setViewportSize({width:1420,height:900});await page.waitForFunction(f=>nightmapDebug.renderer.frame>f,frame);await page.setViewportSize({width:1600,height:1000});await page.waitForTimeout(700);
 await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.evaluate(()=>{document.querySelector('.inspector').scrollTop=0;document.querySelector('main').scrollTop=0;});await page.screenshot({path:'/Users/ss020/Dev/한두리/output/lighting_controls_20261029/demand-render-recovered.png'});
 return {mapTo3D:true,restoredAllSourceShadows:after.shadowCoverage,meanBefore:before.stats.mean,meanAfter:after.stats.mean,resizeRedraw:true};
}
