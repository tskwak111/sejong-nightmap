"""Read all saved support anchor and luminaire coordinates without saving."""
import argparse,hashlib,json,math,sys
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--source-blend',required=True);p.add_argument('--world-scene',default='data/processed/world_scene.json');p.add_argument('--output',required=True);opt=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
path=ROOT/opt.source_blend;sha=hashlib.sha256(path.read_bytes()).hexdigest();world=json.loads((ROOT/opt.world_scene).read_text());bpy.ops.wm.open_mainfile(filepath=str(path));rows=[]
for f in world['fixtures']:
 ob=bpy.data.objects.get(f['id']);r={'id':f['id'],'exists':ob is not None}
 if ob:
  points=[ob.matrix_world@ob.data.vertices[i].co for i in ob.data.polygons[0].vertices];center=[sum(v[k] for v in points)/len(points) for k in range(3)];r.update(type=ob.type,first_cylinder_cap_center_xyz_m=center,xy_error_m=math.dist(center[:2],f['xy']),kind=ob.get('kind'),source_records_json=ob.get('source_records_json'),position_basis=ob.get('position_basis'))
 rows.append(r)
lights=[dict(object=o.name,type=o.type,position=list(o.location),parent=o.parent.name if o.parent else None,powerW=o.data.energy,sign_building_candidate=o.get('source_building_candidate')) for o in bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님'].objects]
result=dict(sourceBlend=opt.source_blend,sha256=sha,fixtures=rows,luminaires=lights,source_unchanged=hashlib.sha256(path.read_bytes()).hexdigest()==sha)
(ROOT/opt.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print('NATIVE_FIXTURE_INVENTORY',len(rows),'LIGHTS',len(lights),'SOURCE_UNCHANGED',result['source_unchanged'],flush=True)
