import * as THREE from 'three';

// Restore native procedural joint detail on photo-referenced materials only.
// Category/color references do not establish individual brick sizes or layout.
export function installSurfaceDetails(root,recipes,center){
 const seen=new Set(),buildings=new Set();let materials=0;
 root?.traverse(object=>{
  if(!object.isMesh||object.userData.simRole==='emitter')return;
  for(const material of Array.isArray(object.material)?object.material:[object.material]){
   const recipe=recipes?.[material?.name];
   if(!recipe||!material.isMeshStandardMaterial||seen.has(material))continue;
   seen.add(material);const {widthM:w,rowHeightM:h,mortarM:m,offsetFraction:o,offsetFrequency:freq}=recipe;
   if(!Array.isArray(recipe.worldXYAxis)||recipe.worldXYAxis.length!==2||![recipe.color1Linear,recipe.color2Linear,recipe.mortarLinear].every(c=>Array.isArray(c)&&c.length===3))continue;
   if(![w,h,m,o,freq,...recipe.worldXYAxis,...recipe.color1Linear,...recipe.color2Linear,...recipe.mortarLinear].every(Number.isFinite)||w<=0||h<=0||m<0)continue;
   const prior=material.onBeforeCompile,priorKey=material.customProgramCacheKey.call(material);
   material.onBeforeCompile=(shader,renderer)=>{
    prior.call(material,shader,renderer);
    shader.uniforms.nmSurfaceOrigin={value:new THREE.Vector2(...center)};
    shader.uniforms.nmSurfaceAxis={value:new THREE.Vector2(...recipe.worldXYAxis)};
    shader.uniforms.nmSurfaceSize={value:new THREE.Vector4(w,h,m,o)};
    shader.uniforms.nmSurfaceFrequency={value:Math.max(1,freq)};
    shader.uniforms.nmSurfaceColor1={value:new THREE.Vector3(...recipe.color1Linear)};
    shader.uniforms.nmSurfaceColor2={value:new THREE.Vector3(...recipe.color2Linear)};
    shader.uniforms.nmSurfaceMortar={value:new THREE.Vector3(...recipe.mortarLinear)};
    shader.vertexShader='varying vec3 nmSurfaceWorld;\n'+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nnmSurfaceWorld=(modelMatrix*vec4(transformed,1.0)).xyz;');
    shader.fragmentShader=`varying vec3 nmSurfaceWorld;
     uniform vec2 nmSurfaceOrigin,nmSurfaceAxis; uniform vec4 nmSurfaceSize;
     uniform float nmSurfaceFrequency; uniform vec3 nmSurfaceColor1,nmSurfaceColor2,nmSurfaceMortar;
     float nmSurfaceHash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
     `+shader.fragmentShader;
    shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
     vec2 nmXY=vec2(nmSurfaceWorld.x+nmSurfaceOrigin.x,nmSurfaceOrigin.y-nmSurfaceWorld.z);
     vec2 nmCoord=vec2(dot(nmXY,nmSurfaceAxis),nmSurfaceWorld.y);
     float nmRow=floor(nmCoord.y/nmSurfaceSize.y);
     float nmShift=mod(nmRow,nmSurfaceFrequency)<0.5?nmSurfaceSize.w:0.0;
     vec2 nmGrid=vec2(nmCoord.x/nmSurfaceSize.x+nmShift,nmCoord.y/nmSurfaceSize.y);
     vec2 nmUV=fract(nmGrid),nmCell=floor(nmGrid);
     vec2 nmDistance=min(nmUV,1.0-nmUV)*nmSurfaceSize.xy;
     float nmEdge=min(nmDistance.x,nmDistance.y);
     float nmAA=max(max(fwidth(nmCoord.x),fwidth(nmCoord.y))*0.6,0.0001);
     float nmSolid=smoothstep(nmSurfaceSize.z-nmAA,nmSurfaceSize.z+nmAA,nmEdge);
     float nmSeed=nmSurfaceHash(nmCell);
     vec3 nmColor=mix(nmSurfaceColor1,nmSurfaceColor2,nmSeed);
     diffuseColor.rgb=mix(nmSurfaceMortar,nmColor,nmSolid);
    `);
    shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=clamp(roughnessFactor+(nmSeed-0.5)*0.04,0.15,1.0);');
   };
   material.customProgramCacheKey=()=>priorKey+'/native-procedural-joints-v1';material.needsUpdate=true;
   material.userData.proceduralSurface={buildingId:recipe.buildingId,fieldMeasured:false};materials++;buildings.add(recipe.buildingId);
  }
 });
 return {materials,buildings:buildings.size,photographicTexture:false,individualJointLayoutObserved:false,numericLightingChanged:false};
}
