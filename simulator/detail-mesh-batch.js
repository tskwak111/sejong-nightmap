import * as THREE from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// The exported detail tiles already store geometry in tile coordinates.
// Batch nearby opaque meshes that share the exact material. Objects with
// simulation IDs, transforms or other custom behavior stay separate.
export function batchDetailMeshes(root) {
 const identity=new THREE.Matrix4();
 const groups=new Map();
 const sourceMeshes=[];
 const cellSize=100;
 root.updateMatrixWorld(true);
 root.traverse(object=>{
  if(object.isMesh)sourceMeshes.push(object);
 });
 if(!root.matrixWorld.equals(identity))return;
 for(const mesh of sourceMeshes){
  const {geometry,material}=mesh;
  if(mesh.parent!==root||!mesh.visible||mesh.isInstancedMesh||mesh.isSkinnedMesh||
     mesh.renderOrder!==0||!mesh.matrixWorld.equals(identity)||Object.keys(mesh.userData).some(key=>key!=='name')||
     material.type!=='MeshStandardMaterial'||material.transparent||material.opacity!==1||
     !material.depthWrite||!geometry.index||geometry.groups.length||
     geometry.drawRange.start!==0||geometry.drawRange.count!==Infinity||
     Object.keys(geometry.morphAttributes).length||
     Object.keys(geometry.attributes).sort().join(',')!=='normal,position')continue;
  geometry.computeBoundingBox();
  const {min,max}=geometry.boundingBox;
  if(max.x-min.x>cellSize||max.z-min.z>cellSize)continue;
  const col=Math.floor((min.x+max.x)/(2*cellSize));
  const row=Math.floor((min.z+max.z)/(2*cellSize));
  const key=`${material.id}/${col}/${row}`;
  const group=groups.get(key)??[];
  group.push(mesh);
  groups.set(key,group);
 }
 const removed=new Set();
 let meshCount=sourceMeshes.length;
 for(const group of groups.values()){
  if(group.length<2)continue;
  const geometry=mergeGeometries(group.map(mesh=>mesh.geometry));
  if(!geometry)continue;
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  const mesh=new THREE.Mesh(geometry,group[0].material);
  mesh.name='Batched static detail';
  root.add(mesh);
  for(const source of group){
   root.remove(source);
   removed.add(source);
  }
  meshCount-=group.length-1;
 }
 // Shared geometry used by an unbatched object must remain live.
 const live=new Set(sourceMeshes.filter(mesh=>!removed.has(mesh)).map(mesh=>mesh.geometry));
 for(const geometry of new Set([...removed].map(mesh=>mesh.geometry))){
  if(!live.has(geometry))geometry.dispose();
 }
 return {sourceMeshes:sourceMeshes.length,meshes:meshCount};
}
