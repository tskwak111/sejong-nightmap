"""Blender background build of the five neighborhoods and local camera views."""
import bpy
import json
import math
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output'
data=json.loads((ROOT/'data/processed/neighborhood_scene.json').read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
def collection(name):
    c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
known=collection('01 공식 높이 건물');unknown=collection('02 높이 누락 윤곽')
roads=collection('03 도로 중심선');lights=collection('04 보안등 위치 표지 — 높이와 밝기 미확인')
markers=collection('05 요청한 다섯 구역');cameras=collection('06 구역별 카메라')
def move(o,col):
    for c in list(o.users_collection):c.objects.unlink(o)
    col.objects.link(o)
def mat(name,color,emit=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=.82
    p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=emit
    return m
blue=mat('공식 높이',(.13,.43,.55));orange=mat('높이 없음',(.83,.35,.08),.35)
ground=mat('평탄 기준면 — 지형 아님',(.075,.12,.15));roadmat=mat('도로 중심선 — 폭 아님',(.34,.48,.53),.25)
gold=mat('공개 보안등 좌표 — 빛의 세기 아님',(.95,.68,.13),.8)
white=mat('설명',(.89,.94,.96),1);mint=mat('캠퍼스 경계',(.3,.78,.67),.7)
def line(name,pts,material,col,radius=.45,closed=False):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=1
    s=c.splines.new('POLY');s.points.add(len(pts)-1)
    for p,co in zip(s.points,pts):p.co=(*co,1)
    s.use_cyclic_u=closed;c.bevel_depth=radius;c.bevel_resolution=0
    o=bpy.data.objects.new(name,c);col.objects.link(o);c.materials.append(material);return o
for b in data['buildings']:
    pts=b['points'];n=len(pts);h=b['height_m'];name=(b['name'] or b['parcel_address'])+' | '+b['official_id']
    if h:
        verts=[(x,y,z) for z in (0,h) for x,y in pts]
        faces=[tuple(i+n for i in tri) for tri in b['roof_triangles']]
        faces.extend(tuple(reversed(tri)) for tri in b['roof_triangles'])
        for ring in b['rings']:
            for i,j in zip(ring,ring[1:]+ring[:1]):faces.append((i,j,j+n,i+n))
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
        o=bpy.data.objects.new(name,mesh);known.objects.link(o);mesh.materials.append(blue)
        o['height_m']=h
    else:
        ring=b['rings'][0]
        o=line(name,[(pts[i][0],pts[i][1],.25) for i in ring],orange,unknown,.35,True)
    for key in ('official_id','parcel_address','levels','dataset_date','record_date','source'):
        o[key]=b[key] if b[key] is not None else ''
    o['areas']=','.join(b['areas']);o['geometry_note']='Official footprint extrusion; flat reference ground and simplified roof; no surveyed facade.'
for r in data['roads']:
    o=line(r['name'] or '도로 '+r['osm_id'],[(x,y,.1) for x,y in r['points']],roadmat,roads,.4)
    o['osm_id']=r['osm_id'];o['width_note']='Display stroke only, not road width'
for bound in data['campus_boundaries']:
    line('캠퍼스 경계 '+bound['id'],[(x,y,.45) for x,y in bound['points']],mint,markers,.9)
# A marker is deliberately a flat disc, not an invented pole or real light.
marker_mesh=bpy.data.meshes.new('XY 좌표 표지 4.4m — 시각화 크기')
marker_mesh.from_pydata([(2.2*math.cos(i*math.tau/12),2.2*math.sin(i*math.tau/12),0) for i in range(12)],[],[tuple(range(12))]);marker_mesh.materials.append(gold)
for i,l in enumerate(data['lights']):
    o=bpy.data.objects.new('보안등 좌표 '+str(i+1),marker_mesh);lights.objects.link(o);o.location=(*l['xy'],.55)
    o['longitude']=l['longitude'];o['latitude']=l['latitude'];o['source_row_count']=l['source_row_count']
    o['source_records_json']=json.dumps(l['records'],ensure_ascii=False);o['status']=l['status'];o['areas']=','.join(l['areas'])

minx=min(p[0] for p in data['aoi']);maxx=max(p[0] for p in data['aoi']);miny=min(p[1] for p in data['aoi']);maxy=max(p[1] for p in data['aoi'])
cx=(minx+maxx)/2;cy=(miny+maxy)/2
bpy.ops.mesh.primitive_cube_add(size=1,location=(cx,cy,-8));base=bpy.context.object
base.name='평탄 기준 지면 — 실제 표고 미반영';base.dimensions=(maxx-minx+180,maxy-miny+180,16);base.data.materials.append(ground)
line('모델 범위',[(x,y,.2) for x,y in data['aoi']],white,markers,.7)
font=bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
def text_obj(body,loc,size,material,col=markers):
    f=bpy.data.curves.new(body,'FONT');f.body=body;f.size=size;f.font=font
    o=bpy.data.objects.new(body,f);col.objects.link(o);o.location=loc;f.materials.append(material);return o
pins=[]
for i,a in enumerate(data['areas']):
    x,y=a['center_xy'];o=bpy.data.objects.new(a['name'],None);markers.objects.link(o);o.location=(x,y,60);o.empty_display_type='SPHERE';o.empty_display_size=12
    o['scope']=a.get('scope_note',f"주변 {a['radius_m']}m 참고 범위; 캠퍼스는 경계+300m")
    # Ground numbers are unobtrusive at local scale; text legend is in the HUD.
    label=text_obj(str(i+1),(x+12,y+12,80),42,gold);pins.append(label)
bpy.ops.object.light_add(type='SUN');sun=bpy.context.object;sun.name='형상 확인용 태양광 — 시뮬레이션 아님';sun.rotation_euler=(.45,-.4,-.5);sun.data.energy=2.6;sun.data.angle=.16
scene.world.color=(.28,.28,.28)

def camera(name,target,scale):
    target=Vector((*target,0));cam=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,cam);cameras.objects.link(o)
    # High axonometric view keeps both campuses visible.
    o.location=target+Vector((scale*.34,-scale*.42,scale*.95))
    o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
    cam.type='ORTHO';cam.ortho_scale=scale;cam.clip_end=15000;return o
overview=camera('00 전체 연결 구간',(cx,cy),3500)
for pin in pins:pin.rotation_euler=overview.rotation_euler
area_cameras={a['id']:camera(a['name'],a['center_xy'],1550 if a['id'] in ('ku','hongik') else 1050 if a['id']=='nongshim' else 820) for a in data['areas']}
hud=collection('07 화면 설명')
title=text_obj('',(0,0,0),1,white,hud);counts=text_obj('',(0,0,0),1,white,hud)
legend=text_obj('',(0,0,0),1,white,hud);note=text_obj('',(0,0,0),1,white,hud)
area_key=text_obj('',(0,0,0),1,gold,hud)
copyright=text_obj('건물: 국토교통부·브이월드 CC BY | 도로·캠퍼스: © OpenStreetMap contributors ODbL',(0,0,0),1,white,hud)
def set_view(cam,name,stats,overview_mode=False):
    scene.camera=cam;s=cam.data.ortho_scale
    rows=[(title,name,.024,.33),(counts,f"공식 높이 {stats['height_records']:,} / 건물 도형 {stats['building_records']:,} / 보안등 좌표 {stats['unique_light_coordinates']:,}",.013,.300),
          (legend,'파랑: 공식 높이  |  주황 윤곽: 높이 누락  |  노랑 점: 보안등 위치',.012,-.305),
          (note,'평탄 지면 · 단순 지붕 · 도로 중심선 · 가로등 높이/밝기/점등 상태 미확인',.010,-.327),
          (copyright,copyright.data.body,.008,-.348)]
    for o,body,size,y in rows:
        o.parent=cam;o.location=(-s*.46,s*y,-s*.05);o.rotation_euler=(0,0,0);o.data.size=s*size;o.data.body=body
    area_key.parent=cam;area_key.location=(-s*.46,s*.275,-s*.05);area_key.rotation_euler=(0,0,0);area_key.data.size=s*.010
    area_key.data.body='1 고려대   2 홍익대   3 농심국제관   4 숙이네밥상   5 서창해물칼국수' if overview_mode else ''
    for p in pins:p.hide_render=not overview_mode

scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX'
scene['source_crs']='EPSG:5186, east/north; translated local origin';scene['origin_easting']=data['origin_xy'][0];scene['origin_northing']=data['origin_xy'][1]
scene['limitations']=data['audit']['limits'];scene['areas']='고려대, 홍익대, 농심국제관 뒤쪽, 숙이네밥상, 서창해물칼국수'
readme=bpy.data.texts.new('먼저 읽어주세요');readme.write(json.dumps(data['audit'],ensure_ascii=False,indent=2))
check=dict(building_meshes=len(known.objects),missing_outlines=len(unknown.objects),lamp_markers=len(lights.objects),
           heights_preserved=all(abs(o.dimensions.z-o['height_m'])<.001 for o in known.objects),
           valid_meshes=all(not o.data.validate() for o in known.objects),actual_lamp_light_objects=0,cameras=len(cameras.objects))
assert check['heights_preserved'] and check['valid_meshes']
assert check['building_meshes']+check['missing_outlines']==len(data['buildings'])
set_view(overview,'조치원 · 두 캠퍼스와 다섯 동네',data['audit'],True)
scene.render.filepath=str(OUT/'sejong_five_neighborhoods_overview.png');bpy.ops.render.render(write_still=True)
for a in data['areas']:
    set_view(area_cameras[a['id']],a['name'],data['audit']['regions'][a['id']])
    scene.render.filepath=str(OUT/('neighborhood_'+a['id']+'.png'));bpy.ops.render.render(write_still=True)
set_view(overview,'조치원 · 두 캠퍼스와 다섯 동네',data['audit'],True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.clip_end=15000;area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'sejong_five_neighborhoods.blend'))
(OUT/'neighborhood_model_validation.json').write_text(json.dumps(check,indent=2));print('VALIDATED',check)
