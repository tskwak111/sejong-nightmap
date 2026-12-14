"""Improve contact and observed window motifs without claiming new observations.

Source footprint/height/location/candidate/HOLD attributes are preserved.
Window frame depth and material microstructure are explicitly visual assumptions.
"""
import argparse
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--input',default='output/remaining_scope_20261028/jochiwon_world.blend')
parser.add_argument('--output-dir',default='output/rigorous_20261028')
parser.add_argument('--skip-renders',action='store_true')
parser.add_argument('--views',help='Comma-separated named renders; omitted renders all four views')
opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=ROOT/opt.output_dir;OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/opt.input
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=day
camera_collection=bpy.data.collections['08 낮 밤 검토 카메라']
if not any(ob.name.startswith('사진 치수 대조') for ob in camera_collection.objects):
    previous=ROOT/'output/remaining_scope_20261028/jochiwon_world.blend'
    with bpy.data.libraries.load(str(previous),link=False) as (src,dst):
        dst.objects=[name for name in src.objects if ('사진 치수 대조' in name or '공식 팜맵 경계' in name) and name not in bpy.data.objects]
    for ob in dst.objects:
        if ob:camera_collection.objects.link(ob)
roads=json.loads((ROOT/'data/processed/road_surface_meshes.json').read_text())
names={'asphalt':'OSM 중심선에서 만든 도로 — 폭 일부 추정','sidewalk':'주요도로 보도 — 배치 추정','markings':'중앙 차선 — 배치 추정'}
area_check={}
for item in roads['surfaces']:
    ob=bpy.data.objects[names[item['kind']]];old=ob.data
    mesh=bpy.data.meshes.new(ob.name+' · 지형 접합')
    mesh.from_pydata(item['vertices'],[],item['triangles']);mesh.update()
    for m in old.materials:mesh.materials.append(m)
    ob.data=mesh
    if old.users==0:bpy.data.meshes.remove(old)
    area=0
    for face in mesh.polygons:
        a,b,c=[mesh.vertices[k].co for k in face.vertices]
        area+=abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))*.5
    assert abs(area-item['xy_area_m2'])<.1,(item['kind'],area,item['xy_area_m2'])
    area_check[item['kind']]=dict(source_xy_area_m2=item['xy_area_m2'],mesh_xy_area_m2=area,faces=len(mesh.polygons))
    ob['source_position_policy']=roads['xy_policy'];ob['elevation_basis']=roads['vertical_policy']
    ob['display_offset_m']=item['display_offset_m'];ob['photo_verified_road_width']=False
    for modifier in list(ob.modifiers):
        if modifier.name.startswith('지표까지 닫는 시각용 단면'):ob.modifiers.remove(modifier)
    if item['kind'] in ('asphalt','sidewalk'):
        solid=ob.modifiers.new('지표까지 닫는 시각용 단면 — 실측 아님','SOLIDIFY')
        solid.thickness=item['display_offset_m'];solid.offset=-1
        ob['section_basis']='Closes display offset down to ground; visual model section, not measured road/curb construction thickness.'

world=json.loads((ROOT/'data/processed/world_scene.json').read_text());buildings={b['official_id']:b for b in world['buildings']}
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text())
before_provenance={o.name:o.get('provenance') for o in bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함'].objects}
old_collection=bpy.data.collections.get('12 사진 참고 창틀 입체화 — 깊이 미측량')
if old_collection:
    for ob in list(old_collection.objects):bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.collections.remove(old_collection)
collection=bpy.data.collections.new('12 사진 참고 창틀 입체화 — 깊이 미측량')
for scene in [day,night]:scene.collection.children.link(collection)
count=0;arched=0
for spec in profiles:
    b=buildings[spec['official_id']];p,q=[Vector(b['points'][i]) for i in spec['edge']]
    t=(q-p).normalized();n=Vector((t.y,-t.x));W=(q-p).length
    gz=b['ground_z']+spec.get('ground_offset_m',0);verts=[];faces=[]
    def box(center,width,height):
        x,z=center;start=len(verts)
        for out in (.21,.29):
            for u,v in [(-width/2,-height/2),(width/2,-height/2),(width/2,height/2),(-width/2,height/2)]:
                at=p+t*(x+u)+n*out;verts.append((at.x,at.y,gz+z+v))
        for ids in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:faces.append(tuple(start+k for k in ids))
    mat=bpy.data.materials.new('사진 참고 창틀 금속 — '+spec['official_id']+' '+str(spec['edge']));mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*spec.get('frame_color',[.025,.03,.033]),1)
    bs.inputs['Metallic'].default_value=.55;bs.inputs['Roughness'].default_value=.32
    for win in spec['windows']:
        x=win['x_fraction']*W;z=win['z'];width=win['width_fraction']*W;height=win['height'];count+=1
        if win.get('shape')=='arch':
            arched+=1
            curve=bpy.data.curves.new('사진 참고 아치 창틀','CURVE');curve.dimensions='3D';curve.bevel_depth=.03;curve.bevel_resolution=2
            radius=(width+.06)/2;bottom=z-height/2-.03;top=z+height/2+.03;cap=top-radius
            points=[(-radius,bottom),(radius,bottom)]+[(radius*math.cos(k*math.pi/32),cap+radius*math.sin(k*math.pi/32)) for k in range(33)]
            spline=curve.splines.new('POLY');spline.points.add(len(points)-1);spline.use_cyclic_u=True
            for point,(u,v) in zip(spline.points,points):
                at=p+t*(x+u)+n*.27;point.co=(at.x,at.y,gz+v,1)
            ob=bpy.data.objects.new('관측 아치 창틀 '+spec['official_id'],curve);collection.objects.link(ob);curve.materials.append(mat)
            ob['source_profile_edge']=json.dumps(spec['edge']);ob['profile_basis']='Existing photo-referenced arch motif; depth/profile section unmeasured.'
            continue
        for zz in (z-height/2-.03,z+height/2+.03):box((x,zz),width+.12,.06)
        for xx in (x-width/2-.03,x+width/2+.03):box((xx,z),.06,height)
    if faces:
        mesh=bpy.data.meshes.new('사진 참고 창틀 '+spec['official_id']);mesh.from_pydata(verts,[],faces);mesh.materials.append(mat);mesh.update()
        ob=bpy.data.objects.new('관측 창틀 입체 '+spec['official_id']+' '+str(spec['edge']),mesh);collection.objects.link(ob)
        bevel=ob.modifiers.new('시각 표현용1mm 모서리','BEVEL');bevel.width=.001;bevel.segments=2
        ob['official_id_candidate']=spec['official_id'];ob['source_edge']=json.dumps(spec['edge'])
        ob['geometry_basis']='Existing window motif positions and6cm outer frame border retained;8cm frame depth and1mm edge bevel are unmeasured visualization assumptions.'
        ob['photo_record_id']=spec.get('photo_record',{}).get('id','')
assert before_provenance=={o.name:o.get('provenance') for o in bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함'].objects}
sys.path.insert(0,str(ROOT/'scripts'))
from blender_source_details import install_source_details
source_details=install_source_details(ROOT,[day,night])

# Sign letters previously inherited an emissive HUD material. Daytime lettering
# is evidence for its shape/color, not for a luminous sign. Keep the real
# photographed sign-light objects and their separately authorized output.
white=bpy.data.materials.get('화면 설명')
sign_white=bpy.data.materials.get('관측 흰 글자 — 발광 미확인')
if sign_white is None:
    sign_white=white.copy();sign_white.name='관측 흰 글자 — 발광 미확인'
    sign_white.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=0
sign_white['illumination_basis']='White daytime lettering; self-illumination unobserved, so emission disabled.'
corrected_sign_objects=[]
for ob in bpy.data.objects:
    if ob.type=='FONT' and ob.name.startswith('관측 간판 '):
        for slot in ob.material_slots:
            if slot.material==white:
                slot.material=sign_white;corrected_sign_objects.append(ob.name)
        ob['self_illumination_observed']=False

# Microstructure affects the material appearance, not the surveyed geometry.
asphalt=bpy.data.materials.get('아스팔트')
if asphalt:
    nodes=asphalt.node_tree.nodes
    for node in nodes:
        if node.type=='TEX_NOISE':node.inputs['Scale'].default_value=400
        if node.type=='BUMP':node.inputs['Distance'].default_value=.0012
    asphalt['microstructure_basis']='Illustrative material grain; not sampled or measured from this road.'

partial_count=len({spec['official_id'] for spec in profiles})+3
summary=dict(road_surfaces=area_check,observed_window_motifs_extruded=count,arched_motifs=arched,
    source_details=source_details,
    new_photo_verified_buildings=0,new_ground_fixtures=0,source_profiles=len(profiles),
    frame_depth_field_measured=False,whole_scope_photo_verified=False,
    sign_letters_with_unobserved_emission_removed=corrected_sign_objects,
    source_blend=str(SOURCE.relative_to(ROOT)),some_referenced_buildings=partial_count,
    coverage=f'{partial_count}partial-reference buildings;{len(world["buildings"])-partial_count}unobserved;0all-sidesverified')
for scene in [day,night]:scene['rigorous_refinement_json']=json.dumps(summary,ensure_ascii=False)
for ob in camera_collection.objects:
    if ob.type=='CAMERA' and ob.name.startswith('세종방송 · 교차로'):
        spec=next(s for s in profiles if s.get('render_id')=='sejong_broadcast_south_candidate')
        b=buildings[spec['official_id']];p,q=[Vector(b['points'][i]) for i in spec['edge']]
        t=(q-p).normalized();n=Vector((t.y,-t.x));center=(p+q)/2
        at=center+n*25+t*13;target=Vector((center.x,center.y,b['ground_z']+11.8))
        ob.location=(at.x,at.y,target.z);ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler()
        ob.data.ortho_scale=39
        ob['preview_basis']='Illustrative southeast review camera, not a surveyed street-view viewpoint.'
(OUT/'geometry_refinement.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_refined.blend'))
print('REFINED_SAVED',summary,flush=True)
if opt.skip_renders:raise SystemExit(0)
hud=bpy.data.collections.get('09 화면 설명')
if hud:hud.hide_render=True
cameras=bpy.data.collections['08 낮 밤 검토 카메라']
source_cam=next(o for o in cameras.objects if o.type=='CAMERA' and o.name.startswith('사진 치수 대조'))
south=next(o for o in cameras.objects if o.type=='CAMERA' and o.name.startswith('서창해물칼국수·사나포차'))
views=[('hand_source_day',day,source_cam),('seochang_day',day,south),('seochang_night',night,south),('hand_source_night',night,source_cam)]
broadcast=next((o for o in cameras.objects if o.type=='CAMERA' and o.name.startswith('세종방송 · 교차로')),None)
if broadcast:views.append(('sejong_broadcast_day',day,broadcast))
for name,scene,camera in views:
    if opt.views and name not in opt.views.split(','):continue
    bpy.context.window.scene=scene;scene.camera=camera;scene.cycles.samples=48
    scene.render.resolution_x=1600;scene.render.resolution_y=1000;scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True);print('REFINED_RENDERED',name,flush=True)
