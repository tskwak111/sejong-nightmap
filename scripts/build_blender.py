"""Run with Blender --background --python scripts/build_blender.py."""
import bpy
import json
import math
import sys
from pathlib import Path
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

ROOT=Path(__file__).resolve().parents[1]
official='--official' in sys.argv
data=json.loads((ROOT/('data/processed/vworld_sample_scene.json' if official else 'data/processed/sample_scene.json')).read_text())
stem='ku_sejong_dolmaru_official' if official else 'ku_sejong_dolmaru'
known_count=sum(b['height_m'] is not None for b in data['buildings'])
missing_count=len(data['buildings'])-known_count
OUT=ROOT/'output';OUT.mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1

def material(name,color,emission=False):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=.72
    if emission:
        p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=1
    return m
blue=material('Official register height' if official else 'OSM height recorded - unverified',(.075,.36,.51))
orange=material('Height missing - footprint only',(.95,.43,.08),True)
ground=material('Flat reference ground - terrain unmeasured',(.18,.23,.27))
roadmat=material('OSM road centreline - width NOT represented',(.42,.55,.58),True)
white=material('Diagram labels',(.86,.92,.95),True)

def collection(name):
    c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
known=collection('01_Official_register_heights' if official else '01_Recorded_OSM_heights_UNVERIFIED')
unknown=collection('02_Missing_heights_FOOTPRINTS_ONLY')
roads=collection('03_Road_centrelines_NOT_road_widths')
def move(obj,col):
    for c in list(obj.users_collection): c.objects.unlink(obj)
    col.objects.link(obj)

def line(name,pts,mat,col,radius=.4,closed=False):
    curve=bpy.data.curves.new(name,'CURVE');curve.dimensions='3D';curve.resolution_u=1
    spline=curve.splines.new('POLY');spline.points.add(len(pts)-1)
    for p,co in zip(spline.points,pts):p.co=(*co,1)
    spline.use_cyclic_u=closed;curve.bevel_depth=radius;curve.bevel_resolution=1
    obj=bpy.data.objects.new(name,curve);col.objects.link(obj);obj.data.materials.append(mat);return obj

for b in data['buildings']:
    pts=b['points'];height=b['height_m']
    name=(b.get('display_name') or b['name'] or 'Building')+' | '+('VW '+b['official_id'] if official else 'OSM '+b['osm_id'])
    if height is None:
        obj=line(name,[(x,y,.25)for x,y in pts],orange,unknown,closed=True)
    else:
        # Normalize winding then triangulate concave roof polygons.
        area=sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts)))
        if area<0:pts=list(reversed(pts))
        n=len(pts);verts=[(x,y,z)for z in (0,height)for x,y in pts]
        vectors=[Vector((x,y,height))for x,y in pts]
        lookup={tuple(v):i+n for i,v in enumerate(vectors)}
        # Blender builds may return vertex indices or Vector objects here.
        roof=[tuple(v+n if isinstance(v,int) else lookup[tuple(v)] for v in tri)for tri in tessellate_polygon([vectors])]
        faces=[tuple(reversed(range(n)))]+roof+[(i,(i+1)%n,(i+1)%n+n,i+n)for i in range(n)]
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
        obj=bpy.data.objects.new(name,mesh);known.objects.link(obj);obj.data.materials.append(blue)
        obj['height_m']=height
    for k in ('osm_id','source_url','height_status','height_raw','height_source','osm_timestamp','official_id','source_shape_id','parcel_address','levels','dataset_date','record_date'):
        obj[k]=b.get(k) or ''
    obj['shape_note']='Flat-roof extrusion; roof shape, terrain and facade are not surveyed.'
for i,segment in enumerate(data['road_segments']):
    line('Road centreline '+str(i),[(x,y,.1)for x,y in segment],roadmat,roads,.3)

bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-1.5));base=bpy.context.object
base.name='Reference slab - 300m x 230m';base.dimensions=(300,230,3);base.data.materials.append(ground)
# Grid ticks and a 50 m scale in actual scene units.
line('50 metre scale',[(-120,-103,.3),(-70,-103,.3)],white,roads,.6)
for x in (-120,-70):line('Scale tick',[(x,-106,.3),(x,-100,.3)],white,roads,.5)
line('North arrow',[(133,65,.3),(133,94,.3),(129,88,.3),(133,94,.3),(137,88,.3)],white,roads,.6)

bpy.ops.object.light_add(type='AREA',location=(-100,-90,240));key=bpy.context.object
key.name='DISPLAY ONLY - soft studio illumination';key.data.energy=1800000;key.data.shape='DISK';key.data.size=230
bpy.ops.object.light_add(type='SUN',location=(0,0,200));sun=bpy.context.object
sun.name='DISPLAY ONLY - daylight, not a streetlight';sun.rotation_euler=(math.radians(25),math.radians(-30),math.radians(-20));sun.data.energy=2;sun.data.angle=.2
scene.world.color=(.22,.22,.22)
bpy.ops.object.camera_add(location=(320,-430,390));camera=bpy.context.object
camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO';camera.data.ortho_scale=440;camera.data.clip_end=3000;scene.camera=camera

def overlay(text,x,y,size,mat=white):
    curve=bpy.data.curves.new(text,'FONT');curve.body=text;curve.size=size;curve.extrude=0
    obj=bpy.data.objects.new(text,curve);scene.collection.objects.link(obj);obj.parent=camera
    obj.location=(x,y,-400);obj.rotation_euler=(0,0,0);curve.materials.append(mat)
overlay('KU SEJONG / DOLMARU-GIL',-204,123,9)
overlay('BUILDING DATA PROTOTYPE   /   27 OCT 2026',-204,112,4.2)
overlay(str(known_count)+(' official register heights' if official else ' recorded heights'),-204,-108,5,white)
overlay(str(missing_count)+' missing: orange outlines',-204,-117,5,orange)
overlay('Streetlight reference data pending.',-204,-128,4.1)
overlay(('VWorld 09 OCT 2026' if official else 'OSM heights unverified')+' / flat terrain / no lux simulation',-204,-136,3.7)
overlay('Buildings: MOLIT / VWorld (CC BY) | Roads/names: OpenStreetMap (ODbL)' if official else 'Data: OpenStreetMap contributors (ODbL) | openstreetmap.org/copyright',-204,-144,3.3)

scene['source']=('Buildings: MOLIT / VWorld GIS building data, CC BY. Roads and advisory names: ' if official else '')+'OpenStreetMap contributors; ODbL; https://www.openstreetmap.org/copyright'
scene['origin_longitude']=data['origin_lon_lat'][0];scene['origin_latitude']=data['origin_lon_lat'][1]
scene['coordinate_system']='WGS84 local tangent plane: X east, Y north; 1 Blender unit = 1 metre'
scene['limitations']=('Official register heights; not field-surveyed.' if official else 'OSM heights unverified against cadastral/building register.')+' Flat terrain. Unknown heights are only outlines. No lamp positions. Lighting is display-only.'
readme=bpy.data.texts.new('READ_ME_FIRST')
readme.write(f'고려대 세종캠 남쪽 돌마루길 시범 모델\n\n높이 있는 도형 {known_count}개 / 높이 없는 윤곽 {missing_count}개\n'+
             ('건물: 국토교통부 / 브이월드 GIS건물통합정보, 2026-10-09, CC BY\nA16 높이(m), 0/누락은 임의로 보완하지 않음. 현장 실측은 아님.\n' if official else '건물: OSM height 기록, 공적 대장 대조 전\n')+
             '평탄 지면, 단순 평지붕, 도로 중심선만 표시. 조도 시뮬레이션이 아님.\n조명은 형태 확인용. 가로등 위치는 수집 중.\nCustom Properties에서 원본 식별자와 높이, 출처 확인 가능.\n도로·참고 건물명: © OpenStreetMap contributors, ODbL\nhttps://www.openstreetmap.org/copyright\n')
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=32;scene.cycles.use_denoising=True
scene.render.resolution_x=1500;scene.render.resolution_y=1050;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(OUT/(stem+'_preview.png'))
scene.view_settings.view_transform='AgX'
# Open the file directly in the camera view.
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')))
bpy.ops.render.render(write_still=True)
check=dict(known_building_objects=len(known.objects),missing_height_outlines=len(unknown.objects),
           all_heights_match=all(abs(o.dimensions.z-o['height_m'])<.001 for o in known.objects),
           all_meshes_valid=all(not o.data.validate()for o in known.objects),
           streetlight_objects=0,display_lights=2)
assert check['known_building_objects']==known_count and check['missing_height_outlines']==missing_count
assert check['all_heights_match'] and check['all_meshes_valid']
(OUT/('official_model_validation.json' if official else 'model_validation.json')).write_text(json.dumps(check,indent=2))
print('VALIDATED',check)
