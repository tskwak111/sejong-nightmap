import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {SpotShadowAtlas} from './atlas-shadows.js';
import {installSurfaceDetails} from './procedural-surfaces.js';
import {GeographicOverview} from './overview-3d.js';
import {ContinuousContext} from './continuous-context.js';
import {batchDetailMeshes} from './detail-mesh-batch.js';
import {initialControl,validateScenario,scenario,direction,effectiveSolidAngle} from './lighting.js';
import {validateObservations,latestObservation,observationFile} from './observations.js';
import {archiveRaw,readArchives} from './storage-backup.js';

const $=id=>document.getElementById(id), clone=value=>structuredClone(value);
const STORE='nightmap.workspace.v1', SAVED='nightmap.saved.v1', OBSERVED='nightmap.observed.v1';
const touchDisplay=matchMedia('(pointer:coarse)').matches,viewPixelRatio=Math.min(devicePixelRatio,touchDisplay?1.25:1.6);
const REGION_LABELS={
 all:'All Five Areas',
 ku:'Korea University Sejong Campus',
 hongik:'Hongik University Sejong Campus',
 nongshim:'Nongshim International Hall',
 suki:'Wonmaru-gil',
 seochang:'Naechang 2-gil',
 demo:'Dolmaru 5-gil - Demo'
};
const PLACE_NAMES={
 '봉산리':'Bongsan-ri',
 '서창리':'Seochang-ri',
 '신안리':'Sinan-ri',
 '침산리':'Chimsan-ri',
};
const LIGHT_NAMES=[
 ['한도령 간판등','Handoryeong sign light'],
 ['섭골골목길 표지 옆 · 사진 후보 조명주','Seopgol Alley sign · Photo-based light'],
 ['브레드마마 맞은편 · 상부 원형등','Opposite Bread Mama · Upper round light'],
 ['브레드마마 맞은편 · 하부 평판등','Opposite Bread Mama · Lower panel light'],
 ['서창해물칼국수 맞은편 · 전주 부착등','Opposite Seochang Seafood Kalguksu · Pole-mounted light'],
 ['가상 보조등 후보','Virtual light'],
];
function placeInEnglish(text){
 return text
  .replace(/^(?:세종특별자치시\s*)?조치원읍\s*(봉산리|서창리|신안리|침산리)\s*(산\s*)?(\d+(?:-\d+)?)$/u,
   (_,town,forest,number)=>`${forest?'San ':''}${number} ${PLACE_NAMES[town]}, Jochiwon-eup, Sejong`)
  .replace(/^(?:조치원읍)?(봉산리|서창리|신안리|침산리)(추가)?(\d+)$/u,
   (_,town,extra,number)=>`${PLACE_NAMES[town]} ${extra?'Supplemental ':''}${number}`)
  .replace('조치원읍','Jochiwon-eup')
  .replace('보안등','Security light')
  .replace('문화융합관','Culture Convergence Hall');
}
function lightLabel(light){
 const publicLabel=/^조치원읍(봉산리|서창리|신안리|침산리)(추가)?(\d+)$/u.exec(light.label);
 if(publicLabel){
  const [,town,extra,number]=publicLabel;
  return `${PLACE_NAMES[town]} ${extra?'Supplemental ':''}${number}`;
 }
 for(const [name,english] of LIGHT_NAMES){
  if(light.label.startsWith(name))return english+light.label.slice(name.length);
 }
 return light.label.startsWith('osm-')?`OpenStreetMap light ${light.label.slice(4)}`:light.label;
}
function lightSource(light){
 if(light.virtual)return 'Virtual candidate';
 if(light.source==='사진 참고 모델')return 'Photo-based model';
 if(light.source?.startsWith('세종특별자치시 보안등정보'))return 'Sejong City security light records (Aug 2026)';
 return light.source||'Source unavailable';
}
const buildingReviewNotes={
 '1982225302633454227300000000':'Maps and street imagery label a nearby pharmacy research building. Its name, footprint, and height have not been matched to this source feature.',
 '2002225495553452007400000000':'This 40.93 m² footprint lies between two Haesong Town buildings. Street imagery from April and September 2025 shows a canopy and vehicles. The ID, full extent, and joins are unverified. The 4.2 m solid model is a display assumption.',
 '1995225786253459921300000000':'This 137.782 m² footprint overlaps part of a possible laundry roof, the road, and a forecourt. The source ID, wall outline, and eaves remain unverified. The model uses the original footprint and 4.7 m source height.',
};
const appearanceNotes={
 '0000225254863460699700000000':'Small structure at 542 Sinan-ri (6.851 m²). The match to the low lattice structure in photos and its actual height are unverified.',
 '0000225258833460709800000000':'Possible glass structure at 542 Sinan-ri (15.071 m²). Visible glazing and frames are based on April 2025 photos. Exact alignment, height, use, and unseen sides are unverified. The analysis uses the existing opaque building volume.',
 '1985225692233459628300000000':'Small footprint at 394-15 Sinan-ri (7.256 m²). The match to the wall, paving, and roof, and any real road conflict, are unverified.',
 '1985225696783459709400000000':'Possible one-story home at 394-15 Sinan-ri (131.999 m²). The gray walls, windows, and green roof color are based on photos. Roof pitch, height, wall edges, and unseen sides are unverified.',
 '1985225708783459712100000000':'Possible brick home at 394-16 Sinan-ri (154.753 m²). The source records two floors. Brickwork, pale bands, visible windows, and roof color are based on photos. Exact geometry and reflectance are unverified.',
};

const REGION_ORDER={all:0,ku:1,hongik:2,nongshim:3,suki:4,seochang:5,demo:6};
const observationDrafts=new Map();let observationFormId=null;
let sourceQuality={lights:{},summary:null};
let surfaceRecipes={},surfaceDetailInfo=null,detailBatching=null;
function lightQuality(light){return sourceQuality.lights[light.id]??{};}
let selectedByRegion={},archivedObservations=[],observationWriteBlocked=false;
let incompatibleScenarios=[],archivedScenarios=[],scenarioWriteBlocked=false,workspaceWriteBlocked=false;
const undoStack=[],redoStack=[];let lastHistoryKey='',lastHistoryAt=0;
let observations=[],calculationId=0,calculationStarted=0,mapView={x:0,y:0,zoom:1},mapColors=[],areaSummaries=[];
const calculationWorker=new Worker(new URL('./calculation-worker.js?protocol=2',import.meta.url),{type:'module'});
let manifest,overview,region,model,heatmap,selectedId,regionToken=0,lastResult,referenceResult,heatVisible=true,difference=false;
let controls={},referenceControls={},settings={ambient:2,threshold:10,occlusion:true},referenceSettings=clone(settings);
let selectedRegion='demo',viewMode='orbit',calcTimer,toastTimer,saved=[],loading=false;
const regionCache=new Map(),lightObjects=new Map(),emitterObjects=new Map(),virtualObjects=new Map();
const scene=new THREE.Scene();scene.background=new THREE.Color('#0c1420');
const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'high-performance'});
renderer.setPixelRatio(viewPixelRatio);renderer.outputColorSpace=THREE.SRGBColorSpace;
renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;
renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.shadowMap.autoUpdate=false;
renderer.localClippingEnabled=true;
$('scene').append(renderer.domElement);
renderer.domElement.addEventListener('webglcontextrestored',()=>{renderer.shadowMap.needsUpdate=true;for(const light of lightObjects.values())light.shadow.needsUpdate=true;requestView();});
const camera=new THREE.PerspectiveCamera(46,1,.1,1800);
const orbit=new OrbitControls(camera,renderer.domElement);orbit.enableDamping=true;orbit.rotateSpeed=touchDisplay ? .7 : 1;orbit.maxPolarAngle=Math.PI*.485;orbit.minDistance=3;orbit.maxDistance=650;
const ambientLight=new THREE.HemisphereLight(0xadc4f1,0x27313e,.14);scene.add(ambientLight);
const lightGroup=new THREE.Group(), markerGroup=new THREE.Group();scene.add(lightGroup,markerGroup);
const arrow=new THREE.ArrowHelper(new THREE.Vector3(0,-1,0),new THREE.Vector3(),8,0x70e1b6,1.1,.6);scene.add(arrow);arrow.visible=false;
const loader=new GLTFLoader(),raycaster=new THREE.Raycaster(),pointer=new THREE.Vector2();
let pointerStart,shadowAtlas,viewRequested=false,wholeView,overview3D=false,continuousContext;
function updateContextUI(){
 if(!continuousContext)return;const info=continuousContext.info(),isMap=region?.mode==='map';
 $('contextToggle').hidden=isMap;
 $('contextToggle').classList.toggle('active',info.enabled);$('contextToggle').setAttribute('aria-pressed',String(info.enabled));
 if(!isMap)$('sceneLabel').textContent=info.visible?'NIGHT / CONNECTED VIEW':info.loading&&info.enabled?'NIGHT / CONNECTING':'NIGHT / SIMULATION';
 if(window.nightmapDebug)window.nightmapDebug.continuousContext=info;
}
function requestView(){
 if(viewRequested)return;viewRequested=true;requestAnimationFrame(()=>{viewRequested=false;if(region?.mode==='map')return;orbit.update();renderView();});
}
orbit.addEventListener('change',requestView);
// Explicit rendering keeps canvas-to-video capture valid when the normal
// interactive scene is idle and its drawing buffer has been discarded.
window.nightmapCapture3DFrame=()=>{if(overview3D&&wholeView)return wholeView.captureFrame();orbit.update();renderView();return renderer.domElement;};
function shadowCoverage(){return {mode:shadowAtlas?'all-source-atlas':'limited-native',sources:shadowAtlas?.lights.length??[...lightObjects.values()].filter(l=>l.castShadow).length,baked:shadowAtlas?.bakedCount??0,lastBakeMs:shadowAtlas?.lastBakeMs??0};}
function renderView(){
 try{if(shadowAtlas)shadowAtlas.render(scene,camera);else renderer.render(scene,camera);if(window.nightmapDebug){window.nightmapDebug.renderer=renderer.info.render;window.nightmapDebug.continuousContext=continuousContext?.info();window.nightmapDebug.cameraDistance=orbit.getDistance();window.nightmapDebug.cameraTargetWorld=region?[orbit.target.x+region.center[0],region.center[1]-orbit.target.z,orbit.target.y]:null;}if(window.nightmapDebug&&window.nightmapDebug.shadowCoverage?.baked!==(shadowAtlas?.bakedCount??0))window.nightmapDebug.shadowCoverage=shadowCoverage();}
 catch(error){if(!shadowAtlas)throw error;shadowAtlas.dispose();shadowAtlas=null;renderer.setRenderTarget(null);renderer.autoClear=true;renderer.shadowMap.needsUpdate=true;$('shadowPolicy').textContent='This device previews a subset of shadows. The analysis includes every modeled light.';toast('Showing a subset of shadows because of graphics hardware limits.',true);console.warn(error);renderer.render(scene,camera);}
}
function worldPosition(p){return new THREE.Vector3(p[0]-region.center[0],p[2],-(p[1]-region.center[1]));}
function toast(message,error=false){$('toast').textContent=message;$('toast').style.borderColor=error?'#d07870':'#579980';$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,4500);}
async function getJSON(url){const r=await fetch(url);if(!r.ok)throw Error(`${url}: ${r.status}`);return r.json();}
function writeStorage(key,value){try{localStorage.setItem(key,JSON.stringify(value));return true;}catch{toast('Browser storage is unavailable. Export a file to keep your changes.',true);return false;}}
function backupStatus(){
 const messages=[];
 if(scenarioWriteBlocked)messages.push('Previous scenarios could not be archived. Export them, free up storage, and reload to enable saving.');
 else if(incompatibleScenarios.length||archivedScenarios.length)messages.push('Use the archive export to keep previous scenarios and drafts.');
 if(workspaceWriteBlocked)messages.push('The previous draft could not be archived. Export it, free up storage, and reload to resume autosave.');
 if(observationWriteBlocked)messages.push('Previous observations could not be archived. Export them, free up storage, and reload to enable saving.');
 return messages.join(' ');
}
function persist(){if(!workspaceWriteBlocked)writeStorage(STORE,{version:1,regionId:selectedRegion,selectedByRegion,scenario:capture('Autosaved draft'),reference:capture('Reference',referenceControls,referenceSettings)});}
function capture(name,cs=controls,st=settings,regionId=selectedRegion){return {...scenario(name,cs,st,regionId),datasetId:manifest.datasetId};}
function captureWithComparison(name){return {...capture(name),comparison:capture('Saved reference',referenceControls,referenceSettings)};}
function cleanImported(value,allowComparison=true){
 if(value?.datasetId!==manifest.datasetId)throw Error('This scenario belongs to another dataset. Save a new scenario with the current data.');
 const clean=validateScenario(value,new Set(manifest.lightIds));
 if(value.comparison!==undefined){if(!allowComparison)throw Error('Invalid scenario: nested references are unsupported.');clean.comparison=cleanImported(value.comparison,false);}
 return clean;
}
function allInitial(){const result={};for(const data of regionCache.values())for(const light of data.lights)result[light.id]=initialControl(light);return result;}
function selectedLight(){return region?.lights.find(light=>light.id===selectedId);}
function setLoading(value,message=''){
 loading=value;if(value){document.body.dataset.calculating='true';document.querySelector('.viewport').setAttribute('aria-busy','true');}$('loading').hidden=!value;$('retryLoad').hidden=true;$('loadMessage').textContent=message;
 $('loading').querySelector('strong').textContent='Loading map and lighting data';$('loading').querySelector('.spinner').style.display='';
 for(const el of document.querySelectorAll('.inspector input,.inspector select,.inspector button,.view-buttons button,.viewport-controls button'))el.disabled=value;
 if(!value){updateObservationUI();refreshHistoryButtons();}
}
function disposeGroup(group){group.traverse(obj=>{obj.geometry?.dispose();if(obj.material)for(const m of Array.isArray(obj.material)?obj.material:[obj.material])m.dispose();});}
function clearScene(){shadowAtlas?.dispose();shadowAtlas=null;if(model){scene.remove(model);disposeGroup(model);model=null;}if(heatmap){scene.remove(heatmap);disposeGroup(heatmap);heatmap=null;}for(const child of [...lightGroup.children]){lightGroup.remove(child);child.dispose?.();}for(const child of [...markerGroup.children]){markerGroup.remove(child);disposeGroup(child);}lightObjects.clear();emitterObjects.clear();virtualObjects.clear();}
function resetCamera(view='orbit'){
 if(!region)return;requestView();viewMode=view;markerGroup.visible=view!=='walk';orbit.maxPolarAngle=Math.PI*(view==='walk'?.53:.485);if(region.mode==='map'){if(overview3D&&wholeView){wholeView.resetCamera(view,selectedLight());return;}if(view==='walk'&&selectedLight()){mapView.x=selectedLight().position[0];mapView.y=selectedLight().position[1];mapView.zoom=8;}else mapView={x:region.center[0],y:region.center[1],zoom:1};drawAnalysisMap();return;}const z=region.points.reduce((s,p)=>s+p[2],0)/Math.max(1,region.points.length);
 if(view==='top'){camera.position.set(0,z+Math.max(...region.size)*1.1,.01);orbit.target.set(0,z,0);}
 else if(view==='walk'){
  const light=selectedLight()??region.lights[0],p=worldPosition(light.position);
  const desired=[light.position[0]+10,light.position[1]-15];
  const road=region.points.reduce((best,point)=>Math.hypot(point[0]-desired[0],point[1]-desired[1])<Math.hypot(best[0]-desired[0],best[1]-desired[1])?point:best,region.points[0]);
  const eye=worldPosition(road);camera.position.set(eye.x,eye.y+1.55,eye.z);orbit.target.set(p.x,eye.y+1.35,p.z);
 }else{camera.position.set(region.size[0]*.42,z+region.size[0]*.43,region.size[1]*.63);orbit.target.set(0,z+4,0);}
 orbit.update();if(view==='walk')arrow.visible=false;for(const [id,name] of [['orbitView','orbit'],['walkView','walk'],['topView','top']])$(id).classList.toggle('active',view===name);
}
function createHeatmap(){
 const positions=[],colors=[],indices=[];const half=region.step*.51;
 region.points.forEach((p,i)=>{const at=worldPosition(p);for(const [x,z] of [[-half,-half],[half,-half],[half,half],[-half,half]]){positions.push(at.x+x,at.y+.04,at.z+z);colors.push(0,0,0);}indices.push(i*4,i*4+2,i*4+1,i*4,i*4+3,i*4+2);});
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));g.setIndex(indices);g.computeVertexNormals();
 heatmap=new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,transparent:false,opacity:1,toneMapped:false,depthWrite:false,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:-2}));heatmap.renderOrder=3;scene.add(heatmap);
}
function createLights(){
 const markerGeometry=new THREE.SphereGeometry(.5,10,8);
 // Native shadow maps are a capacity fallback. The atlas below packs all
 // registered spot-light depth maps into one texture for the normal view.
 const shadowIds=new Set([...region.lights].filter(light=>!light.virtual).sort((a,b)=>
  Math.hypot(a.position[0]-region.center[0],a.position[1]-region.center[1])-Math.hypot(b.position[0]-region.center[0],b.position[1]-region.center[1])).slice(0,8).map(light=>light.id));
 for(const light of region.lights){
  const pos=worldPosition(light.position),color=new THREE.Color(...light.color);
  const spot=new THREE.SpotLight(color,light.powerW*25,0,light.beam*Math.PI/360,light.blend,2);
  spot.position.copy(pos);spot.castShadow=shadowIds.has(light.id);spot.shadow.mapSize.set(256,256);spot.shadow.bias=-.00015;spot.shadow.normalBias=.12;spot.shadow.camera.near=.15;spot.shadow.camera.far=220;
  lightGroup.add(spot,spot.target);lightObjects.set(light.id,spot);
  const marker=new THREE.Mesh(markerGeometry.clone(),new THREE.MeshBasicMaterial({color:light.virtual?0x70e1b6:0xffcf77}));marker.position.copy(pos);marker.userData.simLightId=light.id;marker.renderOrder=5;markerGroup.add(marker);
  if(light.virtual){
   const group=new THREE.Group();const material=new THREE.MeshStandardMaterial({color:0x496c65,metalness:.6,roughness:.5});
   const pole=new THREE.Mesh(new THREE.CylinderGeometry(.065,.08,light.height,8),material);pole.position.copy(pos);pole.position.x-=.6;pole.position.y-=light.height/2;
   const arm=new THREE.Mesh(new THREE.CylinderGeometry(.035,.035,.6,8),material);arm.rotation.z=Math.PI/2;arm.position.copy(pos);arm.position.x-=.3;arm.position.y+=.04;
   const head=new THREE.Mesh(new THREE.BoxGeometry(.55,.08,.25),new THREE.MeshStandardMaterial({color:0x97bdab,emissive:0xffd692,emissiveIntensity:0}));head.position.copy(pos);head.position.y+=.08;head.userData.simLightId=light.id;
   group.add(pole,arm,head);group.traverse(o=>{if(o.isMesh)o.receiveShadow=true;});scene.add(group);virtualObjects.set(light.id,group);emitterObjects.set(light.id,[head]);
  }
 }
 markerGeometry.dispose();
}
function update3D(rebuildShadows=false){
 if(!region)return;requestView();if(region.mode==='map'){if(overview3D&&wholeView)wholeView.updateLights(controls,selectedId,sourceQuality.lights);else drawAnalysisMap();return;}
 // Give unlit surfaces a soft visual fill. Analysis uses settings.ambient separately.
 ambientLight.intensity=.46+settings.ambient*.025;
 for(const light of region.lights){
  const c=controls[light.id]??initialControl(light),spot=lightObjects.get(light.id),ratio=c.enabled?c.powerPercent/100:0;
  const d=direction(c.azimuth,c.tilt),at=worldPosition(light.position);
  spot.intensity=light.powerW*40*ratio/effectiveSolidAngle(c.beam,light.blend);spot.angle=c.beam*Math.PI/360;spot.penumbra=light.blend;
  spot.target.position.copy(at).add(new THREE.Vector3(d[0],d[2],-d[1]).multiplyScalar(20));spot.target.updateMatrixWorld();
  for(const mesh of emitterObjects.get(light.id)??[]){for(const mat of Array.isArray(mesh.material)?mesh.material:[mesh.material]){mat.emissive?.setRGB(...light.color);mat.emissiveIntensity=ratio*2;}}
  virtualObjects.get(light.id)?.traverse(obj=>{obj.visible=c.enabled;});
  const marker=markerGroup.children.find(obj=>obj.userData.simLightId===light.id);
  marker.visible=markerIsVisible(light);marker.material.color.setHex(!c.enabled?0x47566a:light.id===selectedId?0x70e1b6:lightQuality(light).insideBuilding?0xb99cf2:light.virtual?0x8ef0cc:0xffcf77);
  marker.scale.setScalar(light.id===selectedId?1.8:1);
 }
 const light=selectedLight();if(light){const c=controls[light.id];const d=direction(c.azimuth,c.tilt);arrow.position.copy(worldPosition(light.position));arrow.setDirection(new THREE.Vector3(d[0],d[2],-d[1]));arrow.visible=viewMode!=='walk';}
 if(shadowAtlas)shadowAtlas.markChanged();else if(rebuildShadows)renderer.shadowMap.needsUpdate=true;
}
const palette=[new THREE.Color('#151c45'),new THREE.Color('#1e468c'),new THREE.Color('#119a94'),new THREE.Color('#d8bb52'),new THREE.Color('#fff2b8')];
function heatColor(value){const x=Math.max(0,Math.min(1,value/100))*4,i=Math.min(3,Math.floor(x));return palette[i].clone().lerp(palette[i+1],x-i);}
function differenceColor(value){return new THREE.Color('#202a39').lerp(new THREE.Color(value<0?'#ee766d':'#70e1b6'),Math.min(1,Math.abs(value)/50));}
const legendStopCache=new Map();
function legendStops(relative){if(!legendStopCache.has(relative))legendStopCache.set(relative,Array.from({length:201},(_,i)=>({at:i/200,color:(relative?differenceColor(i/2-50):heatColor(i/2)).getStyle()})));return legendStopCache.get(relative);}
function markerIsVisible(light){const c=controls[light.id]??initialControl(light);return !light.virtual||c.enabled||light.id===selectedId;}
function updateHeatmap(){
 if(!lastResult)return;requestView();const attr=heatmap?.geometry.attributes.color??(overview3D?wholeView?.colorAttribute:null);if(heatmap)heatmap.visible=heatVisible;
 lastResult.values.forEach((value,i)=>{const color=difference?differenceColor(value-referenceResult.values[i]):heatColor(value);if(attr)for(let k=0;k<4;k++)attr.setXYZ(i*4+k,color.r,color.g,color.b);mapColors[i]=color.getStyle();});if(attr)attr.needsUpdate=true;if(overview3D&&wholeView)wholeView.setHeatmap(heatVisible);drawAnalysisMap();
 $('legendTitle').textContent=difference?'Change vs. reference':'Relative brightness index';$('legendBar').classList.toggle('difference',difference);$('legendLow').textContent=difference?'−50':'0';$('legendMid').textContent=difference?'0':'50';$('legendHigh').textContent=difference?'+50':'100+';
 $('legendBar').style.background=`linear-gradient(90deg,${legendStops(difference).map(s=>`${s.color} ${s.at*100}%`).join(',')})`;
}
function metricDelta(value,base,suffix=''){
 const d=value-base,digits=suffix?1:3;
 if(Math.abs(d)<1e-9)return 'Same as reference';
 if(Math.abs(d)<.5*10**-digits)return `${d>0?'Slight increase':'Slight decrease'} vs. reference`;
 return `${d>0?'+':''}${d.toFixed(digits)}${suffix?' '+suffix:''} vs. reference`;
}
function recalculate(){
 if(!region||loading)return;document.body.dataset.calculating='true';document.querySelector('.viewport').setAttribute('aria-busy','true');calculationStarted=performance.now();$('sceneStatus').textContent='Calculating lighting';
 calculationWorker.postMessage({type:'calculate',id:++calculationId,controls,referenceControls,settings,referenceSettings});
}
calculationWorker.onmessage=({data})=>{
 if(data.id!==calculationId||loading)return;
 if(data.error){document.body.dataset.calculating='error';$('sceneStatus').textContent='Calculation error';toast(`Calculation failed: ${data.error}`,true);return;}
 if(data.regionId!==region?.id)return;
 if(data.protocol!==2||!Array.isArray(data.areaSummaries)||!Array.isArray(data.referenceAreas)){document.body.dataset.calculating='error';$('sceneStatus').textContent='Data version mismatch';toast('The analysis engine and data versions differ. Reload the page.',true);return;}
 document.body.dataset.calculating='false';document.querySelector('.viewport').setAttribute('aria-busy','false');
 areaSummaries=data.areaSummaries.map((a,i)=>({...a,comparisonStats:data.referenceAreas[i].stats}));
 lastResult={values:data.values,stats:data.stats};referenceResult={values:data.referenceValues,stats:data.referenceStats};
 updateHeatmap();
 $('sceneStatus').textContent=`${region.points.length.toLocaleString('en-US')} samples · ${data.elapsed.toFixed(0)} ms`;
 persist();window.nightmapDebug={calculationId:data.id,regionId:region.id,selectedId,stats:clone(data.stats),referenceStats:clone(data.referenceStats),calculationMs:data.elapsed,roundTripMs:performance.now()-calculationStarted,controls:clone(controls),reference:manifest.reference,lightCount:region.lights.length,exposure:renderer.toneMappingExposure,values:[...data.values],emission:[...emitterObjects].map(([id,meshes])=>({id,intensity:meshes[0]?.material?.emissiveIntensity})),observations:clone(observations),areaSummaries:clone(areaSummaries),shadowCoverage:shadowCoverage(),wholeOverview:overview3D&&wholeView?wholeView.info():null,continuousContext:continuousContext?.info(),surfaceDetail:surfaceDetailInfo,detailBatching,renderer:renderer.info.render};
};
calculationWorker.onerror=event=>{document.body.dataset.calculating='error';toast('The analysis engine stopped. Reload the page to try again.',true);$('sceneStatus').textContent='Analysis engine error';console.error(event.message);};
function scheduleCalc(shadows=false){if(loading)return;document.body.dataset.calculating='true';document.querySelector('.viewport').setAttribute('aria-busy','true');++calculationId;update3D(shadows);$('sceneStatus').textContent='Updating lighting';clearTimeout(calcTimer);calcTimer=setTimeout(recalculate,50);}
function selectLight(id){if(loading||!region?.lights.some(light=>light.id===id))return;selectedId=id;selectedByRegion[region.id]=id;if(![...$('lightSelect').options].some(o=>o.value===id)){$('lightSearch').value='';rebuildSelect();}$('lightSelect').value=id;updateInspector();update3D();persist();if(window.nightmapDebug)window.nightmapDebug.selectedId=id;}
function updateInspector(preservePowerInput=false){
 const light=selectedLight();if(!light)return;const c=controls[light.id];
 for(const id of ['enabled','power','powerNumber','azimuth','tilt','beam','singleFailure'])$(id).disabled=false;
 $('enabled').checked=c.enabled;$('power').value=Math.min(200,c.powerPercent);if(!preservePowerInput)$('powerNumber').value=c.powerPercent;$('azimuth').value=c.azimuth;$('azimuthValue').textContent=`${c.azimuth.toFixed(0)}°`;$('tilt').value=c.tilt.toFixed(1);$('beam').value=c.beam.toFixed(1);
 $('powerSummary').textContent=c.enabled?`${c.powerPercent.toFixed(1)}% of baseline · Field status unverified`:'Off in the simulation';
 const card=$('lightEvidence');card.replaceChildren();const title=document.createElement('strong');title.textContent=light.virtual?'Virtual light candidate':lightLabel(light);card.append(title,document.createElement('br'));
 const basis=light.heightBasis.startsWith('conditional_')?'Photo-based estimate':light.virtual?'Virtual mounting height':'Assumed height';
 if(light.address){card.append(document.createTextNode(placeInEnglish(light.address)),document.createElement('br'));}
 card.append(document.createTextNode(`Modeled fixture height: approx. ${light.height.toFixed(1)} m · ${basis}`),document.createElement('br'),document.createTextNode(light.positionBasis==='conditional_multiview_photo_georeference'?'Location estimated from multiple photo viewpoints. Absolute accuracy is unverified.':light.positionBasis==='manual_candidate_20m'?'Location estimated manually from a map.':light.virtual?'Proposed location for a virtual light.':light.positionBasis==='candidate_building_relative'?'Location modeled relative to a building identified in photos.':light.supportId?.startsWith('osm-')?'Location from a user-contributed OpenStreetMap point. Exact placement is unverified.':'Location based on public coordinates. Exact placement is unverified.'));
 const q=lightQuality(light);
 if(q.nameplateTextReview){
  const review=q.nameplateTextReview,note=document.createElement('p');note.className='source-warning';note.textContent=`Compared the wording on the sign (${review.observedLines.map(placeInEnglish).join(' / ')}) with the public record. Photo: ${review.photos[0]?.month??'date unknown'}. Current fixture identity, coordinates, and height are unverified.`;card.append(note);
  for(const photo of review.photos){
   let url;try{url=new URL(photo.url);}catch{continue;}if(url.protocol!=='https:'||url.hostname!=='map.naver.com')continue;
   const link=document.createElement('a');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent='Street view with readable signage';card.append(link,document.createElement('br'));
  }
 }
 if(q.photoObservedHeadCount){const note=document.createElement('p');note.className='micro';note.textContent=`The ${q.photoDate} imagery shows ${q.photoObservedHeadCount} fixtures on one pole. Heights are photo-based estimates. Current on/off status is unverified.`;card.append(note);}
 if(q.heightEstimationNote){const note=document.createElement('p');note.className='source-warning';note.textContent='The estimate assumes level ground and a consistent camera height. View-based estimates span roughly 6.7 to 8.2 m. Field accuracy is unverified.';card.append(note);}
 if(q.photoStyleReview){
  const note=document.createElement('p');note.className='source-warning';note.textContent='Photos show the same metal pole, oval light, and curved arm. The views disagree on placement, so the model uses the earlier location and assumed 6 m height.';card.append(note);
  for(const [i,photo] of q.photoStyleReview.photos.entries()){
   let url;try{url=new URL(photo.url);}catch{continue;}if(url.protocol!=='https:'||url.hostname!=='map.naver.com')continue;
   const link=document.createElement('a');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent=`Street view reference ${i+1} · Placement and height unverified`;card.append(link,document.createElement('br'));
  }
 }
 if(q.possiblePhotoSourceAssociations?.length){const note=document.createElement('p');note.className='source-warning';note.textContent=`A nearby public record may describe the same pole (${q.possiblePhotoSourceAssociations.map(a=>a.supportId+' · approx. '+a.distanceM.toFixed(1)+' m').join(', ')}). Enabling both may count it twice.`;card.append(note);}
 if(q.areaPhotoReview){
  const review=q.areaPhotoReview,note=document.createElement('p');note.className='source-warning';note.textContent='Maps and street imagery near this record were reviewed. Fixture identity, location, and height are unverified.';card.append(note);
  if(review.observedSceneHeadLowerBound>0){
   const detail=document.createElement('p');detail.className='micro';
   detail.textContent=`The imagery shows at least ${review.observedSceneHeadLowerBound} light fixtures nearby. Their match to this record is unverified.`;card.append(detail);
  }
  for(const [i,photo] of review.photos.entries()){
   let url;try{url=new URL(photo.url);}catch{continue;}if(url.protocol!=='https:'||!['map.naver.com','map.kakao.com'].includes(url.hostname))continue;
   const provider=url.hostname==='map.kakao.com'?'Kakao':'NAVER';
   const link=document.createElement('a');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent=`${provider} street view ${i+1}${photo.month?' · '+photo.month:''} (fixture match unverified)`;card.append(link,document.createElement('br'));
  }
 }
 if(q.insideBuilding){const warning=document.createElement('p');warning.className='source-warning';warning.textContent=`Location check: This modeled light sits about ${q.insideDepthM.toFixed(1)} m inside a building footprint. With occlusion enabled, it has no direct path to the full-map road samples. Its field location and on/off status are unverified.`;card.append(warning);}
 if(q.possibleNearbyRecords?.length){const note=document.createElement('p');note.className='source-warning';note.textContent=`${q.possibleNearbyRecords.length} other records are within 2 m. The records remain separate pending fixture identification.`;card.append(note);}
 if(q.sourceAnchorLonLat){const note=document.createElement('p');note.className='micro';note.textContent=`${q.photoObservedHeadCount?'Earlier manual estimate':'Source coordinates'}: ${q.sourceAnchorLonLat[1].toFixed(8)} latitude, ${q.sourceAnchorLonLat[0].toFixed(8)} longitude. Accuracy is unverified. ${q.photoObservedHeadCount?'The photo-based estimate is listed separately.':'The modeled fixture is offset by its assumed arm length.'}`;card.append(note);}
 if(q.candidateBaseLonLat){const note=document.createElement('p');note.className='micro';note.textContent=`Photo-based pole estimate: ${q.candidateBaseLonLat[1].toFixed(8)} latitude, ${q.candidateBaseLonLat[0].toFixed(8)} longitude. Absolute accuracy is unverified.`;card.append(note);}
 if(q.coLocatedSourceRows>1){const note=document.createElement('p');note.className='source-warning';note.textContent=`This coordinate has ${q.coLocatedSourceRows} differently named source records. The analysis represents them with one light. The actual pole count and fixture locations are unverified.`;card.append(note);}
 updateObservationUI();
}
function editorSnapshot(){return {controls:clone(controls),settings:clone(settings),referenceControls:clone(referenceControls),referenceSettings:clone(referenceSettings),title:$('scenarioTitle').textContent};}
function refreshHistoryButtons(){$('undoChange').disabled=loading||!undoStack.length;$('redoChange').disabled=loading||!redoStack.length;}
function rememberChange(key=''){
 const now=performance.now();if(key&&key===lastHistoryKey&&now-lastHistoryAt<450){lastHistoryAt=now;return;}
 undoStack.push(editorSnapshot());if(undoStack.length>50)undoStack.shift();redoStack.length=0;lastHistoryKey=key;lastHistoryAt=now;refreshHistoryButtons();
}
function restoreEditor(snapshot){controls={...allInitial(),...snapshot.controls};settings=snapshot.settings;referenceControls={...allInitial(),...snapshot.referenceControls};referenceSettings=snapshot.referenceSettings;$('scenarioTitle').textContent=snapshot.title;lastHistoryKey='';syncGlobalInputs();updateInspector();scheduleCalc(true);refreshHistoryButtons();}
function undoChange(){if(!undoStack.length||loading)return;redoStack.push(editorSnapshot());restoreEditor(undoStack.pop());toast('Previous lighting settings restored.');}
function redoChange(){if(!redoStack.length||loading)return;undoStack.push(editorSnapshot());restoreEditor(redoStack.pop());toast('Lighting settings reapplied.');}
function changeControl(key,value,shadow=false){if(loading)return;const c=controls[selectedId];if(!c||c[key]===value)return;rememberChange(['powerPercent','azimuth'].includes(key)?`light/${selectedId}/${key}`:'');c[key]=value;updateInspector(key==='powerPercent'&&document.activeElement===$('powerNumber'));$('scenarioTitle').textContent='Edited scenario';scheduleCalc(shadow);}
function rebuildSelect(){
 const select=$('lightSelect'),query=$('lightSearch').value.trim().toLowerCase();select.replaceChildren();
 const filter=$('qualityFilter').value;
 const lights=region.lights.filter(l=>[lightLabel(l),l.label,l.address&&placeInEnglish(l.address),l.address,l.id,l.supportId].filter(Boolean).join(' ').toLowerCase().includes(query)&&(filter==='all'||filter==='blocked'&&lightQuality(l).insideBuilding||filter==='nearby'&&lightQuality(l).possibleNearbyRecords?.length));
 for(const light of lights)select.append(new Option((lightQuality(light).insideBuilding?'[Check location] ':'')+lightLabel(light),light.id));select.disabled=loading||!lights.length;
 if(!lights.length){select.append(new Option('No matching lights',''));selectedId=null;$('lightEvidence').textContent='No lights match the current search and filter.';arrow.visible=false;updateObservationUI();update3D();}
 else if(lights.some(l=>l.id===selectedId))select.value=selectedId;
 else if(!loading)selectLight(lights[0].id);
 $('lightCount').textContent=`${region.lights.filter(l=>!l.virtual).length} modeled · ${region.lights.filter(l=>l.virtual).length} virtual`+(query?` · ${lights.length} matches`:'');
 for(const id of ['enabled','power','powerNumber','azimuth','tilt','beam','singleFailure'])$(id).disabled=loading||!lights.length;
}
async function loadRegion(id){
 if(!manifest.regions.some(r=>r.id===id))return;wholeView?.dispose();wholeView=null;overview3D=false;$('overviewScene3D').hidden=true;const token=++regionToken;++calculationId;clearTimeout(calcTimer);selectedRegion=id;$('mobileRegion').value=id;setLoading(true,'Loading analysis data and 3D geometry.');$('regionTitle').textContent=manifest.regions.find(r=>r.id===id)?.name??id;
 $('lightSearch').value='';$('qualityFilter').value='all';for(const button of $('regions').children)button.classList.toggle('active',button.dataset.id===id);
 try{
  const data=regionCache.get(id)??await getJSON(`data/${id}.json`);data.name=REGION_LABELS[id]??data.name;regionCache.set(id,data);
  const gltf=data.mode==='map'?null:await loader.loadAsync(`data/${id}.glb`);if(token!==regionToken){if(gltf)disposeGroup(gltf.scene);return;}
  for(const group of virtualObjects.values()){scene.remove(group);disposeGroup(group);}clearScene();region=data;lastResult=null;referenceResult=null;mapColors=[];model=gltf?.scene;detailBatching=model&&!gltf.animations.length?batchDetailMeshes(model):null;if(model)scene.add(model);
  const isMap=data.mode==='map';if(isMap)$('shadowPolicy').textContent='The full map shows relative direct lighting. Full 3D overlays the road heatmap on terrain and buildings. Select a detailed area to see nighttime lighting and shadows.';$('overview3DView').hidden=!isMap;$('overview3DView').textContent='Full 3D';$('overview3DView').setAttribute('aria-pressed','false');document.querySelector('.viewport').classList.toggle('map-mode',isMap);$('analysisMap').hidden=!isMap;$('sceneLabel').textContent=isMap?'FULL AREA / 5m ANALYSIS':'NIGHT / SIMULATION';$('orbitView').textContent=isMap?'Fit All':'3D View';$('walkView').textContent=isMap?'Focus Light':'Street View';$('topView').hidden=isMap;$('viewInstructions').textContent=isMap?'Drag to pan · Scroll or pinch to zoom · Select a light':'Drag to orbit · Scroll to zoom · Right-drag to pan · Select a light';
  for(const light of region.lights){controls[light.id]??=initialControl(light);referenceControls[light.id]??=initialControl(light);}
  model?.traverse(ob=>{if(ob.isMesh){ob.castShadow=true;ob.receiveShadow=true;if(ob.userData.simRole==='emitter'){const id=ob.userData.simLightId;ob.material=ob.material.clone();const array=emitterObjects.get(id)??[];array.push(ob);emitterObjects.set(id,array);}}});
  surfaceDetailInfo=installSurfaceDetails(model,surfaceRecipes,data.center);
  continuousContext?.setRegion(data,model);updateContextUI();
  if(!isMap){createLights();createHeatmap();
   try{shadowAtlas=new SpotShadowAtlas(renderer,[...lightObjects.values()]);shadowAtlas.install(scene);$('shadowPolicy').textContent='This device previews shadows for all lights in the area. The view uses detailed geometry, while the analysis uses building volumes and terrain.';}
   catch(error){shadowAtlas?.dispose();shadowAtlas=null;$('shadowPolicy').textContent='This device previews a subset of shadows. The analysis includes every modeled light.';console.warn('Limited shadow preview:',error.message);}
  }rebuildSelect();selectedId=region.lights.some(l=>l.id===selectedByRegion[id])?selectedByRegion[id]:region.lights.find(light=>light.object?.startsWith('사진 참고 간판등'))?.id??region.lights.find(light=>!light.virtual)?.id??region.lights[0]?.id;
  selectedByRegion[id]=selectedId;$('lightSelect').value=selectedId;updateInspector();resetCamera();setLoading(false);const {id:regionId,points,normals,lights,visibility,routeSamples,step}=data;
  calculationWorker.postMessage({type:'region',region:{id:regionId,points,normals,lights,visibility,routeSamples,step},reference:manifest.reference,areas:isMap?overview.areas:[]});update3D(true);recalculate();drawOverview();
 }catch(error){if(token!==regionToken)return;$('loadMessage').textContent=`Could not load: ${error.message}`;$('retryLoad').hidden=false;$('loading').querySelector('strong').textContent='Could not load area';$('loading').querySelector('.spinner').style.display='none';$('sceneStatus').textContent='Data error';console.error(error);}
}
function drawOverview(){
 if(!overview)return;const canvas=$('overview'),ctx=canvas.getContext('2d');ctx.clearRect(0,0,canvas.width,canvas.height);ctx.fillStyle='#0a111c';ctx.fillRect(0,0,480,480);
 const xs=overview.buildings.flatMap(b=>b.points.map(p=>p[0])),ys=overview.buildings.flatMap(b=>b.points.map(p=>p[1]));const minX=Math.min(...xs)-80,maxX=Math.max(...xs)+80,minY=Math.min(...ys)-80,maxY=Math.max(...ys)+80;
 const scale=Math.min(430/(maxX-minX),430/(maxY-minY)),project=p=>[25+(p[0]-minX)*scale,455-(p[1]-minY)*scale];
 ctx.strokeStyle='#25374c';ctx.lineWidth=1;for(const r of overview.roads){ctx.beginPath();r.points.forEach((p,i)=>{const q=project(p);i?ctx.lineTo(...q):ctx.moveTo(...q);});ctx.stroke();}
 ctx.fillStyle='#35475b';for(const b of overview.buildings){ctx.beginPath();b.points.forEach((p,i)=>{const q=project(p);i?ctx.lineTo(...q):ctx.moveTo(...q);});ctx.closePath();ctx.fill();}
 drawObservedCandidateOutlines(ctx,project);
 for(const data of manifest.regions){const p=project(data.center);ctx.beginPath();ctx.arc(...p,data.id===selectedRegion?9:5,0,Math.PI*2);ctx.fillStyle=data.id===selectedRegion?'#70e1b6':'#ffd17b';ctx.fill();}
 if(region){const a=project([region.center[0]-region.size[0]/2,region.center[1]+region.size[1]/2]);ctx.strokeStyle='#70e1b6';ctx.lineWidth=2;ctx.strokeRect(...a,region.size[0]*scale,region.size[1]*scale);}
}
function drawObservedCandidateOutlines(ctx,project){
 ctx.save();ctx.strokeStyle='#ffd17b';ctx.fillStyle='#ffd17b18';ctx.lineWidth=1.2;ctx.setLineDash([4,3]);
 for(const candidate of manifest.displayOnlyObservedBuildings??[]){ctx.beginPath();candidate.points.forEach((p,i)=>{const q=project(p);i?ctx.lineTo(...q):ctx.moveTo(...q);});ctx.closePath();ctx.fill();ctx.stroke();}
 ctx.restore();
}
function refreshSaved(){const select=$('savedScenarios');select.replaceChildren(new Option('Saved scenarios',''));saved.forEach((data,index)=>select.append(new Option(data.name,String(index))));}
function applyScenario(value){const clean=cleanImported(value);rememberChange();controls={...allInitial(),...clean.controls};settings=clean.settings;if(clean.comparison){referenceControls={...allInitial(),...clean.comparison.controls};referenceSettings=clean.comparison.settings;}$('scenarioTitle').textContent=clean.name;syncGlobalInputs();updateInspector();scheduleCalc(true);}
function syncGlobalInputs(){$('ambient').value=settings.ambient;$('ambientValue').textContent=settings.ambient.toFixed(1);$('threshold').value=settings.threshold;$('occlusion').checked=settings.occlusion;}
function initialReset(){rememberChange();controls=allInitial();referenceControls=clone(controls);settings={ambient:2,threshold:10,occlusion:true};referenceSettings=clone(settings);syncGlobalInputs();updateInspector();scheduleCalc(true);$('scenarioTitle').textContent='Baseline scenario';}
function downloadJSON(value,name){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
function localDateInput(date=new Date()){const local=new Date(date.getTime()-date.getTimezoneOffset()*60000);return local.toISOString().slice(0,16);}
function updateObservationUI(force=false){
 const light=selectedLight(),record=light?latestObservation(observations,light.id):null,isVirtual=Boolean(light?.virtual);
 $('observedSummary').textContent=isVirtual?'Field records apply to modeled fixtures only.':record?`Manual observation: ${record.state==='on'?'On':record.state==='off'?'Off':'Unknown'} · ${new Date(record.observedAt).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'})}`:'No field observation · Status unverified';
 if(observationFormId!==(light?.id??null)||force){
  if(observationFormId&&observationFormId!==light?.id)observationDrafts.set(observationFormId,{state:$('observedState').value,at:$('observedAt').value,note:$('observationNote').value});
  const draft=!force&&light?observationDrafts.get(light.id):null;
  $('observedState').value=draft?.state??record?.state??'unknown';$('observedAt').value=draft?.at??localDateInput(record?new Date(record.observedAt):new Date());$('observationNote').value=draft?.note??record?.note??'';observationFormId=light?.id??null;
 }
 for(const id of ['observedState','observedAt','observationNote','recordObservation'])$(id).disabled=loading||isVirtual||!light;
 $('applyObservation').disabled=loading||isVirtual||!record||record.state==='unknown';
}
function bindObservations(){
 $('recordObservation').addEventListener('click',()=>{
  if(observationWriteBlocked)return toast('Previous observations could not be archived. Export them before saving.',true);
  const light=selectedLight();if(loading||!light||light.virtual)return;
  try{
   if(observations.length>=10000)throw Error('The observation limit has been reached. Export your records to keep a copy.');
   const date=new Date($('observedAt').value);if(!Number.isFinite(date.getTime()))throw Error('Enter the observation time.');
   const row={id:light.id,state:$('observedState').value,observedAt:date.toISOString(),recordedAt:new Date().toISOString(),note:$('observationNote').value,basis:'manual_user_confirmation'};
   const next=validateObservations(observationFile([...observations,row],manifest.datasetId),new Set(manifest.lightIds),manifest.datasetId);
   if(writeStorage(OBSERVED,observationFile(next,manifest.datasetId))){observations=next;observationDrafts.delete(light.id);updateObservationUI(true);if(window.nightmapDebug)window.nightmapDebug.observations=clone(observations);toast('Field observation saved.');}
  }catch(error){toast(error.message,true);}
 });
 $('applyObservation').addEventListener('click',()=>{const record=latestObservation(observations,selectedId);if(!record||record.state==='unknown')return;changeControl('enabled',record.state==='on');toast('Observation applied to the simulated light.');});
 $('exportObservations').addEventListener('click',()=>downloadJSON(observationFile(observations,manifest.datasetId),'nightmap-manual-observations.json'));
 $('exportArchivedObservations').addEventListener('click',()=>downloadJSON({type:'nightmap.observation-backups',backups:archivedObservations},'nightmap-previous-observation-backups.json'));
 $('importObservations').addEventListener('click',()=>$('observationFile').click());
 $('observationFile').addEventListener('change',async event=>{
  const file=event.target.files[0];if(!file)return;if(observationWriteBlocked)return toast('Export your previous observations before importing.',true);
  try{if(file.size>5*1024*1024)throw Error('Choose an observation file of 5 MB or less.');
   const imported=validateObservations(JSON.parse(await file.text()),new Set(manifest.lightIds),manifest.datasetId),seen=new Set(observations.map(r=>JSON.stringify(r))),merged=[...observations];
   for(const row of imported){const key=JSON.stringify(row);if(!seen.has(key)){merged.push(row);seen.add(key);}}
   if(merged.length>10000)throw Error('The combined observations exceed the storage limit.');
   if(writeStorage(OBSERVED,observationFile(merged,manifest.datasetId))){observations=merged;if(selectedId)observationDrafts.delete(selectedId);updateObservationUI(true);toast('Field observations merged.');}
  }catch(error){toast(`Could not import observations: ${error.message}`,true);}finally{event.target.value='';}
 });
}
function mapProjection(){
 const canvas=$('analysisMap'),w=canvas.clientWidth,h=canvas.clientHeight;
 const scale=Math.min((w-65)/region.size[0],(h-65)/region.size[1])*mapView.zoom;
 return {w,h,scale,project:p=>[(p[0]-mapView.x)*scale+w/2,h/2-(p[1]-mapView.y)*scale]};
}
let mapPathCache;
function cachedMapPaths(){
 if(mapPathCache?.source===overview)return mapPathCache;
 const make=(shape,closed)=>{const path=new Path2D();let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  shape.points.forEach((p,i)=>{i?path.lineTo(p[0],p[1]):path.moveTo(p[0],p[1]);minX=Math.min(minX,p[0]);maxX=Math.max(maxX,p[0]);minY=Math.min(minY,p[1]);maxY=Math.max(maxY,p[1]);});
  if(closed)path.closePath();return {path,minX,minY,maxX,maxY};
 };
 return mapPathCache={source:overview,roads:overview.roads.map(s=>make(s,false)),buildings:overview.buildings.map(s=>make(s,true))};
}
function paintMapPaths(ctx,paths,scale,w,h,dpr,fill){
 const pad=Math.max(2,2/scale),left=mapView.x-w/(2*scale)-pad,right=mapView.x+w/(2*scale)+pad,bottom=mapView.y-h/(2*scale)-pad,top=mapView.y+h/(2*scale)+pad;
 ctx.save();ctx.setTransform(dpr*scale,0,0,-dpr*scale,dpr*(w/2-mapView.x*scale),dpr*(h/2+mapView.y*scale));ctx.lineWidth=fill ? .5/scale : Math.max(1/scale,4);
 for(const p of paths){if(p.maxX<left||p.minX>right||p.maxY<bottom||p.minY>top)continue;if(fill){ctx.fill(p.path);if(scale>.5)ctx.stroke(p.path);}else ctx.stroke(p.path);}
 ctx.restore();
}
function drawAnalysisMap(){
 if(region?.mode!=='map'||!overview||overview3D)return;
 const canvas=$('analysisMap'),{w,h,scale,project}=mapProjection();if(w<1||h<1)return;
 const dpr=Math.min(devicePixelRatio,touchDisplay?1.25:2);if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);}
 const ctx=canvas.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);ctx.fillStyle='#121e2b';ctx.fillRect(0,0,w,h);
 ctx.strokeStyle='#3a4d63';ctx.lineWidth=Math.max(1,scale*4);
 const paths=cachedMapPaths();paintMapPaths(ctx,paths.roads,scale,w,h,dpr,false);
 if(heatVisible&&lastResult){const side=Math.max(.7,region.step*scale*1.02);ctx.globalAlpha=.85;
  for(let i=0;i<region.points.length;i++){const p=region.points[i],x=(p[0]-mapView.x)*scale+w/2,y=h/2-(p[1]-mapView.y)*scale;if(x<-side||x>w+side||y<-side||y>h+side)continue;ctx.fillStyle=mapColors[i]??'#14213c';ctx.fillRect(x-side/2,y-side/2,side,side);}ctx.globalAlpha=1;
 }
 ctx.fillStyle='#475c71';ctx.strokeStyle='#687d92';ctx.lineWidth=.5;
 paintMapPaths(ctx,paths.buildings,scale,w,h,dpr,true);
 drawObservedCandidateOutlines(ctx,project);
 const areaLabels={ku:'Korea University',hongik:'Hongik University',nongshim:'Nongshim Hall'};
 const labelBoxes=[];
 ctx.fillStyle='#d6e0ea';
 ctx.strokeStyle='#0d1522';
 ctx.lineWidth=3;
 ctx.lineJoin='round';
 ctx.font='10px system-ui, sans-serif';
 for(const area of overview.areas){
  const [x,y]=project(area.center_xy);
  if(x<0||x>w||y<0||y>h)continue;
  const label=areaLabels[area.id]??area.name;
  const width=ctx.measureText(label).width;
  const left=Math.max(4,Math.min(x+7,w-width-4));
  for(const offset of [-9,-23,12,26,-37]){
   const top=y+offset-10;
   if(top<6||top+13>h-6||labelBoxes.some(b=>left<b.right+5&&left+width+5>b.left&&top<b.bottom+2&&top+15>b.top))continue;
   ctx.strokeText(label,left,top+10);
   ctx.fillText(label,left,top+10);
   labelBoxes.push({left,right:left+width,top,bottom:top+13});
   break;
  }
 }
 for(const light of region.lights){const c=controls[light.id]??initialControl(light),[x,y]=project(light.position);if(x<0||x>w||y<0||y>h||!markerIsVisible(light))continue;
  ctx.beginPath();ctx.arc(x,y,light.id===selectedId?5:Math.max(1.5,Math.min(3,scale*1.2)),0,Math.PI*2);ctx.fillStyle=!c.enabled?'#65758b':light.id===selectedId?'#70e1b6':lightQuality(light).insideBuilding?'#b99cf2':light.virtual?'#9af7d1':'#ffd17b';ctx.fill();
  if(light.id===selectedId){ctx.strokeStyle='#caffea';ctx.lineWidth=1.5;ctx.beginPath();ctx.arc(x,y,10,0,Math.PI*2);ctx.stroke();}
 }
 ctx.font='10px sans-serif';ctx.fillStyle='#aebed0';ctx.fillText('N',w-26,62);
 const metres=mapView.zoom>4?50:mapView.zoom>1.5?100:500;ctx.strokeStyle='#9baec2';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(20,h-95);ctx.lineTo(20+metres*scale,h-95);ctx.stroke();ctx.fillText(`${metres} m · Model scale`,20,h-103);
}
let mapDrawPending=false;
function requestMapDraw(){
 if(mapDrawPending)return;mapDrawPending=true;
 requestAnimationFrame(()=>{mapDrawPending=false;drawAnalysisMap();});
}
function bindAnalysisMap(){
 const canvas=$('analysisMap'),pointers=new Map();let gesture,tap;
 function beginGesture(){
  const points=[...pointers.values()],projection=mapProjection();
  if(points.length===1){const p=points[0];gesture={kind:'pan',x:p.x,y:p.y,cx:mapView.x,cy:mapView.y,scale:projection.scale};}
  else if(points.length>=2){const [a,b]=points,rect=canvas.getBoundingClientRect(),x=(a.x+b.x)/2-rect.left,y=(a.y+b.y)/2-rect.top;gesture={kind:'pinch',distance:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y)),zoom:mapView.zoom,worldX:mapView.x+(x-projection.w/2)/projection.scale,worldY:mapView.y-(y-projection.h/2)/projection.scale};}
  else gesture=null;
 }
 canvas.addEventListener('pointerdown',event=>{
  if(loading)return;canvas.setPointerCapture(event.pointerId);pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  tap=pointers.size===1?{id:event.pointerId,x:event.clientX,y:event.clientY}:null;beginGesture();
 });
 canvas.addEventListener('pointermove',event=>{
  if(!pointers.has(event.pointerId)||!gesture)return;pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  if(tap&&Math.hypot(event.clientX-tap.x,event.clientY-tap.y)>6)tap=null;
  const points=[...pointers.values()];
  if(gesture.kind==='pan'){const p=points[0];mapView.x=gesture.cx-(p.x-gesture.x)/gesture.scale;mapView.y=gesture.cy+(p.y-gesture.y)/gesture.scale;}
  else if(points.length>=2){const [a,b]=points,rect=canvas.getBoundingClientRect();mapView.zoom=Math.max(.6,Math.min(30,gesture.zoom*Math.hypot(a.x-b.x,a.y-b.y)/gesture.distance));const {w,h,scale}=mapProjection();mapView.x=gesture.worldX-((a.x+b.x)/2-rect.left-w/2)/scale;mapView.y=gesture.worldY+((a.y+b.y)/2-rect.top-h/2)/scale;}
  requestMapDraw();
 });
 canvas.addEventListener('pointerup',event=>{
  if(!pointers.has(event.pointerId))return;const clicked=tap&&tap.id===event.pointerId&&Math.hypot(event.clientX-tap.x,event.clientY-tap.y)<=6;pointers.delete(event.pointerId);tap=null;beginGesture();
  if(!clicked||pointers.size)return;const rect=canvas.getBoundingClientRect(),x=event.clientX-rect.left,y=event.clientY-rect.top,{project}=mapProjection();let nearest,distance=16;
  for(const light of region.lights){if(!markerIsVisible(light))continue;const p=project(light.position),d=Math.hypot(p[0]-x,p[1]-y);if(d<distance){nearest=light;distance=d;}}
  if(nearest)selectLight(nearest.id);
 });
 canvas.addEventListener('pointercancel',event=>{pointers.delete(event.pointerId);tap=null;beginGesture();});
 canvas.addEventListener('lostpointercapture',event=>{if(pointers.delete(event.pointerId)){tap=null;beginGesture();}});
 canvas.addEventListener('wheel',event=>{if(loading)return;event.preventDefault();const rect=canvas.getBoundingClientRect(),x=event.clientX-rect.left,y=event.clientY-rect.top,before=mapProjection();
  const worldX=mapView.x+(x-before.w/2)/before.scale,worldY=mapView.y-(y-before.h/2)/before.scale;
  mapView.zoom=Math.max(.6,Math.min(30,mapView.zoom*Math.exp(-event.deltaY*.0015)));const after=mapProjection();mapView.x=worldX-(x-after.w/2)/after.scale;mapView.y=worldY+(y-after.h/2)/after.scale;requestMapDraw();
 },{passive:false});
}

function resultReady(){if(loading||document.body.dataset.calculating!=='false'||!lastResult){toast('Wait for the calculation to finish before exporting.');return false;}return true;}
function exportAnalysis(){
 if(!resultReady())return;
 downloadJSON({type:'nightmap.relative-light-analysis',version:1,datasetId:manifest.datasetId,exportedAt:new Date().toISOString(),
  region:{id:region.id,name:region.name,center:region.center,size:region.size,gridStepM:region.step},
  sourceBlend:manifest.sourceBlend,geometryRevision:manifest.geometryRevision??manifest.datasetId,buildingPresenceReview:manifest.buildingPresenceReview??null,buildingFootprintReview:manifest.buildingFootprintReview??null,displayOnlyObservedBuildings:manifest.displayOnlyObservedBuildings??[],visualContext:region.mode==='map'?null:continuousContext?.info(),reference:manifest.reference,referencePolicy:manifest.referencePolicy,
  quantity:'relative_direct_incident_light_index_not_lux',
  simulation:capture($('scenarioTitle').textContent),comparison:capture('Reference',referenceControls,referenceSettings),
  statistics:lastResult.stats,comparisonStatistics:referenceResult.stats,areaSummaries,areaOverlapPolicy:'Source area radius circles overlap; do not sum area lengths/areas.',
  sourceQualitySummary:sourceQuality.summary,sourceInventory:sourceQuality.inventory??null,lightEvidence:region.lights.map(l=>({id:l.id,label:lightLabel(l),virtual:l.virtual,position:l.position,height:l.height,heightBasis:l.heightBasis,positionBasis:l.positionBasis,source:lightSource(l),modelQuality:lightQuality(l)})),
  samples:region.points.map((p,i)=>({position:p,index:lastResult.values[i],comparisonIndex:referenceResult.values[i],delta:lastResult.values[i]-referenceResult.values[i]})),
  limitations:manifest.limitations},`nightmap-analysis-${region.id}.json`);
}
function exportSampleCSV(){
 if(!resultReady())return;
 const rows=['model_x_m,model_y_m,model_z_m,relative_index_not_lux,comparison_index,delta,below_threshold,threshold,ambient_assumption'];
 region.points.forEach((p,i)=>rows.push([...p,lastResult.values[i].toFixed(6),referenceResult.values[i].toFixed(6),(lastResult.values[i]-referenceResult.values[i]).toFixed(6),Number(lastResult.values[i]<settings.threshold),settings.threshold,settings.ambient].join(',')));
 const url=URL.createObjectURL(new Blob(['\ufeff'+rows.join('\r\n')],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download=`nightmap-relative-samples-${region.id}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function exportComparisonPNG(){
 if(!resultReady())return;
 if(region.mode==='map'&&!overview3D)drawAnalysisMap();else if(region.mode!=='map')renderView();
 const source=overview3D&&wholeView?wholeView.captureFrame():region.mode==='map'?$('analysisMap'):renderer.domElement,out=document.createElement('canvas');out.width=1600;out.height=1040;const ctx=out.getContext('2d');
 ctx.fillStyle='#0b1018';ctx.fillRect(0,0,1600,1040);ctx.fillStyle='#70e1b6';ctx.font='600 15px sans-serif';ctx.fillText('SEJONG NIGHTMAP / LIGHTING SIMULATION',40,37);
 ctx.fillStyle='#e8edf4';ctx.font='600 29px sans-serif';ctx.fillText(region.name,40,80);ctx.fillStyle='#94a7bd';ctx.font='14px sans-serif';ctx.fillText(`${$('scenarioTitle').textContent} · ${new Date().toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'})}`,40,110);
 const metrics=[['Mean relative brightness',lastResult.stats.mean,referenceResult.stats.mean,''],['Minimum relative brightness',lastResult.stats.min,referenceResult.stats.min,''],['Low-light road length',lastResult.stats.darkLength,referenceResult.stats.darkLength,'m'],['Low-light surface area',lastResult.stats.darkArea,referenceResult.stats.darkArea,'m²']];
 metrics.forEach(([label,value,base,unit],i)=>{const x=40+i*385,digits=unit?1:3;ctx.fillStyle='#14202e';ctx.fillRect(x,137,365,86);ctx.fillStyle='#a8b8cb';ctx.font='13px sans-serif';ctx.fillText(label,x+16,159);ctx.fillStyle='#ffd17b';ctx.font='600 25px sans-serif';ctx.fillText(value.toLocaleString('en-US',{maximumFractionDigits:digits})+(unit?' '+unit:''),x+16,190);ctx.fillStyle='#9aadc2';ctx.font='11px sans-serif';ctx.fillText(`Reference ${base.toLocaleString('en-US',{maximumFractionDigits:digits})}${unit?' '+unit:''} · ${metricDelta(value,base,unit)}`,x+16,211);});
 const maxW=1520,maxH=660,ratio=Math.min(maxW/source.width,maxH/source.height),w=source.width*ratio,h=source.height*ratio;
 ctx.drawImage(source,40+(maxW-w)/2,242+(maxH-h)/2,w,h);
 const gradient=ctx.createLinearGradient(40,0,440,0);legendStops(difference).forEach(s=>gradient.addColorStop(s.at,s.color));ctx.fillStyle=gradient;ctx.fillRect(40,921,400,10);ctx.fillStyle='#bccadc';ctx.font='12px sans-serif';ctx.fillText(difference?'Change vs. reference: −50 / 0 / +50':'Fixed relative index: 0 / 50 / 100+',40,951);
 ctx.fillText(`Threshold ${settings.threshold} · Ambient ${settings.ambient} · Grid ${region.step} m · Occlusion ${settings.occlusion?'on':'off'}`,620,934);
 ctx.fillStyle='#96a8be';ctx.font='13px sans-serif';ctx.fillText('Relative modeled lighting index. Field illuminance, current on/off status, and safety are unverified.',40,983);ctx.font='11px sans-serif';ctx.fillText(`Dataset ${manifest.datasetId} · Public records, photo references, and model assumptions · ${overview3D?'Full 3D with road heatmap':region.mode==='map'?'Full-area analysis map':continuousContext?.info().visible?'Detailed lighting with surrounding context':'Approximate 3D lighting and shadows'}`,40,1008);
 out.toBlob(blob=>{if(!blob)return;const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`nightmap-comparison-${region.id}.png`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);},'image/png');
}

async function toggleWholeOverview(){
 if(loading||region?.id!=='all')return;const token=regionToken;setLoading(true,'Loading buildings, terrain, and fields.');
 try{
  if(!overview3D){
   if(!wholeView){wholeView=new GeographicOverview($('overviewScene3D'),region,id=>selectLight(id));const loaded=await wholeView.load();if(!loaded||token!==regionToken)return;}
   overview3D=true;wholeView.setVisible(true);wholeView.updateLights(controls,selectedId,sourceQuality.lights);wholeView.resetCamera();
  }else{overview3D=false;wholeView?.setVisible(false);}
  $('analysisMap').hidden=overview3D;$('topView').hidden=!overview3D;$('overview3DView').textContent=overview3D?'2D Map':'Full 3D';$('overview3DView').setAttribute('aria-pressed',String(overview3D));
  $('sceneLabel').textContent=overview3D?'FULL AREA / GEOGRAPHIC 3D':'FULL AREA / 5m ANALYSIS';$('viewInstructions').textContent=overview3D?'Drag to orbit · Scroll to zoom · Select a light':'Drag to pan · Scroll or pinch to zoom · Select a light';
  $('shadowPolicy').textContent=overview3D?'Full 3D shows the road brightness index alongside buildings, terrain, and fields. Detailed areas show nighttime lighting and shadows.':'The full map shows a relative direct-light index for all modeled lights.';
  clearTimeout(toastTimer);$('toast').hidden=true;setLoading(false);updateHeatmap();drawAnalysisMap();recalculate();
 }catch(error){if(token!==regionToken)return;wholeView?.dispose();wholeView=null;overview3D=false;$('overviewScene3D').hidden=true;$('analysisMap').hidden=false;$('topView').hidden=true;$('overview3DView').textContent='Full 3D';$('overview3DView').setAttribute('aria-pressed','false');setLoading(false);drawAnalysisMap();recalculate();toast(`Could not open Full 3D: ${error.message}`,true);}
}
function bindUI(){
 $('qualityFilter').addEventListener('change',rebuildSelect);
 bindObservations();bindAnalysisMap();$('contextToggle').addEventListener('click',()=>continuousContext?.setEnabled(!continuousContext.enabled));$('overview3DView').addEventListener('click',toggleWholeOverview);$('undoChange').addEventListener('click',undoChange);$('redoChange').addEventListener('click',redoChange);$('exportAnalysis').addEventListener('click',exportAnalysis);$('exportCSV').addEventListener('click',exportSampleCSV);$('exportFigure').addEventListener('click',exportComparisonPNG);$('mobileRegion').addEventListener('change',event=>loadRegion(event.target.value));
 $('enabled').addEventListener('change',event=>changeControl('enabled',event.target.checked));
 for(const id of ['power','powerNumber'])$(id).addEventListener('input',event=>{if(event.target.value==='')return;const n=Number(event.target.value);if(Number.isFinite(n)&&n>=0&&n<=500)changeControl('powerPercent',n);});
 $('powerNumber').addEventListener('change',event=>{const n=Number(event.target.value);if(event.target.value===''||!Number.isFinite(n)||n<0||n>500){updateInspector();toast('Enter an output percentage from 0 to 500.',true);}});
 $('azimuth').addEventListener('input',event=>changeControl('azimuth',Number(event.target.value),true));
 for(const [id,min,max] of [['tilt',0,85],['beam',5,170]])$(id).addEventListener('change',event=>{const n=Number(event.target.value);if(!Number.isFinite(n)||n<min||n>max){updateInspector();toast('Enter a value within the permitted range.',true);return;}changeControl(id,n,true);});
 $('lightSearch').addEventListener('input',()=>rebuildSelect());
 $('lightSelect').addEventListener('change',event=>selectLight(event.target.value));
 $('ambient').addEventListener('input',event=>{rememberChange('ambient');settings.ambient=Number(event.target.value);$('ambientValue').textContent=settings.ambient.toFixed(1);scheduleCalc();});
 $('threshold').addEventListener('change',event=>{const n=Number(event.target.value);if(Number.isFinite(n)&&n>=0&&n<=200){rememberChange();settings.threshold=n;scheduleCalc();}else syncGlobalInputs();});
 $('occlusion').addEventListener('change',event=>{rememberChange();settings.occlusion=event.target.checked;scheduleCalc();});
 $('heatToggle').addEventListener('click',()=>{heatVisible=!heatVisible;$('heatToggle').classList.toggle('active',heatVisible);$('heatToggle').setAttribute('aria-pressed',String(heatVisible));updateHeatmap();});
 $('differenceToggle').addEventListener('click',()=>{difference=!difference;$('differenceToggle').classList.toggle('active',difference);$('differenceToggle').setAttribute('aria-pressed',String(difference));updateHeatmap();});
 for(const [id,view] of [['orbitView','orbit'],['walkView','walk'],['topView','top']])$(id).addEventListener('click',()=>resetCamera(view));$('resetCamera').addEventListener('click',()=>resetCamera());
 $('singleFailure').addEventListener('click',()=>{changeControl('enabled',false);$('scenarioTitle').textContent='Selected light switched off';});
 $('setReference').addEventListener('click',()=>{rememberChange();referenceControls=clone(controls);referenceSettings=clone(settings);recalculate();toast('Current settings saved as the reference.');});
 $('resetState').addEventListener('click',()=>{initialReset();toast('Baseline settings and reference restored.');});
 $('reducePower').addEventListener('click',()=>{rememberChange();for(const light of region.lights)if(!light.virtual)controls[light.id].powerPercent=70;updateInspector();scheduleCalc();$('scenarioTitle').textContent='Area output at 70%';});
 $('addCandidate').addEventListener('click',()=>{const light=region.lights.find(l=>l.virtual&&!controls[l.id].enabled);if(!light)return toast('All virtual light candidates in this area are already on.');rememberChange();controls[light.id].enabled=true;selectLight(light.id);scheduleCalc(true);$('scenarioTitle').textContent='Virtual light scenario';});
 $('saveScenario').addEventListener('click',()=>{if(scenarioWriteBlocked)return toast('Previous scenarios could not be archived. Export them before saving.',true);const name=$('scenarioName').value.trim();if(!name)return toast('Enter a scenario name.',true);const value=captureWithComparison(name);cleanImported(value);const next=saved.slice(),index=next.findIndex(s=>s.name===name);if(index>=0)next[index]=value;else next.push(value);if(writeStorage(SAVED,[...next,...incompatibleScenarios])){saved=next;refreshSaved();$('saveStatus').textContent=`“${name}” saved in this browser. ${backupStatus()}`;toast('Scenario saved.');}});
 $('loadScenario').addEventListener('click',async()=>{const index=$('savedScenarios').value;if(index==='')return toast('Select a saved scenario.');try{const value=saved[Number(index)];applyScenario(value);if(value.regionId!==region.id&&manifest.regions.some(r=>r.id===value.regionId))await loadRegion(value.regionId);toast('Saved scenario loaded.');}catch(error){toast(error.message,true);}});
 $('exportScenario').addEventListener('click',()=>{const value=captureWithComparison($('scenarioName').value.trim()||'Lighting scenario'),blob=new Blob([JSON.stringify(value,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='nightmap-scenario.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);});
 $('exportArchivedScenarios').addEventListener('click',()=>downloadJSON({type:'nightmap.scenario-backups',version:1,incompatibleScenarios,backups:archivedScenarios},'nightmap-previous-scenario-backups.json'));
 $('importScenario').addEventListener('click',()=>$('scenarioFile').click());$('scenarioFile').addEventListener('change',async event=>{const file=event.target.files[0];if(!file)return;try{if(file.size>1024*1024)throw Error('Choose a scenario file of 1 MB or less.');const value=JSON.parse(await file.text());cleanImported(value);applyScenario(value);if(value.regionId!==region.id&&manifest.regions.some(r=>r.id===value.regionId))await loadRegion(value.regionId);toast('Scenario imported.');}catch(error){toast(`Could not import the file: ${error.message}`,true);}finally{event.target.value='';}});
 $('closeHelp').addEventListener('click',()=>$('helpDialog').close());$('retryLoad').addEventListener('click',()=>loadRegion(selectedRegion));
 renderer.domElement.addEventListener('pointerdown',event=>pointerStart=[event.clientX,event.clientY]);
 renderer.domElement.addEventListener('pointerup',event=>{if(!region||!markerGroup.visible||!pointerStart||Math.hypot(event.clientX-pointerStart[0],event.clientY-pointerStart[1])>6)return;const rect=renderer.domElement.getBoundingClientRect();pointer.set((event.clientX-rect.left)/rect.width*2-1,-(event.clientY-rect.top)/rect.height*2+1);raycaster.setFromCamera(pointer,camera);const hit=raycaster.intersectObjects(markerGroup.children.filter(m=>m.visible),false)[0];if(hit)selectLight(hit.object.userData.simLightId);});
}

function resize(){const rect=document.querySelector('.viewport').getBoundingClientRect();renderer.setSize(rect.width,rect.height,false);camera.aspect=rect.width/Math.max(1,rect.height);camera.updateProjectionMatrix();drawAnalysisMap();requestView();}
new ResizeObserver(resize).observe(document.querySelector('.viewport'));
requestView();

async function boot(){
 try{
  [manifest,overview]=await Promise.all([getJSON('data/manifest.json'),getJSON('data/overview.json')]);
  for(const data of manifest.regions)data.name=REGION_LABELS[data.id]??data.name;
  manifest.regions.sort((a,b)=>(REGION_ORDER[a.id]??99)-(REGION_ORDER[b.id]??99));
  for(const area of overview.areas)area.name=REGION_LABELS[area.id]??area.name;
  $('scopeCount').textContent=`${overview.buildings.length.toLocaleString('en-US')} buildings`;
  try{const q=await getJSON('data/source-quality.json');if(q.datasetId===manifest.datasetId&&q.geometryRevision===manifest.geometryRevision)sourceQuality=q;}catch{}
  try{const s=await getJSON('data/surface-recipes.json');if(s.geometryRevision===manifest.geometryRevision&&s.sourceBlend===manifest.sourceBlend&&s.recipes&&typeof s.recipes==='object'&&!Array.isArray(s.recipes))surfaceRecipes=s.recipes;}catch{}
  
  const whole=manifest.regions.find(r=>r.id==='all');
  continuousContext=new ContinuousContext(scene,whole.center,requestView,updateContextUI);
  camera.far=Math.max(1800,...whole.size)*4;camera.updateProjectionMatrix();orbit.maxDistance=Math.max(...whole.size)*2;
  if(!manifest.regions.length)throw Error('No analysis areas are available.');
  const translations=['Field illuminance and current fixture status are unverified.','Most light heights, beam directions, and beam patterns are modeled assumptions.',`${overview.buildings.filter(b=>b.heightBasis!=='official_A16').length.toLocaleString('en-US')} of ${overview.buildings.length.toLocaleString('en-US')} building footprints lack an official height.`,'Numerical occlusion uses building volumes and terrain. Trees and fine facade details are excluded.','Road widths and pedestrian access require further verification.','The current status of individual buildings is unverified.'];
  if(manifest.buildingPresenceReview)translations.push(`Image review flagged ${manifest.buildingPresenceReview.excluded_ids.length} source building volumes for exclusion from display and occlusion. Building identity, exact boundaries, and demolition status remain unverified. The original GIS records are retained.`);
  if(manifest.buildingFootprintReview)translations.push(`For ${manifest.buildingFootprintReview.admitted_ids.length} buildings recorded as 0.08 m², the display uses OpenStreetMap outlines cross-checked against addresses and imagery. Original footprints and recorded heights are retained. Outlines and facade details are approximate.`);
  if(manifest.parkingSourceDisplay)translations.push('Near 142-2 Seochang-ri, satellite imagery shows a paved parking area while April 2025 street imagery shows soil and grass. Current surface conditions and the date of any change are unverified. Parking boundaries, elevations, markings, reflectance, capacity, and access are approximate or unverified. The original farm classification and terrain are retained.');
  if(manifest.mapRegistrationCorrection)translations.push('Display markings and pavement were realigned with the corrected imagery. Building footprints were reviewed against the updated view. Absolute image accuracy, actual building boundaries, and heights are unverified.');
  const displayCandidates=manifest.displayOnlyObservedBuildings??[],candidateNote=$('observedBuildingNote');
  if(candidateNote){candidateNote.hidden=!displayCandidates.length;candidateNote.textContent=displayCandidates.length?`${displayCandidates.length} photo-based building candidate(s). Gold dashed outlines mark assumed footprints, excluded from numerical occlusion.`:'';}
  for(const candidate of displayCandidates)translations.push(`Photo-based gabled building east of the Seochang parking area. Display heights of ${candidate.modelEaveHeightM} m at the eaves and ${candidate.modelRidgeHeightM} m at the ridge are assumptions. The rear and wall base are estimated. Annex and stairs are incomplete. This building is excluded from numerical occlusion.`);
  if(manifest.watercourseDisplay)translations.push('The Naechang and Songgok streams follow OpenStreetMap centerlines. Width, bed, water level, and flow are unverified.');
  if(Object.keys(surfaceRecipes).length)translations.push('Some facades use procedural brick and mortar patterns based on photo references. Individual brick dimensions and placement are approximate.');
  if(manifest.photoReferencedRecesses?.length)translations.push(`${manifest.photoReferencedRecesses.length} photo-referenced entrances use shallow modeled recesses. Their dimensions and column placement are estimated, and rear geometry and through-access are unverified. These recesses are included in numerical occlusion.`);
  for(const roof of manifest.photoRoofProxies??[])translations.push(`Photo-based roof model with a source maximum height of ${roof.max_height_m} m and the original footprint. Assumed dimensions include ${roof.eave_height_m} m eaves, a ${roof.entry_height_m} m entry, a ${roof.entry_depth_m} m setback, and a ${roof.skylight.peak_height_m} m skylight peak. Curves and rear geometry are approximate. The analysis treats this geometry as opaque. The base and stairs follow the 30 m terrain model. Actual elevations and access are unverified.`);
  if(manifest.displayBaseCorrections)translations.push('Some building bases were aligned to the model ground using photos of entrances. Absolute elevations are unverified. Source ground values and official heights are retained.');
  for(const hold of manifest.photoAppearanceHolds??[]){
    const heightNote=hold.sourceHeightM==null?`Assumed display height: ${hold.displayHeightM} m.`:`Source height: ${hold.sourceHeightM} m.`;
    translations.push(`${appearanceNotes[hold.sourceId]??'Photo-based building candidate.'} ${heightNote}`);
  }
  for(const review of sourceQuality.buildingSourceReviews??[]){
    const label=review.sourceName||review.sourceAddress||review.buildingId;
    const height=review.sourceHeightM==null?'No official height':`Source height ${review.sourceHeightM} m`;
    const floors=review.sourceFloors>0?`${review.sourceFloors} floors`:'Floor count unavailable';
    const assumed=review.displayAssumedHeightM==null?'':` Assumed display height: ${review.displayAssumedHeightM} m.`;
    translations.push(`Building match unverified: ${placeInEnglish(label)} (${height} · ${floors}).${assumed} ${buildingReviewNotes[review.buildingId]??''}`);
  }
  for(const [id,label] of [['seochang','Seochang'],['nongshim','Nongshim'],['hongik','Hongik']]){
    const scope=manifest.regionScopeChanges?.[id];if(!scope)continue;
    const extension=[['west',scope.westExtensionM],['east',scope.eastExtensionM],['north',scope.northExtensionM],['south',scope.southExtensionM]].filter(([,m])=>m>0).map(([direction,m])=>`${m} m ${direction}`).join('·');
    const size=scope.current?.size?` Current area: ${scope.current.size.join(' × ')} m.`:'';
    translations.push(`The ${label} analysis area was extended ${extension}.${size} Saved settings are recalculated for the new footprint. Values from the two footprints describe different areas.`);
  }
  for(const message of translations){const li=document.createElement('li');li.textContent=message;$('limitations').append(li);}$('sourceBlend').textContent=`Source model: ${manifest.sourceBlend}`;
  for(const data of manifest.regions){$('mobileRegion').append(new Option(data.name,data.id));const button=document.createElement('button');button.dataset.id=data.id;button.textContent=data.name;const small=document.createElement('small');small.textContent=data.mode==='map'?`${overview.lights.length} modeled lights · Road analysis`:`${data.samples.toLocaleString('en-US')} samples · ${data.size.map(n=>Math.round(n)).join(' × ')} m`;button.append(small);button.addEventListener('click',()=>loadRegion(data.id));$('regions').append(button);}
  // Every allowed light is initialized as its region first loads. Imported
  // controls remain global by stable ID across overlapping region tiles.
  const scenarioMemoryBackups=[];let rawSaved=null,rawWorkspace=null;
  try{
   rawSaved=localStorage.getItem(SAVED);
   if(rawSaved!==null){
    try{const values=JSON.parse(rawSaved);if(!Array.isArray(values))throw Error('Invalid saved scenario list');
     for(const value of values){try{cleanImported(value);saved.push(value);}catch{incompatibleScenarios.push(value);}}
    }catch{const backup=archiveRaw(localStorage,SAVED,rawSaved,'unreadable');scenarioWriteBlocked=!backup.persisted;if(!backup.persisted)scenarioMemoryBackups.push({...backup.entry,source:SAVED});}
   }
  }catch{scenarioWriteBlocked=true;if(rawSaved!==null)scenarioMemoryBackups.push({key:null,source:SAVED,originalRaw:rawSaved,storage:'memory_only'});}
  try{
   rawWorkspace=localStorage.getItem(STORE);
   if(rawWorkspace!==null){
    let old;try{old=JSON.parse(rawWorkspace);const current=cleanImported(old.scenario),ref=cleanImported(old.reference);selectedByRegion=Object.fromEntries(Object.entries(old.selectedByRegion??{}).filter(([id,light])=>manifest.regions.some(r=>r.id===id)&&manifest.lightIds.includes(light)));controls=current.controls;settings=current.settings;referenceControls=ref.controls;referenceSettings=ref.settings;if(manifest.regions.some(r=>r.id===old.regionId))selectedRegion=old.regionId;}
    catch{const backup=archiveRaw(localStorage,STORE,rawWorkspace,old?.scenario?.datasetId??old?.datasetId);workspaceWriteBlocked=!backup.persisted;if(!backup.persisted)scenarioMemoryBackups.push({...backup.entry,source:STORE});}
   }
  }catch{workspaceWriteBlocked=true;if(rawWorkspace!==null)scenarioMemoryBackups.push({key:null,source:STORE,originalRaw:rawWorkspace,storage:'memory_only'});}
  try{archivedScenarios=[...readArchives(localStorage,SAVED).map(b=>({...b,source:SAVED})),...readArchives(localStorage,STORE).map(b=>({...b,source:STORE})),...scenarioMemoryBackups];}
  catch{scenarioWriteBlocked=true;workspaceWriteBlocked=true;archivedScenarios=scenarioMemoryBackups;}
  let observationMemoryBackup=null;
  try{
   const raw=localStorage.getItem(OBSERVED);
   if(raw!==null){try{observations=validateObservations(JSON.parse(raw),new Set(manifest.lightIds),manifest.datasetId);}catch{
    let old;try{old=JSON.parse(raw);}catch{}
    const backup=archiveRaw(localStorage,OBSERVED,raw,old?.datasetId);observationWriteBlocked=!backup.persisted;if(!backup.persisted)observationMemoryBackup=backup.entry;
    toast(backup.persisted?'Previous field records were archived. Use Export Archived Observations to keep a copy.':'Previous observations could not be archived automatically. Export them to keep a copy.',true);
   }}
   archivedObservations=readArchives(localStorage,OBSERVED);if(observationMemoryBackup)archivedObservations.push(observationMemoryBackup);
  }catch{observationWriteBlocked=true;if(observationMemoryBackup)archivedObservations.push(observationMemoryBackup);toast('Observation storage is unavailable. Export your records to keep a copy.',true);}
  $('exportArchivedObservations').hidden=!archivedObservations.length;
  $('exportArchivedScenarios').hidden=!(incompatibleScenarios.length||archivedScenarios.length);
  if(backupStatus())$('saveStatus').textContent=backupStatus();
  refreshSaved();syncGlobalInputs();bindUI();drawOverview();await loadRegion(selectedRegion);
 }catch(error){$('loadMessage').textContent=`Startup failed: ${error.message}`;$('loading').querySelector('strong').textContent='Could not start the simulator';$('loading').querySelector('.spinner').style.display='none';$('retryLoad').hidden=false;$('retryLoad').onclick=()=>location.reload();console.error(error);}
}
boot();
