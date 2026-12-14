"""Export a batched geographic3D overview from saved source geometry.

Generic unobserved facade meshes, trees and wires remain omitted. Existing
photo-referenced fronts and frames retain their source model's geometry.
No source file, analytical samples, heights or facility positions are changed.
"""
from pathlib import Path
import argparse,bpy,json,hashlib,sys,time
p=argparse.ArgumentParser();p.add_argument('--data-dir',default='simulator/data');p.add_argument('--world-scene',default='data/processed/world_scene.json');opt=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/opt.data_dir;start=time.monotonic()
manifest=json.loads((OUT/'manifest.json').read_text());data=json.loads((OUT/'all.json').read_text());cx,cy=data['center'];source=ROOT/manifest['sourceBlend']
bpy.ops.wm.open_mainfile(filepath=str(source));day=bpy.data.scenes['조치원 · 낮'];bpy.context.window.scene=day;depsgraph=bpy.context.evaluated_depsgraph_get()
prefixes=('01 실제 표고','02 건물 전체','03 창문 외장 추정','04 도로','05 공개 보안등','08 거리뷰 참고 외관 3동','10 공식 팜맵','11 OSM 실제 수면','12 OSM 하천 선형','12 사진 참고 창틀','13 사진 참고 간판','14 사진 대조 지면','15 사진 관측 건물 후보')
selected=[col for col in bpy.data.collections if col.name.startswith(prefixes)]
display_candidates=[]
for col in selected:
 if not col.name.startswith('15 사진 관측 건물 후보'):continue
 for item in json.loads(col.get('display_candidate_manifest','[]')):
  assert item['displayOnly'] is True and item['includedInNumericOcclusion'] is False
  display_candidates.append(item)
print('OVERVIEW_COLLECTIONS',[c.name for c in selected],flush=True)
groups={};seen=set();counts={};triangles=0;frontage_profiles=0;frontage_ids=set();source_detail_objects=0
for col in selected:
 count=0
 for ob in col.all_objects:
  if ob in seen or ob.type not in ('MESH','CURVE','FONT') or ob.hide_render or not ob.visible_get(view_layer=day.view_layers[0]):continue
  # Keep photo-referenced fronts; the same collection also contains thousands
  # of unobserved procedural windows which remain excluded from this overview.
  if col.name.startswith('03 ') and not ob.get('provenance') and not ob.name.startswith('관측 간판 '):continue
  seen.add(ob);count+=1;evaluated=ob.evaluated_get(depsgraph);mesh=evaluated.to_mesh()
  if not mesh:continue
  if col.name.startswith('03 ') and ob.get('provenance'):
   profile=json.loads(ob['provenance']);frontage_profiles+=1;frontage_ids.add(profile['official_id'])
  if col.name.startswith(('03 ','12 사진','13 사진')):source_detail_objects+=1
  verts=[ob.matrix_world@v.co for v in mesh.vertices];by_mat={}
  for face in mesh.polygons:by_mat.setdefault(face.material_index,[]).append(tuple(face.vertices))
  for index,faces in by_mat.items():
   original=ob.material_slots[index].material if index<len(ob.material_slots) else None
   color=tuple(original.diffuse_color) if original else (.3,.35,.4,1)
   if original and original.use_nodes:
    bs=original.node_tree.nodes.get('Principled BSDF')
    if bs and not bs.inputs['Base Color'].is_linked:color=tuple(bs.inputs['Base Color'].default_value)
    brick=next((n for n in original.node_tree.nodes if n.type=='TEX_BRICK'),None)
    if brick:color=tuple((brick.inputs['Color1'].default_value[k]+brick.inputs['Color2'].default_value[k])/2 for k in range(4))
   # The facade shaders' procedural/photo links are not baked into a map asset.
   key=(col.name[:2],tuple(round(v,3) for v in color[:3]));g=groups.setdefault(key,dict(vertices=[],faces=[],color=(*color[:3],1)))
   used=sorted({i for face in faces for i in face});offset=len(g['vertices']);mapping={i:offset+j for j,i in enumerate(used)}
   g['vertices'].extend((verts[i].x-cx,verts[i].y-cy,verts[i].z) for i in used);g['faces'].extend(tuple(mapping[i] for i in face) for face in faces);triangles+=sum(len(f)-2 for f in faces)
  evaluated.to_mesh_clear()
 counts[col.name]=count
print('OVERVIEW_GEOMETRY',counts,'material batches',len(groups),'triangles',triangles,flush=True)
world=json.loads((ROOT/opt.world_scene).read_text())
excluded=set(world.get('building_presence_review',{}).get('excluded_ids',[]))
assert not any(o.get('official_id') in excluded for o in bpy.data.objects),'Excluded source mass remains in Blender'
# Three original photo-model replacements suppress their ordinary bodies;
# the foundation batch contributes one further object in this collection.
assert counts.get('02 건물 전체 — 높이 근거는 객체 속성',0)>=len(world['buildings'])-3,'Unexpected missing building collection'
assert counts.get('04 도로 — 실제 중심선과 일부 추정 폭',0)>0,'Missing source roads'
assert triangles<2000000,'Inspect geometry before creating an overlarge web asset'
scene=bpy.data.scenes.new('전체 GIS 개략3D — 광량은 분석 히트맵');bpy.context.window.scene=scene
for k,g in groups.items():
 mesh=bpy.data.meshes.new('Overview '+str(k));mesh.from_pydata(g['vertices'],[],g['faces']);mesh.update();ob=bpy.data.objects.new('Overview '+str(k),mesh);scene.collection.objects.link(ob)
 if k[0] in ('01','04','10','11','12','14'):
  for polygon in mesh.polygons:polygon.use_smooth=True
 mat=bpy.data.materials.new('Overview '+str(k));mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=g['color'];bs.inputs['Roughness'].default_value=1;mesh.materials.append(mat)
 ob['context_view_not_photoreal']=True;ob['source_collection_group']=k[0]
bpy.ops.export_scene.gltf(filepath=str(OUT/'all-overview.glb'),export_format='GLB',use_active_scene=True,export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
report=dict(sourceBlend=manifest['sourceBlend'],sourceSha256=hashlib.sha256(source.read_bytes()).hexdigest(),datasetId=manifest['datasetId'],center=data['center'],sourceObjects=counts,batches=len(groups),triangles=triangles,glbBytes=(OUT/'all-overview.glb').stat().st_size,kind='batched source-model geographic overview; analytical road heatmap supplies brightness, no physical preview spotlights',limits=['No complete facades or all-sides photo verification','Most building and fixture heights still assumed','No native nighttime light/shadow solution in the geographic overview; detailed tiles retain that renderer'])
report['geometryRevision']=manifest.get('geometryRevision',manifest['datasetId'])
report['buildingPresenceReview']=world.get('building_presence_review')
detail=dict(displayRevision=hashlib.sha256(source.read_bytes()+Path(__file__).read_bytes()).hexdigest()[:20],sourceReferencedFrontageObjects=frontage_profiles,sourceReferencedBuildingIds=sorted(frontage_ids),sourceDetailObjects=source_detail_objects,genericUnobservedFacadeMeshesIncluded=False,photographicTexturesUsed=False,fieldMeasuredDimensions=False,canonicalBuildingIdentitiesNewlyVerified=False,numericLightingChanged=False)
report['sourceFrontageDetail']=detail
manifest['overviewDetail']=detail
manifest['displayOnlyObservedBuildings']=display_candidates
report['displayOnlyObservedBuildings']=display_candidates
(OUT/'all-overview.metadata.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
overview_path=OUT/'overview.json'
overview=json.loads(overview_path.read_text());overview['displayOnlyObservedBuildings']=display_candidates
overview_path.write_text(json.dumps(overview,ensure_ascii=False,separators=(',',':'))+'\n')
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print('OVERVIEW3D_EXPORTED',report['glbBytes'],'bytes',round(time.monotonic()-start,1),'seconds',flush=True)
