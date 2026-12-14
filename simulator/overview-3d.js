import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {batchStaticOverview} from './static-overview-batch.js';

// Geographic context, not a calibrated nighttime renderer. All light changes
// are shown by the same analytical road samples used in the full2Dmap.
export class GeographicOverview {
 constructor(container,data,onSelect){
  this.container=container;this.data=data;this.onSelect=onSelect;this.visible=false;this.disposed=false;this.pending=false;
  this.scene=new THREE.Scene();this.scene.background=new THREE.Color('#101c29');
  this.renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'});this.renderer.setPixelRatio(Math.min(devicePixelRatio,matchMedia('(pointer:coarse)').matches?1.25:1.5));this.renderer.outputColorSpace=THREE.SRGBColorSpace;this.renderer.toneMapping=THREE.ACESFilmicToneMapping;this.renderer.toneMappingExposure=1;container.append(this.renderer.domElement);
  this.camera=new THREE.PerspectiveCamera(46,1,2,Math.max(...data.size)*6);this.orbit=new OrbitControls(this.camera,this.renderer.domElement);this.orbit.enableDamping=true;this.orbit.rotateSpeed=matchMedia('(pointer:coarse)').matches ? .7 : 1;this.orbit.maxPolarAngle=Math.PI*.485;this.orbit.minDistance=25;this.orbit.maxDistance=Math.max(...data.size)*3;this.orbit.addEventListener('change',()=>this.invalidate());
  this.scene.add(new THREE.HemisphereLight(0xb4d5ec,0x454638,1.6));this.meanZ=data.points.reduce((n,p)=>n+p[2],0)/data.points.length;
  this.createHeatmap();this.createMarkers();this.resizeObserver=new ResizeObserver(()=>this.resize());this.resizeObserver.observe(container);
  this.renderer.domElement.addEventListener('webglcontextrestored',()=>this.invalidate());
  let down;
  this.renderer.domElement.addEventListener('pointerdown',e=>down=[e.clientX,e.clientY]);
  this.renderer.domElement.addEventListener('pointerup',e=>{if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6)return;const rect=this.renderer.domElement.getBoundingClientRect();let match,distance=11;
   this.data.lights.forEach((l,i)=>{if(!this.markerGeometry.attributes.markerSize.array[i])return;const p=this.position(l.position).project(this.camera);if(p.z<-1||p.z>1)return;const d=Math.hypot(rect.left+(p.x+1)*rect.width/2-e.clientX,rect.top+(1-p.y)*rect.height/2-e.clientY);if(d<distance){distance=d;match=l.id;}});if(match)this.onSelect(match);
  });
 }
 position(p){return new THREE.Vector3(p[0]-this.data.center[0],p[2],-(p[1]-this.data.center[1]));}
 async load(){
  const gltf=await new GLTFLoader().loadAsync('data/all-overview.glb');
  if(this.disposed){this.disposeObject(gltf.scene);return false;}const batched=await batchStaticOverview(gltf.scene);if(this.disposed){this.disposeObject(batched.root);return false;}this.batching=batched.stats;this.model=batched.root;this.scene.add(this.model);this.bounds=new THREE.Box3().setFromObject(this.model);for(const light of this.data.lights)this.bounds.expandByPoint(this.position(light.position));this.resetCamera();return true;
 }
 createHeatmap(){
  const p=[],c=[],indices=[],half=this.data.step*.51;this.data.points.forEach((point,i)=>{const v=this.position(point);for(const [x,z]of[[-half,-half],[half,-half],[half,half],[-half,half]]){p.push(v.x+x,v.y+.04,v.z+z);c.push(0,0,0);}indices.push(i*4,i*4+2,i*4+1,i*4,i*4+3,i*4+2);});
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setAttribute('color',new THREE.Float32BufferAttribute(c,3));g.setIndex(indices);this.colorAttribute=g.attributes.color;
  this.heatmap=new THREE.Mesh(g,new THREE.MeshBasicMaterial({vertexColors:true,toneMapped:false,side:THREE.DoubleSide,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-3}));this.heatmap.renderOrder=3;this.scene.add(this.heatmap);
 }
 createMarkers(){
  const positions=this.data.lights.flatMap(l=>this.position(l.position).toArray()),count=this.data.lights.length;
  this.markerGeometry=new THREE.BufferGeometry();this.markerGeometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));this.markerGeometry.setAttribute('color',new THREE.Float32BufferAttribute(new Float32Array(count*3),3));this.markerGeometry.setAttribute('markerSize',new THREE.Float32BufferAttribute(new Float32Array(count),1));
  const material=new THREE.ShaderMaterial({uniforms:{pixelRatio:{value:this.renderer.getPixelRatio()}},vertexColors:true,depthTest:false,depthWrite:false,toneMapped:false,vertexShader:'attribute float markerSize; uniform float pixelRatio; varying vec3 markColor; void main(){markColor=color;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);gl_PointSize=markerSize*pixelRatio;}',fragmentShader:'varying vec3 markColor;void main(){if(length(gl_PointCoord-vec2(.5))>.5)discard;gl_FragColor=vec4(markColor,1.0);\n#include <colorspace_fragment>\n}'});
  this.markers=new THREE.Points(this.markerGeometry,material);this.markers.renderOrder=5;this.scene.add(this.markers);
 }
 updateLights(controls,selected,quality={}){
  const colors=this.markerGeometry.attributes.color,sizes=this.markerGeometry.attributes.markerSize;
  this.data.lights.forEach((l,i)=>{const c=controls[l.id],active=c?.enabled&&c.powerPercent>0;const color=new THREE.Color(l.id===selected?'#70e1b6':!active?'#65758b':quality[l.id]?.insideBuilding?'#b99cf2':l.virtual?'#a4f6d4':'#ffd17b');colors.setXYZ(i,color.r,color.g,color.b);sizes.setX(i,l.virtual&&!c?.enabled&&l.id!==selected?0:l.id===selected?9:4);});colors.needsUpdate=true;sizes.needsUpdate=true;this.invalidate();
 }
 setHeatmap(visible){this.heatmap.visible=visible;this.colorAttribute.needsUpdate=true;this.invalidate();}
 setVisible(value){this.visible=value;this.container.hidden=!value;if(value){this.resize();this.invalidate();}}
 resetCamera(view='orbit',selected){
  if(view==='walk'&&selected){const p=this.position(selected.position);this.orbit.target.set(p.x,p.y,p.z);this.camera.position.set(p.x+130,p.y+120,p.z+150);}
  else this.fitBounds(view==='top'?new THREE.Vector3(0,1,.001):new THREE.Vector3(.45,.7,.75));
  this.orbit.update();this.invalidate();
 }
 fitBounds(direction){
  if(!this.bounds)return;direction.normalize();const center=this.bounds.getCenter(new THREE.Vector3()),right=new THREE.Vector3().crossVectors(new THREE.Vector3(0,1,0),direction).normalize(),up=new THREE.Vector3().crossVectors(direction,right),tanV=Math.tan(this.camera.fov*Math.PI/360),tanH=tanV*this.camera.aspect;let distance=0;
  for(const x of [this.bounds.min.x,this.bounds.max.x])for(const y of [this.bounds.min.y,this.bounds.max.y])for(const z of [this.bounds.min.z,this.bounds.max.z]){const p=new THREE.Vector3(x,y,z).sub(center);distance=Math.max(distance,Math.abs(p.dot(right))/tanH+p.dot(direction),Math.abs(p.dot(up))/tanV+p.dot(direction));}
  distance*=1.12;this.camera.far=Math.max(this.camera.far,distance*4);this.camera.updateProjectionMatrix();this.orbit.maxDistance=Math.max(this.orbit.maxDistance,distance*2);this.orbit.target.copy(center);this.camera.position.copy(center).addScaledVector(direction,distance);
 }
 focusArea(center,radius){const p=this.position([center[0],center[1],this.meanZ+10]);this.orbit.target.copy(p);this.camera.position.set(p.x+radius,p.y+radius,p.z+radius);this.orbit.update();this.invalidate();}
 resize(){if(!this.visible||this.disposed)return;const rect=this.container.getBoundingClientRect();if(rect.width<1||rect.height<1)return;this.renderer.setSize(rect.width,rect.height,false);this.camera.aspect=rect.width/rect.height;this.camera.updateProjectionMatrix();this.invalidate();}
 invalidate(){if(this.pending||!this.visible||this.disposed)return;this.pending=true;this.frame=requestAnimationFrame(()=>{this.pending=false;if(!this.visible||this.disposed)return;this.orbit.update();this.renderer.render(this.scene,this.camera);});}
 captureFrame(){this.orbit.update();this.renderer.render(this.scene,this.camera);return this.renderer.domElement;}
 info(){const projected=[];if(this.bounds)for(const x of [this.bounds.min.x,this.bounds.max.x])for(const y of [this.bounds.min.y,this.bounds.max.y])for(const z of [this.bounds.min.z,this.bounds.max.z])projected.push(new THREE.Vector3(x,y,z).project(this.camera).toArray());return {projectedBounds:projected,view:'geographic-overview-3d',batching:this.batching??null,roadSamples:this.data.points.length,registeredLights:this.data.lights.filter(l=>!l.virtual).length,render:this.renderer.info.render,memory:this.renderer.info.memory};}
 disposeObject(root){root.traverse(o=>{o.geometry?.dispose();for(const m of o.material?(Array.isArray(o.material)?o.material:[o.material]):[])m.dispose();});}
 dispose(){this.disposed=true;cancelAnimationFrame(this.frame);this.resizeObserver.disconnect();this.orbit.dispose();this.disposeObject(this.scene);this.renderer.dispose();this.renderer.forceContextLoss();this.renderer.domElement.remove();}
}
