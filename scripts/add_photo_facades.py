"""Add three photo-reference facades; dimensions of details are estimated.

Official base footprints/heights remain separately accessible in the blend.
Screenshots are references only: no photo textures, hidden-face reconstruction,
physical lighting, or survey accuracy is claimed.
"""
import bpy, json, math
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'sejong_five_neighborhoods.blend'))
scene=bpy.context.scene
data=json.loads((ROOT/'data/processed/neighborhood_scene.json').read_text())
source={b['official_id']:b for b in data['buildings']}
def collection(name):
 c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
samples=collection('08 거리뷰 참고 외관 3동 — 세부 치수 추정')
references=collection('09 상세화 전 공식 도형 — 비교용 숨김')
references.hide_render=True;references.hide_viewport=True
presentation=collection('10 상세 샘플 카메라와 설명')
font=bpy.data.fonts.get('Arial Unicode.ttf') or bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
def mat(name,rgb,rough=.7,metal=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*rgb,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 return m
stone=mat('사진 참고 · 밝은 회색 석재풍',(.48,.48,.46));dark=mat('사진 참고 · 어두운 하부',(.075,.085,.09))
brick=mat('사진 참고 · 적갈색 벽돌',(.3,.11,.055));glass=mat('사진 참고 · 청회색 유리',(.055,.19,.24),.23,.36)
frame=mat('사진 참고 · 은색 프레임',(.62,.65,.64),.3,.5);cream=mat('사진 참고 · 필로티 기둥',(.73,.72,.65))
roof=mat('미관측 · 단순 옥상',(.18,.20,.21));unknown=mat('미관측 면 · 중성 회색',(.30,.33,.34))
white=mat('상세 설명',(.88,.93,.94));white.node_tree.nodes.get('Principled BSDF').inputs['Emission Color'].default_value=(.88,.93,.94,1);white.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=1
# Metric procedural brick approximation, not a sampled/copyrighted photo texture.
n=brick.node_tree.nodes;l=brick.node_tree.links
pos=n.new('ShaderNodeNewGeometry');sep=n.new('ShaderNodeSeparateXYZ');combine=n.new('ShaderNodeCombineXYZ');tex=n.new('ShaderNodeTexBrick')
l.new(pos.outputs['Position'],sep.inputs[0]);l.new(sep.outputs['X'],combine.inputs['X']);l.new(sep.outputs['Z'],combine.inputs['Y']);l.new(combine.outputs[0],tex.inputs['Vector'])
tex.inputs['Scale'].default_value=1;tex.inputs['Brick Width'].default_value=.24;tex.inputs['Row Height'].default_value=.075;tex.inputs['Mortar Size'].default_value=.005
tex.inputs['Color1'].default_value=(.29,.095,.035,1);tex.inputs['Color2'].default_value=(.12,.045,.02,1);tex.inputs['Mortar'].default_value=(.4,.36,.31,1)
l.new(tex.outputs['Color'],n.get('Principled BSDF').inputs['Base Color'])

active_parent=None
def register(o,name,material=None):
 o.name=name
 for c in list(o.users_collection):c.objects.unlink(o)
 samples.objects.link(o)
 if material:o.data.materials.append(material)
 o.parent=active_parent
 o['detail_status']='photo_reference_approximation; dimensions/materials not surveyed'
 return o
def prism(name,pts,z0,z1,material):
 count=len(pts);verts=[(x,y,z) for z in (z0,z1) for x,y in pts]
 faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
 faces += [(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
 o=bpy.data.objects.new(name,mesh);samples.objects.link(o);o.parent=active_parent;mesh.materials.append(material)
 o['detail_status']='photo_reference_approximation';return o

def edge(b,i,j):
 p=Vector(b['points'][i]);q=Vector(b['points'][j]);t=(q-p).normalized();normal=Vector((t.y,-t.x))
 return p,t,normal,(q-p).length

def block(name,e,along,out,z,w,d,h,material):
 p,t,n,L=e;xy=p+t*along+n*out
 bpy.ops.mesh.primitive_cube_add(size=1,location=(xy.x,xy.y,z));o=bpy.context.object
 o.rotation_euler.z=math.atan2(t.y,t.x);o.dimensions=(w,d,h)
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 return register(o,name,material)

def window(e,x,z,w=2,h=1.3):
 block('窓 · 사진 참고',e,x,.035,z,w,.07,h,glass)
 for dx in (-w/2,w/2):block('창틀',e,x+dx,.10,z,.055,.10,h+.10,frame)
 for dz in (-h/2,h/2):block('창틀',e,x,.10,z+dz,w+.1,.10,.055,frame)
 for dx in (-w*.25,w*.25):block('창 분할',e,x+dx,.11,z,.035,.09,h,frame)

def facade_text(body,e,x,z,size,material,out=.32):
 p,t,n,L=e;xy=p+t*x+n*out
 c=bpy.data.curves.new(body,'FONT');c.body=body;c.font=font;c.size=size;c.align_x='CENTER';c.extrude=.008
 o=bpy.data.objects.new(body,c);samples.objects.link(o);o.parent=active_parent;o.location=(xy.x,xy.y,z)
 o.rotation_euler=(math.pi/2,0,math.atan2(t.y,t.x));c.materials.append(material);o['sign_face_fixed']=out>.32;return o

def band(e,z,material=dark):block('층간 띠 · 위치 추정',e,e[3]/2,.10,z,e[3],.22,.12,material)
def roof_edge(b,z):
 for i,j in zip(b['rings'][0],b['rings'][0][1:]+b['rings'][0][:1]):
  e=edge(b,i,j);block('파라펫 · 치수 추정',e,e[3]/2,-.11,z,e[3],.22,.32,stone)
def slim_rail(e,x,z,w):
 block('창 앞 난간',e,x,.35,z+.36,w,.04,.04,frame)
 for step in range(7):block('난간 세로대',e,x-w/2+w*step/6,.35,z,.025,.04,.72,frame)

specs=[
 ('rich','리치타운 · 돌마루4길 3','2008226012003450419400000000','starcastle',3,0),
 ('hero','영웅홈피스텔 · 돌마루4길 5','2009226027363450472100000000','hero-homepistel',5,0),
 ('seyeong','세영빌딩 · 돌마루5길 2-1','2013226003003450865900000000','seyeong-building',7,8),
]
roots=[];cameras={};report=[]
for key,name,oid,folder,i,j in specs:
 b=source[oid];h=b['height_m'];pts=b['points'];front=edge(b,i,j);W=front[3]
 original=next(o for o in bpy.data.collections['01 공식 높이 건물'].objects if o.get('official_id')==oid)
 for c in list(original.users_collection):c.objects.unlink(original)
 references.objects.link(original)
 active_parent=bpy.data.objects.new(name,None);samples.objects.link(active_parent);roots.append(active_parent)
 active_parent['official_id']=oid;active_parent['official_height_m']=h;active_parent['official_levels']=b['levels'];active_parent['parcel_address']=b['parcel_address']
 active_parent['photo_month']='2025-04';active_parent['photo_reference_folder']='data/raw/aside/collection/03-streetview/'+folder
 active_parent['confidence']='Footprint and total height: official GIS; facade pattern: photo reference; detail dimensions and hidden surfaces: estimated/unknown'
 if key=='hero':
  prism('공식 외곽선 상부 · 필로티 높이 추정',pts,3.0,h-.18,unknown)
  # Apply brick only to the observed frontage; unobserved walls stay neutral.
  block('전면 벽돌 외장',front,W/2,.015,(3+h-.18)/2,W,.025,h-3-.18,brick)
  block('필로티 상부 보',front,W/2,.18,2.95,W,.6,.72,stone)
  for x in (.25,W*.49,W-.25):block('필로티 기둥 · 배치 추정',front,x,-.12,1.25,.42,.5,2.5,cream)
  for row in range(3):
   z=4.55+row*2.85
   for col,x in enumerate((W*.18,W*.50,W*.82)):
    window(front,x,z,2.05,1.65 if col<2 else 1.35)
    if col<2:slim_rail(front,x,z-.48,1.88)
  stair=edge(b,3,4)
  block('계단실 전면 벽돌',stair,stair[3]/2,-.05,h/2,stair[3],.15,h,brick)
  window(stair,stair[3]/2,5.9,1.55,10.4)
  for z in (2.3,4.8,7.3,9.8):block('계단실 유리 분절 · 위치 추정',stair,stair[3]/2,.12,z,1.55,.1,.10,frame)
  facade_text('영 웅 홈 피 스 텔',front,W/2,2.72,.37,dark,out=.51)
  band(front,5.65);band(front,8.5);roof_edge(b,h-.16)
  # Parking recess is intentionally approximate and has no fabricated interior.
  back=edge(b,1,2);block('미관측 후벽',back,back[3]/2,-.25,1.5,back[3],.5,3,unknown)
 elif key=='rich':
  split=h-2.4;center=sum((Vector(p) for p in pts),Vector((0,0)))/len(pts)
  inset=[list(center+(Vector(p)-center)*.84) for p in pts]
  prism('공식 외곽선 · 하부',pts,0,3,dark)
  prism('공식 외곽선 · 중간층',pts,3,split,unknown)
  prism('최상층 후퇴 · 사진 참고 추정',inset,split,h,unknown)
  block('관측 전면 석재풍',front,W/2,.015,(3+split)/2,W,.025,split-3,stone)
  for row in range(3):
   z=4.35+row*2.55
   window(front,W*.23,z,2.2,1.2);window(front,W*.72,z,3.0,1.3);band(front,z-1.12)
  for x in (W*.12,W*.35,W*.58,W*.81):block('석재 줄눈 · 위치 추정',front,x,.04,(3+split)/2,.02,.02,split-3,dark)
  for z in [3.6+i*.9 for i in range(9)]:block('가로 줄눈 · 위치 추정',front,W/2,.04,z,W,.02,.018,dark)
  window(front,W*.68,1.35,4.4,2.2);window(front,W*.20,1.25,1.5,2.4)
  facade_text('리치타운',front,W*.2,2.7,.27,cream)
  block('상가 간판 · 글자 생략',front,W*.68,.13,2.74,4.7,.2,.45,stone)
  # Top windows follow the explicitly estimated setback outline.
  btop=dict(b,points=inset);topedge=edge(btop,3,0)
  for x in (topedge[3]*.23,topedge[3]*.72):window(topedge,x,12.95,2.1,1.35)
  for x in (W*.20,W*.73):slim_rail(front,x,split+.36,2.8)
  roof_edge(btop,h-.16)
 else:
  prism('공식 외곽선 · 세영 기본체',pts,0,h,unknown)
  block('관측 전면 어두운 하부',front,W/2,.015,2.2,W,.025,4.4,dark)
  # The near photograph shows a vertical glass strip and a broad louver screen.
  window(front,W*.17,h*.50,2.1,h-1.0)
  for z in [1+i*1.4 for i in range(16)]:block('세로 유리 띠 분절',front,W*.17,.13,z,2.1,.1,.08,frame)
  block('루버 뒤 유리면 · 추정',front,W*.65,.03,13.0,W*.62,.06,17.2,glass)
  for step in range(58):block('관측 수평 루버 · 간격 추정',front,W*.66,.30,4.65+step*.31,W*.66,.40,.075,frame)
  block('출입구 캐노피',front,W*.17,.42,3.2,2.9,.8,.46,stone)
  facade_text('세영오피스텔',front,W*.17,3.07,.25,cream,out=.85)
  roof_edge(b,h-.16)
 # Add a camera that faces the observed wall; preserves real position/orientation.
 p,t,n,W=front;target=Vector((*(p+t*(W/2)-n*2),h*.46))
 camdata=bpy.data.cameras.new(name+' 상세 카메라');cam=bpy.data.objects.new(name+' 상세 카메라',camdata);presentation.objects.link(cam)
 cam.location=target+Vector((*(n*34+t*15),h*.34));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
 camdata.type='ORTHO';camdata.ortho_scale=max(29,h*1.8);camdata.clip_end=10000;cameras[key]=cam
 report.append(dict(id=oid,name=name,height_m=h,photo_month='2025-04',observed_facade_edge=[i,j],hidden_faces='neutral and unknown',detail_dimensions='estimated',reference_folder=folder))
active_parent=None
# Standalone closeups hide surrounding blocks for an unobstructed model review.
for o in bpy.data.collections['07 화면 설명'].objects:o.hide_render=True
prior={o:o.hide_render for o in scene.objects}
for colname in ('01 공식 높이 건물','02 높이 누락 윤곽','03 도로 중심선','04 보안등 위치 표지 — 높이와 밝기 미확인','05 요청한 다섯 구역'):
 for o in bpy.data.collections[colname].objects:o.hide_render=True
labels=[]
def hud(body,x,y,size):
 c=bpy.data.curves.new(body,'FONT');c.body=body;c.size=size;c.font=font
 o=bpy.data.objects.new(body,c);presentation.objects.link(o);c.materials.append(white);labels.append(o);return o
heading=hud('',0,0,1);sub=hud('',0,0,1);foot=hud('',0,0,1)
scene.cycles.samples=48;scene.render.resolution_x=1500;scene.render.resolution_y=1200
for spec in specs:
 key,name,oid,*_=spec;cam=cameras[key];scene.camera=cam;s=cam.data.ortho_scale
 for root in roots:
  for o in root.children:o.hide_render=root.get('official_id')!=oid
 for ob,text,size,y in [(heading,name,.026,.35),(sub,f"공식 높이 {source[oid]['height_m']}m · NAVER 거리뷰 2025.04 참고",.013,.32),(foot,'외관 참고 모델 · 세부 치수/층고 추정 · 미관측 면 중성 처리 · 실측 복원 아님',.011,-.36)]:
  ob.parent=cam;ob.location=(-s*.45,s*y,-s*.05);ob.rotation_euler=(0,0,0);ob.data.body=text;ob.data.size=s*size
 scene.render.filepath=str(OUT/('facade_'+key+'.png'));bpy.ops.render.render(write_still=True)
# Restore the complete regional scene. Detailed building samples remain visible.
for ob,value in prior.items():ob.hide_render=value
for root in roots:
 for ob in root.children:ob.hide_render=False
for ob in labels:ob.hide_render=True
for ob in bpy.data.collections['07 화면 설명'].objects:ob.hide_render=False
scene.camera=bpy.data.objects['00 전체 연결 구간'];scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.cycles.samples=24
scene.render.filepath=str(OUT/'sejong_five_neighborhoods_overview.png')
# Bounds check is on the complete assemblies, not just original reference objects.
checks=[]
for root in roots:
 zs=[(o.matrix_world@Vector(c)).z for o in root.children if o.type=='MESH' for c in o.bound_box]
 checks.append(dict(id=root['official_id'],assembly_z_min=min(zs),assembly_z_max=max(zs),official_height=root['official_height_m']))
 assert min(zs)>=-.001 and abs(max(zs)-root['official_height_m'])<.02,checks[-1]
readme=bpy.data.texts.new('사진 기반 외관 샘플 안내');readme.write(json.dumps(report,ensure_ascii=False,indent=2))
scene['facade_samples']='3 reference-based facades; official total heights; all detail dimensions estimated; unobserved faces neutral. Photo date 2025-04.'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'sejong_five_neighborhoods.blend'))
bpy.ops.render.render(write_still=True)
(OUT/'facade_validation.json').write_text(json.dumps(dict(models=report,bounds=checks),ensure_ascii=False,indent=2))
print('FACADES_VALIDATED',checks)
