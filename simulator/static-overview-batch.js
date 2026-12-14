import * as THREE from 'three';

// These static overview assets differ only in opaque base color. Preserve all
// positions, normals and triangles; spatial batches only reorganize index ranges.
export async function batchStaticOverview(root){
 root.updateMatrixWorld(true);const meshes=[];let unsupported=false;root.traverse(o=>{if(!o.visible||o.isLine||o.isPoints||o.isSprite||o.isLight||o.isCamera)unsupported=true;if(o.isMesh)meshes.push(o);});
 const stats={sourceMeshes:meshes.length,meshes:meshes.length,vertices:0,triangles:0,optimized:false};
 for(const o of meshes){stats.vertices+=o.geometry.attributes.position?.count??0;stats.triangles+=(o.geometry.index?.count??o.geometry.attributes.position?.count??0)/3;}
 if(unsupported||meshes.length<2||!stats.vertices||!stats.triangles)return {root,stats};
 const identity=new THREE.Matrix4(),signature=m=>{const {metadata,uuid,name,color,...properties}=m.toJSON();return JSON.stringify(properties);};
 const first=meshes[0].material;if(Array.isArray(first)||first?.type!=='MeshStandardMaterial')return {root,stats};const expected=signature(first);
 for(const o of meshes){const g=o.geometry,m=o.material,p=g.attributes.position,n=g.attributes.normal;
  if(o.isSkinnedMesh||o.isInstancedMesh||!o.visible||o.renderOrder!==0||!o.matrixWorld.equals(identity)||Array.isArray(m)||m.type!=='MeshStandardMaterial'||m.transparent||m.opacity!==1||m.vertexColors||signature(m)!==expected||Object.values(m).some(v=>v?.isTexture)||Object.keys(g.attributes).sort().join(',')!=='normal,position'||Object.keys(g.morphAttributes).length||g.groups.length||!g.index||g.drawRange.start!==0||(g.drawRange.count!==Infinity&&g.drawRange.count!==g.index.count)||p.isInterleavedBufferAttribute||n.isInterleavedBufferAttribute||!(p.array instanceof Float32Array)||!(n.array instanceof Float32Array)||p.itemSize!==3||n.itemSize!==3||p.count!==n.count)return {root,stats};
 }
 const positions=new Float32Array(stats.vertices*3),normals=new Float32Array(positions.length),colors=new Float32Array(positions.length),indices=new Uint32Array(stats.triangles*3),bounds=new THREE.Box3();
 let vertexOffset=0,indexOffset=0,sinceYield=0;
 for(const o of meshes){const g=o.geometry,count=g.attributes.position.count,color=o.material.color;
  positions.set(g.attributes.position.array,vertexOffset*3);normals.set(g.attributes.normal.array,vertexOffset*3);
  for(let i=vertexOffset*3,end=(vertexOffset+count)*3;i<end;i+=3){colors[i]=color.r;colors[i+1]=color.g;colors[i+2]=color.b;}
  for(let i=0;i<g.index.count;i++)indices[indexOffset+i]=g.index.getX(i)+vertexOffset;
  if(!g.boundingBox)g.computeBoundingBox();bounds.union(g.boundingBox);vertexOffset+=count;indexOffset+=g.index.count;sinceYield+=count;
  if(sinceYield>=200000){sinceYield=0;await new Promise(requestAnimationFrame);}
 }
 // Spatial batches keep frustum culling useful when walking close to a tile.
 const cellSize=500,columns=Math.max(1,Math.ceil((bounds.max.x-bounds.min.x)/cellSize)),cells=new Map(),triangleCells=new Uint32Array(stats.triangles);
 for(let t=0;t<stats.triangles;t++){
  const a=indices[t*3]*3,b=indices[t*3+1]*3,c=indices[t*3+2]*3,x=(positions[a]+positions[b]+positions[c])/3,z=(positions[a+2]+positions[b+2]+positions[c+2])/3;
  const key=Math.max(0,Math.floor((z-bounds.min.z)/cellSize))*columns+Math.max(0,Math.min(columns-1,Math.floor((x-bounds.min.x)/cellSize)));triangleCells[t]=key;
  let cell=cells.get(key);if(!cell){cell={count:0,bounds:new THREE.Box3()};cells.set(key,cell);}cell.count+=3;
  const box=cell.bounds;box.min.x=Math.min(box.min.x,positions[a],positions[b],positions[c]);box.max.x=Math.max(box.max.x,positions[a],positions[b],positions[c]);box.min.y=Math.min(box.min.y,positions[a+1],positions[b+1],positions[c+1]);box.max.y=Math.max(box.max.y,positions[a+1],positions[b+1],positions[c+1]);box.min.z=Math.min(box.min.z,positions[a+2],positions[b+2],positions[c+2]);box.max.z=Math.max(box.max.z,positions[a+2],positions[b+2],positions[c+2]);
  if(t%200000===199999)await new Promise(requestAnimationFrame);
 }
 const ordered=new Uint32Array(indices.length);let offset=0;for(const cell of cells.values()){cell.start=offset;cell.cursor=offset;offset+=cell.count;}
 for(let t=0;t<stats.triangles;t++){const cell=cells.get(triangleCells[t]),at=t*3;ordered[cell.cursor++]=indices[at];ordered[cell.cursor++]=indices[at+1];ordered[cell.cursor++]=indices[at+2];if(t%200000===199999)await new Promise(requestAnimationFrame);}
 const position=new THREE.BufferAttribute(positions,3),normal=new THREE.BufferAttribute(normals,3),color=new THREE.BufferAttribute(colors,3),material=first.clone();material.name='Static overview · preserved vertex colors';material.color.setRGB(1,1,1);material.vertexColors=true;
 const batched=new THREE.Group();batched.name=root.name;stats.meshes=cells.size;stats.optimized=true;stats.cellSize=cellSize;batched.userData={...root.userData,renderBatching:stats};
 for(const [key,cell] of cells){const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',position);geometry.setAttribute('normal',normal);geometry.setAttribute('color',color);geometry.setIndex(new THREE.BufferAttribute(ordered.subarray(cell.start,cell.start+cell.count),1));geometry.boundingBox=cell.bounds;geometry.boundingSphere=cell.bounds.getBoundingSphere(new THREE.Sphere());const mesh=new THREE.Mesh(geometry,material);mesh.name='Static overview · spatial batch '+key;batched.add(mesh);}

 for(const g of new Set(meshes.map(o=>o.geometry)))g.dispose();for(const m of new Set(meshes.map(o=>o.material)))m.dispose();
 return {root:batched,stats};
}
