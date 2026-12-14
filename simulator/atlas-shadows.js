import * as THREE from 'three';

// Pinned to the vendored r180 shadow renderer. Pack all static spot-light depth
// maps into one texture, avoiding one texture sampler per fixture in the main
// material shader. This affects the illustrative 3D view, never road indices.
export class SpotShadowAtlas {
 constructor(renderer,lights,{tileSize=256}={}){
  if(THREE.REVISION!=='180')throw Error('Shadow atlas requires the pinned Three r180 renderer.');
  this.renderer=renderer;this.lights=lights;this.tileSize=tileSize;
  this.columns=Math.ceil(Math.sqrt(Math.max(1,lights.length)));this.size=this.columns*tileSize;
  if(this.size>renderer.capabilities.maxTextureSize)throw Error('GPU atlas capacity is insufficient.');
  this.target=new THREE.WebGLRenderTarget(this.size,this.size,{minFilter:THREE.NearestFilter,magFilter:THREE.NearestFilter,depthBuffer:false});
  this.target.texture.name='All-fixture shadow atlas';this.target.texture.colorSpace=THREE.NoColorSpace;
  this.matrices=lights.map(()=>new THREE.Matrix4());this.dirty=new Set(lights.map((_,i)=>i));this.signatures=[];this.materials=new Map();this.originalCast=lights.map(l=>l.castShadow);this.lastBakeMs=0;this.bakedCount=0;
  // A float data texture avoids adding four fragment-uniform vectors for
  // every source; the82-source tile otherwise exceeds this Mac's budget.
  this.matrixData=new Float32Array(lights.length*16);
  this.matrixTexture=new THREE.DataTexture(this.matrixData,4,lights.length,THREE.RGBAFormat,THREE.FloatType);this.matrixTexture.needsUpdate=true;
  this.uniforms={simShadowAtlas:{value:this.target.texture},simShadowTransforms:{value:this.matrixTexture},simCameraWorld:{value:new THREE.Matrix4()}};
  this.copyMaterial=new THREE.ShaderMaterial({uniforms:{source:{value:null}},vertexShader:'varying vec2 uvCopy; void main(){uvCopy=uv;gl_Position=vec4(position.xy,0.,1.);}',fragmentShader:'uniform sampler2D source; varying vec2 uvCopy; void main(){gl_FragColor=texture2D(source,uvCopy);}',depthTest:false,depthWrite:false,toneMapped:false});
  this.copyScene=new THREE.Scene();this.copyCamera=new THREE.OrthographicCamera(-1,1,1,-1,0,1);this.copyQuad=new THREE.Mesh(new THREE.PlaneGeometry(2,2),this.copyMaterial);this.copyQuad.frustumCulled=false;this.copyScene.add(this.copyQuad);
  for(const light of lights){light.castShadow=false;light.shadow.autoUpdate=false;light.shadow.mapSize.set(tileSize,tileSize);}
  this.contextRestored=()=>{this.lights.forEach((_,i)=>this.dirty.add(i));};
  renderer.domElement.addEventListener('webglcontextrestored',this.contextRestored);
 }
 install(root){
  root.traverse(object=>{
   if(!object.isMesh)return;
   for(const material of Array.isArray(object.material)?object.material:[object.material]){
    if(!material?.isMeshStandardMaterial||this.materials.has(material))continue;
    this.materials.set(material,{onBeforeCompile:material.onBeforeCompile,cacheKey:material.customProgramCacheKey});
    const previous=material.onBeforeCompile,previousCacheKey=material.customProgramCacheKey.call(material);
    material.onBeforeCompile=(shader,renderer)=>{
     previous.call(material,shader,renderer);Object.assign(shader.uniforms,this.uniforms);
     shader.fragmentShader=shader.fragmentShader.replace('#include <packing>','#include <packing>\n'+this.fragmentPrelude());
     const spot='getSpotLightInfo( spotLight, geometryPosition, directLight );';
     const lightsChunk=THREE.ShaderChunk.lights_fragment_begin;
     if(!lightsChunk.includes(spot))throw Error('Pinned spot-light shader changed.');
     const spotStart=lightsChunk.indexOf(spot);
     const direct='RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );';
     const directStart=lightsChunk.indexOf(direct,spotStart);
     if(directStart<0)throw Error('Pinned spot-light integrator changed.');
     // Outside the light cone, Three sets directLight.color to zero. Skip
     // evaluating the material response for those zero contributions.
     const spotChunk=lightsChunk.slice(spotStart,directStart)
      .replace(spot,spot+'\n if(directLight.visible && receiveShadow) directLight.color *= simAtlasVisibility(UNROLLED_LOOP_INDEX,geometryPosition,geometryNormal);');
     const optimized=lightsChunk.slice(0,spotStart)+spotChunk+'if ( directLight.visible ) '+lightsChunk.slice(directStart);
     shader.fragmentShader=shader.fragmentShader.replace('#include <lights_fragment_begin>',optimized);
    };
    material.customProgramCacheKey=()=>`nightmap-all-spot-atlas-v2/${this.lights.length}/${this.columns}/${previousCacheKey}`;material.needsUpdate=true;
   }
  });
 }
 fragmentPrelude(){
  const columns=this.columns.toFixed(1),size=this.size.toFixed(1),tile=this.tileSize.toFixed(1);
  return `
uniform sampler2D simShadowAtlas;
uniform sampler2D simShadowTransforms;
uniform mat4 simCameraWorld;
float simAtlasVisibility(const in int index,const in vec3 viewPosition,const in vec3 viewNormal){
 vec3 wp=(simCameraWorld*vec4(viewPosition,1.0)).xyz;
 vec3 wn=normalize(mat3(simCameraWorld)*viewNormal);
 float row=(float(index)+0.5)/${this.lights.length.toFixed(1)};
 mat4 shadowMatrix=mat4(texture2D(simShadowTransforms,vec2(0.125,row)),texture2D(simShadowTransforms,vec2(0.375,row)),texture2D(simShadowTransforms,vec2(0.625,row)),texture2D(simShadowTransforms,vec2(0.875,row)));
 vec4 q=shadowMatrix*vec4(wp+wn*0.08,1.0);
 if(q.w<=0.0)return 1.0;
 vec3 coord=q.xyz/q.w;
 if(any(lessThan(coord,vec3(0.0)))||any(greaterThan(coord,vec3(1.0))))return 1.0;
 float compare=coord.z-0.00015;
 vec2 cell=vec2(mod(float(index),${columns}),floor(float(index)/${columns}));
 vec2 lo=(cell*${tile}+0.5)/${size};
 vec2 hi=((cell+1.0)*${tile}-0.5)/${size};
 vec2 uv=(cell+coord.xy)/${columns};
 float result=0.0;
 for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){
  vec2 tap=clamp(uv+vec2(float(x),float(y))/${size},lo,hi);
  result+=step(compare,unpackRGBAToDepth(texture2D(simShadowAtlas,tap)));
 }
 return result/9.0;
}`;
 }
 markChanged(){
  this.lights.forEach((light,i)=>{
   const signature=[...light.position.toArray(),...light.target.position.toArray(),light.angle,light.shadow.camera.near,light.shadow.camera.far].join('/');
   if(this.signatures[i]!==signature){this.signatures[i]=signature;this.dirty.add(i);}
  });
 }
 render(scene,camera){
  camera.updateMatrixWorld(true);this.uniforms.simCameraWorld.value.copy(camera.matrixWorld);
  if(this.dirty.size){
   // r180's shadow pass requires an active render-state stack. The scene's
   // after-render hook supplies that state; the second draw shows the newly
   // baked atlas before the browser presents the frame.
   const previous=scene.onAfterRender;let baked=false,failure;
   scene.onAfterRender=(...args)=>{previous.apply(scene,args);if(!baked){baked=true;try{this.bake(scene,camera);}catch(error){failure=error;}}};
   try{this.renderer.render(scene,camera);}finally{scene.onAfterRender=previous;}
   if(failure)throw failure;
  }
  this.renderer.render(scene,camera);
 }
 bake(scene,camera){
  this.uniforms.simCameraWorld.value.copy(camera.matrixWorld);
  if(!this.dirty.size)return;
  const start=performance.now(),renderer=this.renderer,indices=[...this.dirty],savedTarget=renderer.getRenderTarget(),savedAuto=renderer.autoClear,clear=new THREE.Color();renderer.getClearColor(clear);const alpha=renderer.getClearAlpha();
  try{
  scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);
  const queue=indices.map(i=>this.lights[i]);for(const light of queue)light.shadow.needsUpdate=true;
  renderer.shadowMap.needsUpdate=true;renderer.shadowMap.render(queue,scene,camera);
  renderer.autoClear=false;
  for(const i of indices){
   const light=this.lights[i];this.matrices[i].copy(light.shadow.matrix);this.matrixData.set(light.shadow.matrix.elements,i*16);
   this.copyMaterial.uniforms.source.value=light.shadow.map.texture;
   this.target.viewport.set(i%this.columns*this.tileSize,Math.floor(i/this.columns)*this.tileSize,this.tileSize,this.tileSize);
   this.target.scissor.copy(this.target.viewport);this.target.scissorTest=true;
   renderer.setRenderTarget(this.target);renderer.render(this.copyScene,this.copyCamera);
   // Atlas retains the depth bytes; release the individual texture/depth
   // attachment rather than keeping an additional map per fixture in memory.
   light.shadow.map.dispose();light.shadow.map=null;
  }
  this.matrixTexture.needsUpdate=true;
  }finally{renderer.autoClear=savedAuto;renderer.setRenderTarget(savedTarget);renderer.setClearColor(clear,alpha);}
  this.dirty.clear();this.bakedCount+=indices.length;this.lastBakeMs=performance.now()-start;
 }
 dispose(){
  this.renderer.domElement.removeEventListener('webglcontextrestored',this.contextRestored);
  for(const [material,original] of this.materials){material.onBeforeCompile=original.onBeforeCompile;material.customProgramCacheKey=original.cacheKey;material.needsUpdate=true;}this.materials.clear();
  this.lights.forEach((light,i)=>{light.castShadow=this.originalCast[i];light.shadow.autoUpdate=true;light.shadow.needsUpdate=true;});
  this.target.dispose();this.matrixTexture.dispose();this.copyQuad.geometry.dispose();this.copyMaterial.dispose();
 }
}
