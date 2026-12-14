"""Check the changed saved model and keep a full-height candidate preview."""
import hashlib
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/rigorous_20261028'
path=OUT/'jochiwon_refined.blend';bpy.ops.wm.open_mainfile(filepath=str(path))
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)']
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text())
before=json.loads((OUT/'facade_overrides_before_broadcast.json').read_text())
world=json.loads((ROOT/'data/processed/world_scene.json').read_text());bm={b['official_id']:b for b in world['buildings']}
fronts=bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함']
neutral_ids={s['official_id'] for s in profiles if s.get('neutral_unobserved_remainder')}
for ob in bpy.data.objects:
    if ob.name.startswith('推定 외관 ') and ob.get('official_id') in neutral_ids:
        ob.hide_render=True;ob.hide_viewport=True
        ob['visibility_basis']='Unobserved remainder kept neutral; procedural windows/AC are hidden, not represented as photo evidence.'
    if ob.name.startswith('관측 전면 ') and ob.get('provenance'):
        old=json.loads(ob['provenance'])
        if old.get('official_id') in neutral_ids:
            new=next(s for s in profiles if s.get('render_id')==old.get('render_id'))
            assert {k:v for k,v in old.items() if k!='neutral_unobserved_remainder'}=={k:v for k,v in new.items() if k!='neutral_unobserved_remainder'}
            ob['provenance']=json.dumps(new,ensure_ascii=False)
actual=[json.loads(ob['provenance']) for ob in fronts.objects if ob.name.startswith('관측 전면 ') and ob.get('provenance')]
assert len(actual)==len(profiles) and all(spec in actual for spec in profiles)
assert len(before)==63 and all(spec in actual for spec in before)
body=bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성']
official_checks=0
for ob in body.objects:
    if ob.get('height_basis')=='official_A16':
        height=max(v.co.z for v in ob.data.vertices)-ob['ground_z']
        assert abs(height-bm[ob['official_id']]['height_m'])<.002,(ob.name,height)
        official_checks+=1
fixtures=[ob for ob in bpy.data.collections['05 공개 보안등 및 관측 시설 — 높이 출력 추정'].objects if ob.get('id')]
assert len(fixtures)==334
assert not {ob['id'] for ob in fixtures}&{'H-F11','H-NEW-POLE-80-0241','H-NEW-POLE-86-0301'}
lights=bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님']
assert len(lights.objects)==335
signlights=[ob for ob in lights.objects if ob.get('source_building_candidate')=='2003226185913452493500000000']
assert len(signlights)==5 and all(ob.data.energy==15 for ob in signlights)
sign_count=0
for ob in bpy.data.objects:
    if ob.type=='FONT' and ob.name.startswith('관측 간판 '):
        for slot in ob.material_slots:
            if slot.material and slot.material.use_nodes:
                assert slot.material.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value==0
        sign_count+=1
details=bpy.data.collections['13 사진 참고 간판 받침과 표면 — 깊이 미측량']
assert len(details.objects)==2
for ob in details.objects:
    spec=json.loads(ob['provenance']);s=next(s for s in profiles if s['official_id']==spec['official_id_candidate'] and s['edge']==spec['edge'])
    expected=min(v[1] for v in spec['wall_polygon_u_z_m'])+bm[spec['official_id_candidate']]['ground_z']+s.get('ground_offset_m',0)
    assert abs(min(v.co.z for v in ob.data.vertices)-expected)<.0001
    assert hashlib.sha256((ROOT/spec['source']).read_bytes()).hexdigest()==Path(spec['source']).stem
    # All prism faces must point away from its centroid.
    center=sum((v.co for v in ob.data.vertices),Vector())/len(ob.data.vertices)
    assert all((face.center-center).dot(face.normal)>0 for face in ob.data.polygons)
assert all(details.name in scene.collection.children for scene in [day,night])
assert all('10 공식 팜맵 농경지 — 필지별 촬영연도 보존' in scene.collection.children for scene in [day,night])
cameras=bpy.data.collections['08 낮 밤 검토 카메라']
hand=next(ob for ob in cameras.objects if ob.name.startswith('사진 치수 대조'))
broadcast=next(ob for ob in cameras.objects if ob.type=='CAMERA' and ob.name.startswith('세종방송 · 교차로'))
broadcast.data.ortho_scale=39
broadcast['preview_basis']='Review framing fits22.7m body at1600x1000; not measured street camera.'
day.camera=hand;night.camera=hand
note=bpy.data.texts.get('엄밀화 작업의 현재 범위') or bpy.data.texts.new('엄밀화 작업의 현재 범위')
note.clear();note.write('다섯 구역 전체2606동 유지. 사진을 일부 참고한57동/67면, 전면·후면 모두 검증된 건물0동. 나머지2549동 외관은 미관측 추정입니다.\n새 세종방송 남측 정면·동측 루버·타워2면은 단일 지번·두 파노라마 및 지도에 따른 후보 정합이며 법적 동일성·참조 높이/벽 끝점·정확 치수 미확정. 후면은 미복원입니다. 루버/타워의 분할·단면과 치수는 사진 참고 추정입니다.\n사진 참고 창309개 모티프의 테두리를 입체화. 두 간판 받침은 사진 윤곽을 기존 조건부 평면으로 옮긴 형태이며 깊이/모서리는 미측량.\n미확인 흰 간판 글자의 자체 발광을 제거했습니다. 사진에 있는 한도령 간판등5개는 유지했고 광량15W는 임의입니다.\n334개 지지체와335개 가상광원 유지, 이번에 추가 배치된 지지체0. 대부분 지지체 높이와 암 방향·야간 점등 상태는 가정입니다.\n논·밭·과수·시설 필지2086개는 공식 팜맵 경계이나 작물·재료 표현과 논두렁 높이를 실측한 것은 아닙니다. 지형은 필터링한30m DSM입니다.\n새 내창2길30의 세 파노라마는 보관했지만 카메라/높이 계산이 일관되지 않아 그 치수를 확정 반영하지 않았습니다.\nAAA 완성·전수 사진검증·현장 실측 완료 상태가 아닙니다. 원본·공식·관측·추정·보류 근거를 유지합니다.\n')
for scene in [day,night]:
    scene['whole_scope_photo_verified']=False
    scene['some_photo_referenced_buildings']=57
    scene['not_photo_observed_buildings']=2549
bpy.context.window.scene=day
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(path))
report=dict(saved_source_reopened=True,existing63profiles_preserved=True,total_profiles=len(profiles),
    some_photo_referenced_buildings=57,all_sides_photo_verified=0,not_photo_observed_buildings=2549,
    official_generated_body_height_checks=official_checks,ground_supports=334,illustrative_lights=335,
    source_sign_lights=5,non_emissive_sign_text_objects=sign_count,
    source_sign_brackets=2,bracket_prism_normals_outward=True,bracket_ground_offset_matches_profile=True,
    shared_day_night_details=True,farmland_preserved_in_both_scenes=True,
    new_candidate_unobserved_remainder_neutral=True,
    new_metric_height_admissions=0,new_ground_facilities=0,whole_scope_complete=False)
(OUT/'saved_model_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('SAVED_REFINED_VALIDATED',json.dumps(report),flush=True)
if '--skip-renders' in sys.argv:raise SystemExit(0)
hud=bpy.data.collections.get('09 화면 설명')
if hud:hud.hide_render=True
day.camera=broadcast;day.cycles.samples=48;day.render.resolution_x=1600;day.render.resolution_y=1000
day.render.filepath=str(OUT/'sejong_broadcast_day.png')
bpy.ops.render.render(write_still=True);print('FULL_HEIGHT_BROADCAST_RENDERED',flush=True)
