"""Check the saved fit and render a source-camera comparison and actual night."""
import json
import hashlib
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/dimension_fit_20261028'
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text());before=json.loads((OUT/'facade_overrides_before_fit.json').read_text())
measure=json.loads((OUT/'photo_measurements.json').read_text());ids={'2003226185913452493500000000','2014226164123452450900000000'}
assert len(profiles)==61 and all(p in profiles for p in before if p['official_id'] not in ids)
new={p['official_id']:p for p in profiles if p['official_id'] in ids}
body_col=bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성'];body={o.get('official_id'):o for o in body_col.objects if o.get('official_id')}
facades=bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함']
world=json.loads((ROOT/'data/processed/world_scene.json').read_text());bs={b['official_id']:b for b in world['buildings']}
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=day
for a1,s in new.items():
    ob=body[a1];assert ob['height_basis']=='official_A16'
    assert abs(max(v.co.z for v in ob.data.vertices)-ob['ground_z']-bs[a1]['display_height_m'])<.01
    assert s['candidate_status_preserved'] and s['dimension_fit_version']=='photo_fit_20261028'
    profile=next(o for o in facades.objects if o.name.startswith('관측 전면 '+a1));assert json.loads(profile['provenance'])==s
for key in ('hand','chaeum'):
    p=ROOT/measure[key]['source'];assert hashlib.sha256(p.read_bytes()).hexdigest()==p.stem

hand=new['2003226185913452493500000000'];a1=hand['official_id'];b=bs[a1];ob=body[a1]
p,q=[Vector(b['points'][i]) for i in hand['edge']];t=(q-p).normalized();n=Vector((t.y,-t.x));gz=ob['ground_z'];P=np.array(measure['hand']['bracket_fit']['projection_matrix_x_z_out'])
def projection(coords):
    v=np.c_[np.asarray(coords),np.ones(len(coords))]@P.T;return v[:,:2]/v[:,2:]
expected=np.array(measure['hand']['source_pixels']['lamp_heads']);lights=bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님']
lamps=sorted((o for o in lights.objects if o.get('source_building_candidate')==a1),key=lambda o:int(o.name.rsplit(' ',1)[-1]))
assert len(lamps)==5 and all(o.data.energy==15 for o in lamps)
actual=[]
for lo in lamps:
    xy=Vector(lo.location[:2]);actual.append([(xy-p).dot(t),lo.location.z+.06-gz,(xy-p).dot(n)-.17])
after_error=float(np.sqrt(np.mean((projection(actual)-expected)**2)))
old=next(p for p in before if p['official_id']==a1)
oldcoords=[[f['x_fraction']*measure['hand']['known_gis_width_m'],f['z'],.65-.17] for f in old['sign_lights']]
before_error=float(np.sqrt(np.mean((projection(oldcoords)-expected)**2)))
assert after_error<7 and after_error<before_error/3

chaeum=new['2014226164123452450900000000'];a1=chaeum['official_id'];b=bs[a1];ob=body[a1]
rp,rq=[Vector(b['points'][i]) for i in chaeum['edge']];rt=(rq-rp).normalized();rn=Vector((rt.y,-rt.x))
roof=[]
for u in (.10,.85):
    xy=rp+(rq-rp)*u-rn
    hit,at,_,_=ob.ray_cast(Vector((xy.x,xy.y,ob['ground_z']+18)),Vector((0,0,-1)),distance=30)
    assert hit;roof.append(at.z-ob['ground_z'])
assert abs(roof[0]-15.35)<.02 and abs(roof[1]-13.2)<.02
generic=next(o for o in facades.objects if o.name.startswith('推定 외관 '+a1))
for u in (.1,.2,.4,.5,.7,.9):
    xy=rp+(rq-rp)*u+rn;hit,*_=generic.ray_cast(Vector((xy.x,xy.y,ob['ground_z']+1.3)),Vector((-rn.x,-rn.y,0)),distance=50);assert not hit
fixtures=bpy.data.collections['05 공개 보안등 및 관측 시설 — 높이 출력 추정'];assert len([o for o in fixtures.objects if o.get('id')])==334 and len(lights.objects)==335
assert not any(o.get('id') in {'H-F11','H-NEW-POLE-80-0241','H-NEW-POLE-86-0301'} for o in fixtures.objects)
assert len(chaeum['windows'])==17 #13main windows plus4upper railing motifs

# Recreate the conditional source camera; photo/GIS correspondence and camera
# intrinsics are still assumptions. Store the camera for editable inspection.
h=measure['hand'];f=h['inferred_focal_px'];K=np.array([[f,0,1440],[0,f,900],[0,0,1.]])
R=np.linalg.inv(K)@P[:,:3];translation=np.linalg.inv(K)@P[:,3]
assert np.linalg.norm(R.T@R-np.eye(3))<1e-7 and np.linalg.det(R)>.99
axes=np.column_stack((np.r_[t,0],np.array([0,0,1]),np.r_[n,0]));origin=np.r_[np.array(p)+np.array(n)*.17,gz]
camera_location=origin+axes@(-R.T@translation);rotation=axes@R.T@np.diag([1,-1,-1])
name='사진 치수 대조 — 한도령 조건부 카메라'
cam=bpy.data.objects.get(name)
if cam is None:
    cam=bpy.data.objects.new(name,bpy.data.cameras.new(name));bpy.data.collections['08 낮 밤 검토 카메라'].objects.link(cam)
cam.location=camera_location.tolist();cam.rotation_euler=Matrix(rotation.tolist()).to_euler();cam.data.lens=f/2880*36;cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL';cam.data.clip_end=20000
cam['basis']='Conditional square-pixel camera/window/GIS-width fit. Not surveyed viewpoint; see photo_measurements.json.'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
day.camera=cam;day.render.resolution_x=1440;day.render.resolution_y=900;day.cycles.samples=20
bpy.context.view_layer.update()
projected=[]
for lo in lamps:
    head=lo.location+Vector((0,0,.06));co=world_to_camera_view(day,cam,head);projected.append([co.x*2880,(1-co.y)*1800])
camera_error=float(np.max(np.linalg.norm(np.array(projected)-projection(actual),axis=1)));assert camera_error<.1
hud=day.view_layers[0].layer_collection.children['09 화면 설명'];hud.exclude=True
day.render.filepath=str(OUT/'hand_source_camera_day.png');bpy.ops.render.render(write_still=True)
bpy.context.window.scene=night;night.camera=bpy.data.objects[hand['name']+' 관측면 검토'];night.cycles.samples=20
night.render.filepath=str(OUT/'saved_scene_hand_night.png');bpy.ops.render.render(write_still=True)
report=dict(saved_file_reopened=True,unchanged_profile_count=59,total_profiles=61,some_referenced_buildings=55,
    conditional_dimension_fits=2,official_max_heights_preserved=True,road_supports=334,illustrative_lights=335,
    fixture_fit_pixel_rms_before=before_error,fixture_fit_pixel_rms_after=after_error,
    pixel_error_is_fitting_residual_not_field_accuracy=True,blender_camera_projection_consistency_px=camera_error,
    chaeum_main_windows=13,chaeum_upper_railing_motifs=4,chaeum_body_roof_heights=roof,
    parking_generic_window_regression_passed=True,source_holds_preserved=True,
    sign_art='Editable source-ink contour geometry; no whole-facade photograph texture.',
    critical_limits=['Two conditional fits only; other buildings/fixtures retain earlier assumptions.','Candidate identity, reference-plane match, camera model and occluded bases not field verified.','Fixture thickness/short dimension/tilt and terrace setback/rear depth unmeasured.'])
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print('PHOTO_FIT_VALIDATED',json.dumps(report,ensure_ascii=False),flush=True)
