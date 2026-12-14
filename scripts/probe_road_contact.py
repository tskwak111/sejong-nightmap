"""Measure visible road/terrain intersections in a saved world; no source survey claim."""
import argparse
import json
import sys
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--blend',default='output/remaining_scope_20261028/jochiwon_world.blend');p.add_argument('--out',default='output/rigorous_20261028/road_contact_before.json')
opt=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/opt.blend))
terrain=bpy.data.objects['Copernicus DSM 필터링 지형']
road=next(o for o in bpy.data.objects if o.name.startswith('OSM 중심선에서 만든 도로') and o.type=='MESH')
def bvh(ob):return BVHTree.FromPolygons([ob.matrix_world@v.co for v in ob.data.vertices],[tuple(p.vertices) for p in ob.data.polygons])
ground=bvh(terrain);surface=bvh(road);errors=[];misses=0
step=max(1,len(road.data.polygons)//6000)
for face in list(road.data.polygons)[::step]:
    pos=face.center
    a=surface.ray_cast((pos.x,pos.y,1000),(0,0,-1))[0]
    g=ground.ray_cast((pos.x,pos.y,1000),(0,0,-1))[0]
    if a is None or g is None:misses+=1;continue
    errors.append(dict(x=pos.x,y=pos.y,clearance_m=a.z-g.z))
values=sorted(x['clearance_m'] for x in errors)
report=dict(blend=opt.blend,road_faces=len(road.data.polygons),samples=len(values),misses=misses,
    buried_below_ground=sum(v<-.002 for v in values),clearance_min_m=values[0],clearance_max_m=values[-1],
    clearance_median_m=values[len(values)//2],worst=sorted(errors,key=lambda x:x['clearance_m'])[:12],
    note='Model surface contact only; does not validate real road width, elevation, pavement, markings or survey accuracy.')
(ROOT/opt.out).write_text(json.dumps(report,ensure_ascii=False,indent=2));print('ROAD_CONTACT',report,flush=True)
