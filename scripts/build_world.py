"""Build an editable day/night Jochiwon context model.
Most facade details are procedural estimates. Official geometry, photo samples,
public fixture positions and all assumptions remain inspectable in the blend.
"""
import bpy,json,math,random,argparse,sys
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
parser=argparse.ArgumentParser();parser.add_argument('--preview',action='store_true');parser.add_argument('--views',help='Comma-separated changed preview names; omitted renders all views');parser.add_argument('--output-dir',help='Separate version directory, relative to project or absolute');opt=parser.parse_args(args)
if opt.output_dir:OUT=(ROOT/opt.output_dir).resolve();OUT.mkdir(parents=True,exist_ok=True)
data=json.loads((ROOT/'data/processed/world_scene.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1

def col(name):
 c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
terrain_col=col('01 실제 표고 기반 지형 — 30m DSM 필터링')
building_col=col('02 건물 전체 — 높이 근거는 객체 속성')
facade_col=col('03 창문 외장 추정 — 거리뷰 미검증 부분 포함')
road_col=col('04 도로 — 실제 중심선과 일부 추정 폭')
fixture_col=col('05 공개 보안등 및 관측 시설 — 높이 출력 추정')
light_col=col('06 야간 가상 광원 — 실측 조도 아님')
plant_col=col('07 OSM 녹지 내 추정 수목')
camera_col=col('08 낮 밤 검토 카메라')
hud_col=col('09 화면 설명')

def material(name,color,rough=.7,metal=0,emit=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
 bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 bs.inputs['Emission Color'].default_value=(*color,1);bs.inputs['Emission Strength'].default_value=emit
 return m
soil=material('기준 지표 — 색상 추정',(.19,.22,.14),.95);forest=material('OSM 산림',(.075,.13,.055),1)
grass=material('OSM 잔디 녹지',(.22,.29,.12),1);farm=material('OSM 농경지',(.29,.27,.16),1);water=material('OSM 수면',(.04,.13,.16),.22)
asphalt=material('아스팔트',(.075,.082,.088),.94);paving=material('보도 추정',(.35,.32,.28),.88)
yellow=material('추정 도로 중앙선',(.70,.48,.06),.8);concrete=material('추정 전주 콘크리트',(.45,.44,.39),.88)
metal=material('등주 금속',(.26,.29,.30),.38,.55);wiremat=material('전선 — 연결 경로 추정',(.014,.018,.022),.6)
roofmat=material('평지붕 방수면 — 미관측',(.25,.30,.25),.85);framemat=material('추정 창틀',(.55,.57,.55),.35,.45)
recessmat=material('관측 개방부 내부 — 마감 추정',(.11,.12,.12),.95)
glass=material('추정 창 유리',(.065,.16,.19),.20,.4);litglass=material('임의 점등 창',(.68,.44,.22),.3,.1,.1)
bulb=material('임의 조명 발광부',(.99,.68,.32),.3,0,.2)
white=material('화면 설명',(.93,.94,.9),.8,0,1)
sign_white=material('관측 흰 글자 — 발광 미확인',(.93,.94,.9),.8)
brick=material('추정 적갈색 벽돌',(.34,.14,.075));stone=material('추정 회색 석재',(.55,.53,.49));ivory=material('추정 회백색 외장',(.68,.66,.59));brown=material('추정 갈색 외장',(.28,.23,.18))
wallmats=[brick,stone,ivory,brown]
leafmats=[material('수목 잎 '+str(i),c,1) for i,c in enumerate([(.075,.17,.045),(.13,.22,.065),(.24,.29,.10),(.21,.17,.07)])]
trunkmat=material('수목 줄기',(.14,.095,.055),1)
# Fine procedural material grain, not photo-derived or claimed measured.
for m,scale,amount in [(asphalt,24,.18),(soil,.45,.25),(forest,.25,.22),(stone,4,.1)]:
 nodes=m.node_tree.nodes;links=m.node_tree.links;tex=nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=scale
 bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=amount;bump.inputs['Distance'].default_value=.02
 links.new(tex.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs[0],nodes.get('Principled BSDF').inputs['Normal'])
# Brick coordinates run horizontally in world XY and vertically in Z.
n=brick.node_tree.nodes;l=brick.node_tree.links;geom=n.new('ShaderNodeNewGeometry');sep=n.new('ShaderNodeSeparateXYZ');combine=n.new('ShaderNodeCombineXYZ');tex=n.new('ShaderNodeTexBrick')
l.new(geom.outputs['Position'],sep.inputs[0]);l.new(sep.outputs['X'],combine.inputs['X']);l.new(sep.outputs['Z'],combine.inputs['Y']);l.new(combine.outputs[0],tex.inputs['Vector'])
tex.inputs['Scale'].default_value=1;tex.inputs['Brick Width'].default_value=.24;tex.inputs['Row Height'].default_value=.075;tex.inputs['Mortar Size'].default_value=.005
tex.inputs['Color1'].default_value=(.33,.12,.045,1);tex.inputs['Color2'].default_value=(.15,.055,.025,1);tex.inputs['Mortar'].default_value=(.4,.35,.28,1)
l.new(tex.outputs['Color'],n.get('Principled BSDF').inputs['Base Color'])

class Batch:
 def __init__(self):self.v=[];self.f=[];self.mi=[]
 def face(self,pts,mi=0):
  start=len(self.v);self.v.extend(pts);self.f.append(tuple(range(start,len(self.v))));self.mi.append(mi)
 def box(self,center,dims,mi=0,t=(1,0)):
  x,y,z=center;w,d,h=[s/2 for s in dims];tx,ty=t;nx,ny=-ty,tx
  verts=[(x+tx*a+nx*b,y+ty*a+ny*b,z+c) for c in (-h,h) for a,b in [(-w,-d),(w,-d),(w,d),(-w,d)]]
  for ids in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:self.face([verts[i] for i in ids],mi)
 def cylinder(self,a,b,r1,r2=None,mi=0,n=10,stretch=(1,1),tangent=(1,0)):
  a=Vector(a);b=Vector(b);axis=(b-a).normalized();ref=Vector((0,0,1)) if abs(axis.z)<.9 else Vector((1,0,0));u=axis.cross(ref).normalized();v=axis.cross(u);r2=r1 if r2 is None else r2
  if stretch!=(1,1):u=Vector((tangent[0],tangent[1],0));v=Vector((-tangent[1],tangent[0],0))
  rings=[[tuple(p+(u*math.cos(i*math.tau/n)*stretch[0]+v*math.sin(i*math.tau/n)*stretch[1])*r) for i in range(n)] for p,r in [(a,r1),(b,r2)]]
  self.face(list(reversed(rings[0])),mi);self.face(rings[1],mi)
  for i in range(n):j=(i+1)%n;self.face([rings[0][i],rings[0][j],rings[1][j],rings[1][i]],mi)
 def object(self,name,collection,mats):
  mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.v,[],self.f);mesh.update()
  for m in mats:mesh.materials.append(m)
  for p,mi in zip(mesh.polygons,self.mi):p.material_index=mi
  ob=bpy.data.objects.new(name,mesh);collection.objects.link(ob);return ob

def curve(name,pts,radius,mat,collection):
 c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=1;s=c.splines.new('POLY');s.points.add(len(pts)-1)
 for p,xyz in zip(s.points,pts):p.co=(*xyz,1)
 c.bevel_depth=radius;c.bevel_resolution=1;o=bpy.data.objects.new(name,c);collection.objects.link(o);c.materials.append(mat);return o
T=data['terrain'];nx=T['nx'];ny=T['ny'];grid=T['values'];land=T['landcover']
def z(x,y):
 c=max(0,min(nx-1.00001,(x-T['x0'])/T['step']));r=max(0,min(ny-1.00001,(T['y0']-y)/T['step']));i=int(c);j=int(r);fx=c-i;fy=r-j
 return (grid[j][i]*(1-fx)+grid[j][i+1]*fx)*(1-fy)+(grid[j+1][i]*(1-fx)+grid[j+1][i+1]*fx)*fy
verts=[(T['x0']+i*T['step'],T['y0']-j*T['step'],grid[j][i]) for j in range(ny) for i in range(nx)]
faces=[(j*nx+i,(j+1)*nx+i,(j+1)*nx+i+1,j*nx+i+1) for j in range(ny-1) for i in range(nx-1)]
mesh=bpy.data.meshes.new('실제 표고 지형');mesh.from_pydata(verts,[],faces);mesh.update();terrain=bpy.data.objects.new('Copernicus DSM 필터링 지형',mesh);terrain_col.objects.link(terrain)
for m in (soil,forest,grass,farm,water):mesh.materials.append(m)
for j in range(ny-1):
 for i in range(nx-1):p=mesh.polygons[j*(nx-1)+i];p.material_index=land[j][i];p.use_smooth=True
terrain['source']=T['source'];terrain['source_url']=T['source_url'];terrain['note']=T['note'];terrain['z_datum_m']=T['z_datum_m']
print('TERRAIN_BUILT',nx,ny,flush=True)

photo_ids={'2008226012003450419400000000','2009226027363450472100000000','2013226003003450865900000000'}
building_map={b['official_id']:b for b in data['buildings']}
source_blend=ROOT/'output/sejong_five_neighborhoods.blend'
if source_blend.exists():
 with bpy.data.libraries.load(str(source_blend),link=False) as (src,dst):dst.collections=['08 거리뷰 참고 외관 3동 — 세부 치수 추정']
 for c in dst.collections:
  if c:
   scene.collection.children.link(c)
   for o in c.objects:
    if o.type=='EMPTY' and o.get('official_id') in photo_ids:o.location.z=building_map[o['official_id']]['ground_z']
else:photo_ids=set()
profile_path=ROOT/'data/processed/facade_overrides.json'
profile_specs=json.loads(profile_path.read_text()) if profile_path.exists() else []
observations_path=ROOT/'data/processed/streetview_observations.json'
current_facades={r.get('id'):r for r in json.loads(observations_path.read_text())['facades']} if observations_path.exists() else {}
withheld_profiles=[];admitted_profiles=[];local_hold_reviews=[]
for spec in profile_specs:
 current=current_facades.get(spec.get('photo_record',{}).get('id'),{});hold=current.get('mapping_hold',{})
 if hold.get('active') and spec.get('local_mapping_review',{}).get('decision')!='usable_candidate_observed_wall':withheld_profiles.append(spec['official_id']);continue
 if hold.get('active'):local_hold_reviews.append(dict(candidate_A1=spec['official_id'],review=spec['local_mapping_review']))
 admitted_profiles.append(spec)
profile_specs=admitted_profiles;data['summary']['source_held_facade_profiles_not_applied']=withheld_profiles;data['summary']['locally_reviewed_candidate_walls_with_external_holds']=local_hold_reviews
ground_corrections={}
for spec in profile_specs:
 if 'ground_offset_m' not in spec:continue
 ident=spec['official_id'];offset=spec['ground_offset_m']
 assert ident not in ground_corrections or ground_corrections[ident]['offset_m']==offset,'Conflicting estimated ground offsets'
 ground_corrections[ident]=dict(offset_m=offset,basis=spec['ground_offset_basis'])
for ident,correction in ground_corrections.items():
 b=building_map[ident];b['ground_z_original']=b['ground_z'];b['ground_z']+=correction['offset_m'];b['ground_z_basis']=correction['basis']
data['summary']['estimated_building_ground_corrections']=ground_corrections
observed_edges={};observed_height_limits={};observed_height_starts={};observed_ranges={};base_estimates={};ground_openings={}
neutral_remainders={s['official_id'] for s in profile_specs if s.get('neutral_unobserved_remainder')}
for spec in profile_specs:
 observed_edges.setdefault(spec['official_id'],set()).add(tuple(spec['edge']))
 if 'observed_z_max_m' in spec:observed_height_limits[(spec['official_id'],tuple(spec['edge']))]=spec['observed_z_max_m']
 if 'observed_z_min_m' in spec:observed_height_starts[(spec['official_id'],tuple(spec['edge']))]=spec['observed_z_min_m']
 if 'surface_u_range' in spec:observed_ranges[(spec['official_id'],tuple(spec['edge']))]=spec['surface_u_range']
 if spec.get('base_color_estimate'):base_estimates[spec['official_id']]=material('미관측 면 중립색 추정 '+spec['official_id'],tuple(spec['base_color_estimate']))
 if spec.get('ground_opening'):ground_openings[(spec['official_id'],tuple(spec['edge']))]=spec['ground_opening']
roof_estimates={s['official_id']:material('사진 참고 지붕색 추정 '+s['official_id'],tuple(s['roof_color_estimate']),.83) for s in profile_specs if s.get('roof_color_estimate')}
window_count=0
roof_steps={s['official_id']:s['roof_step'] for s in profile_specs if s.get('roof_step')}
through_window_masks={}
for (ident,edge),opening in ground_openings.items():
 if opening.get('mode')!='through':continue
 points=building_map[ident]['points'];a=Vector(points[edge[0]]);d=Vector(points[edge[1]]);width=(d-a).length
 through_window_masks.setdefault(ident,[]).append((a,(d-a)/width,width*opening['u0'],width*opening['u1'],opening['height_m']))
for index,b in enumerate(data['buildings']):
 if b['official_id'] in photo_ids:continue
 pts=b['points'];N=len(pts);h=b['display_height_m'];gz=b['ground_z'];rng=random.Random(int(b['official_id'][-12:] or index));wall=wallmats[rng.randrange(len(wallmats))]
 if b['official_id'] in base_estimates:wall=base_estimates[b['official_id']]
 verts=[(x,y,gz+zz) for zz in (0,h) for x,y in pts];faces=[tuple(i+N for i in tri) for tri in b['roof_triangles']]+[tuple(reversed(tri)) for tri in b['roof_triangles']]
 roof_n=len(faces)
 recess_faces=[];recess_floor_colors={}
 for ring in b['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):
   opening=ground_openings.get((b['official_id'],(i,j)))
   if not opening or opening.get('mode')=='through':faces.append((i,j,j+N,i+N));continue
   p=Vector(pts[i]);q=Vector(pts[j]);t=(q-p).normalized();n=Vector((t.y,-t.x));u0=opening['u0'];u1=opening['u1'];oh=opening['height_m'];depth=opening['depth_m']
   def surface(coords,inside=False):
    start=len(verts)
    for u,zz,inset in coords:
     xy=p+(q-p)*u-n*inset;verts.append((xy.x,xy.y,gz+zz))
    if inside:recess_faces.append(len(faces))
    faces.append(tuple(range(start,len(verts))))
   surface([(0,0,0),(u0,0,0),(u0,h,0),(0,h,0)])
   surface([(u1,0,0),(1,0,0),(1,h,0),(u1,h,0)])
   surface([(u0,oh,0),(u1,oh,0),(u1,h,0),(u0,h,0)])
   surface([(u0,0,depth),(u1,0,depth),(u1,oh,depth),(u0,oh,depth)],True)
   surface([(u0,0,0),(u0,0,depth),(u0,oh,depth),(u0,oh,0)],True)
   surface([(u1,0,depth),(u1,0,0),(u1,oh,0),(u1,oh,depth)],True)
   surface([(u0,oh,0),(u0,oh,depth),(u1,oh,depth),(u1,oh,0)],True)
   floor_face=len(faces);surface([(u0,.02,depth),(u0,.02,0),(u1,.02,0),(u1,.02,depth)],True)
   if opening.get('floor_color'):recess_floor_colors[floor_face]=opening['floor_color']
 mesh=bpy.data.meshes.new(b['official_id']);mesh.from_pydata(verts,[],faces);mesh.update();mesh.materials.append(wall);mesh.materials.append(roof_estimates.get(b['official_id'],roofmat));mesh.materials.append(recessmat)
 for p in list(mesh.polygons)[:roof_n]:p.material_index=1
 for index_recess in recess_faces:mesh.polygons[index_recess].material_index=2
 for face_index,color in recess_floor_colors.items():
  mesh.materials.append(material('관측 주차 바닥색 참고 '+b['official_id'],tuple(color),.9));mesh.polygons[face_index].material_index=len(mesh.materials)-1
 ob=bpy.data.objects.new((b['name'] or b['parcel_address'])+' | '+b['official_id'],mesh);building_col.objects.link(ob)
 for k in ['official_id','height_m','display_height_m','height_basis','levels','display_levels','parcel_address','ground_z','ground_z_original','ground_z_basis','facade_basis','osm_match_id']:
  ob[k]=b[k] if b.get(k) is not None else ''
 if b['official_id'] in roof_steps:
  rs=roof_steps[b['official_id']];rp,rq=[Vector(pts[i]) for i in rs['edge']];rt=(rq-rp).normalized();rn=Vector((rt.y,-rt.x));rw=(rq-rp).length
  depth=max(-(Vector(v)-rp).dot(rn) for v in pts)+2;lo=rw*rs['u_break_fraction'];hi=max((Vector(v)-rp).dot(rt) for v in pts)+2
  center=rp+rt*(lo+hi)/2-rn*depth/2;top=rs['main_top_m']
  cut=Batch();cut.box((center.x,center.y,gz+(top+h+2)/2),(hi-lo,depth+4,h+2-top),t=tuple(rt));cutter=cut.object('임시 옥상 단차 절삭',building_col,[roofmat])
  mod=ob.modifiers.new('사진 참고 옥상 단차 — 깊이 추정','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
  bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.modifier_apply(modifier=mod.name);ob.select_set(False);bpy.data.objects.remove(cutter,do_unlink=True)
  ob['roof_step_basis']=rs['basis']
 for (ident,edge),opening in ground_openings.items():
  if ident!=b['official_id'] or opening.get('mode')!='through':continue
  p=Vector(pts[edge[0]]);q=Vector(pts[edge[1]]);t=(q-p).normalized();n=Vector((t.y,-t.x));W=(q-p).length
  depth=max(-(Vector(v)-p).dot(n) for v in pts)+1;center=p+t*W*(opening['u0']+opening['u1'])/2-n*depth/2
  cut=Batch();cut.box((center.x,center.y,gz+opening['height_m']/2),(W*(opening['u1']-opening['u0']),depth+2,opening['height_m']+.06),t=tuple(t));cutter=cut.object('임시 통로 절삭',building_col,[recessmat])
  mod=ob.modifiers.new('관측 통로 — 폭·높이·내부 추정','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
  bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.modifier_apply(modifier=mod.name);ob.select_set(False);bpy.data.objects.remove(cutter,do_unlink=True)
  ob['passage_basis']=opening['basis']
 ob.color=wall.diffuse_color
 if b['area_m2']<35 or h<3.5:continue
 batch=Batch();levels=max(1,min(b['display_levels'],24));floor=h/levels
 for ring in b['rings'][:1]:
  for i,j in zip(ring,ring[1:]+ring[:1]):
   observed_limit=observed_height_limits.get((b['official_id'],(i,j)))
   observed_start=observed_height_starts.get((b['official_id'],(i,j)),0)
   observed_range=observed_ranges.get((b['official_id'],(i,j)))
   if (i,j) in observed_edges.get(b['official_id'],set()) and observed_limit is None and observed_range is None:continue
   p=Vector(pts[i]);q=Vector(pts[j]);length=(q-p).length
   if length<2:continue
   tangent=(q-p).normalized();normal=Vector((tangent.y,-tangent.x));cols=max(1,int(length/2.5));w=min(1.8,length/(cols+1)*.78);wh=min(1.5,floor*.51)
   for lev in range(levels):
    zz=gz+(lev+.5)*floor
    overlaps_observed_height=zz-gz+wh/2>=observed_start and (observed_limit is None or zz-gz-wh/2<=observed_limit)
    if observed_limit is not None and overlaps_observed_height and observed_range is None:continue
    for c in range(cols):
     if observed_range and observed_range[0]<=(c+.5)/cols<=observed_range[1] and overlaps_observed_height:continue
     center=p+tangent*(length*(c+.5)/cols);glassmi=2 if rng.random()<.22 else 1
     if b['official_id'] in roof_steps:
      rs=roof_steps[b['official_id']];rp,rq=[Vector(pts[k]) for k in rs['edge']];rt=(rq-rp).normalized()
      if (center-rp).dot(rt)>(rq-rp).length*rs['u_break_fraction'] and zz-gz+wh/2>rs['main_top_m']:continue
     # Body booleans do not cut the separately generated facade panels. Omit
     # provisional windows overlapping a through-opening on every wall,
     # including its rear exit, while preserving the random stream elsewhere.
     overlaps_passage=False
     for anchor,axis,lo,hi,opening_height in through_window_masks.get(b['official_id'],[]):
      span=[(center+tangent*side-anchor).dot(axis) for side in (-(w+.12)/2,(w+.12)/2)]
      if zz-gz-wh/2-.06<opening_height and max(span)>lo and min(span)<hi:
       overlaps_passage=True;break
     if overlaps_passage:continue
     def panel(width,height,out,mi):
      xy=center+normal*out;a=xy-tangent*width/2;d=xy+tangent*width/2
      batch.face([(a.x,a.y,zz-height/2),(d.x,d.y,zz-height/2),(d.x,d.y,zz+height/2),(a.x,a.y,zz+height/2)],mi)
     panel(w+.11,wh+.11,.055,0);panel(w,wh,.065,glassmi)
     xy=center+normal*.08;batch.box((xy.x,xy.y,zz),(.04,.035,wh),0,tuple(tangent));window_count+=1
   # Sparse provisional AC hardware gives scale without copying unseen photos.
   if levels>1 and length>6 and rng.random()<.35 and (observed_limit is None or floor*1.15>observed_limit):
    xy=p+tangent*length*.75+normal*.24;batch.box((xy.x,xy.y,gz+floor*1.15),(.85,.45,.5),0,tuple(tangent))
 facade=batch.object('推定 외관 '+b['official_id'],facade_col,[framemat,glass,litglass]);facade['official_id']=b['official_id'];facade['basis']='procedural estimate; unverified window/AC positions'
 if b['official_id'] in neutral_remainders:
  facade.hide_render=True;facade.hide_viewport=True;facade['visibility_basis']='Unobserved remainder kept neutral; procedural windows/AC hidden.'
 if index%400==0:print('BUILDINGS',index,flush=True)
print('BUILDINGS_DONE',len(data['buildings']),window_count,flush=True)

# Manually reviewed observation profiles supersede generic frontage only in
# the visible scope; source images and unobserved upper/rear scope are retained.
observed_fronts=[]
if profile_specs:
 for spec in profile_specs:
  b=building_map.get(spec['official_id'])
  if not b:continue
  i,j=spec['edge'];p=Vector(b['points'][i]);q=Vector(b['points'][j]);t=(q-p).normalized();n=Vector((t.y,-t.x));W=(q-p).length;gz=b['ground_z'];H=b['display_height_m']
  batch=Batch();black=material('관측 창틀 '+spec['official_id'],tuple(spec.get('frame_color',[.025,.03,.033])),.38,.4)
  windowglass=material('관측 유리 참고 '+spec['official_id'],tuple(spec.get('glass_color',[.065,.16,.19])),.20,.3)
  mats=[black,windowglass,ivory,stone]
  def panel(x,z0,z1,width,out,mi):
   c=p+t*x+n*out;a=c-t*width/2;d=c+t*width/2
   batch.face([(a.x,a.y,gz+z0),(d.x,d.y,gz+z0),(d.x,d.y,gz+z1),(a.x,a.y,gz+z1)],mi)
  opening=spec.get('ground_opening');profile_top=min(H,spec.get('observed_z_max_m',H));profile_bottom=spec.get('observed_z_min_m',0);surface_lo,surface_hi=spec.get('surface_u_range',[0,1])
  if spec.get('suppress_base_panel'):pass
  elif opening:
   u0=opening['u0'];u1=opening['u1'];oh=opening['height_m'];panel(W*(surface_lo+surface_hi)/2,oh,profile_top,W*(surface_hi-surface_lo),.16,3)
   if u0>surface_lo:panel(W*(surface_lo+u0)/2,0,oh,W*(u0-surface_lo),.16,3)
   if surface_hi>u1:panel(W*(u1+surface_hi)/2,0,oh,W*(surface_hi-u1),.16,3)
  else:panel(W*(surface_lo+surface_hi)/2,profile_bottom,profile_top,W*(surface_hi-surface_lo),.16,3)
  for part in spec['panels']:
   if part.get('material') in ('light_brick','mixed_brick','stone_tiles'):
    m=brick.copy();m.name='관측 벽돌 참고 '+spec['official_id'];tex=next(n for n in m.node_tree.nodes if n.type=='TEX_BRICK')
    colors=[(.66,.57,.47,1),(.51,.45,.37,1),(.74,.72,.67,1)] if part['material']=='light_brick' else [(.64,.44,.30,1),(.23,.21,.19,1),(.63,.59,.51,1)]
    if part['material']=='stone_tiles':colors=part.get('tile_colors',[(.63,.59,.51,1),(.45,.42,.36,1),(.30,.29,.27,1)]);tex.inputs['Brick Width'].default_value=part.get('tile_width_m',.43);tex.inputs['Row Height'].default_value=part.get('tile_row_height_m',.25)
    if 'tile_offset' in part:tex.offset=part['tile_offset']
    colors=part.get('brick_colors',colors)
    for socket,color in zip(('Color1','Color2','Mortar'),colors):tex.inputs[socket].default_value=color
    # Brick courses follow this actual GIS wall tangent instead of world X.
    nodes=m.node_tree.nodes;links=m.node_tree.links;coord=next(v for v in nodes if v.type=='COMBXYZ');geom=next(v for v in nodes if v.type=='NEW_GEOMETRY');dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT';dot.inputs[1].default_value=(t.x,t.y,0);links.new(geom.outputs['Position'],dot.inputs[0]);links.new(dot.outputs['Value'],coord.inputs['X'])
    if part.get('joint_bump_m'):
     bump=nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=part['joint_bump_m'];bump.inputs['Strength'].default_value=.55;links.new(tex.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal'])
   else:m=material('관측 전면 외장 '+str(len(mats)),tuple(part['color']))
   mats.append(m);panel(W*part.get('x_fraction',.5),part['z0'],part['z1'],W*part.get('width_fraction',1),part.get('out',.17),len(mats)-1)
  for win in spec['windows']:
   x=win['x_fraction']*W;w=win['width_fraction']*W;h=win['height'];zz=win['z']
   if win.get('shape')=='traced_polygon':
    # Normalized photo outline; absolute size and facade registration remain
    # explicitly separate assumptions in the profile's provenance.
    outline=win['outline_uv']
    if len(outline)<3 or any(len(v)!=2 or any(not math.isfinite(a) or a<0 or a>1 for a in v) for v in outline):
     raise ValueError('Invalid normalized photo window outline')
    for width,height,out,mi in [(w+.12,h+.12,.23,0),(w,h,.24,1)]:
     verts=[]
     for u,v in outline:
      c=p+t*(x+(u-.5)*width)+n*out;verts.append((c.x,c.y,gz+zz-height/2+v*height))
     batch.face(verts,mi)
   elif win.get('shape')=='arch':
    def arch(width,height,out,mi):
     bottom=zz-height/2;top=zz+height/2;radius=width/2;cap=top-radius
     points=[(-width/2,bottom),(width/2,bottom)]+[(radius*math.cos(a*math.pi/16),cap+radius*math.sin(a*math.pi/16)) for a in range(17)]
     verts=[]
     for u,v in points:
      c=p+t*(x+u)+n*out;verts.append((c.x,c.y,gz+v))
     batch.face(verts,mi)
    arch(w+.12,h+.12,.23,0);arch(w,h,.24,1)
   else:panel(x,zz-h/2-.06,zz+h/2+.06,w+.12,.23,0);panel(x,zz-h/2,zz+h/2,w,.24,1)
   if win.get('curtain_fraction'):
    frac=win['curtain_fraction'];side=1 if win.get('curtain_side','right')=='right' else -1
    mats.append(material('사진 참고 커튼 명암',tuple(win.get('curtain_color',[.25,.31,.30]))));panel(x+side*w*(1-frac)/2,zz-h/2,zz+h/2,w*frac,.245,len(mats)-1)
   divisions=win.get('divisions',4 if w>5 else 2 if w>2 else 1)
   mullion_width=win.get('mullion_width_m',.045)
   for k in range(1,divisions):
    c=p+t*(x-w/2+w*k/divisions)+n*.26;batch.box((c.x,c.y,gz+zz),(mullion_width,.04,h),0,tuple(t))
   for k in range(1,win.get('horizontal_divisions',1)):
    c=p+t*x+n*.27;level=gz+zz-h/2+h*k/win['horizontal_divisions'];batch.box((c.x,c.y,level),(w,.045,mullion_width),0,tuple(t))
   if win.get('trim'):
    trim=win['trim'];mats.append(material('사진 참고 창 상하 돌출 테두리',tuple(trim['color'])));mi=len(mats)-1
    for level in (zz-h/2-.1,zz+h/2+.1):
     c=p+t*x+n*(.25+trim['projection_m']/2);batch.box((c.x,c.y,gz+level),(w+trim['extra_width_m'],trim['projection_m'],trim['height_m']),mi,tuple(t))
   if win.get('guard_rails'):
    c=p+t*x+n*.42
    for level in (.25,.55):batch.box((c.x,c.y,gz+zz-h/2+level),(w+.12,.035,.035),0,tuple(t))
   if win.get('grille'):
    grille=win['grille'];mats.append(material('사진 참고 얇은 창 격자',tuple(grille['color'])));mi=len(mats)-1;thin=grille.get('bar_m',.014)
    for k in range(1,grille['columns']):
     c=p+t*(x-w/2+w*k/grille['columns'])+n*.28;batch.box((c.x,c.y,gz+zz),(thin,.018,h),mi,tuple(t))
    for k in range(1,grille['rows']):
     c=p+t*x+n*.28;batch.box((c.x,c.y,gz+zz-h/2+h*k/grille['rows']),(w,.018,thin),mi,tuple(t))
  siding=spec.get('siding')
  if siding:
   zz=siding['z0']
   while zz<siding['z1']:
    c=p+t*W/2+n*.20;batch.box((c.x,c.y,gz+zz),(W,.025,.012),3,tuple(t));zz+=siding['spacing']
  for band in spec.get('vertical_bands',[]):
   mats.append(material('관측 세로 외장',tuple(band['color'])));panel(W*band['x_fraction'],band['z0'],band['z1'],W*band['width_fraction'],band.get('out',.245),len(mats)-1)
  for awning in spec.get('awnings',[]):
   mats.append(material('관측 차양 참고',tuple(awning['color'])));x=W*awning['x_fraction'];width=W*awning['width_fraction'];zz=gz+awning['z'];reach=awning['depth_m'];drop=awning['drop_m'];c=p+t*x
   if awning.get('shape')=='curved':
    # A photographed curved canopy profile; span, depth and rise are estimates.
    for k in range(12):
     cross=[]
     for step in (k,k+1):
      angle=step*math.pi/24
      at=c+n*(.25+reach*math.sin(angle));height=zz-drop*(1-math.cos(angle))
      cross.append((at,height))
     batch.face([(cross[0][0].x-t.x*width/2,cross[0][0].y-t.y*width/2,cross[0][1]),(cross[0][0].x+t.x*width/2,cross[0][0].y+t.y*width/2,cross[0][1]),(cross[1][0].x+t.x*width/2,cross[1][0].y+t.y*width/2,cross[1][1]),(cross[1][0].x-t.x*width/2,cross[1][0].y-t.y*width/2,cross[1][1])],len(mats)-1)
   else:
    coords=[c-t*width/2+n*.25,c+t*width/2+n*.25,c+t*width/2+n*(.25+reach),c-t*width/2+n*(.25+reach)]
    batch.face([(v.x,v.y,zz-(drop if i>1 else 0)) for i,v in enumerate(coords)],len(mats)-1)
  for sign in spec.get('signs',([spec['sign']] if spec.get('sign') else [])):
   x=W*sign['x_fraction']
   sign_mi=0
   if sign.get('background_color'):mats.append(material('관측 간판 바탕색',tuple(sign['background_color'])));sign_mi=len(mats)-1
   if sign.get('background',True):panel(x,sign['z']-sign['height']/2,sign['z']+sign['height']/2,W*sign['width_fraction'],sign.get('outset_m',.32),sign_mi)
   font=bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Unicode.ttf',check_existing=True)
   curve_text=bpy.data.curves.new(spec['name'],'FONT');curve_text.body=sign['text'];curve_text.font=font;curve_text.size=sign.get('font_size',.27);curve_text.align_x='CENTER'
   ob=bpy.data.objects.new('관측 간판 '+spec['official_id'],curve_text);facade_col.objects.link(ob);c=p+t*x+n*(sign.get('outset_m',.32)+.03);ob.location=(c.x,c.y,gz+sign['z']-.10);ob.rotation_euler=(math.pi/2,0,math.atan2(t.y,t.x));curve_text.materials.append(material('관측 글자색',tuple(sign['text_color'])) if sign.get('text_color') else sign_white)
  if spec.get('sign_art'):
   art=json.loads((ROOT/spec['sign_art']['file']).read_text());bounds=spec['sign_art']['bounds_m']
   for layer in art['layers']:
    mats.append(material('원본 윤곽 참고 간판 도형',tuple(layer['color'])));mi=len(mats)-1
    for tri in layer['triangles']:
     coords=[]
     for u,v in tri:
      c=p+t*(bounds[0]+u*(bounds[2]-bounds[0]))+n*spec['sign_art'].get('outset_m',.355);coords.append((c.x,c.y,gz+bounds[1]+v*(bounds[3]-bounds[1])))
     batch.face(coords,mi)
  for group in spec.get('louver_groups',[]):
   mats.append(material('사진 참고 은색 루버',tuple(group['color']),.38,.55));mi=len(mats)-1
   width=W*group['width_fraction'];low=gz+group['z0'];high=gz+group['z1'];c=p+t*(W*group['x_fraction'])+n*(.20+group['depth_m']/2)
   for j in range(group['slats']):
    level=low+(high-low)*j/(group['slats']-1);batch.box((c.x,c.y,level),(width,group['depth_m'],group['slat_height_m']),mi,tuple(t))
   for side in (-1,1):
    at=c+t*(side*width/2);batch.box((at.x,at.y,(low+high)/2),(.07,group['depth_m'],high-low+.07),mi,tuple(t))
  for balcony in spec.get('balconies',[]):
   x=W*balcony['x_fraction'];width=W*balcony['width_fraction'];bottom=gz+balcony['z'];depth=balcony['depth_m'];c=p+t*x+n*(depth/2+.17)
   batch.box((c.x,c.y,bottom),(width,depth,.17),3,tuple(t))
   rail_center=p+t*x+n*(depth+.17);rail_z=bottom+balcony.get('rail_height_m',.9)
   batch.box((rail_center.x,rail_center.y,rail_z),(width,.045,.045),0,tuple(t))
   for j in range(9):
    at=rail_center+t*width*(j/8-.5);batch.cylinder((at.x,at.y,bottom+.1),(at.x,at.y,rail_z),.018,mi=0,n=6)
  for bay in spec.get('curved_bays',[]):
   c=p+t*(W*bay['x_fraction'])+n*.24;radius=bay['radius_m'];low=gz+bay['z0'];high=gz+bay['z1'];arcs=[]
   for j in range(13):
    angle=-math.pi/2+j*math.pi/12;arcs.append(c+t*(radius*math.sin(angle))+n*(radius*math.cos(angle)))
   for a,bay_end in zip(arcs,arcs[1:]):batch.face([(a.x,a.y,low),(bay_end.x,bay_end.y,low),(bay_end.x,bay_end.y,high),(a.x,a.y,high)],1)
   for level in bay.get('mullion_z',[]):
    for a,bay_end in zip(arcs,arcs[1:]):batch.cylinder((a.x,a.y,gz+level),(bay_end.x,bay_end.y,gz+level),.025,mi=0,n=6)
  for column in spec.get('round_columns',[]):
   mats.append(material('관측 원형 장식 기둥',tuple(column['color']),.35,.25));c=p+t*(W*column['x_fraction'])+n*.3
   batch.cylinder((c.x,c.y,gz+column.get('z0',0)),(c.x,c.y,gz+column.get('z1',H)),column['radius_m'],mi=len(mats)-1,n=16)
  for decoration in spec.get('decorations',[]):
   mats.append(material('관측 외벽 장식',tuple(decoration['color'])));c=p+t*(W*decoration['x_fraction'])+n*.30;w=W*decoration['width_fraction']/2;zz=gz+decoration['z'];h=decoration['height']/2
   coords=[(-w,-h),(w,-h),(0,h)] if decoration['shape']=='triangle' else [(0,-h),(w,0),(0,h),(-w,0)]
   batch.face([(c.x+t.x*x,c.y+t.y*x,zz+y) for x,y in coords],len(mats)-1)
  for ac in spec.get('air_conditioners',[]):
   c=p+t*(W*ac['x_fraction'])+n*.42;zz=gz+ac['z'];batch.box((c.x,c.y,zz),(.75,.43,.48),2,tuple(t));fan=c+n*.23;batch.cylinder((fan.x,fan.y,zz),(fan.x+n.x*.025,fan.y+n.y*.025,zz),.18,mi=0,n=12)
  for index,fixture in enumerate(spec.get('sign_lights',[])):
   c=p+t*(W*fixture['x_fraction']);mount_z=gz+fixture.get('mount_z',fixture['z']-.18);zz=gz+fixture['z'];mount=c+n*.20;head=c+n*fixture.get('outset_m',.65)
   batch.cylinder((mount.x,mount.y,mount_z),(head.x,head.y,zz),.018,mi=0,n=8)
   size=fixture.get('head_dimensions_m',[.28,.15,.075]);batch.box((head.x,head.y,zz),tuple(size),2,tuple(t))
   if bulb not in mats:mats.append(bulb)
   batch.box((head.x,head.y,zz-size[2]/2-.007),(size[0]*.84,size[1]*.8,.015),mats.index(bulb),tuple(t))
   name='사진 참고 간판등 '+spec['official_id']+' '+str(index+1)
   ld_sign=bpy.data.lights.new(name,'SPOT');ld_sign.energy=fixture.get('energy_w',15);ld_sign.color=(1,.85,.65);ld_sign.spot_size=math.radians(85);ld_sign.spot_blend=.7
   lo_sign=bpy.data.objects.new(name,ld_sign);light_col.objects.link(lo_sign);lo_sign.location=(head.x,head.y,zz-.06)
   target=c+n*.22;direction=Vector((target.x-head.x,target.y-head.y,-.85));lo_sign.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
   lo_sign['source_building_candidate']=spec['official_id'];lo_sign['position_basis']='Photographed sign light count; building-relative position/size/height estimated, not surveyed ground fixture.';lo_sign['output_basis']='Illustrative15W default authorized by user; not measured brightness.'
  for terrace in spec.get('roof_terraces',[]):
   if terrace.get('brick_pattern'):
    tm=brick.copy();tm.name='사진 참고 옥상 벽돌';tex=next(n for n in tm.node_tree.nodes if n.type=='TEX_BRICK')
    for socket,color in zip(('Color1','Color2','Mortar'),[(.28,.10,.055,1),(.15,.045,.02,1),(.38,.32,.27,1)]):tex.inputs[socket].default_value=color
    mats.append(tm)
   else:mats.append(material('사진 참고 옥상 벽돌',tuple(terrace['color'])))
   mi=len(mats)-1
   c=p+t*(W*terrace['x_fraction'])-n*terrace['setback_m'];low=gz+terrace['z0'];high=gz+terrace['z1'];ww=W*terrace['width_fraction'];depth=terrace['depth_m']
   batch.box((c.x,c.y,(low+high)/2),(ww,depth,high-low),mi,tuple(t))
   for frac in (.02,.35,.68,.98):
    at=c+t*ww*(frac-.5)+n*(depth/2+.2);batch.cylinder((at.x,at.y,low),(at.x,at.y,high),.035,mi=2,n=8)
   batch.box((c.x,c.y,high),(ww+.25,depth+.5,.12),0,tuple(t))
  for array in spec.get('roof_solar_arrays',[]):
   mats.append(material('사진 참고 태양광 캐노피 — 높이·기울기 미측량',(.055,.10,.16),.3,.35));mi=len(mats)-1
   c=p+t*(W*array['x_fraction'])-n*array['setback_m'];ww=W*array['width_fraction'];depth=array['depth_m']
   verts=[]
   for side,deep in [(-1,1),(1,1),(1,-1),(-1,-1)]:
    at=c+t*(side*ww/2)+n*(deep*depth/2);height=array['z_front_m'] if deep>0 else array['z_back_m']
    verts.append((at.x,at.y,gz+height))
   batch.face(verts,mi)
   for k in range(4):batch.cylinder(verts[k],verts[(k+1)%4],.025,mi=0,n=6)
   for k in range(4):
    at=verts[k];base_level=6.7 if array['x_fraction']<.5 else H
    if at[2]>gz+base_level:batch.cylinder((at[0],at[1],gz+base_level),at,.03,mi=0,n=6)
  for spire in spec.get('roof_spires',[]):
   c=p+t*(W*spire['x_fraction'])-n*spire['setback_m'];base=gz+H;top=base+spire['height_m'];mats.append(material('사진 참고 주황 첨탑',(.72,.20,.045)))
   batch.cylinder((c.x,c.y,base),(c.x,c.y,top),spire['base_radius_m'],.04,len(mats)-1,n=8)
   batch.box((c.x,c.y,top+.6),(.085,.085,1.3),0,tuple(t));batch.box((c.x,c.y,top+.8),(.8,.085,.085),0,tuple(t))
  ob=batch.object('관측 전면 '+spec['official_id'],facade_col,mats);ob['official_id']=spec['official_id'];ob['provenance']=json.dumps(spec,ensure_ascii=False)
  observed_fronts.append(dict(spec=spec,center=list((p+q)/2),normal=list(n),tangent=list(t),ground_z=gz,height=H))

# Surveyed floor elevations are absent. Skirts close visible gaps between each
# flat building base and the provisional sloped ground, without altering A16.
foundations=Batch()
for b in data['buildings']:
 pts=b['points'];gz=b['ground_z']
 for ring in b['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):
   x,y=pts[i];u,v=pts[j];zi=min(gz-.03,z(x,y)-.03);zj=min(gz-.03,z(u,v)-.03)
   foundations.face([(x,y,zi),(u,v,zj),(u,v,gz+.015),(x,y,gz+.015)])
foundation=foundations.object('지형 접합 기초 — 기준고 추정',building_col,[concrete]);foundation['basis']='provisional skirt to close terrain gaps; floor elevations not surveyed'

road_batch=Batch();sidewalk_batch=Batch();mark_batch=Batch()
for r in data['roads']:
 pts=r['points'];resampled=[]
 for a,b in zip(pts,pts[1:]):
  dist=math.dist(a,b);n=max(1,math.ceil(dist/8))
  resampled.extend([(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n) for i in range(n)])
 resampled.append(pts[-1]);w=r['width_m'];edges=[]
 for i,p in enumerate(resampled):
  a=Vector(resampled[max(0,i-1)]);b=Vector(resampled[min(len(resampled)-1,i+1)]);t=(b-a).normalized();normal=Vector((-t.y,t.x));p=Vector(p)
  edges.append((p,normal))
 for i,((p,n),(q,m)) in enumerate(zip(edges,edges[1:])):
  def strip(o1,o2,batch,raise_z):
   coords=[p+n*o1,q+m*o1,q+m*o2,p+n*o2];batch.face([(v.x,v.y,z(v.x,v.y)+raise_z) for v in coords])
  strip(-w/2,w/2,road_batch,.11)
  if r['kind'] in ('primary','secondary','tertiary'):
   strip(-w/2-1.1,-w/2,sidewalk_batch,.22);strip(w/2,w/2+1.1,sidewalk_batch,.22)
   if i%3!=2:strip(-.055,.055,mark_batch,.125)
road_batch.object('OSM 중심선에서 만든 도로 — 폭 일부 추정',road_col,[asphalt]);sidewalk_batch.object('주요도로 보도 — 배치 추정',road_col,[paving]);mark_batch.object('중앙 차선 — 배치 추정',road_col,[yellow])
print('ROADS_DONE',len(data['roads']),flush=True)

# Shared low-poly tree meshes with smooth crowns; instances are not surveyed trees.
def tree_mesh(variant):
 b=Batch();b.cylinder((0,0,0),(0,0,.64),.025,.014,0,8)
 for cx,cy,cz,rx,ry,rz in [(0,0,.65,.27,.25,.34),(.12,0,.78,.20,.21,.26),(-.1,.07,.8,.18,.19,.24)]:
  for ring in range(6):
   phi1=math.pi*ring/6;phi2=math.pi*(ring+1)/6
   for j in range(10):
    th1=math.tau*j/10;th2=math.tau*(j+1)/10
    def point(ph,th):return(cx+rx*math.sin(ph)*math.cos(th),cy+ry*math.sin(ph)*math.sin(th),cz+rz*math.cos(ph))
    b.face([point(phi1,th1),point(phi2,th1),point(phi2,th2),point(phi1,th2)],1)
 proto=b.object('tree prototype'+str(variant),plant_col,[trunkmat,leafmats[variant]])
 for p in proto.data.polygons:p.use_smooth=True
 mesh=proto.data;bpy.data.objects.remove(proto,do_unlink=True);return mesh
leafmeshes=[tree_mesh(i) for i in range(4)]
for i,t in enumerate(data['vegetation']):
 ob=bpy.data.objects.new('추정 수목 '+str(i+1),leafmeshes[t['variant']]);plant_col.objects.link(ob);ob.location=(t['x'],t['y'],t['z']);ob.scale=(t['height'],)*3;ob.rotation_euler.z=(i*2.39)%math.tau
 ob['source_osm_polygon']=t['source_osm_area'];ob['position_basis']='procedural placement within mapped green area; individual location/height unverified'
print('TREES_DONE',len(data['vegetation']),flush=True)

pole_locations=[];fixture_mats=[concrete,metal,bulb,wiremat]
fixture_style_path=ROOT/'data/processed/fixture_overrides.json';fixture_styles=json.loads(fixture_style_path.read_text()) if fixture_style_path.exists() else {}
for f in data['fixtures']:
 x,y=f['xy'];gz=f['ground_z'];typ=f.get('installation_type','');is_utility=(typ=='한전주' or f['kind']=='utility_pole');wall=(typ=='건축물');h=f.get('height_m',8 if is_utility else 6);arm=f.get('arm_xy',[1,0]);dx,dy=arm
 b=Batch();fit=f.get('photo_geometry_fit') or f.get('photo_style_fit');own_mats=list(fixture_mats)
 if fit:
  pole_style=fit['pole_style'];concrete_pole=pole_style.get('material')=='concrete'
  own_mats.extend([material('사진 참고 지주 '+f['id'],pole_style['color_linear_rgb'],.9 if concrete_pole else .55,0 if concrete_pole else .55),material('사진 참고 등기구 '+f['id'],tuple(pole_style.get('head_color_linear_rgb',[.53,.56,.54])),.55,.55),material('사진 참고 암 '+f['id'],tuple(pole_style.get('arm_color_linear_rgb',pole_style['color_linear_rgb'])),.55,.55)])
 if not wall:
  b.cylinder((x,y,gz-.15),(x,y,gz+h),fit['pole_style']['base_diameter_m']/2 if fit else .16 if is_utility else .075,fit['pole_style']['top_diameter_m']/2 if fit else .11 if is_utility else .065,4 if fit else 0 if is_utility else 1,24 if fit else 12)
 if is_utility:
  if fit and fit.get('utility_hardware'):
   sys.path.insert(0,str(ROOT/'scripts'))
   from blender_fixture_details import add_observed_utility_details
   yellow_index=len(own_mats);own_mats.append(material('사진 참고 전주 보호띠 '+f['id'],(.65,.40,.025)))
   add_observed_utility_details(b.cylinder,b.face,f,fit['utility_hardware'],3,yellow_index)
  else:
   b.box((x,y,gz+h-.7),(1.35,.10,.10),1)
   for offset in (-.5,0,.5):b.cylinder((x+offset,y,gz+h-.7),(x+offset,y,gz+h-.4),.04,.04,3,6)
  if not (fit and fit.get('suppress_assumed_wire_connections')):pole_locations.append((x,y,gz+h-.5,f['id']))
 style=fixture_styles.get(f['id'],{})
 for j in range(style.get('transformer_count',0)):
  tx=x+(j-(style['transformer_count']-1)/2)*.7;ty=y+.26;bottom=gz+h-2
  b.cylinder((tx,ty,bottom),(tx,ty,bottom+.8),.23,mi=0,n=14);b.cylinder((tx,ty,bottom+.8),(tx,ty,bottom+.87),.27,mi=1,n=14)
 if f['kind']!='utility_pole':
  lh=6.0 if is_utility else h;reach=1.15 if not wall else .5
  heads=f.get('lamp_heads') or [dict(index=1,xy=[x+dx*reach,y+dy*reach],center_height_m=lh,arm_attach_height_m=lh-.4,shape='default',radiant_power_w=f.get('energy_w',75))]
  for head in heads:
   hx,hy=head['xy'];zz=gz+head['center_height_m']
   if fit and fit.get('style_only'):
    mid=(x+(hx-x)*.7,y+(hy-y)*.7,zz+.05);b.cylinder((x,y,gz+head['arm_attach_height_m']),mid,.035,.030,6,16);b.cylinder(mid,(hx,hy,zz),.030,.028,6,16)
   else:b.cylinder((x,y,gz+head['arm_attach_height_m']),(hx,hy,zz),.035,.028 if fit else .035,6 if fit else 1,16 if fit else 8)
   if head['shape']=='round_disc':
    b.cylinder((hx,hy,zz-.06),(hx,hy,zz+.06),head['size_m'][0]/2,mi=4,n=32);b.cylinder((hx,hy,zz-.068),(hx,hy,zz-.061),head['size_m'][0]*.43,mi=2,n=32)
   elif head['shape']=='slim_oval':
    length=math.hypot(hx-x,hy-y);t=((hx-x)/length,(hy-y)/length)
    b.cylinder((hx,hy,zz-.04),(hx,hy,zz+.04),.5,mi=5,n=24,stretch=tuple(head['size_m'][:2]),tangent=t);b.cylinder((hx,hy,zz-.048),(hx,hy,zz-.041),.5,mi=2,n=24,stretch=(head['size_m'][0]*.85,head['size_m'][1]*.83),tangent=t)
   else:
    b.box((hx,hy,zz),(.48,.22,.10),1);b.box((hx,hy,zz-.062),(.39,.17,.025),2)
   ld=bpy.data.lights.new(f['id']+' head '+str(head['index']),'SPOT');ld.energy=head['radiant_power_w'];ld.color=(1,.78,.48);ld.spot_size=math.radians(115);ld.spot_blend=.6;ld.shadow_soft_size=.13
   lo=bpy.data.objects.new(f['id']+' 가정 광원'+(' '+str(head['index']) if head['index']!=1 else ''),ld);light_col.objects.link(lo);lo.location=(hx,hy,zz-.10);lo['source_support_id']=f['id'];lo['source_head_index']=head['index'];lo['output_basis']='illustrative assumption authorized by user; not measured brightness'
 ob=b.object(f['id'],fixture_col,own_mats)
 if style:ob['observed_details_json']=json.dumps(style,ensure_ascii=False)
 for k,v in f.items():
  if k in ('xy','source_records'):continue
  ob[k]=v if isinstance(v,(str,int,float,bool)) else json.dumps(v,ensure_ascii=False)
 if f.get('source_records'):ob['source_records_json']=json.dumps(f['source_records'],ensure_ascii=False)
# These connections are hypotheses. Reject spans that penetrate the provisional
# building masses; do not shift source fixture coordinates to hide conflicts.
solid_vertices=[];solid_faces=[];solid_owners=[]
for b in data['buildings']:
 start=len(solid_vertices);N=len(b['points']);gz=b['ground_z'];height=b['display_height_m']
 solid_vertices.extend((x,y,gz+zz) for zz in (0,height) for x,y in b['points'])
 for tri in b['roof_triangles']:
  solid_faces.append(tuple(start+N+i for i in tri));solid_owners.append(b['official_id'])
 for ring in b['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):solid_faces.append((start+i,start+j,start+N+j,start+N+i));solid_owners.append(b['official_id'])
building_bvh=BVHTree.FromPolygons(solid_vertices,solid_faces,epsilon=.04)
def blocked_by_building(points):
 for a,b in zip(points,points[1:]):
  start=Vector(a);delta=Vector(b)-start;length=delta.length
  if length<.001:continue
  hit,normal,index,distance=building_bvh.ray_cast(start,delta/length,length)
  if hit is not None:return solid_owners[index]
 return None
connections=set();checked_connections=set();blocked_connections=[]
for i,p in enumerate(pole_locations):
 neighbors=sorted((math.dist(p[:2],q[:2]),j,q) for j,q in enumerate(pole_locations) if j!=i)
 for dist,j,q in neighbors[:2]:
  pair=tuple(sorted((i,j)))
  if not 5<dist<50 or pair in checked_connections:continue
  checked_connections.add(pair);paths=[]
  for offset in (-.34,.34):
   pts=[]
   for k in range(9):
    t=k/8;pts.append((p[0]+(q[0]-p[0])*t+offset,p[1]+(q[1]-p[1])*t,p[2]+(q[2]-p[2])*t-math.sin(t*math.pi)*min(.8,dist*.016)))
   paths.append(pts)
  blockers=[owner for pts in paths if (owner:=blocked_by_building(pts))]
  if blockers:
   blocked_connections.append(dict(poles=[p[3],q[3]],blocking_building_ids=sorted(set(blockers))));continue
  connections.add(pair)
  for pts in paths:
   ob=curve('전주간 연결선 — 경로 추정',pts,.012,wiremat,fixture_col);ob['basis']='nearest-neighbor visual approximation; provisional building collision filter; not verified electrical topology';ob['source_pole_ids']=json.dumps([p[3],q[3]])
wire_audit=dict(candidate_pairs=len(checked_connections),kept_pairs=len(connections),omitted_pairs=len(blocked_connections),omitted=blocked_connections,note='Omit spans intersecting provisional masses; unknown heights can cause false omissions. Remaining topology is assumed.')
scene['wire_span_audit_json']=json.dumps(wire_audit,ensure_ascii=False)
print('FIXTURES_DONE',len(data['fixtures']),len(connections),flush=True)

# Optional image-to-facade mapping is admitted only with an explicit identified
# wall and four inspected source-image corners; browser UI is not auto-textured.
textures_path=ROOT/'data/processed/facade_textures.json'
if textures_path.exists():
 for spec in json.loads(textures_path.read_text()):
  b=building_map.get(spec['official_id']);imgpath=ROOT/spec['image_file']
  if not b or not imgpath.exists() or not spec.get('verified_visible_wall'):continue
  i,j=spec['edge'];p=Vector(b['points'][i]);q=Vector(b['points'][j]);n=Vector(((q-p).y,-(q-p).x)).normalized();outset=spec.get('outset_m',.13);p+=n*outset;q+=n*outset
  low=b['ground_z']+spec['z_min'];high=b['ground_z']+spec['z_max']
  mesh=bpy.data.meshes.new('사진 외관');mesh.from_pydata([(p.x,p.y,low),(q.x,q.y,low),(q.x,q.y,high),(p.x,p.y,high)],[],[(0,1,2,3)]);mesh.update()
  uv=mesh.uv_layers.new();image=bpy.data.images.load(str(imgpath),check_existing=True)
  for loop,xy in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=xy
  m=material('NAVER 관측면 사진 '+spec['official_id'],(.6,.6,.6));nodes=m.node_tree.nodes;links=m.node_tree.links;tex=nodes.new('ShaderNodeTexImage');tex.image=image
  uvnode=nodes.new('ShaderNodeTexCoord');split=nodes.new('ShaderNodeSeparateXYZ');vec=nodes.new('ShaderNodeCombineXYZ');links.new(uvnode.outputs['UV'],split.inputs[0]);links.new(split.outputs['X'],vec.inputs['X']);links.new(split.outputs['Y'],vec.inputs['Y']);vec.inputs['Z'].default_value=1
  H=spec['homography'];terms=[]
  for row in range(3):
   dot=nodes.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT';dot.inputs[1].default_value=H[row*3:row*3+3];links.new(vec.outputs[0],dot.inputs[0]);terms.append(dot.outputs['Value'])
  image_uv=nodes.new('ShaderNodeCombineXYZ')
  for k,axis in enumerate(('X','Y')):
   div=nodes.new('ShaderNodeMath');div.operation='DIVIDE';links.new(terms[k],div.inputs[0]);links.new(terms[2],div.inputs[1]);links.new(div.outputs[0],image_uv.inputs[axis])
  links.new(image_uv.outputs[0],tex.inputs['Vector']);links.new(tex.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
  mesh.materials.append(m);ob=bpy.data.objects.new('사진 관측면 '+spec['official_id'],mesh);facade_col.objects.link(ob);ob['provenance']=json.dumps(spec,ensure_ascii=False)

font=bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
def camera(name,position,target,ortho=None):
 c=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,c);camera_col.objects.link(o);o.location=position;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();c.clip_end=20000;c.lens=28
 if ortho:c.type='ORTHO';c.ortho_scale=ortho
 return o
allpts=[p for b in data['buildings'] for p in b['points']];cx=sum(p[0] for p in allpts)/len(allpts);cy=sum(p[1] for p in allpts)/len(allpts)
overview=camera('00 전체 지형',(cx+1550,cy-2000,2350),(cx,cy,40),4300)
local_cams={}
for a in data['areas']:
 x,y=a['center_xy'];zz=z(x,y)
 local_cams[a['id']]=camera(a['name']+' 조감',(x+360,y-420,zz+390),(x,y,zz+8))
x,y=350,-941;zz=z(x,y)
street=camera('돌마루4길 보행 시점',(x,y,zz+1.7),(405,-921,zz+5.8))
# Stable viewing locations accompany the real POIs; they are illustrative cameras.
hongik_street=camera('홍익대 주변 보행 검토',(280,710,z(280,710)+1.7),(230,740,z(230,740)+6))
observed_cams=[];seen_render_ids=set()
for front in observed_fronts:
 spec=front['spec'];render_id=spec.get('render_id',spec['official_id'])
 if render_id in seen_render_ids:continue
 seen_render_ids.add(render_id)
 c=Vector(spec.get('camera_center',front['center']));n=Vector(front['normal']);t=Vector(front['tangent']);gz=front['ground_z'];h=front['height']
 position=c+n*spec.get('camera_distance',28)+t*spec.get('camera_tangent_offset',12)
 cam=camera(spec['name']+' 관측면 검토',(position.x,position.y,gz+spec.get('camera_z',h*.65)),(c.x,c.y,gz+spec.get('camera_target_z',h*.43)),spec.get('camera_scale',max(25,h*1.7)))
 observed_cams.append((front,cam))
hud_title=bpy.data.curves.new('현재 보기','FONT');hud_title.font=font;hud_title.size=1
title=bpy.data.objects.new('현재 보기',hud_title);hud_col.objects.link(title);hud_title.materials.append(white)
hud_note=bpy.data.curves.new('가정 안내','FONT');hud_note.font=font;hud_note.size=1
note=bpy.data.objects.new('가정 안내',hud_note);hud_col.objects.link(note);hud_note.materials.append(white)
def hud(cam,body,night):
 for ob,text,size,y in [(title,body,.026,.285),(note,'높이·외장 일부 추정 / 30m DSM 기반 지형 / 조명 출력·높이·점등 가정'+(' / 실제 조도 아님' if night else ''),.010,-.295)]:
  ob.parent=cam;ob.rotation_euler=(0,0,0);ob.data.body=text
  if cam.data.type=='ORTHO':s=cam.data.ortho_scale;ob.location=(-s*.46,s*y,-1);ob.data.size=s*size
  else:ob.location=(-.55,y*.9,-1);ob.data.size=size*1.25
world=bpy.data.worlds.new('실외 환경');world.use_nodes=True;scene.world=world
bg=world.node_tree.nodes.get('Background')
hdri_path=ROOT/'data/raw/assets/overcast_soil_puresky_2k.hdr'
hdri_node=None
if hdri_path.exists():
 hdri_node=world.node_tree.nodes.new('ShaderNodeTexEnvironment');hdri_node.image=bpy.data.images.load(str(hdri_path))
 world['environment_source']='Overcast Soil PureSky / Poly Haven / Jarod Guest, Sergej Majboroda / CC0; illustrative environment, not Jochiwon sky capture'

ld=bpy.data.lights.new('형상 확인용 태양 달빛','SUN');sun=bpy.data.objects.new('형상 확인용 태양 달빛',ld);scene.collection.objects.link(sun);sun.rotation_euler=Vector((.35,.65,-.8)).to_track_quat('-Z','Y').to_euler();ld.angle=.12

def lighting(night):
 if night:
  for link in list(bg.inputs['Color'].links):world.node_tree.links.remove(link)
  bg.inputs['Color'].default_value=(.065,.105,.19,1);bg.inputs['Strength'].default_value=.16;ld.energy=.065;ld.color=(.46,.61,1)
 else:
  if hdri_node:world.node_tree.links.new(hdri_node.outputs['Color'],bg.inputs['Color'])
  bg.inputs['Color'].default_value=(.60,.72,.90,1);bg.inputs['Strength'].default_value=.45;ld.energy=3.;ld.color=(1,.91,.76)
 for ob in light_col.objects:ob.hide_render=not night;ob.hide_viewport=not night
 litglass.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=3.0 if night else .03
 bulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=8 if night else .2

scene.render.engine='CYCLES';scene.cycles.samples=20 if opt.preview else 48;scene.cycles.use_denoising=True;scene.cycles.device='CPU'
scene.render.threads_mode='FIXED';scene.render.threads=8
scene.render.resolution_x=1400 if opt.preview else 1800;scene.render.resolution_y=900 if opt.preview else 1200;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX'
scene['origin_xy']=data['origin_xy'];scene['source_crs']='EPSG:5186 shifted local origin';scene['vertical_reference']=T['source']+'; z datum='+str(T['z_datum_m'])
scene['accuracy_notes']=json.dumps(data['summary'],ensure_ascii=False)
sys.path.insert(0,str(ROOT/'scripts'))
from blender_farmland import install_farmland
farmland_summary=install_farmland(ROOT,[scene])
from blender_watercourse import install_watercourse
install_watercourse(ROOT,[scene])
readme=bpy.data.texts.new('이 모델의 실제 자료와 추정 범위');readme.write(json.dumps(data['summary'],ensure_ascii=False,indent=2))
# Save before rendering so a long render can be resumed without rebuilding.
lighting(False);scene.camera=overview;hud(overview,'조치원 두 캠퍼스 · 지형과 동네 확장',False)
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.shading.color_type='MATERIAL';area.spaces.active.clip_end=20000;area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
views=[('world_day',overview,False,'조치원 · 두 캠퍼스와 주변 산지'),('world_night',overview,True,'조치원 · 임의 조명 야간 시연'),('dolmaru_day',street,False,'돌마루4길 · 보행 시점'),('dolmaru_night',street,True,'돌마루4길 · 임의 밝기 야간 시연'),('hongik_day',local_cams['hongik'],False,'홍익대 세종캠 주변'),('ku_day',local_cams['ku'],False,'고려대 세종캠 주변')]
views.extend((a['id']+'_day',local_cams[a['id']],False,a['name']) for a in data['areas'] if a['id'] in ('nongshim','suki','seochang'))
views.extend(('observed_'+front['spec'].get('render_id',front['spec']['official_id']),cam,False,front['spec']['name']) for front,cam in observed_cams)
views.extend(('observed_'+front['spec'].get('render_id',front['spec']['official_id'])+'_night',cam,True,front['spec']['name']+' · 임의 출력 야간') for front,cam in observed_cams if front['spec'].get('night_preview'))
if opt.views:
 requested=set(opt.views.split(','));known_views={v[0] for v in views}
 assert requested<=known_views,'Unknown preview names: '+str(requested-known_views)
 views=[v for v in views if v[0] in requested]
for name,cam,isnight,label in views:
 scene.camera=cam;lighting(isnight);hud(cam,label,isnight);scene.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True);print('RENDERED',name,flush=True)
lighting(False);scene.camera=overview;hud(overview,'조치원 두 캠퍼스 · 지형과 동네 확장',False)
def editable_night_scene():
 """Keep two usable scenes without requiring the user to run a Python toggle."""
 scene.name='조치원 · 낮'
 night=scene.copy();night.name='조치원 · 밤 (임의 출력)';night.use_fake_user=True
 night.world=scene.world.copy()
 nb=night.world.node_tree.nodes.get('Background')
 for link in list(nb.inputs['Color'].links):night.world.node_tree.links.remove(link)
 nb.inputs['Color'].default_value=(.065,.105,.19,1);nb.inputs['Strength'].default_value=.16
 moon=sun.copy();moon.data=sun.data.copy();moon.name='시연용 달빛';moon.data.energy=.065;moon.data.color=(.46,.61,1)
 night.collection.objects.unlink(sun);night.collection.objects.link(moon)
 for o in light_col.objects:o.hide_render=False;o.hide_viewport=False
 scene.view_layers[0].layer_collection.children[light_col.name].exclude=True
 night.view_layers[0].layer_collection.children[light_col.name].exclude=False
 # Facade copies share geometry but override only the illustrative lit material.
 nf=bpy.data.collections.new('야간 외관 — 공유 도형과 별도 발광');night.collection.children.link(nf)
 nm=litglass.copy();nm.name='야간 임의 점등 창';nm.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=3
 nightbulb=bulb.copy();nightbulb.name='야간 등기구 발광부 — 임의 밝기';nightbulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=8
 for ob in facade_col.objects:
  copy=ob.copy();nf.objects.link(copy)
  for slot in copy.material_slots:
   if slot.material==litglass:slot.link='OBJECT';slot.material=nm
   if slot.material==bulb:slot.link='OBJECT';slot.material=nightbulb
 night.view_layers[0].layer_collection.children[facade_col.name].exclude=True
 # Object material overrides keep fixture emission consistent with the
 # temporary night renders without changing the shared daytime material.
 nfixtures=bpy.data.collections.new('야간 시설 — 공유 도형과 별도 발광');night.collection.children.link(nfixtures)
 for ob in fixture_col.objects:
  copy=ob.copy();nfixtures.objects.link(copy)
  for slot in copy.material_slots:
   if slot.material==bulb:slot.link='OBJECT';slot.material=nightbulb
 night.view_layers[0].layer_collection.children[fixture_col.name].exclude=True
 night.camera=street
 night['lighting_assumptions']='Illustrative75W spot lights, assumed pole heights, directions and status. Not measured lux.'
 return night
night_scene=editable_night_scene()
if (ROOT/'data/processed/photo_surface_details.json').exists():
 from blender_source_details import install_source_details
 install_source_details(ROOT,[scene,night_scene])
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
validation=dict(building_footprints=len(data['buildings']),generated_building_meshes=sum(bool(o.get('official_id')) for o in building_col.objects),photo_facade_samples=len(photo_ids),new_observed_frontages=len(observed_fronts),new_observed_buildings=len({f['spec']['official_id'] for f in observed_fronts}),window_panels=window_count,fixture_objects=len(data['fixtures']),observed_sign_light_details=sum(len(s.get('sign_lights',[])) for s in profile_specs),light_objects=len(light_col.objects),tree_instances=len(plant_col.objects),terrain_grid=[nx,ny],assumed_wire_pairs=len(connections),omitted_colliding_wire_pairs=len(blocked_connections),editable_day_and_night_scenes=True,assumptions_preserved=True)
(OUT/'world_model_validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2));print('WORLD_VALIDATED',validation,flush=True)
