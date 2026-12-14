async page => {
 const ready=()=>page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false',null,{timeout:45000});
 const frame=()=>page.evaluate(()=>window.nightmapDebug.renderer.frame);
 const settle=()=>page.waitForFunction(()=>{const current=window.nightmapDebug?.renderer.frame;const now=performance.now();const value=window.idleFrameCheck??={frame:current,since:now};if(value.frame!==current){value.frame=current;value.since=now;}return now-value.since>450;},null,{polling:100,timeout:15000});
 const assert=(ok,m)=>{if(!ok)throw Error(m);};
 await page.reload();await ready();if(await page.evaluate(()=>nightmapDebug.regionId!=='demo')){await page.locator('#regions button[data-id="demo"]').click();await ready();}
 await page.waitForFunction(()=>nightmapDebug.continuousContext?.ready&&!nightmapDebug.continuousContext.loading,null,{timeout:60000});
 await settle();const idleStart=await frame();await page.waitForTimeout(1200);const idleEnd=await frame();assert(idleStart===idleEnd,'idle scene keeps rendering');
 const before=await frame();await page.locator('#heatToggle').click();await page.waitForFunction(b=>window.nightmapDebug.renderer.frame>b,before);await settle();const heatFrame=await frame();await page.locator('#heatToggle').click();await settle();
 await page.locator('#powerNumber').fill('50.5');await ready();await settle();let state=await page.evaluate(()=>structuredClone(nightmapDebug));assert(state.controls[state.selectedId].powerPercent===50.5,'power did not propagate');assert(state.renderer.frame>heatFrame,'power changed without a 3D redraw');
 const rectangle=await page.locator('#scene').boundingBox(),dragBefore=await frame();await page.mouse.move(rectangle.x+rectangle.width*.55,rectangle.y+rectangle.height*.45);await page.mouse.down();await page.mouse.move(rectangle.x+rectangle.width*.65,rectangle.y+rectangle.height*.55,{steps:8});await page.mouse.up();await settle();assert(await frame()>dragBefore,'orbit interaction did not redraw');
 const stable=await frame();await page.waitForTimeout(700);assert(await frame()===stable,'damping never becomes idle');
 await page.locator('#resetState').click();await ready();await page.locator('#orbitView').click();await settle();
 const capture=await page.evaluate(()=>{const canvas=window.nightmapCapture3DFrame();const sample=document.createElement('canvas');sample.width=canvas.width;sample.height=canvas.height;const ctx=sample.getContext('2d');ctx.drawImage(canvas,0,0);const data=ctx.getImageData(0,0,sample.width,sample.height).data;let nonblack=0;for(let i=0;i<data.length;i+=4)if(data[i]+data[i+1]+data[i+2]>12)nonblack++;return {nonblack,total:data.length/4};});assert(capture.nonblack>capture.total*.5,'explicit capture produced a blank frame');
 return {idleRenderCalls:idleEnd-idleStart,heatToggleRedraw:true,powerAndOrbitRedraw:true,dampingSettles:true,capture};
}
