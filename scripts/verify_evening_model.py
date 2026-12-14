"""Focused checks of new walls, a real parking opening and saved sign lighting."""
import hashlib
import json
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/evening_20261028'
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text())
baseline=json.loads((OUT/'facade_overrides_before_evening.json').read_text())
new=[p for p in profiles if p.get('integration_round')=='evening_20261028']
assert len(baseline)==56 and all(p in profiles for p in baseline)
assert len(new)==5 and len(profiles)==61
assert Path(bpy.data.filepath).resolve()==(OUT/'jochiwon_world.blend').resolve()
world=json.loads((ROOT/'data/processed/world_scene.json').read_text());buildings={b['official_id']:b for b in world['buildings']}
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=day
body_col=bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성'];body={o.get('official_id'):o for o in body_col.objects if o.get('official_id')}
facades=bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함']
report=dict(saved_file_reopened=True,previous56profiles_unchanged=True,new_candidate_wall_references=5,
    some_referenced_buildings=len({p['official_id'] for p in profiles})+3,profiled_walls=len(profiles),
    candidate_associations=len({p['official_id'] for p in profiles if p.get('candidate_status_preserved')}),new_heights={},partial_walls={},parking_checks={})

for spec in new:
    a1=spec['official_id'];b=buildings[a1];ob=body[a1];source=spec['photo_record']
    assert ob['height_basis']==b['height_basis'] and abs(ob['display_height_m']-b['display_height_m'])<.001
    assert abs(max(v.co.z for v in ob.data.vertices)-ob['ground_z']-b['display_height_m'])<.002
    assert abs(ob['ground_z_original']-b['ground_z'])<.001
    assert spec['candidate_status_preserved'] and not spec['local_mapping_review']['independent_review']
    assert source.get('official_id') is None and source.get('official_building_id') is None
    for rel in spec['local_mapping_review']['source_images']:
        path=ROOT/rel;assert path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==path.stem
    if spec['local_mapping_review'].get('source_record'):
        path=ROOT/spec['local_mapping_review']['source_record'];assert hashlib.sha256(path.read_bytes()).hexdigest()==path.stem
    profile=next(o for o in facades.objects if o.name.startswith('관측 전면 '+a1))
    assert json.loads(profile['provenance'])==spec
    localz=[v.co.z-ob['ground_z'] for v in profile.data.vertices]
    assert min(localz)>-.10 and max(localz)<=spec['observed_z_max_m']+.1
    report['new_heights'][a1]={'m':b['display_height_m'],'basis':b['height_basis']}
    report['partial_walls'][a1]={'reference_max_m':spec['observed_z_max_m'],'unobserved_scope':spec['unobserved_scope']}
    opening=spec.get('ground_opening')
    if opening:
        p,q=[Vector(b['points'][i]) for i in spec['edge']];t=(q-p).normalized();n=Vector((t.y,-t.x))
        xy=(p+q)/2+n;origin=Vector((xy.x,xy.y,ob['ground_z']+1.3))
        hit,at,_,_=ob.ray_cast(origin,Vector((-n.x,-n.y,0)),distance=50)
        if opening.get('mode')=='through':
            assert not hit,'Observed parking passage must pass through the body'
            generic=next(o for o in facades.objects if o.name.startswith('推定 외관 '+a1))
            for fraction in (.10,.20,.25,.40,.45,.55,.70,.75,.80,.90):
                at_xy=p+(q-p)*fraction+n
                ray_origin=Vector((at_xy.x,at_xy.y,ob['ground_z']+1.3))
                generic_hit,_,_,_=generic.ray_cast(ray_origin,Vector((-n.x,-n.y,0)),distance=50)
                assert not generic_hit,'Procedural rear window is floating across the parking opening at u='+str(fraction)
            upper=Vector((xy.x,xy.y,ob['ground_z']+4))
            upper_hit,at,_,_=ob.ray_cast(upper,Vector((-n.x,-n.y,0)),distance=50)
            assert upper_hit and abs((at-upper).length-1)<.02
            report['parking_checks'][a1]='open through body, upper wall retained; interior dimensions estimated'
        else:
            assert hit and abs((at-origin).length-5)<.02
            report['parking_checks'][a1]='4m assumed recess is genuinely open'

# Verify the source-specific curved canopy is curved in the saved geometry.
super_spec=next(s for s in new if s['official_id']=='1995225550463470113800000000')
b=buildings[super_spec['official_id']];p,q=[Vector(b['points'][i]) for i in super_spec['edge']];t=(q-p).normalized();n=Vector((t.y,-t.x))
profile=next(o for o in facades.objects if o.name.startswith('관측 전면 '+b['official_id']))
curve=[]
for v in profile.data.vertices:
    xy=Vector((v.co.x,v.co.y));out=(xy-p).dot(n);zz=v.co.z-body[b['official_id']]['ground_z']
    if .3<out<1.11 and 2.6<zz<3.21:curve.append((out,zz))
assert len(curve)>=36 and max(o for o,z in curve)>1.09
assert any(.8<o<.9 and z>3.0 for o,z in curve)
report['curved_canopy_saved']=True

# The same facade filter also affects the pre-existing Hanaro passage.
old_passage=next(p for p in baseline if p.get('ground_opening',{}).get('mode')=='through')
a1=old_passage['official_id'];b=buildings[a1];ob=body[a1]
p,q=[Vector(b['points'][i]) for i in old_passage['edge']];t=(q-p).normalized();n=Vector((t.y,-t.x))
generic=next(o for o in facades.objects if o.name.startswith('推定 외관 '+a1))
opening=old_passage['ground_opening']
for step in (.1,.3,.5,.7,.9):
    fraction=opening['u0']+(opening['u1']-opening['u0'])*step;xy=p+(q-p)*fraction+n
    hit,_,_,_=generic.ray_cast(Vector((xy.x,xy.y,ob['ground_z']+1.3)),Vector((-n.x,-n.y,0)),distance=50)
    assert not hit,'Previous Hanaro passage retains a floating generic window'
report['previous_hanaro_passage_clear_of_generic_windows']=True

fixtures=bpy.data.collections['05 공개 보안등 및 관측 시설 — 높이 출력 추정']
fixture_ids={o.get('id') for o in fixtures.objects if o.get('id')}
assert len(fixture_ids)==334 and fixture_ids=={f['id'] for f in world['fixtures']}
assert not fixture_ids.intersection({'H-NEW-POLE-80-0241','H-NEW-POLE-86-0301','H-F11'})
lights=bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님']
sign_lights=[o for o in lights.objects if o.get('source_building_candidate')]
assert len(sign_lights)==5 and len(lights.objects)==335
assert all(o.data.energy==15 and o.get('source_building_candidate')=='2003226185913452493500000000' for o in sign_lights)
assert day.view_layers[0].layer_collection.children[lights.name].exclude
assert not night.view_layers[0].layer_collection.children[lights.name].exclude
night_facades=bpy.data.collections['야간 외관 — 공유 도형과 별도 발광']
night_profile=next(o for o in night_facades.objects if o.name.startswith('관측 전면 2003226185913452493500000000'))
night_bulb=bpy.data.materials['야간 등기구 발광부 — 임의 밝기']
assert night_bulb in [slot.material for slot in night_profile.material_slots]
assert night_bulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value==8
assert abs(bpy.data.materials['임의 조명 발광부'].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value-.2)<.001
report.update(road_support_assemblies=334,new_placed_road_supports=0,photographed_sign_light_details=5,
    illustrative_light_objects=335,sign_output_w=15,output_not_measured=True,source_holds_preserved=True,
    saved_night_sign_emission_isolated=True)

# Evaluate the saved editable night scene, rather than only the build toggle.
bpy.context.window.scene=night
hand=next(s for s in new if s['official_id']=='2003226185913452493500000000')
night.camera=bpy.data.objects[hand['name']+' 관측면 검토']
night.render.filepath=str(OUT/'saved_scene_handoryeong_night.png');night.cycles.samples=20
bpy.ops.render.render(write_still=True)
report['saved_scene_night_render']='saved_scene_handoryeong_night.png'
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('EVENING_VALIDATED',json.dumps(report,ensure_ascii=False),flush=True)
