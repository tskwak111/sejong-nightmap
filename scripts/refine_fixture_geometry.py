"""Save a separate photo-refined native version; do not mutate the source blend."""
import argparse,copy,hashlib,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from fixture_photo_refinements import apply_fixture_photo_refinements
p=argparse.ArgumentParser();p.add_argument('--source',default='output/building_verification_20261029/jochiwon_verified.blend');p.add_argument('--output',default='output/reality_alignment_20261029/jochiwon_reality_aligned.blend');p.add_argument('--render',action='store_true');p.add_argument('--fixture',action='append',help='Only update the named existing support(s); preserve other refinements');opt=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
source=ROOT/opt.source;OUT=(ROOT/opt.output).parent;OUT.mkdir(parents=True,exist_ok=True);source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
world=apply_fixture_photo_refinements(copy.deepcopy(json.loads((ROOT/'data/processed/world_scene.json').read_text())))
bpy.ops.wm.open_mainfile(filepath=str(source));day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=day
class Batch:
 def __init__(self):self.vertices=[];self.faces=[];self.materials=[]
 def face(self,points,material):
  n=len(self.vertices);self.vertices.extend(points);self.faces.append(tuple(range(n,len(self.vertices))));self.materials.append(material)
 def cylinder(self,a,b,r1,r2=None,material=0,n=24,stretch=(1,1),tangent=(1,0)):
  a=Vector(a);b=Vector(b);axis=(b-a).normalized();ref=Vector((0,0,1)) if abs(axis.z)<.9 else Vector((1,0,0));u=axis.cross(ref).normalized();v=axis.cross(u);r2=r1 if r2 is None else r2
  if stretch!=(1,1):u=Vector((tangent[0],tangent[1],0));v=Vector((-tangent[1],tangent[0],0))
  rings=[[tuple(p+u*math.cos(i*math.tau/n)*r*stretch[0]+v*math.sin(i*math.tau/n)*r*stretch[1]) for i in range(n)] for p,r in [(a,r1),(b,r2)]]
  self.face(list(reversed(rings[0])),material);self.face(rings[1],material)
  for i in range(n):j=(i+1)%n;self.face([rings[0][i],rings[0][j],rings[1][j],rings[1][i]],material)
 def mesh(self,name,mats):
  mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.vertices,[],self.faces);mesh.update()
  for m in mats:mesh.materials.append(m)
  for face,mi in zip(mesh.polygons,self.materials):face.material_index=mi
  return mesh

def material(name,color):
 m=bpy.data.materials.get(name) or bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1);bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=.55;bs.inputs['Metallic'].default_value=.55;return m

cameras=[]
for f in world['fixtures']:
 fit=f.get('photo_geometry_fit') or f.get('photo_style_fit')
 if not fit or (opt.fixture and f['id'] not in opt.fixture):continue
 # These IDs are stable old manual candidates; preserve the source records.
 original=bpy.data.objects[f['id']];old_mesh=original.data;day_mats=list(old_mesh.materials)
 pole_index=len(day_mats);head_index=pole_index+1;arm_index=pole_index+2
 concrete=fit['pole_style'].get('material')=='concrete'
 pole_mat=material('사진 참고 지주 '+f['id'],fit['pole_style']['color_linear_rgb'])
 pole_bs=pole_mat.node_tree.nodes.get('Principled BSDF');pole_bs.inputs['Roughness'].default_value=.9 if concrete else .55;pole_bs.inputs['Metallic'].default_value=0 if concrete else .55
 head_mat=material('사진 참고 등기구 '+f['id'],fit['pole_style'].get('head_color_linear_rgb',[.53,.56,.54]));arm_mat=material('사진 참고 암 '+f['id'],fit['pole_style'].get('arm_color_linear_rgb',fit['pole_style']['color_linear_rgb']))
 mats=day_mats+[pole_mat,head_mat,arm_mat];x,y=f['xy'];gz=f['ground_z'];b=Batch();b.cylinder((x,y,gz-.15),(x,y,gz+f['height_m']),fit['pole_style']['base_diameter_m']/2,fit['pole_style']['top_diameter_m']/2,pole_index)
 if fit.get('utility_hardware'):
  from blender_fixture_details import add_observed_utility_details
  def cyl(a,z,r1,r2,mi,n):b.cylinder(a,z,r1,r2,mi,n)
  hardware=fit['utility_hardware'];black_index=len(mats);mats.append(material('사진 참고 검은 전주 부품 '+f['id'],(.025,.027,.025)));yellow_index=len(mats);mats.append(material('사진 참고 전주 보호띠 '+f['id'],(.65,.40,.025)))
  add_observed_utility_details(cyl,b.face,f,hardware,black_index,yellow_index)
 for h in f['lamp_heads']:
  hx,hy=h['xy'];zz=gz+h['center_height_m'];dx,dy=hx-x,hy-y;length=math.hypot(dx,dy);t=(dx/length,dy/length)
  if fit.get('style_only'):
   mid=(x+dx*.7,y+dy*.7,zz+.05);b.cylinder((x,y,gz+h['arm_attach_height_m']),mid,.035,.030,arm_index,n=16);b.cylinder(mid,(hx,hy,zz),.030,.028,arm_index,n=16)
  else:b.cylinder((x,y,gz+h['arm_attach_height_m']),(hx,hy,zz),.035,.028,arm_index,n=16)
  if h['shape']=='round_disc':
   b.cylinder((hx,hy,zz-.06),(hx,hy,zz+.06),h['size_m'][0]/2,material=pole_index,n=32)
   b.cylinder((hx,hy,zz-.068),(hx,hy,zz-.061),h['size_m'][0]*.43,material=2,n=32)
  else:
   b.cylinder((hx,hy,zz-.04),(hx,hy,zz+.04),.5,material=head_index,n=24,stretch=(h['size_m'][0],h['size_m'][1]),tangent=t)
   b.cylinder((hx,hy,zz-.048),(hx,hy,zz-.041),.5,material=2,n=24,stretch=(h['size_m'][0]*.85,h['size_m'][1]*.83),tangent=t)
 new_mesh=b.mesh(f['id']+' 写真条件部',mats)
 replacements=[o for o in bpy.data.objects if o.type=='MESH' and o.data==old_mesh]
 for ob in replacements:
  ob.data=new_mesh;ob['photo_style_fit_json' if fit.get('style_only') else 'photo_geometry_fit_json']=json.dumps(fit,ensure_ascii=False);ob['height_m']=f['height_m'];ob['ground_z']=gz;ob['height_basis']=f['height_basis'];ob['position_basis']=f['position_basis'];ob['photo_observed_head_count']=fit['photo_observed_head_count'];ob['old_manual_anchor_xy_json']=json.dumps(f.get('pre_photo_refinement',f)['xy'])
  if any(c.name.startswith('야간 시설') for c in ob.users_collection):
   ob.material_slots[2].link='OBJECT';ob.material_slots[2].material=bpy.data.materials['야간 등기구 발광부 — 임의 밝기']
 original_light=bpy.data.objects[f['id']+' 가정 광원']
 for h in f['lamp_heads']:
  name=f['id']+' 가정 광원'+(' '+str(h['index']) if h['index']!=1 else '')
  ob=bpy.data.objects.get(name)
  if ob is None:
   ob=original_light.copy()
   ob.data=original_light.data.copy();ob.name=f['id']+' 가정 광원 '+str(h['index']);bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님'].objects.link(ob)
  ob['source_support_id']=f['id'];ob['source_head_index']=h['index'];ob['photo_style_fit_json' if fit.get('style_only') else 'photo_geometry_fit_json']=json.dumps(fit,ensure_ascii=False);ob.location=(h['xy'][0],h['xy'][1],gz+h['center_height_m']-.10);ob.data.energy=h['radiant_power_w'];ob['output_basis']=h['power_basis']
 if fit.get('style_only'):
  print('PHOTO_STYLE_ONLY',f['id'],'POSE_AND_HEIGHT_PRESERVED',flush=True)
  continue
 for wire in bpy.data.objects:
  if f['id'] in json.loads(wire.get('source_pole_ids','[]')):
   wire.hide_render=True;wire.hide_viewport=True;wire['suppressed_after_photo_pose_change']='Original assumed connection retained but hidden; endpoints/topology not re-observed.'
 # A source-camera view provides a repeatable photo/model comparison.
 fit_data=json.loads((ROOT/fit['fit_record']).read_text());heights={r['frame']:r['cameraAboveAssumedCommonBaseZ'] for r in fit_data['heightEstimatesM']}
 for frame in fit['pixels_and_camera_gps']:
  if frame['id'] not in ('a','c','d'):continue
  px,py=frame['camera_local_xy_m']
  cam_data=bpy.data.cameras.new('사진 교차검토 '+f['id'].removeprefix('streetview-')+' '+frame['id']);cam_data.sensor_fit='VERTICAL';cam_data.sensor_height=32;cam_data.lens=16/math.tan(math.radians(40));cam_data.clip_end=10000;cam=bpy.data.objects.new(cam_data.name,cam_data);bpy.data.collections['08 낮 밤 검토 카메라'].objects.link(cam);cam.location=(px,py,gz+heights[frame['id']]);yaw,pitch=math.radians(frame['yaw']),math.radians(frame['pitch']);cam.rotation_euler=Vector((math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch))).to_track_quat('-Z','Y').to_euler();cameras.append(cam)
 assert len(replacements)==2,'Expected shared day/night fixture meshes'
 print('REFINED_FIXTURE',f['id'],'SOURCE_PRESERVED',len(f['source_records']),'PHOTO_HEADS',len(f['lamp_heads']),flush=True)
world['summary']['modeled_luminaires_after_photo_refinement']=len(bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님'].objects)
(OUT/'world_scene.json').write_text(json.dumps(world,ensure_ascii=False,separators=(',',':')))
text=bpy.data.texts.new('사진 3시점 시설 보정 — 현장 실측 아님');text.write(json.dumps(world['summary'],ensure_ascii=False,indent=2)+'\n원본 CSV와 원본 Blender 보존. 조건부 사진 위치/치수이며 절대 위치·높이·현재 점등 검증이 아님. 지주와 등머리 수를 구별.\n')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/opt.output));assert hashlib.sha256(source.read_bytes()).hexdigest()==source_sha
if opt.render:
 day=bpy.data.scenes['조치원 · 낮'];bpy.context.window.scene=day
 for cam in cameras:
  day.camera=cam;day.render.resolution_x=1280;day.render.resolution_y=800;day.render.resolution_percentage=100;day.cycles.samples=12;day.render.filepath=str(OUT/(cam.name+'.png'));bpy.ops.render.render(write_still=True);print('RENDERED_PHOTO_COMPARISON',cam.name,flush=True)
print('PHOTO_REFINED_VERSION_SAVED',opt.output,'LIGHTS',world['summary']['modeled_luminaires_after_photo_refinement'],'ORIGINAL_UNCHANGED',flush=True)
