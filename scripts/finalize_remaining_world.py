"""Preserve useful saved cameras, check new candidate walls, save and render the delivery."""
import json
import shutil
from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/remaining_scope_20261028'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'integrated/jochiwon_world.blend'))
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text())
before=json.loads((OUT/'facade_overrides_before_remaining.json').read_text())
assert len(profiles)==63 and all(s in profiles for s in before)
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)']
bpy.context.window.scene=day
camera_col=bpy.data.collections['08 낮 밤 검토 카메라']
farm_checkpoint=OUT/'farmland_only_checkpoint.blend'
if not farm_checkpoint.exists():shutil.copyfile(OUT/'jochiwon_world.blend',farm_checkpoint)
for source,pattern in [
    (ROOT/'output/dimension_fit_20261028/jochiwon_world.blend','사진 치수 대조'),
    (farm_checkpoint,'공식 팜맵 경계')]:
    with bpy.data.libraries.load(str(source),link=False) as (src,dst):
        dst.objects=[name for name in src.objects if pattern in name and name not in bpy.data.objects]
    for ob in dst.objects:
        if ob:camera_col.objects.link(ob)
west=next(s for s in profiles if s.get('render_id')=='seochang_restaurant_west')
world=json.loads((ROOT/'data/processed/world_scene.json').read_text())
b=next(b for b in world['buildings'] if b['official_id']==west['official_id'])
p,q=[Vector(b['points'][i]) for i in west['edge']];t=(q-p).normalized();n=Vector((t.y,-t.x))
center=Vector(west['camera_center']);pos=center+n*west['camera_distance']+t*west['camera_tangent_offset']
cam=next(o for o in camera_col.objects if o.type=='CAMERA' and o.name.startswith('서창해물칼국수 · 서측'))
cam.location=(pos.x,pos.y,b['ground_z']+west['camera_z'])
cam.rotation_euler=(Vector((center.x,center.y,b['ground_z']+west['camera_target_z']))-cam.location).to_track_quat('-Z','Y').to_euler()
for collection_name in ['03 창문 외장 추정 — 거리뷰 미검증 부분 포함','야간 외관 — 공유 도형과 별도 발광']:
    for ob in bpy.data.collections[collection_name].objects:
        if ob.get('provenance'):
            old=json.loads(ob['provenance'])
            if old.get('render_id')==west['render_id']:ob['provenance']=json.dumps(west,ensure_ascii=False)
body=next(o for o in bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성'].objects if o.get('official_id')==b['official_id'])
assert abs(max(v.co.z for v in body.data.vertices)-body['ground_z']-7.9)<.01
assert body['height_basis']=='official_A16'
source_profiles=[json.loads(o['provenance']) for o in bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함'].objects if o.name.startswith('관측 전면 ') and o.get('provenance')]
missing=[s for s in before if s not in source_profiles]
if missing:
    first=missing[0]
    candidates=[s for s in source_profiles if s.get('official_id')==first['official_id'] and s.get('edge')==first['edge']]
    print('PROFILE_PRESERVATION_DIAGNOSTIC',len(source_profiles),len(missing),first['official_id'],
          {k:(first.get(k),candidates[0].get(k)) for k in set(first)|set(candidates[0]) if first.get(k)!=candidates[0].get(k)} if candidates else 'no corresponding profile',flush=True)
assert len(source_profiles)==63 and not missing
for s in profiles:
    assert s in source_profiles
night['remaining_scope_status']='Whole scope incomplete.334ground assemblies; most heights still defaults. New unlocated street observations withheld. Brightness arbitrary.'
note=bpy.data.texts.new('이번 추가 범위와 남은 실측')
note.write('실제 공식 팜맵 농경지 경계·분류·필지별 영상시점 추가.\n기존55동 외관 보존, 서창 식당 후보1동2벽면 추가로56동/63벽면.\n서창 본체7.9m는 공식A16, 기준 사각형·낮은 서쪽날개·태양광 캐노피의 깊이·기울기·지지대 높이는 조건부 사진/GIS 추정. 현장 실측 아님.\n334개 지지체/335가상광원 보존. 새 관측3시설은 지도 접점·절대높이 미확정으로 배치하지 않음. 전체 가로등 설치·높이 계측 완료 아님.\n숙이네·율곡관은 후보 도형과 사진벽 일대일 대응 미확정으로 새 외관 미배치.\n')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
(OUT/'integration_validation.json').write_text(json.dumps(dict(
    old61profiles_preserved=True,new_candidate_buildings=1,new_candidate_wallprofiles=2,
    candidate_body_official_height_m=7.9,canonical_identity_promoted=False,
    some_referenced_buildings=56,wallprofiles=63,new_ground_fixtures=0,
    photo_height_survey_complete=False,whole_scope_complete=False,
    photo_fit_camera_preserved=any(o.name.startswith('사진 치수 대조') for o in camera_col.objects)),ensure_ascii=False,indent=2))
hud=bpy.data.collections.get('09 화면 설명')
if hud:hud.hide_render=True
south=next(o for o in camera_col.objects if o.type=='CAMERA' and o.name.startswith('서창해물칼국수·사나포차'))
rice=next(o for o in camera_col.objects if o.type=='CAMERA' and o.name.startswith('논 · 신안리'))
for name,scene,camera in [('seochang_south_day',day,south),('seochang_west_day',day,cam),
                          ('seochang_saved_night',night,south),('farmland_rice_day',day,rice)]:
    bpy.context.window.scene=scene;scene.camera=camera;scene.render.resolution_x=1440;scene.render.resolution_y=940
    scene.cycles.samples=20;scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True);print('FINAL_RENDERED',name,flush=True)
