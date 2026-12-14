"""Export source Blender geometry and static visibility for the local simulator.

Ray visibility uses saved terrain/building masses. Photometry is an explicitly
assumed cone and relative inverse-square contribution, not measured lux.
"""
import argparse
import base64
import hashlib
import json
import math
import sys
import time
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--region',help='One region for focused repair');parser.add_argument('--skip-assets',action='store_true');parser.add_argument('--assets-only',action='store_true',help='Refresh render materials/geometry without recalculating analytical data');parser.add_argument('--source-blend');parser.add_argument('--world-scene',default='data/processed/world_scene.json');parser.add_argument('--snapshot',default='data/processed/lighting_parameter_snapshot.json');parser.add_argument('--data-dir',default='simulator/data');parser.add_argument('--preserve-reference',action='store_true')
opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=ROOT/opt.data_dir;OUT.mkdir(parents=True,exist_ok=True)
source=opt.source_blend or json.loads((ROOT/'overnight_status.json').read_text())['world_file']
previous_manifest=json.loads((OUT/'manifest.json').read_text()) if (OUT/'manifest.json').exists() else {}
previous_regions={p.stem:json.loads(p.read_text()) for p in OUT.glob('*.json') if p.stem in ('all','demo','ku','hongik','nongshim','suki','seochang')}
bpy.ops.wm.open_mainfile(filepath=str(ROOT/source));day=bpy.data.scenes['조치원 · 낮'];bpy.context.window.scene=day
world=json.loads((ROOT/opt.world_scene).read_text())
snapshot=json.loads((ROOT/opt.snapshot).read_text())
snapshot_by_object={r['blender_object']:r for r in snapshot['luminaires']}
fixtures_by_id={r['id']:r for r in world['fixtures']}
lights=[]
for ob in bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님'].objects:
    # The daytime view layer excludes these lights, so matrix_world may still
    # be stale after loading. Root light rotations are saved Euler transforms.
    record=snapshot_by_object[ob.name]
    assert ob.parent is None,'Explicit parent transform handling is required'
    axis=ob.rotation_euler.to_quaternion()@Vector((0,0,-1))
    support=record['source_support_id'];label=support.replace('public-security-','보안등 ').replace('streetview-','사진 후보 ') if support else '한도령 간판등 '+record['id'].rsplit('-',1)[-1]
    fixture=fixtures_by_id.get(support,{})
    if fixture.get('lamp_heads'):label+=' · 등머리 '+record['id'].rsplit('-',1)[-1]
    for head in fixture.get('lamp_heads',[]):
        if head['index']==int(record['id'].rsplit('-',1)[-1]) and head.get('display_label'):label=head['display_label']
    source_record=next(iter(fixture.get('source_records',[])),{})
    if source_record.get('보안등위치명'):label=source_record['보안등위치명']
    lights.append(dict(id=record['id'],object=ob.name,label=label,position=list(ob.location),powerW=ob.data.energy,
        azimuth=math.degrees(math.atan2(axis.x,axis.y))%360,tilt=math.degrees(math.acos(max(-1,min(1,-axis.z)))),
        beam=math.degrees(ob.data.spot_size),blend=ob.data.spot_blend,color=list(ob.data.color),virtual=False,
        height=record['model_head_center_height_m'],heightBasis=record['height_basis'],
        positionBasis='conditional_multiview_photo_georeference' if fixture.get('photo_geometry_fit') else 'manual_candidate_20m' if support and support.startswith('streetview-') else 'osm_mapped_point' if support and support.startswith('osm-') else 'public_source_coordinate' if support else 'candidate_building_relative',
        observedOn=None,address=source_record.get('소재지도로명주소') or source_record.get('소재지지번주소',''),
        supportId=support,source=fixture.get('source','사진 참고 모델'),
        sourceDate=source_record.get('데이터기준일자',''),installationType=fixture.get('installation_type','미확인')))
lights.sort(key=lambda light:light['id'])
regions=[dict(id='demo',name='돌마루5길 · 대표 시연',center=[537.3624,-712.7106],size=[180,160])]
for area in world['areas']:
    detail=world.get('detail_region_overrides',{}).get(area['id'],{})
    regions.append(dict(id=area['id'],name=area['name'],center=detail.get('center',area['center_xy']),size=detail.get('size',[320,260])))
all_xy=[p for b in world['buildings'] for p in b['points']]+[l['position'][:2] for l in lights]
lo=[min(p[i] for p in all_xy)-80 for i in (0,1)];hi=[max(p[i] for p in all_xy)+80 for i in (0,1)]
regions.insert(1,dict(id='all',name='전체 다섯 구역 · 등록 조명 전체',center=[(lo[i]+hi[i])/2 for i in (0,1)],size=[hi[i]-lo[i] for i in (0,1)],mode='map'))

def mesh_bvh(objects):
    verts=[];faces=[]
    for ob in objects:
        if ob.type!='MESH':continue
        start=len(verts);verts.extend(tuple(ob.matrix_world@v.co) for v in ob.data.vertices)
        faces.extend(tuple(start+i for i in face.vertices) for face in ob.data.polygons)
    return BVHTree.FromPolygons(verts,faces,all_triangles=False)

roads=[bpy.data.objects[name] for name in ['OSM 중심선에서 만든 도로 — 폭 일부 추정','주요도로 보도 — 배치 추정']]
road_bvh=mesh_bvh(roads)
building_objects=list(bpy.data.collections['02 건물 전체 — 높이 근거는 객체 속성'].objects)
photo_collection=bpy.data.collections.get('08 거리뷰 참고 외관 3동 — 세부 치수 추정')
if photo_collection:building_objects+=list(photo_collection.all_objects)
building_bvh=mesh_bvh(building_objects)
obstacles=building_objects+list(bpy.data.collections['01 실제 표고 기반 지형 — 30m DSM 필터링'].objects)
obstacle_bvh=mesh_bvh(obstacles)
depsgraph=bpy.context.evaluated_depsgraph_get()
print('VISIBILITY_BVHS_READY',flush=True)

def baseline_values(data):
    points=np.array(data['points']);normals=np.array(data['normals']);values=np.zeros(len(points))
    mask=np.unpackbits(np.frombuffer(base64.b64decode(data['visibility']),dtype=np.uint8),bitorder='little')
    for j,light in enumerate(data['lights']):
        if light['virtual']:continue
        v=points-np.array(light['position']);d2=np.sum(v*v,axis=1);unit=v/np.sqrt(d2[:,None]);a,t=np.radians([light['azimuth'],light['tilt']])
        axis=np.array([np.sin(a)*np.sin(t),np.cos(a)*np.sin(t),-np.cos(t)])
        cosine=unit@axis;outer=math.cos(math.radians(light['beam']/2));inner=math.cos(math.radians(light['beam']/2*(1-light['blend'])))
        f=np.clip((cosine-outer)/max(1e-9,inner-outer),0,1);f=f*f*(3-2*f)
        incidence=np.maximum(0,-np.sum(unit*normals,axis=1))
        solid_angle=2*math.pi*(1-(inner+outer)/2)
        values+=light['powerW']/solid_angle*incidence/d2*f*mask[j*len(points):(j+1)*len(points)]
    return values

def geometry_intersects(ob,bounds):
    corners=[ob.matrix_world@Vector(corner) for corner in ob.bound_box]
    return max(c.x for c in corners)>=bounds[0] and min(c.x for c in corners)<=bounds[2] and max(c.y for c in corners)>=bounds[1] and min(c.y for c in corners)<=bounds[3]

material_cache={}
def simple_material(original):
    if original and original.name in material_cache:return material_cache[original.name]
    name=original.name if original else 'neutral'
    mat=bpy.data.materials.new('WEB '+name);mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF')
    if original and original.use_nodes:
        source_bs=original.node_tree.nodes.get('Principled BSDF')
        if source_bs:
            color=list(source_bs.inputs['Base Color'].default_value)
            if original.name.startswith('공식 분류 ') and source_bs.inputs['Base Color'].is_linked:
                # FarmMap noise/row shaders cannot be exported as glTF nodes.
                # Their source diffuse swatch holds the intended soil palette;
                # the linked socket's unused default is Blender's pale gray.
                color=list(original.diffuse_color)
            brick=next((n for n in original.node_tree.nodes if n.type=='TEX_BRICK'),None)
            if brick:color=[(brick.inputs['Color1'].default_value[k]+brick.inputs['Color2'].default_value[k])/2 for k in range(4)]
            bs.inputs['Base Color'].default_value=color
            for prop in ['Roughness','Metallic']:bs.inputs[prop].default_value=source_bs.inputs[prop].default_value
    else:bs.inputs['Base Color'].default_value=(.45,.45,.42,1)
    mat.diffuse_color=bs.inputs['Base Color'].default_value;material_cache[name]=mat
    return mat

def export_asset(region,data):
    cx,cy=region['center'];sx,sy=region['size'];bounds=[cx-sx/2-35,cy-sy/2-35,cx+sx/2+35,cy+sy/2+35]
    scene=bpy.data.scenes.new('WEB EXPORT '+region['id']);collection=scene.collection
    emitted=0;objects=0;triangles=0
    for ob in list(day.objects):
        if ob.type not in ('MESH','CURVE','FONT') or ob.hide_render or not ob.visible_get(view_layer=day.view_layers[0]):continue
        if any('화면 설명' in c.name or '카메라' in c.name for c in ob.users_collection):continue
        if not geometry_intersects(ob,bounds):continue
        evaluated=ob.evaluated_get(depsgraph);mesh=evaluated.to_mesh()
        if not mesh:continue
        verts=[ob.matrix_world@v.co for v in mesh.vertices];huge=ob.dimensions.x>sx*1.5 or ob.dimensions.y>sy*1.5
        groups={}
        source_mats=[slot.material for slot in ob.material_slots]
        for face in mesh.polygons:
            if huge:
                coords=[verts[i] for i in face.vertices]
                if max(c.x for c in coords)<bounds[0] or min(c.x for c in coords)>bounds[2] or max(c.y for c in coords)<bounds[1] or min(c.y for c in coords)>bounds[3]:continue
            material=source_mats[face.material_index] if face.material_index<len(source_mats) else None
            key=('ordinary',face.material_index)
            if material and (material.name.startswith('임의 조명 발광부') or material.name.startswith('야간 등기구 발광부')):
                center=ob.matrix_world@face.center
                nearest=min(data['lights'],key=lambda light:(Vector(light['position'])-center).length_squared)
                if (Vector(nearest['position'])-center).length<1:
                    key=('emitter',nearest['id']);emitted+=1
            groups.setdefault(key,[]).append(tuple(face.vertices))
        for key,faces in groups.items():
            used=sorted({i for face in faces for i in face});mapping={i:j for j,i in enumerate(used)}
            local=[(verts[i].x-cx,verts[i].y-cy,verts[i].z) for i in used]
            target=bpy.data.meshes.new('WEB '+ob.name);target.from_pydata(local,[],[tuple(mapping[i] for i in f) for f in faces]);target.update()
            target_object=bpy.data.objects.new(ob.name+' '+str(key),target);collection.objects.link(target_object)
            if key[0]=='emitter':
                mat=bpy.data.materials.new('WEB emitter '+str(key[1]));mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.9,.75,.45,1)
                bs.inputs['Emission Color'].default_value=(1,.7,.35,1);bs.inputs['Emission Strength'].default_value=2
                target_object['simLightId']=key[1];target_object['simRole']='emitter';target.materials.append(mat)
            else:target.materials.append(simple_material(source_mats[key[1]] if key[1]<len(source_mats) else None))
            objects+=1;triangles+=sum(len(f)-2 for f in faces)
        evaluated.to_mesh_clear()
    bpy.context.window.scene=scene
    bpy.ops.export_scene.gltf(filepath=str(OUT/(region['id']+'.glb')),export_format='GLB',use_selection=False,
        use_active_scene=True,export_cameras=False,export_lights=False,export_extras=True,export_animations=False)
    bpy.context.window.scene=day
    for ob in list(scene.objects):bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.scenes.remove(scene)
    print('GLB_SAVED',region['id'],objects,triangles,'emitter_faces',emitted,flush=True)

for region in regions:
    if opt.region and region['id']!=opt.region:continue
    if opt.assets_only:
        if region.get('mode')!='map':
            data=json.loads((OUT/(region['id']+'.json')).read_text())
            export_asset(region,data)
        continue
    start=time.monotonic();cx,cy=region['center'];sx,sy=region['size'];step=5 if region.get('mode')=='map' else 2.5
    points=[];normals=[];cells=[];nx=math.ceil(sx/step);ny=math.ceil(sy/step)
    for j in range(ny):
        for i in range(nx):
            x=cx-sx/2+(i+.5)*step;y=cy-sy/2+(j+.5)*step
            hit,normal,_,_=road_bvh.ray_cast(Vector((x,y,500)),Vector((0,0,-1)),600)
            if hit is None:continue
            sample=hit+Vector((0,0,.15))
            # A modeled road-width strip can overlap a building mass. Do not
            # count points inside solid buildings as dark outdoor walkways.
            ceiling,ceiling_normal,_,_=building_bvh.ray_cast(sample,Vector((0,0,1)),500)
            if ceiling is not None and ceiling_normal.z>.1:continue
            points.append([x,y,hit.z+.15]);normals.append(list(normal if normal.z>0 else -normal));cells.append([i,j])
    selected=[]
    for light in lights:
        x,y,_=light['position'];dx=max(0,abs(x-cx)-sx/2);dy=max(0,abs(y-cy)-sy/2)
        if region.get('mode')=='map' or math.hypot(dx,dy)<=100:selected.append(dict(light))
    # Three explicit virtual candidates, never represented as existing assets.
    candidates=[]
    for point in sorted(points,key=lambda p:min(math.dist(p[:2],l['position'][:2]) for l in selected),reverse=True):
        if min(math.dist(point[:2],l['position'][:2]) for l in selected)<12:continue
        if any(math.dist(point[:2],p[:2])<30 for p in candidates):continue
        candidates.append(point)
        if len(candidates)==3:break
    previous_candidates=[l for l in previous_regions.get(region['id'],{}).get('lights',[]) if l['virtual']]
    # Removing a stale obstruction must not silently move previously exposed
    # hypothetical proposals. Reuse them only while their road sample remains.
    point_keys={(round(p[0],3),round(p[1],3),round(p[2],3)) for p in points}
    reusable=len(previous_candidates)==3 and all((round(l['position'][0],3),round(l['position'][1],3),round(l['position'][2]-5.85,3)) in point_keys for l in previous_candidates)
    if reusable:selected.extend(previous_candidates)
    else:
        for k,p in enumerate(candidates):
            selected.append(dict(id=f'candidate/{region["id"]}/{k+1}',label=f'가상 보조등 후보 {k+1}',position=[p[0],p[1],p[2]+5.85],powerW=75,azimuth=0,tilt=0,beam=115,blend=.6,color=[1,.78,.48],virtual=True,height=6,heightBasis='hypothetical_installation',positionBasis='virtual_road_sample_not_approved_site',observedOn=None))
    count=len(points);bits=np.zeros(len(selected)*count,dtype=np.uint8)
    for j,light in enumerate(selected):
        target=Vector(light['position'])
        for i,coords in enumerate(points):
            point=Vector(coords);delta=target-point;distance=delta.length
            hit,_,_,d=obstacle_bvh.ray_cast(point,delta.normalized(),max(0,distance-.05))
            bits[j*count+i]=1 if hit is None else 0
    route_samples=[]
    # Road-centerline samples, explicitly not surveyed pedestrian trajectories.
    if points:
        grid={tuple(cell):i for i,cell in enumerate(cells)}
        for road in world['roads']:
            if road['kind'] in ('motorway','motorway_link','trunk','trunk_link'):continue
            for a,b in zip(road['points'],road['points'][1:]):
                length=math.dist(a,b);n=max(1,math.ceil(length/5))
                for k in range(n):
                    x=a[0]+(b[0]-a[0])*(k+.5)/n;y=a[1]+(b[1]-a[1])*(k+.5)/n
                    cell=(math.floor((x-(cx-sx/2))/step),math.floor((y-(cy-sy/2))/step))
                    if cell in grid:route_samples.append(dict(point=grid[cell],length=length/n,roadId=road['id']))
    data=dict(**region,step=step,nx=nx,ny=ny,points=np.round(points,5).tolist(),normals=np.round(normals,6).tolist(),cells=cells,
        lights=selected,visibility=base64.b64encode(np.packbits(bits,bitorder='little').tobytes()).decode(),routeSamples=route_samples,
        visibilityBasis='Saved building masses and terrain; fine facade accessories and trees excluded from numeric occlusion.',
        roadBasis='OSM centers and partly assumed widths; 2.5m sensor grid15cm over modeled surface, not surveyed walkway.')
    data['baselineRaw']=np.round(baseline_values(data),10).tolist()
    (OUT/(region['id']+'.json')).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    print('REGION_FIELDS_SAVED',region['id'],count,len(selected),round(time.monotonic()-start,1),flush=True)
    if not opt.skip_assets and region.get('mode')!='map':export_asset(region,data)

def preserve_surface_detail(manifest):
    # Display detail is separate from the stable lighting/scenario dataset.
    sys.path.insert(0,str(ROOT/'scripts'))
    from export_surface_recipes import write_surface_recipes
    surface=write_surface_recipes(ROOT/source,OUT/'surface-recipes.json',manifest['geometryRevision'])
    manifest['surfaceDetail']={'file':'surface-recipes.json','sourceSha256':surface['sourceSha256'],'recipeCount':len(surface['recipes']),'fieldMeasured':False,'individualPatternObserved':False,'numericLightingChanged':False}
    runtime=ROOT/'simulator'
    manifest['materialRevision']=hashlib.sha256((OUT/'surface-recipes.json').read_bytes()+b''.join((runtime/name).read_bytes() for name in ('procedural-surfaces.js','atlas-shadows.js','app.js'))).hexdigest()[:20]

if opt.assets_only:
    manifest=json.loads((OUT/'manifest.json').read_text())
    preserve_surface_detail(manifest)
    manifest['farmlandMaterialPolicy']='Preserve source FarmMap soil diffuse swatches when flattening procedural shaders; no measured albedo or numerical-lighting change.'
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('SIMULATOR_MATERIAL_ASSETS_REFRESHED',flush=True)
    sys.exit(0)

existing=[]
for region in regions:
    path=OUT/(region['id']+'.json')
    if path.exists():
        data=json.loads(path.read_text());canonical={l['id']:l for l in lights}
        for light in data['lights']:
            if light['id'] in canonical:
                for key in ['label','address','supportId','source','sourceDate','installationType']:light[key]=canonical[light['id']][key]
        path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
        existing.append(data)
positive=np.concatenate([np.array(data['baselineRaw']) for data in existing if data.get('mode')!='map']);positive=positive[positive>0]
reference=previous_manifest['reference'] if opt.preserve_reference and previous_manifest else float(np.percentile(positive,95)) if len(positive) else 1
sys.path.insert(0,str(ROOT/'scripts'))
from analysis_geometry_revision import analysis_geometry_revision
geometry_revision=analysis_geometry_revision((ROOT/source).read_bytes(),Path(__file__).read_bytes(),existing)
from light_layout_compatibility import controls_compatible
compatible=bool(previous_manifest) and controls_compatible(previous_regions,{data['id']:data for data in existing})
dataset_id=previous_manifest['datasetId'] if compatible else geometry_revision
manifest=dict(version=1,datasetId=dataset_id,geometryRevision=geometry_revision,datasetIdPolicy='Retain controls only when every global emitter pose/default/category is unchanged and every old regional light remains available. A view may expand to existing global emitters. Geometry revision separately identifies changed occlusion/domain.',sourceBlend=source,reference=reference,referencePolicy='One pooled baseline95th-percentile reference for all regions; fixed across scenario changes. Index is not lux.',
    regions=[dict(id=data['id'],name=data['name'],center=data['center'],size=data['size'],lights=len(data['lights']),samples=len(data['points']),mode=data.get('mode','3d')) for data in existing],
    assetCoverage=f'Full five-area source extent and all{len(lights)}modeled emitters in5m analysis map; six bounded2.5m detailed3Dtiles.',
    buildingPresenceReview=world.get('building_presence_review'),
    buildingFootprintReview=world.get('building_footprint_review'),
    limitations=['No field-calibrated lux or current real on/off status.','Most lamp heights/directions and generic cone photometry assumed.',f'Source building height missing for{sum(b.get("height_m") is None for b in world["buildings"])}of{len(world["buildings"])}active footprints.','Numeric occlusion uses building masses and30mDSM; detailed facade/tree shadows are not in the numeric model.','Road widths and pedestrian access not fully verified.',f"Official update dates do not establish physical presence. {len(world.get('building_presence_review',{}).get('excluded_ids',[]))} source-position masses withheld by imagery review; physical identity, exact boundary and current legal status remain unverified. Other buildings not exhaustively checked."],
    lightIds=sorted({light['id'] for data in existing for light in data['lights']}))
if world.get('watercourse_display'):
    watercourse=world['watercourse_display']
    manifest['watercourseDisplay']=dict(source='OpenStreetMap named watercourse centerlines',records=watercourse['summary']['mapped_centerline_records'],lengthM=watercourse['summary']['mapped_centerline_length_m'],widthWaterLevelAndFlowVerified=False,limits=watercourse['limits'])
    manifest['limitations'].append('Watercourse widths, banks, flow strip and levels are illustrative, not surveyed current observations.')
if world.get('building_footprint_review'):
    count=len(world['building_footprint_review']['admitted_ids'])
    manifest['limitations'].append(f'{count} register micro-polygons replaced by individually reviewed OSM display footprints. Original register geometry and A16 heights retained; mapped roofs are not surveyed wall outlines and facades remain unverified.')
if world.get('photo_recess_review'):
    manifest['photoReferencedRecesses']=world['photo_recess_review']
    manifest['limitations'].append('Photo-referenced entry recesses and columns use assumed dimensions; they are not surveyed complete garages or verified through routes. Their modeled body geometry participates in numeric occlusion.')
roof_proxies=[dict(buildingId=b['official_id'],**b['photo_roof_proxy']) for b in world['buildings'] if b.get('photo_roof_proxy')]
if roof_proxies:
    manifest['photoRoofProxies']=roof_proxies
    manifest['limitations'].append('Photo-proportional roof envelopes preserve source maximum heights/footprints, but eaves, setbacks, curve profiles, skylight dimensions and hidden rear completion are assumptions. These opaque envelopes participate in numerical occlusion; glass transmission is not modeled.')
if world.get('summary',{}).get('estimated_building_ground_corrections'):
    manifest['displayBaseCorrections']=world['summary']['estimated_building_ground_corrections']
    manifest['limitations'].append('Building-base offsets align displayed entrances to modeled ground using photo relationships. They are not surveyed absolute elevations; original ground and official building heights are retained.')
if world.get('detail_region_scope_reviews'):
    manifest['regionScopeChanges']=world['detail_region_scope_reviews']
    manifest['limitations'].append('Expanded view statistics use a different sampled domain; changes from older version totals are not measured lighting improvements. Saved controls recalculate on the current domain.')
preserve_surface_detail(manifest)
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
overview=dict(areas=world['areas'],buildings=[dict(id=b['official_id'],points=b['points'],center=b['center'],height=b['display_height_m'],heightBasis=b['height_basis']) for b in world['buildings']],
    lights=[dict(id=light['id'],position=light['position']) for light in lights],roads=[dict(kind=r['kind'],points=r['points']) for r in world['roads']])
(OUT/'overview.json').write_text(json.dumps(overview,ensure_ascii=False,separators=(',',':')))
print('SIMULATOR_EXPORT_COMPLETE',len(existing),'global_reference',reference,flush=True)
