"""Patch reviewed register micro-polygons in a new native file, preserving others."""
import argparse,bmesh,bpy,hashlib,json,math,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--world-scene',required=True);p.add_argument('--output',required=True);p.add_argument('--render',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);OUT=(ROOT/a.output).parent;OUT.mkdir(exist_ok=True,parents=True)
source=ROOT/a.source;source_hash=hashlib.sha256(source.read_bytes()).hexdigest();world=json.loads((ROOT/a.world_scene).read_text());rows=[b for b in world['buildings'] if b.get('footprint_refinement')];ids={b['official_id'] for b in rows}
bpy.ops.wm.open_mainfile(filepath=str(source));day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=day
lights_before={o.name:(tuple(o.location),tuple(o.rotation_euler),o.data.energy) for o in bpy.data.objects if o.type=='LIGHT'}
all_body=bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성'];facade_col=bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함'];camera_col=bpy.data.collections['08 낮 밤 검토 카메라']
cameras=[]
for ident,key in [('2013226028523450910300000000','clover-cluster'),('2013226157003450667400000000','kingdom'),('2013225973493460200400000000','sinan387')]:
 b=next(v for v in rows if v['official_id']==ident);center=Vector((sum(p[0] for p in b['points'])/len(b['points']),sum(p[1] for p in b['points'])/len(b['points']),b['ground_z']+b['display_height_m']*.45))
 cam_data=bpy.data.cameras.new('도형 복원 검토 '+key);cam_data.lens=36;cam_data.clip_end=10000;cam=bpy.data.objects.new(cam_data.name,cam_data);camera_col.objects.link(cam);cam.location=center+Vector((-28,-35,27));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cameras.append((key,cam))
def render(scene,cam,path):
 bpy.context.window.scene=scene;scene.camera=cam;scene.render.resolution_x=960;scene.render.resolution_y=720;scene.render.resolution_percentage=100;scene.cycles.samples=12;scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
if a.render:
 for key,cam in cameras[:2]:render(day,cam,OUT/(key+'-before.png'))
bpy.context.window.scene=day
# Shared day/night body meshes are replaced together; known facade profiles are unaffected.
for b in rows:
 objects=[o for o in all_body.objects if o.get('official_id')==b['official_id']];assert len(objects)==1,(b['official_id'],len(objects));ob=objects[0]
 assert not any(o.get('official_id')==b['official_id'] for o in facade_col.objects),'Do not replace a photo-referenced facade automatically'
 old=ob.data;pts=b['points'];n=len(pts);gz=b['ground_z'];h=b['display_height_m'];verts=[(x,y,gz+z) for z in (0,h) for x,y in pts];tri=b['roof_triangles'];faces=[tuple(i+n for i in t) for t in tri]+[tuple(reversed(t)) for t in tri]
 roof_n=len(faces)
 for ring in b['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):faces.append((i,j,j+n,i+n))
 mesh=bpy.data.meshes.new('지도 대조 경계 '+b['official_id']);mesh.from_pydata(verts,[],faces);mesh.update()
 for mat in old.materials:mesh.materials.append(mat)
 for face in list(mesh.polygons)[:roof_n]:face.material_index=1
 for o in bpy.data.objects:
  if o.type=='MESH' and o.data==old:o.data=mesh
 ob['footprint_refinement_json']=json.dumps(b['footprint_refinement'],ensure_ascii=False);ob['original_micro_footprint_json']=json.dumps(b['source_footprint_before_refinement'],ensure_ascii=False);ob['footprint_basis']=b['footprint_basis'];ob['osm_match_id']=b['osm_match_id'];ob['height_basis']=b['height_basis'];ob['actual_all_sides_verified']=False
 # Neutral dark window motifs are illustrative, not an invented shop/light state.
 vs=[];fs=[];mi=[]
 def panel(a,c,z,width,height,offset,material):
  t=(c-a).normalized();normal=Vector((t.y,-t.x));q=(a+c)*.5+normal*offset;v=q-t*width/2;u=q+t*width/2;start=len(vs);vs.extend([(v.x,v.y,z-height/2),(u.x,u.y,z-height/2),(u.x,u.y,z+height/2),(v.x,v.y,z+height/2)]);fs.append(tuple(range(start,start+4)));mi.append(material)
 floors=max(1,min(24,b['display_levels']));fh=h/floors
 for ring in b['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):
   start,end=Vector(pts[i]),Vector(pts[j]);length=(end-start).length
   if length<2:continue
   count=max(1,int(length/2.5));width=min(1.8,length/(count+1)*.78);height=min(1.5,fh*.51);axis=(end-start).normalized()
   for floor in range(floors):
    for col in range(count):
     center=start+axis*length*(col+.5)/count;aa=center-axis*width/2;cc=center+axis*width/2;z=gz+(floor+.5)*fh
     panel(aa,cc,z,width+.11,height+.11,.055,0);panel(aa,cc,z,width,height,.065,1)
 m=bpy.data.meshes.new('미관측 창문 패턴 '+b['official_id']);m.from_pydata(vs,[],fs);m.update();m.materials.append(bpy.data.materials['추정 창틀']);m.materials.append(bpy.data.materials['추정 창 유리'])
 for face,index in zip(m.polygons,mi):face.material_index=index
 o=bpy.data.objects.new('미관측 외관 '+b['official_id'],m);facade_col.objects.link(o);o['official_id']=b['official_id'];o['basis']='procedural unverified window motifs; no measured or current illumination claim'
 # The original daytime facade collection is excluded in the night scene.
 # Reuse the dark motifs there too; do not invent a lit-window pattern.
 night_copy=o.copy();bpy.data.collections['야간 외관 — 공유 도형과 별도 발광'].objects.link(night_copy)
# Remove32 former micro-edge skirts, then install only the new perimeter skirts.
keys=[]
for b in rows:
 old=b['source_footprint_before_refinement']
 for ring in old['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):keys.append((old['points'][i],old['points'][j]))
def distance(a,b):return min(max(math.dist(a[0],b[0]),math.dist(a[1],b[1])),max(math.dist(a[0],b[1]),math.dist(a[1],b[0])))
foundation=bpy.data.objects['지형 접합 기초 — 기준고 추정'];bm=bmesh.new();bm.from_mesh(foundation.data);remove=[]
for f in bm.faces:
 xy=sorted({(float((foundation.matrix_world@v.co).x),float((foundation.matrix_world@v.co).y)) for v in f.verts})
 if len(xy)==2 and any(distance(xy,k)<.002 for k in keys):remove.append(f)
assert len(remove)==len(keys),(len(remove),len(keys));bmesh.ops.delete(bm,geom=remove,context='FACES');bm.to_mesh(foundation.data);bm.free();foundation.data.update()
T=world['terrain']
def ground(x,y):
 c=max(0,min(T['nx']-1.00001,(x-T['x0'])/T['step']));r=max(0,min(T['ny']-1.00001,(T['y0']-y)/T['step']));i,j=int(c),int(r);fx,fy=c-i,r-j;g=T['values'];return (g[j][i]*(1-fx)+g[j][i+1]*fx)*(1-fy)+(g[j+1][i]*(1-fx)+g[j+1][i+1]*fx)*fy
vertices=[];faces=[]
for b in rows:
 for ring in b['rings']:
  for i,j in zip(ring,ring[1:]+ring[:1]):
   x,y=b['points'][i];u,v=b['points'][j];gz=b['ground_z'];start=len(vertices);vertices.extend([(x,y,min(gz-.03,ground(x,y)-.03)),(u,v,min(gz-.03,ground(u,v)-.03)),(u,v,gz+.015),(x,y,gz+.015)]);faces.append(tuple(range(start,start+4)))
m=bpy.data.meshes.new('보정 도형 지면 접합');m.from_pydata(vertices,[],faces);m.update();m.materials.append(bpy.data.materials['추정 전주 콘크리트']);o=bpy.data.objects.new('지도 대조8동 지면 접합 — 높이 기준 미측량',m);all_body.objects.link(o);o['basis']='display skirts; original base datum unchanged, no surveyed floor level'
assert lights_before=={o.name:(tuple(o.location),tuple(o.rotation_euler),o.data.energy) for o in bpy.data.objects if o.type=='LIGHT'}
for scene in [day,night]:scene['building_footprint_review_json']=json.dumps(world['building_footprint_review'],ensure_ascii=False)
text=bpy.data.texts.new('지도 대조 건물 경계 보정 — 원본 보존');text.write(json.dumps(world['building_footprint_review'],ensure_ascii=False,indent=2)+'\n층수/창문/외장/지붕 형태는 관측 범위 밖에서 가정이며 원본A16높이는 유지.\n')
bpy.context.window.scene=day;day.camera=cameras[1][1];bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/a.output));assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
report={'source':a.source,'sourceSha256':source_hash,'output':a.output,'changedIds':sorted(ids),'lightsUnchanged':True,'heightAndBaseUnchanged':True,'oldFoundationFacesRemoved':len(remove),'newFoundationFaces':len(faces),'facadesAreProcedural':True,'actualFieldOutlineVerified':False};(OUT/'native-footprint-correction.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
if a.render:
 for key,cam in cameras:render(day,cam,OUT/(key+'-after.png'))
 render(night,cameras[1][1],OUT/'kingdom-night.png')
print('MAPPED_FOOTPRINTS_NATIVE_SAVED',len(ids),'LIGHT_POSES_UNCHANGED',flush=True)
