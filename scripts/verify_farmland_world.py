"""Reopen the delivered file and check source/mesh correspondence and terrain contact."""
import hashlib
import json
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/remaining_scope_20261028'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
data=json.loads((ROOT/'data/processed/farmland_scene.json').read_text())
for name,sha in data['provenance']['source_files'].items():
    assert hashlib.sha256((ROOT/'data/raw/landcover'/name).read_bytes()).hexdigest()==sha
day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)']
collection=bpy.data.collections['10 공식 팜맵 농경지 — 필지별 촬영연도 보존']
assert day.collection.children[collection.name]==night.collection.children[collection.name]
objects={o['id']:o for o in collection.objects}
assert len(objects)==len(data['fields'])==2086
terrain=bpy.data.objects['Copernicus DSM 필터링 지형']
bvh=BVHTree.FromPolygons([v.co for v in terrain.data.vertices],
                        [tuple(p.vertices) for p in terrain.data.polygons],all_triangles=True)
max_area_error=0;max_contact_error=0;sampled=0;total_area=0
for field in data['fields']:
    ob=objects[field['id']]
    assert json.loads(ob['source_properties_json'])==field['source_properties']
    assert ob['class_code']==field['source_properties']['CLSF_CD']
    area=0
    for p in ob.data.polygons:
        a,b,c=[ob.data.vertices[k].co for k in p.vertices]
        area+=abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))*.5
    max_area_error=max(max_area_error,abs(area-field['display_area_m2']))
    total_area+=area
    # Use face interiors: a ray exactly on the outer terrain border can miss
    # due to Blender float32/triangle-edge arithmetic (first observed at
    # y=2284.048095703125). Parcel boundaries remain checked by projected area.
    for face in list(ob.data.polygons)[::max(1,len(ob.data.polygons)//4)]:
        if face.area<1e-5:continue
        p=sum((ob.data.vertices[k].co for k in face.vertices),Vector())/3
        hit=bvh.ray_cast((p.x,p.y,1000),(0,0,-1))
        assert hit[0] is not None,(field['id'],tuple(p),'terrain interior ray missed')
        max_contact_error=max(max_contact_error,abs(p.z-hit[0].z-.035));sampled+=1
assert max_area_error<.1,(max_area_error,'mesh area')
assert max_contact_error<.002,(max_contact_error,'terrain contact')
assert sum(o.type=='MESH' for o in bpy.data.collections['05 공개 보안등 및 관측 시설 — 높이 출력 추정'].objects)==334
assert len(bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님'].objects)==335
result=dict(saved_file_reopened=True,source_hashes_match=True,official_parcels=2086,
    source_class_and_dates_preserved=True,max_parcel_area_error_m2=max_area_error,
    projected_field_area_m2=total_area,terrain_contact_samples=sampled,
    max_display_offset_error_m=max_contact_error,shared_editable_day_night_farmland=True,
    ground_supports=334,illustrative_lights=335,new_ground_supports=0,
    limitations='No all-area facility survey or all-height measurement claimed; crop/season appearance unobserved.')
(OUT/'saved_farmland_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print('SAVED_FARMLAND_VALIDATED',result,flush=True)
