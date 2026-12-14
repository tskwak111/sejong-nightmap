import test from 'node:test';
import assert from 'node:assert/strict';
import {contribution,initialControl,unpackVisibility,calculate,failureRanking,validateScenario,scenario,effectiveSolidAngle,coneWeight,createCalculator,prepareAreaSamples,summarizeAreas} from '../lighting.js';
import {validateObservations,latestObservation,observationFile} from '../observations.js';
import fs from 'node:fs';
const light={id:'one',label:'기준등',position:[0,0,10],powerW:100,azimuth:0,tilt:0,beam:100,blend:.6};
test('isolated source obeys power ratio and inverse-square distance, off contributes zero',()=>{
 const c=initialControl(light),p=[0,0,0],n=[0,0,1];
 const base=contribution(light,c,p,n);
 assert.ok(base>0);
 assert.equal(contribution(light,{...c,powerPercent:50},p,n),base*.5);
 assert.equal(contribution({...light,position:[0,0,20]},c,p,n),base*.25);
 assert.equal(contribution(light,{...c,enabled:false},p,n),0);
 assert.equal(contribution(light,c,p,n,false),0);
});
test('occlusion, ambient and fixed reference are independent of display normalization',()=>{
 const region=unpackVisibility({points:[[0,0,0],[0,0,0]],normals:[[0,0,1],[0,0,1]],lights:[light],visibility:'AQ==',step:2,routeSamples:[{point:0,length:5},{point:1,length:5}]});
 const controls={one:initialControl(light)};
 const full=calculate(region,controls,{ambient:2,reference:1,threshold:10});
 assert.ok(Math.abs(full.values[0]-(100/effectiveSolidAngle(light.beam,light.blend)+2))<1e-9);assert.equal(full.values[1],2);
 const half=calculate(region,{one:{...controls.one,powerPercent:50}},{ambient:2,reference:1,threshold:10});
 assert.ok(Math.abs(half.values[0]-(full.values[0]-2)/2-2)<1e-9);assert.equal(half.values[1],2);
 assert.equal(full.stats.darkLength,5);
 assert.equal(failureRanking(region,full,controls,10)[0].addedDarkLength,5);
 assert.equal(calculate(region,controls,{ambient:2,reference:1,threshold:10,occlusion:false}).stats.darkArea,0);
});
test('changing cone width conserves emitted power rather than creating light',()=>{
 for(const beam of [15,60,115,160])for(const blend of [0,.4,.9]){
  let sum=0;const steps=12000,outer=Math.cos(beam*Math.PI/360),width=1-outer;
  // Integrate the nonzero cap, resolving even a narrow hard-edged beam.
  for(let i=0;i<steps;i++){const cosine=outer+(i+.5)/steps*width;sum+=coneWeight(cosine,beam,blend)/effectiveSolidAngle(beam,blend)*2*Math.PI*width/steps;}
  assert.ok(Math.abs(sum-1)<.002,`${beam}/${blend}: integrated relative power ${sum}`);
 }
 assert.ok(contribution(light,{...initialControl(light),beam:30},[0,0,0],[0,0,1])>contribution(light,{...initialControl(light),beam:120},[0,0,0],[0,0,1]));
});
test('scenario round trip is lossless; invalid imports cannot mutate controls',()=>{
 const controls={one:initialControl(light)},settings={ambient:2,threshold:10,occlusion:true};
 const data=JSON.parse(JSON.stringify(scenario('비교',controls,settings,'demo')));
 assert.deepEqual(validateScenario(data,new Set(['one'])).controls,controls);
 for(const patch of [{id:'__proto__'},{powerPercent:NaN},{enabled:'false'},{beam:500}]) {
  const bad=structuredClone(data);Object.assign(bad.lights[0],patch);
  assert.throws(()=>validateScenario(bad,new Set(['one'])));
 }
 const duplicate=structuredClone(data);duplicate.lights.push(duplicate.lights[0]);assert.throws(()=>validateScenario(duplicate,new Set(['one'])));
});
test('all exported regional baselines agree with browser model and share one reference',()=>{
 const manifest=JSON.parse(fs.readFileSync(new URL('../data/manifest.json',import.meta.url)));
 assert.equal(manifest.regions.length,7);
 for(const item of manifest.regions){
  const region=unpackVisibility(JSON.parse(fs.readFileSync(new URL('../data/'+item.id+'.json',import.meta.url))));
  const result=calculate(region,{}, {ambient:0,reference:manifest.reference,threshold:10});
  const maxError=Math.max(...region.baselineRaw.map((v,i)=>Math.abs(v*100/manifest.reference-result.values[i])));
  assert.ok(maxError<.002,item.id+' baseline mismatch '+maxError);
  assert.ok(result.stats.samples>0,item.id+' has no road samples');
  // The full map includes the OSM context light and excludes virtual candidates.
  if(item.id==='all')assert.equal(region.lights.filter(l=>!l.virtual).length,336);
 }
});
test('cached worker calculator matches direct model after power, pose, reference and occlusion changes',()=>{
 const region=unpackVisibility(JSON.parse(fs.readFileSync(new URL('../data/demo.json',import.meta.url))));
 const cached=createCalculator(region,1.4),controls=Object.fromEntries(region.lights.map(l=>[l.id,initialControl(l)]));
 const light=region.lights.find(l=>!l.virtual),reference=structuredClone(controls);
 for(const patch of [{powerPercent:50.5},{beam:40,tilt:30,azimuth:115},{enabled:false},{enabled:true,powerPercent:200},{beam:160,tilt:85,azimuth:300}]){
  Object.assign(controls[light.id],patch);
  for(const occlusion of [true,false])for(const cs of [controls,reference]){
   const settings={ambient:3.4,threshold:11,reference:1.4,occlusion};
   const a=calculate(region,cs,settings),b=cached(cs,settings);
   assert.ok(a.values.every((v,i)=>Math.abs(v-b.values[i])<1e-8));
   assert.ok(Math.abs(a.stats.darkLength-b.stats.darkLength)<1e-9);
  }
 }
});
test('manual observations preserve timestamps, reject virtual/unknown facilities, and remain separate from scenarios',()=>{
 const row={id:'one',state:'off',observedAt:'2026-10-28T22:00:00+09:00',recordedAt:'2026-10-28T13:10:00Z',note:'직접 확인'};
 const parsed=validateObservations(observationFile([row],'dataset'),new Set(['one']),'dataset');
 assert.equal(parsed[0].observedAt,'2026-10-28T13:00:00.000Z');
 assert.equal(latestObservation([...parsed,{...parsed[0],state:'on',observedAt:'2026-10-28T12:00:00Z'}],'one').state,'off');
 for(const patch of [{id:'candidate/all/1'},{id:'unknown'},{state:'maybe'},{observedAt:'invalid'}])assert.throws(()=>validateObservations(observationFile([{...row,...patch}],'dataset'),new Set(['one','candidate/all/1']),'dataset'));
 const controls={one:initialControl(light)};validateScenario(scenario('model',controls,{ambient:2,threshold:10,occlusion:true},'demo'),new Set(['one']));
 assert.equal(parsed[0].state,'off');assert.equal(controls.one.enabled,true);
});

test('five-area summaries retain source radii and treat overlapping samples independently',()=>{
 const region={step:5,points:[[0,0,0],[10,0,0],[20,0,0]],routeSamples:[{point:0,length:5},{point:1,length:5},{point:2,length:5}]};
 const areas=prepareAreaSamples(region,[{id:'a',name:'A',center_xy:[0,0],radius_m:11},{id:'b',name:'B',center_xy:[20,0],radius_m:11}]);
 const result=summarizeAreas(areas,new Float64Array([2,20,2]),10);
 assert.equal(result[0].stats.mean,11);assert.equal(result[1].stats.mean,11);
 assert.equal(result[0].stats.darkLength,5);assert.equal(result[1].stats.darkLength,5);
 assert.equal(result[0].stats.sampledLength+result[1].stats.sampledLength,20);
 assert.equal(region.routeSamples.reduce((n,r)=>n+r.length,0),15);
});
