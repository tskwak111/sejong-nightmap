async page => {
 const assert=(v,m)=>{if(!v)throw Error(m)};
 const ready=id=>page.waitForFunction(id=>window.nightmapDebug&&(!id||nightmapDebug.regionId===id)&&document.body.dataset.calculating==='false'&&document.querySelector('#loading').hidden,id,{timeout:60000});
 const backup=await page.evaluate(()=>Object.fromEntries(Object.keys(localStorage).filter(k=>k.startsWith('nightmap.')).map(k=>[k,localStorage.getItem(k)])));
 const viewport=page.viewportSize(),errors=[],errorListener=e=>errors.push(e.message);
 page.on('pageerror',errorListener);
 try {
  await page.reload();await ready();
  const catalog=await page.evaluate(async()=>await (await fetch('data/source-quality.json')).json());
  assert(catalog.inventory.publicSourceRows===396&&catalog.inventory.publicUniqueCoordinates===326,'source count reconciliation missing');
  assert(catalog.inventory.modeledExistingEmitters===catalog.inventory.modeledPublicEmitters+catalog.inventory.modeledOsmEmitters+catalog.inventory.modeledPhotoCandidateEmitters+catalog.inventory.modeledPhotoSignEmitters,'model inventory mismatch');
  assert(Object.values(catalog.lights).reduce((s,q)=>s+(q.representedPublicRows??0),0)===396,'source records lost from quality catalog');
  assert(Object.values(catalog.lights).filter(q=>q.sourceKind==='osm_mapped_point').length===1,'OSM source misclassified');
  assert(await page.locator('#sourceQualityPanel').count()===0,'removed source panel still present');
  await page.locator('#regions button[data-id="all"]').click();await ready('all');
  assert((await page.locator('#lightCount').textContent()).includes(`모델 등록 ${catalog.inventory.modeledExistingEmitters} · 가상 3`),'real/model/virtual count ambiguous');
  await page.locator('#lightSelect').selectOption('public-security-201/modeled-head-1');
  const coLocated=await page.locator('#lightEvidence').textContent();
  assert(coLocated.includes('원본 6기록')&&coLocated.includes('대표 광원 1개')&&coLocated.includes('모두 재현한 상태가 아닙니다'),'co-located source multiplicity hidden');
  assert(coLocated.includes('36.61977361')&&coLocated.includes('127.28810050'),'wrong source anchor');
  await page.locator('#lightEvidence').screenshot({path:'output/light_inventory_20261029/colocated-six-source-rows.png'});
  await page.locator('#lightSelect').selectOption('osm-4403654425/modeled-head-1');
  const osm=await page.locator('#lightEvidence').textContent();
  assert(osm.includes('OSM 사용자 지도점')&&!osm.includes('공개 원본 좌표 기반'),'OSM shown as official CSV');
  const photoId=Object.entries(catalog.lights).find(([,q])=>q.sourceKind==='manual_photo_candidate')[0];
  await page.locator('#lightSelect').selectOption(photoId);
  assert((await page.locator('#lightEvidence').textContent()).includes('수동 지도 후보'),'photo position promoted to verified');
  await page.locator('#lightSelect').selectOption('candidate/all/1');
  const virtual=await page.locator('#lightEvidence').textContent();
  assert(virtual.includes('실제 시설이 아닌 가상 후보')&&!virtual.includes('원본 기준점:'),'virtual proposal has false source coordinates');
  await page.locator('#qualityFilter').selectOption('blocked');await page.locator('#walkView').click();
  assert(await page.locator('#lightSelect option').count()===70,'blocked filter count changed after source inventory');
  await page.locator('#lightEvidence').screenshot({path:'output/light_inventory_20261029/count-and-position-panel.png'});
  await page.setViewportSize({width:390,height:844});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'inventory panel causes horizontal overflow');
  assert(errors.length===0,'page errors: '+errors.join(','));
  return {publicSourceRows:396,publicCoordinateGroups:326,modeledEmitters:catalog.inventory.modeledExistingEmitters,allMapVirtual:3,coLocatedSourceGroups:38,sourceRowsPreservedInCatalog:true,coLocatedSixRowWarning:true,sourceAnchorCorrect:true,osmCategoryCorrect:true,photoAndVirtualDistinguished:true,blockedFilterCount:70,mobileNoOverflow:true,pageErrors:errors};
 } finally {
  await page.setViewportSize(viewport??{width:1700,height:1150});
  await page.evaluate(backup=>{for(const k of Object.keys(localStorage))if(k.startsWith('nightmap.')&&!(k in backup))localStorage.removeItem(k);for(const [k,v]of Object.entries(backup))localStorage.setItem(k,v);},backup);
  await page.reload();await ready();page.off('pageerror',errorListener);
 }
}
