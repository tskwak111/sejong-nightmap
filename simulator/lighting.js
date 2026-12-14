// Relative direct-light model. No display pixels, lux conversion or field claim.
export function direction(azimuth, tilt) {
  const a = azimuth * Math.PI / 180, t = tilt * Math.PI / 180;
  return [Math.sin(a)*Math.sin(t), Math.cos(a)*Math.sin(t), -Math.cos(t)];
}

export function coneWeight(cosine, fullAngle, blend) {
  const outer = Math.cos(fullAngle * Math.PI / 360);
  const inner = Math.cos(fullAngle * Math.PI / 360 * (1-blend));
  if (cosine <= outer) return 0;
  if (cosine >= inner || inner-outer < 1e-9) return 1;
  const x = (cosine-outer)/(inner-outer);
  return x*x*(3-2*x);
}

export function effectiveSolidAngle(fullAngle,blend) {
  const outer=Math.cos(fullAngle*Math.PI/360);
  const inner=Math.cos(fullAngle*Math.PI/360*(1-blend));
  // Integral of smoothstep in cosine-space is exactly half its interval.
  return 2*Math.PI*(1-(inner+outer)/2);
}

export function contribution(light, control, point, normal, visible = true) {
  if (!control.enabled || !visible || control.powerPercent === 0) return 0;
  const v = point.map((p,i) => p-light.position[i]);
  const d2 = v.reduce((sum,n) => sum+n*n,0);
  if (d2 < .04) return 0;
  const d = Math.sqrt(d2), axis = direction(control.azimuth,control.tilt);
  const dot = v.reduce((sum,n,i) => sum+n/d*axis[i],0);
  const incidence = Math.max(0,-v.reduce((sum,n,i) => sum+n/d*normal[i],0));
  return light.powerW * control.powerPercent/100 / effectiveSolidAngle(control.beam,light.blend) * incidence / d2 * coneWeight(dot,control.beam,light.blend);
}

export function initialControl(light) {
  return {enabled:!light.virtual,powerPercent:100,azimuth:light.azimuth,tilt:light.tilt,beam:light.beam};
}

export function unpackVisibility(region) {
  const binary = typeof atob==='function' ? atob(region.visibility) : Buffer.from(region.visibility,'base64').toString('binary');
  region.visibilityBytes = Uint8Array.from(binary,c=>c.charCodeAt(0));
  return region;
}

export function calculate(region, controls, {ambient=2,threshold=10,occlusion=true,reference}={}) {
  const count=region.points.length, all=new Float64Array(count), individual=[];
  const scale=100/reference;
  for (let j=0;j<region.lights.length;j++) {
    const light=region.lights[j], control=controls[light.id] ?? initialControl(light);
    const values=new Float64Array(count);
    for (let i=0;i<count;i++) {
      const k=j*count+i;
      const visible=!occlusion || Boolean(region.visibilityBytes[k>>3] & (1<<(k&7)));
      const x=contribution(light,control,region.points[i],region.normals[i],visible)*scale;
      values[i]=x;all[i]+=x;
    }
    individual.push(values);
  }
  for(let i=0;i<count;i++)all[i]+=ambient;
  return {values:all,individual,stats:statistics(region,all,threshold)};
}

// Cache only nonzero contributions. Keep the source order so each road
// sample receives the same additions as in the direct calculation.
export function createCalculator(region,reference) {
 const caches=region.lights.map(()=>new Map());
 const count=region.points.length;
 return (controls,{ambient=2,threshold=10,occlusion=true}={})=>{
  const values=new Float64Array(count);
  for(let j=0;j<region.lights.length;j++){
   const light=region.lights[j], c=controls[light.id]??initialControl(light);
   if(!c.enabled||c.powerPercent===0)continue;
   const key=[c.azimuth,c.tilt,c.beam,occlusion].join('/');
   const cache=caches[j];
   let field=cache.get(key);
   if(!field){
    const indices=[], contributions=[];
    const axis=direction(c.azimuth,c.tilt);
    const outer=Math.cos(c.beam*Math.PI/360), inner=Math.cos(c.beam*Math.PI/360*(1-light.blend));
    const factor=light.powerW/effectiveSolidAngle(c.beam,light.blend)*100/reference;
    const [lx,ly,lz]=light.position;
    for(let i=0;i<count;i++){
     const k=j*count+i;
     if(occlusion&&!(region.visibilityBytes[k>>3]&(1<<(k&7))))continue;
     const p=region.points[i], n=region.normals[i];
     const x=p[0]-lx, y=p[1]-ly, z=p[2]-lz, d2=x*x+y*y+z*z;
     if(d2<.04)continue;
     const inv=1/Math.sqrt(d2), dot=(x*axis[0]+y*axis[1]+z*axis[2])*inv;
     if(dot<=outer)continue;
     const incidence=Math.max(0,-(x*n[0]+y*n[1]+z*n[2])*inv);
     if(incidence===0)continue;
     let weight=1;
     if(dot<inner&&inner-outer>=1e-9){
      const f=(dot-outer)/(inner-outer);
      weight=f*f*(3-2*f);
     }
     indices.push(i);
     contributions.push(factor*incidence/d2*weight);
    }
    field={indices:Uint32Array.from(indices), contributions:Float64Array.from(contributions)};
    // Keep the baseline and a recently edited pose for each source.
    if(cache.size>=2)cache.delete(cache.keys().next().value);
    cache.set(key,field);
   }
   const ratio=c.powerPercent/100;
   for(let i=0;i<field.indices.length;i++){
    values[field.indices[i]]+=field.contributions[i]*ratio;
   }
  }
  for(let i=0;i<count;i++)values[i]+=ambient;
  return {values,stats:statistics(region,values,threshold)};
 };
}

export function statistics(region, values, threshold) {
  let sum=0,min=Infinity,dark=0;
  for(const v of values){sum+=v;min=Math.min(min,v);if(v<threshold)dark++;}
  let darkLength=0,sampledLength=0;
  for(const sample of region.routeSamples ?? []) {
    sampledLength+=sample.length;
    if(values[sample.point]<threshold)darkLength+=sample.length;
  }
  return {mean:values.length?sum/values.length:0,min:values.length?min:0,
    darkArea:dark*region.step**2,darkPercent:values.length?dark/values.length*100:0,
    darkLength,sampledLength,samples:values.length};
}

export function prepareAreaSamples(region,areas){
 return areas.map(area=>{
  const indices=[],lookup=new Map(),[cx,cy]=area.center_xy;
  region.points.forEach((p,i)=>{if(Math.hypot(p[0]-cx,p[1]-cy)<=area.radius_m){lookup.set(i,indices.length);indices.push(i);}});
  return {id:area.id,name:area.name,radiusM:area.radius_m,center:area.center_xy,indices,
   region:{step:region.step,routeSamples:(region.routeSamples??[]).filter(r=>lookup.has(r.point)).map(r=>({...r,point:lookup.get(r.point)}))}};
 });
}
export function summarizeAreas(prepared,values,threshold){
 return prepared.map(area=>({id:area.id,name:area.name,radiusM:area.radiusM,center:area.center,
  stats:statistics(area.region,Float64Array.from(area.indices,i=>values[i]),threshold)}));
}

export function failureRanking(region, result, controls, threshold) {
  return region.lights.map((light,j)=>{
    const control=controls[light.id]??initialControl(light);
    if(!control.enabled || light.virtual)return null;
    const remaining=Float64Array.from(result.values,(v,i)=>v-result.individual[j][i]);
    const stats=statistics(region,remaining,threshold);
    return {id:light.id,label:light.label,meanLoss:result.stats.mean-stats.mean,
      addedDarkArea:stats.darkArea-result.stats.darkArea,addedDarkLength:stats.darkLength-result.stats.darkLength};
  }).filter(Boolean).sort((a,b)=>b.addedDarkLength-a.addedDarkLength || b.addedDarkArea-a.addedDarkArea || b.meanLoss-a.meanLoss);
}

export function validateScenario(value, allowedIds) {
  if(!value || value.version!==1 || !Array.isArray(value.lights) || value.lights.length>1000)throw Error('Unsupported scenario format.');
  if(typeof value.name!=='string' || value.name.length>120)throw Error('Check the scenario name.');
  const globals=value.settings;
  if(!globals || !Number.isFinite(globals.ambient) || globals.ambient<0 || globals.ambient>50 ||
    !Number.isFinite(globals.threshold) || globals.threshold<0 || globals.threshold>200 || typeof globals.occlusion!=='boolean')throw Error('Invalid ambient light or analysis settings.');
  const clean={},seen=new Set();
  for(const row of value.lights) {
    if(!row || typeof row.id!=='string' || !allowedIds.has(row.id) || seen.has(row.id))throw Error('Duplicate or unknown light ID.');
    seen.add(row.id);
    if(typeof row.enabled!=='boolean')throw Error('Invalid on/off state.');
    for(const [key,low,high] of [['powerPercent',0,500],['azimuth',0,360],['tilt',0,85],['beam',5,170]]) {
      if(!Number.isFinite(row[key]) || row[key]<low || row[key]>high)throw Error('A light setting is outside its permitted range.');
    }
    clean[row.id]={enabled:row.enabled,powerPercent:row.powerPercent,azimuth:row.azimuth,tilt:row.tilt,beam:row.beam};
  }
  return {name:value.name,controls:clean,settings:{ambient:globals.ambient,threshold:globals.threshold,occlusion:globals.occlusion}};
}

export function scenario(name,controls,settings,regionId) {
  return {version:1,name,regionId,savedAt:new Date().toISOString(),
    settings:{ambient:settings.ambient,threshold:settings.threshold,occlusion:settings.occlusion},
    lights:Object.entries(controls).map(([id,values])=>({id,...values}))};
}
