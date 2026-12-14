async page => {
 await page.waitForFunction(()=>window.fixtureReady);
 return page.evaluate(()=>{
  const f=window.atlasFixture,result=[];
  for(let i=0;i<f.lights.length;i++){
   const blocked=f.probe(i,[0,.08,-1.2]),open=f.probe(i,[-5,.08,3]);
   if(blocked.visible||!open.visible)throw Error('Depth packing/atlas slot failed at source '+i);
   result.push({source:i,blockedDepth:blocked.depth,receiverDepth:blocked.coord[2],open:open.visible});
  }
  const initialBakes=f.atlas.bakedCount;f.camera.position.set(0,16,.001);f.camera.lookAt(0,0,0);f.camera.updateMatrixWorld();f.render();
  if(f.atlas.bakedCount!==initialBakes)throw Error('Camera changes rebaked static shadows');
  f.lights.forEach((l,i)=>l.intensity=i===11?40:0);f.render();
  const pixel=p=>{const q=p.clone().project(f.camera),bytes=new Uint8Array(4);f.renderer.getContext().readPixels(Math.floor((q.x+1)/2*900),Math.floor((q.y+1)/2*600),1,1,f.renderer.getContext().RGBA,f.renderer.getContext().UNSIGNED_BYTE,bytes);return [...bytes];};
  const V=f.box.position.constructor,blocked=pixel(new V(0,.01,-1.7)),open=pixel(new V(-5,.01,3));
  if(blocked.slice(0,3).reduce((a,b)=>a+b,0)>=open.slice(0,3).reduce((a,b)=>a+b,0)*.2)throw Error('12th source shader does not darken blocked receiver: '+JSON.stringify({blocked,open}));
  const before=f.atlas.bakedCount;f.lights[11].angle*=.9;f.render();if(f.atlas.bakedCount!==before+1)throw Error('One source pose rebuilds more than one slot');
  return {depthSlots:result,pixelBlocked:blocked,pixelOpen:open,allTwelveSourcesPass:true,poseRebakes:1,cameraRebakes:0,bakeMs:f.atlas.lastBakeMs};
 });
}
