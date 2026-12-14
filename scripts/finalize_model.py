"""Light facade review views, pack fonts, and verify the saved regional model."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'sejong_five_neighborhoods.blend'))
scene=bpy.context.scene
# Text was inside the projecting sign beam: move it to the visible face.
for name,distance in [('영 웅 홈 피 스 텔',.19),('세영오피스텔',.53)]:
 o=bpy.data.objects.get(name)
 if o and not o.get('sign_face_fixed'):
  o.location += (o.rotation_euler.to_matrix()@Vector((0,0,1)))*distance
  o['sign_face_fixed']=True
prior={o:o.hide_render for o in scene.objects}
sun=next(o for o in scene.objects if o.type=='LIGHT' and o.data.type=='SUN')
sunrot=sun.rotation_euler.copy();sunenergy=sun.data.energy
roots=[o for o in bpy.data.collections['08 거리뷰 참고 외관 3동 — 세부 치수 추정'].objects if o.type=='EMPTY']
col=bpy.data.collections['10 상세 샘플 카메라와 설명']
labels=[o for o in col.objects if o.type=='FONT']
heading,sub,foot=labels
for cname in ['01 공식 높이 건물','02 높이 누락 윤곽','03 도로 중심선','04 보안등 위치 표지 — 높이와 밝기 미확인','05 요청한 다섯 구역','07 화면 설명']:
 for o in bpy.data.collections[cname].objects:o.hide_render=True
scene.cycles.samples=48;scene.render.resolution_x=1500;scene.render.resolution_y=1200
keys=['rich','hero','seyeong']
for root,key in zip(roots,keys):
 cam=bpy.data.objects[root.name+' 상세 카메라'];scene.camera=cam;s=cam.data.ortho_scale
 # Illumination is solely for inspection. It is never a measured field light.
 sun.rotation_euler=cam.rotation_euler;sun.data.energy=2.6
 for r in roots:
  for o in r.children:o.hide_render=(r!=root)
 for ob,body,size,y in [(heading,root.name,.026,.35),(sub,f"공식 높이 {root['official_height_m']}m · NAVER 거리뷰 2025.04 참고",.013,.32),(foot,'외관 참고 모델 · 세부 치수/층고 추정 · 미관측 면 중성 처리 · 실측 복원 아님',.011,-.36)]:
  ob.hide_render=False;ob.parent=cam;ob.location=(-s*.45,s*y,-s*.02);ob.rotation_euler=(0,0,0);ob.data.size=s*size;ob.data.body=body
 scene.render.filepath=str(OUT/('facade_'+key+'.png'));bpy.ops.render.render(write_still=True)
for o,v in prior.items():o.hide_render=v
sun.rotation_euler=sunrot;sun.data.energy=sunenergy
scene.camera=bpy.data.objects['00 전체 연결 구간'];scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.cycles.samples=24
scene.render.filepath=str(OUT/'sejong_five_neighborhoods_overview.png')
# Keep a small human-readable guide with the model itself.
guide=bpy.data.texts.get('사용 안내') or bpy.data.texts.new('사용 안내')
guide.clear();guide.write((ROOT/'README.md').read_text())
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   area.spaces.active.shading.color_type='MATERIAL'
   area.spaces.active.clip_end=15000
   area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'sejong_five_neighborhoods.blend'))
# Reopen the saved deliverable, so checks cover serialization and external assets.
bpy.ops.wm.open_mainfile(filepath=str(OUT/'sejong_five_neighborhoods.blend'))
s=bpy.context.scene
known=bpy.data.collections['01 공식 높이 건물'].objects
refs=bpy.data.collections['09 상세화 전 공식 도형 — 비교용 숨김'].objects
unknown=bpy.data.collections['02 높이 누락 윤곽'].objects
lights=bpy.data.collections['04 보안등 위치 표지 — 높이와 밝기 미확인'].objects
raw=json.loads((ROOT/'data/processed/neighborhood_scene.json').read_text())
expected={b['official_id']:b['height_m'] for b in raw['buildings'] if b['height_m']}
assert len(known)+len(refs)==765 and len(unknown)==1841 and len(lights)==326
assert all(abs(o.dimensions.z-expected[o['official_id']])<.001 for o in list(known)+list(refs))
assert all(abs(o.location.x-l['xy'][0])<.001 and abs(o.location.y-l['xy'][1])<.001 for o,l in zip(lights,raw['lights']))
assert all(f.packed_file for f in bpy.data.fonts if f.filepath and f.filepath!='<builtin>')
result={'reopened_saved_blend':True,'official_height_records':len(known)+len(refs),'missing_height_outlines':len(unknown),'unique_security_light_positions':len(lights),'source_height_match':True,'light_xy_match_within_mm':True,'photo_facade_samples':3,'external_fonts_packed':True,'scene_light_count':sum(o.type=='LIGHT' for o in s.objects),'physical_lighting_simulation':False}
(OUT/'final_model_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print('FINAL_VALIDATED',result)
