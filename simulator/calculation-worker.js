import {unpackVisibility,createCalculator,prepareAreaSamples,summarizeAreas} from './lighting.js';
let region,calculator,areas=[];
self.onmessage=({data})=>{
 try{
  if(data.type==='region'){region=unpackVisibility(data.region);calculator=createCalculator(region,data.reference);areas=prepareAreaSamples(region,data.areas??[]);return;}
  const start=performance.now();
  const current=calculator(data.controls,data.settings);
  const reference=calculator(data.referenceControls,{...data.referenceSettings,threshold:data.settings.threshold});
  const areaSummaries=summarizeAreas(areas,current.values,data.settings.threshold),referenceAreas=summarizeAreas(areas,reference.values,data.settings.threshold);
  self.postMessage({protocol:2,id:data.id,regionId:region.id,values:current.values,referenceValues:reference.values,areaSummaries,referenceAreas,
   stats:current.stats,referenceStats:reference.stats,elapsed:performance.now()-start},[current.values.buffer,reference.values.buffer]);
 }catch(error){self.postMessage({id:data.id,error:error.message});}
};
