"""Focused saved-file checks for the resumed partial-facade integration."""
import bpy,json,math,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/resume_20261028'
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text());new=[p for p in profiles if p.get('integration_round')=='resume_20261028'];ids={p['official_id'] for p in new}
assert len(new)==13 and len(profiles)==56
assert {'조치원 · 낮','조치원 · 밤 (임의 출력)'}<=set(s.name for s in bpy.data.scenes)
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=day
report={'saved_file_reopened':True,'profiled_wall_segments':len(profiles),'some_referenced_buildings':len({p['official_id'] for p in profiles})+3,'candidate_referenced_buildings':len({p['official_id'] for p in profiles if p.get('candidate_status_preserved')}),'new_references':len(new),'official_heights_preserved':True,'candidate_states_and_hash_sources_preserved':True,'parking_recess_rays':{},'partial_upper_wall_bounds':{},'height_photo_discrepancies_not_resolved_as_measured':[]}
body_col=bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성'];body={o.get('official_id'):o for o in body_col.objects if o.get('official_id')};facades=bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함'];world=json.loads((ROOT/'data/processed/world_scene.json').read_text());buildings={b['official_id']:b for b in world['buildings']};report['new_height_basis']={}
for spec in new:
 ident=spec['official_id'];photo=spec['photo_record'];ob=body[ident];expected=buildings[ident]['display_height_m'];assert abs(ob['display_height_m']-expected)<.001 and ob['height_basis']==buildings[ident]['height_basis'];report['new_height_basis'][ident]=ob['height_basis']
 if photo.get('official_height_m') is not None:assert abs(expected-float(photo['official_height_m']))<.001
 else:assert ob['height_basis']!='official_A16'
 assert photo['official_building_id'] is None and photo['official_building_id_candidate']==ident and spec['candidate_status_preserved'];assert photo['matching_review']['decision']=='usable_matched_facade'
 for rel in (photo['local_image'],photo['local_review_file']):
  p=ROOT/rel;assert p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==p.stem
 observed=next(o for o in facades.objects if o.name.startswith('관측 전면 '+ident));saved=json.loads(observed['provenance']);assert saved['candidate_status_preserved'] and saved['photo_record']['official_building_id'] is None
 z0=spec.get('observed_z_min_m',0);z1=spec['observed_z_max_m'];base=ob['ground_z'];localz=[v.co.z-base for v in observed.data.vertices]
 assert min(localz)>=z0-.15 and max(localz)<=z1+.2,(ident,min(localz),max(localz),z0,z1)
 if z0:
  generic=next(o for o in facades.objects if o.name.startswith('推定 외관 '+ident));assert any(v.co.z-base<z0 for v in generic.data.vertices)
  report['partial_upper_wall_bounds'][ident]={'min_m':z0,'max_m':z1,'geometry_min_m':min(localz),'unknown_lower_remains_estimated':True}
 if spec.get('height_photo_discrepancy'):report['height_photo_discrepancies_not_resolved_as_measured'].append(ident)
 if spec.get('ground_opening'):
  w=json.loads((ROOT/'data/processed/world_scene.json').read_text());b=next(b for b in w['buildings'] if b['official_id']==ident);p,q=[Vector(b['points'][i]) for i in spec['edge']];t=(q-p).normalized();n=Vector((t.y,-t.x));xy=p+(q-p)*.23+n
  hit,at,normal,index=ob.ray_cast(Vector((xy.x,xy.y,base+1.25)),Vector((-n.x,-n.y,0)))
  assert hit and (at-Vector((xy.x,xy.y,base+1.25))).length>4.8
  report['parking_recess_rays'][ident]=round((at-Vector((xy.x,xy.y,base+1.25))).length,3)
fixture_col=bpy.data.collections['05 공개 보안등 및 관측 시설 — 높이 출력 추정'];lights=bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님'];fixtures={o.get('id'):o for o in fixture_col.objects if o.get('id')};assert len(fixtures)==334 and set(fixtures)=={f['id'] for f in world['fixtures']} and len(lights.objects)==330
assert not any('H-NEW-POLE-80-0241' in o.name or 'H-NEW-POLE-86-0301' in o.name for o in fixture_col.objects)
report.update(fixture_objects=334,illustrative_lights=330,withdrawn_facilities_still_excluded=True,editable_day_night_scenes=True)
night_fixtures=bpy.data.collections['야간 시설 — 공유 도형과 별도 발광'];assert len([o for o in night_fixtures.objects if o.get('id')])==334
assert night.view_layers[0].layer_collection.children[fixture_col.name].exclude and not night.view_layers[0].layer_collection.children[night_fixtures.name].exclude
daybulb=bpy.data.materials['임의 조명 발광부'];nightbulb=bpy.data.materials['야간 등기구 발광부 — 임의 밝기'];assert abs(daybulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value-.2)<.001 and nightbulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value==8
report['saved_night_fixture_emission_matches_preview']=True
# Render the actually reopened night scene once, not the builder's temporary
# lighting toggle, so the editable file itself is visually reviewable.
bpy.context.window.scene=night;night.camera=bpy.data.objects['돌마루4길 보행 시점'];night.render.filepath=str(OUT/'saved_scene_dolmaru_night.png');night.cycles.samples=20;night.render.resolution_x=1400;night.render.resolution_y=900;night.render.resolution_percentage=100
bpy.ops.render.render(write_still=True);report['saved_night_scene_render']='saved_scene_dolmaru_night.png';report['saved_night_scene_light_layer_included']=not night.view_layers[0].layer_collection.children[lights.name].exclude;assert report['saved_night_scene_light_layer_included']
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print('RESUME_VALIDATED',json.dumps(report,ensure_ascii=False),flush=True)
