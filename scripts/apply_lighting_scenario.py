"""Apply a browser-exported scenario to a NEW editable Blender copy.

The local dashboard and Blender use the same emitter IDs and model power ratio.
This does not control physical devices, calibrate lux or map the dashboard's
uniform ambient index to Blender's world radiance.
"""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--scenario',required=True);parser.add_argument('--output',required=True);parser.add_argument('--render');parser.add_argument('--width',type=int,default=1280);parser.add_argument('--exposure',type=float,default=2);parser.add_argument('--data-dir',default='simulator/data');parser.add_argument('--snapshot',default='data/processed/lighting_parameter_snapshot.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
scenario_path=Path(args.scenario).resolve();output=Path(args.output).resolve();value=json.loads(scenario_path.read_text())
data_dir=ROOT/args.data_dir
manifest=json.loads((data_dir/'manifest.json').read_text())
if value.get('version')!=1 or value.get('datasetId')!=manifest['datasetId']:raise ValueError('Scenario dataset/version mismatch')
if not isinstance(value.get('lights'),list) or len(value['lights'])>1000:raise ValueError('Invalid light rows')
allowed=set(manifest['lightIds']);controls={}
for row in value['lights']:
    identity=row.get('id')
    if identity not in allowed or identity in controls or type(row.get('enabled')) is not bool:raise ValueError('Unknown/duplicate ID or nonboolean state')
    for key,lo,hi in [('powerPercent',0,500),('azimuth',0,360),('tilt',0,85),('beam',5,170)]:
        number=row.get(key)
        if type(number) not in (float,int) or not math.isfinite(number) or not lo<=number<=hi:raise ValueError('Invalid '+key)
    controls[identity]=row
source=(ROOT/manifest['sourceBlend']).resolve()
if output==source:raise ValueError('Choose a new output; source model must stay unchanged')
output.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(source));night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=night;bpy.context.view_layer.update()
snapshot=json.loads((ROOT/args.snapshot).read_text())
if (ROOT/snapshot['source_blend']).resolve()!=source:raise ValueError('Snapshot/source model mismatch')
source_light_count=len(snapshot['luminaires'])
canonical={}
for area in manifest['regions']:
    for row in json.loads((data_dir/f'{area["id"]}.json').read_text())['lights']:canonical[row['id']]=row
objects={};nominal={};linked=set();matched_faces=0
for row in snapshot['luminaires']:
    ob=bpy.data.objects[row['blender_object']];identity=row['id'];objects[identity]=ob;nominal[identity]=row['render_radiant_power_w']
    ob['nightmap_id']=identity;ob['nominal_model_radiant_power_w']=nominal[identity];ob['power_is_measured']=False
    ob['control_note']='Native Light Power is editable; emitter glow follows it. Model W is not electrical W or calibrated lux.'
# Disabled virtual candidates stay absent in Blender. Enabled ones are explicit
# proposal objects in their own collection, never mixed into real facility data.
virtual_col=bpy.data.collections.new('나이트맵 가상 보조등 — 실제 시설 아님');night.collection.children.link(virtual_col)
for identity,c in controls.items():
    row=canonical[identity]
    if not row['virtual'] or not c['enabled']:continue
    ld=bpy.data.lights.new(identity,'SPOT');ld.energy=row['powerW'];ld.color=row['color'];ld.spot_blend=row['blend'];ld.shadow_soft_size=.13
    ob=bpy.data.objects.new(identity+' 가상 광원',ld);virtual_col.objects.link(ob);ob.location=row['position'];ob['nightmap_id']=identity;ob['virtual_installation_not_real']=True
    objects[identity]=ob;nominal[identity]=row['powerW']
    x,y,z=row['position'];height=row['height'];bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.07,depth=height,location=(x-.6,y,z-height/2));pole=bpy.context.object;pole.name=identity+' 가상 기둥';pole['virtual_installation_not_real']=True
    for col in list(pole.users_collection):col.objects.unlink(pole)
    virtual_col.objects.link(pole)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=.035,depth=.6,location=(x-.3,y,z+.04),rotation=(0,math.pi/2,0));arm=bpy.context.object;arm.name=identity+' 가상 암'
    for col in list(arm.users_collection):col.objects.unlink(arm)
    virtual_col.objects.link(arm)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z+.08));head=bpy.context.object;head.name=identity+' 가상 등머리';head.scale=(.45,.2,.08);head['virtual_installation_not_real']=True
    for col in list(head.users_collection):col.objects.unlink(head)
    virtual_col.objects.link(head)
    mat=bpy.data.materials.new('임의 조명 발광부 '+identity);mat.use_nodes=True;head.data.materials.append(mat)
bpy.context.view_layer.update()
for identity,ob in objects.items():
    c=controls.get(identity)
    if c:
        ob.data.energy=nominal[identity]*c['powerPercent']/100 if c['enabled'] else 0
        a=math.radians(c['azimuth']);t=math.radians(c['tilt']);axis=Vector((math.sin(a)*math.sin(t),math.cos(a)*math.sin(t),-math.cos(t)))
        ob.rotation_euler=axis.to_track_quat('-Z','Y').to_euler();ob.data.spot_size=math.radians(c['beam'])
        ob['imported_scenario_state_json']=json.dumps(c,ensure_ascii=False)
    ob.hide_render=False;ob.hide_viewport=False
# Give each emitter its own material. The source meshes/materials remain in the
# original file; duplicate shared meshes before adding per-face material slots.
materials={}
def linked_material(identity):
    if identity in materials:return materials[identity]
    ob=objects[identity];mat=bpy.data.materials.new('나이트맵 발광 연동 '+identity);mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*ob.data.color,1);bs.inputs['Emission Color'].default_value=(*ob.data.color,1)
    curve=bs.inputs['Emission Strength'].driver_add('default_value');driver=curve.driver;variable=driver.variables.new();variable.name='power';variable.type='SINGLE_PROP';variable.targets[0].id_type='LIGHT';variable.targets[0].id=ob.data;variable.targets[0].data_path='energy';driver.expression=f'8*max(0,power)/{nominal[identity]:.12g}'
    materials[identity]=mat;return mat
candidates=list(objects)
for mesh_ob in list(night.objects):
    if mesh_ob.type!='MESH' or mesh_ob.hide_render or not mesh_ob.visible_get(view_layer=night.view_layers[0]):continue
    emitting={i for i,slot in enumerate(mesh_ob.material_slots) if slot.material and (slot.material.name.startswith('임의 조명 발광부') or slot.material.name.startswith('야간 등기구 발광부'))}
    if not emitting:continue
    faces=[f.index for f in mesh_ob.data.polygons if f.material_index in emitting]
    if not faces:continue
    if mesh_ob.data.users>1:mesh_ob.data=mesh_ob.data.copy()
    slots={}
    for index in faces:
        face=mesh_ob.data.polygons[index];center=mesh_ob.matrix_world@face.center
        identity=min(candidates,key=lambda i:(objects[i].location-center).length_squared)
        if (objects[identity].location-center).length>1:continue
        if identity not in slots:
            slots[identity]=len(mesh_ob.data.materials);mesh_ob.data.materials.append(linked_material(identity))
        face.material_index=slots[identity];linked.add(identity);matched_faces+=1
# Remove unconfirmed decorative window emission in this scenario copy. Window
# geometry remains; real shop/interior light output is not known.
for mat in bpy.data.materials:
    if not mat.use_nodes or mat.name.startswith('나이트맵 발광 연동'):continue
    for node in mat.node_tree.nodes:
        if node.type=='BSDF_PRINCIPLED' and 'Emission Strength' in node.inputs:node.inputs['Emission Strength'].default_value=0
night['nightmap_scenario_json']=json.dumps(value,ensure_ascii=False);night['nightmap_dataset_id']=manifest['datasetId'];night['nightmap_geometry_revision']=manifest.get('geometryRevision',manifest['datasetId']);night['absolute_lux_calibrated']=False
night['ambient_note']='Dashboard uniform ambient index is not converted to Blender world radiance. World/moon stay fixed for renders.'
night['analysis_only_settings_json']=json.dumps(value.get('settings',{}),ensure_ascii=False)
region_id=value.get('regionId','demo');region_meta=next((r for r in manifest['regions'] if r['id']==region_id),manifest['regions'][0])
# Preserve source cameras and provide a clearly named scenario overview camera.
cx,cy=region_meta['center'];sx,sy=region_meta['size'];points=json.loads((data_dir/f'{region_meta["id"]}.json').read_text())['points'];gz=sum(p[2] for p in points)/max(1,len(points))
cam_data=bpy.data.cameras.new('나이트맵 비교 카메라');cam=bpy.data.objects.new('나이트맵 비교 카메라',cam_data);night.collection.objects.link(cam);cam.location=(cx+sx*.42,cy-sy*.63,gz+sx*.43);target=Vector((cx,cy,gz+4));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=36;night.camera=cam
# Exclude source camera-attached HUD labels from the new camera's view.
for ob in night.objects:
    if any('화면 설명' in col.name for col in ob.users_collection):ob.hide_render=True
night.view_settings.exposure=args.exposure;night['fixed_comparison_exposure_stops']=args.exposure;night.render.resolution_x=args.width;night.render.resolution_y=round(args.width*.625);night.render.resolution_percentage=100
night.cycles.samples=48;night.cycles.use_denoising=True
bpy.context.view_layer.update()
assert len(objects)>=source_light_count
assert set(objects)-linked==set(),f'Emitter material association incomplete: {set(objects)-linked}'
for identity,c in controls.items():
    if identity not in objects:continue
    assert abs(objects[identity].data.energy-(nominal[identity]*c['powerPercent']/100 if c['enabled'] else 0))<.0001
bpy.ops.wm.save_as_mainfile(filepath=str(output))
report=dict(source=str(source),output=str(output),scenario=str(scenario_path),datasetId=manifest['datasetId'],geometryRevision=manifest.get('geometryRevision',manifest['datasetId']),sourceLights=source_light_count,linkedEmitters=len(linked),linkedFaces=matched_faces,virtualEnabled=len(objects)-source_light_count,off=[i for i,o in objects.items() if o.data.energy==0],fixedExposureStops=args.exposure,ambientTranslatedToBlender=False,absoluteLuxCalibrated=False,physicalDeviceControl=False)
output.with_suffix('.report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
if args.render:
    night.render.filepath=str(Path(args.render).resolve());bpy.ops.render.render(write_still=True)
print('NIGHTMAP_SCENARIO_APPLIED',json.dumps(report,ensure_ascii=False),flush=True)
