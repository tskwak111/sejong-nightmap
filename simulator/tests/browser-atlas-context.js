async page => {
 await page.reload();await page.waitForFunction(()=>window.fixtureReady);
 const basic=await page.evaluate(()=>{
  const f=atlasFixture;let rejected=false;const flags=f.lights.map(l=>l.castShadow);
  try{new f.atlas.constructor({capabilities:{maxTextureSize:32}},f.lights);}catch(error){rejected=error.message.includes('capacity');}
  if(!rejected||f.lights.some((l,i)=>l.castShadow!==flags[i]))throw Error('capacity fallback modified real light flags');
  return {lowCapacityRejectedBeforeMutation:rejected,initialBakes:f.atlas.bakedCount};
 });
 await page.evaluate(()=>new Promise(resolve=>{const f=atlasFixture;f.renderer.domElement.addEventListener('webglcontextlost',resolve,{once:true});f.renderer.forceContextLoss();}));
 await page.waitForTimeout(180);
 await page.evaluate(()=>new Promise(resolve=>{const f=atlasFixture;f.renderer.domElement.addEventListener('webglcontextrestored',resolve,{once:true});f.renderer.forceContextRestore();}));
 const restored=await page.evaluate(()=>{const f=atlasFixture;f.render();const blocked=f.probe(11,[0,.08,-1.7]),open=f.probe(11,[-5,.08,3]);if(blocked.visible||!open.visible)throw Error('restored atlas has stale/empty depth');return {bakes:f.atlas.bakedCount,blocked:blocked.visible,open:open.visible,textures:f.renderer.info.memory.textures};});
 if(restored.bakes!==basic.initialBakes+12)throw Error('context restoration did not rebuild all depths');return {...basic,restored};
}
