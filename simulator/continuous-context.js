import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {batchStaticOverview} from './static-overview-batch.js';

// One reusable whole-world background surrounds each detailed lighting tile.
// Fixed context shading is deliberately separate from analytical light indices.
export class ContinuousContext {
 constructor(scene,center,invalidate,changed){
  this.center=center;this.invalidate=invalidate;this.changed=changed;this.enabled=true;
  this.root=new THREE.Group();this.root.name='Connected neighborhood context';this.root.visible=false;scene.add(this.root);
  this.planes=[new THREE.Plane(),new THREE.Plane(),new THREE.Plane(),new THREE.Plane()];
  this.detailPlanes=this.planes.map(()=>new THREE.Plane());this.region=null;this.detail=null;this.meshCount=0;this.triangles=0;this.error=null;
 }
 setRegion(region,detail){this.region=region?.mode==='map'?null:region;this.detail=detail;this.update();if(this.region&&this.enabled)this.load();}
 setEnabled(value){this.enabled=value;this.update();if(value&&this.region)this.load();}
 update(){
  const active=Boolean(this.enabled&&this.region);
  this.root.visible=active&&Boolean(this.model);
  if(this.region){
   const [x,y]=this.region.center,[w,h]=this.region.size;this.halfSize=[w/2+25,h/2+25];
   this.root.position.set(this.center[0]-x,0,-(this.center[1]-y));
   const [hx,hz]=this.halfSize;
   this.detailPlanes[0].set(new THREE.Vector3(1,0,0),hx);this.detailPlanes[1].set(new THREE.Vector3(-1,0,0),hx);
   this.detailPlanes[2].set(new THREE.Vector3(0,0,1),hz);this.detailPlanes[3].set(new THREE.Vector3(0,0,-1),hz);
   this.planes.forEach((p,i)=>p.copy(this.detailPlanes[i]).negate());
  }
  // Complementary clipping removes overlapping roofs/ground at the seam.
  // Until the background is ready, retain the entire original detailed tile.
  this.detail?.traverse(o=>{if(!o.isMesh)return;for(const mat of Array.isArray(o.material)?o.material:[o.material]){
   const planes=active&&this.model?this.detailPlanes:null;
   if(mat.clippingPlanes!==planes){mat.clippingPlanes=planes;mat.clipIntersection=false;mat.needsUpdate=true;}
  }});
  this.changed?.();this.invalidate();
 }
 async load(){
  if(this.model||this.pending)return this.pending;
  this.error=null;this.pending=this.loadAsset();this.changed?.();
  try{await this.pending;}catch(error){this.error=error.message;}
  finally{this.pending=null;this.update();}
 }
 async loadAsset(){
  const gltf=await new GLTFLoader().loadAsync('data/all-overview.glb'),batched=await batchStaticOverview(gltf.scene);this.batching=batched.stats;const materials=new Map();
  batched.root.traverse(o=>{
   if(!o.isMesh)return;this.meshCount++;this.triangles+=(o.geometry.index?.count??o.geometry.attributes.position.count)/3;
   o.castShadow=false;o.receiveShadow=false;
   const convert=source=>{
    if(materials.has(source))return materials.get(source);
    const mat=new THREE.MeshBasicMaterial({color:source.color.clone().multiplyScalar(.12),side:source.side,vertexColors:source.vertexColors,clippingPlanes:this.planes,clipIntersection:true});
    mat.name='Surrounding context '+source.name;
    mat.onBeforeCompile=shader=>{
     shader.vertexShader='varying float contextShade;\n'+shader.vertexShader;
     shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\ncontextShade=.48+.52*max(0.,dot(normalize(mat3(modelMatrix)*normal),normalize(vec3(.4,1.,.3))));');
     shader.fragmentShader='varying float contextShade;\n'+shader.fragmentShader;
     shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb*=contextShade;');
    };
    mat.customProgramCacheKey=()=> 'nightmap-context-fixed-shading-v1';materials.set(source,mat);return mat;
   };
   o.material=Array.isArray(o.material)?o.material.map(convert):convert(o.material);
  });
  for(const material of materials.keys())material.dispose();
  this.model=batched.root;this.root.add(this.model);
 }
 info(){return {enabled:this.enabled,ready:Boolean(this.model),visible:this.root.visible,loading:Boolean(this.pending),error:this.error,meshes:this.meshCount,triangles:this.triangles,batching:this.batching??null,regionId:this.region?.id??null,offset:this.root.position.toArray(),detailHalfSize:this.halfSize??null,renderOnly:true};}
}
