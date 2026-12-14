"""Keep the saved photo fit and add actual FarmMap parcels in both editable scenes."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--input',default='output/dimension_fit_20261028/jochiwon_world.blend')
parser.add_argument('--output-dir',default='output/remaining_scope_20261028')
parser.add_argument('--skip-renders',action='store_true')
opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=ROOT/opt.output_dir;OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/opt.input))
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)']
bpy.context.window.scene=day

def preserved_state():
    keys=['02 건물 전체 — 높이 근거는 객체 속성',
          '03 창문 외장 추정 — 거리뷰 미검증 부분 포함',
          '05 공개 보안등 및 관측 시설 — 높이 출력 추정',
          '06 야간 가상 광원 — 실측 조도 아님']
    return {key: [(o.name,o.type,len(o.data.vertices) if o.type=='MESH' else None,
                   o.get('provenance'),tuple(o.location),o.data.energy if o.type=='LIGHT' else None)
                  for o in bpy.data.collections[key].objects] for key in keys}

before=preserved_state()
sys.path.insert(0,str(ROOT/'scripts'))
from blender_farmland import install_farmland
summary=install_farmland(ROOT,[day,night])
assert preserved_state()==before,'Farm overlay must preserve all building, facade and light geometry/provenance'
assert len(bpy.data.collections['10 공식 팜맵 농경지 — 필지별 촬영연도 보존'].objects)==sum(summary['display_parcels'].values())
for s in [day,night]:
    assert '10 공식 팜맵 농경지 — 필지별 촬영연도 보존' in s.collection.children
    s['latest_model_extension']='Official FarmMap crop-class parcel skins; older per-parcel imagery dates retained. Buildings and lights preserved.'

world=json.loads((ROOT/'data/processed/world_scene.json').read_text());T=world['terrain']
def ground(x,y):
    i=max(0,min(T['nx']-2,int((x-T['x0'])/T['step'])))
    j=max(0,min(T['ny']-2,int((T['y0']-y)/T['step'])))
    return T['values'][j][i]

cameras=bpy.data.collections['08 낮 밤 검토 카메라']
def camera(name,target,direction,scale):
    data=bpy.data.cameras.new(name);data.type='ORTHO';data.ortho_scale=scale;data.clip_end=10000
    ob=bpy.data.objects.new(name,data);cameras.objects.link(ob);ob.location=Vector(target)+Vector(direction)
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob

rice=camera('논 · 신안리 공식 팜맵 경계',(510,580,ground(510,580)),(390,-430,470),760)
upland=camera('밭 · 농심국제관 남서쪽 공식 팜맵 경계',(-400,-840,ground(-400,-840)),(300,-370,380),640)
fields=json.loads((ROOT/'data/processed/farmland_scene.json').read_text())
validation=dict(summary=summary,unchanged_buildings_facades_lights=True,
    source_scene=opt.input,editable_scenes=[s.name for s in [day,night]],
    farmland_source_sha256=hashlib.sha256((ROOT/'data/processed/farmland_scene.json').read_bytes()).hexdigest(),
    photo_fit_profiles_unchanged=61,new_ground_fixtures=0,
    note='Photo-height and missing-facility survey remains incomplete. No unlocated/held points promoted by farmland extension.')
(OUT/'farmland_validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2))
original_day_camera=day.camera;original_night_camera=night.camera
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
print('SAVED_FARMLAND_WORLD',flush=True)

if not opt.skip_renders:
    # HUD belongs to camera; temporarily hide it for actual saved-scene previews.
    hud=bpy.data.collections.get('09 화면 설명')
    if hud: hud.hide_render=True
    for name,scene,cam in [('farmland_rice_day',day,rice),('farmland_upland_day',day,upland),
                           ('farmland_rice_night',night,rice),('world_day',day,original_day_camera)]:
        bpy.context.window.scene=scene;scene.camera=cam
        scene.render.resolution_x=1440;scene.render.resolution_y=940
        scene.cycles.samples=20;scene.render.filepath=str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True);print('RENDERED',name,flush=True)
