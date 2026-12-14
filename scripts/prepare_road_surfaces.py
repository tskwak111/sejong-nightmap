"""Preserve existing road XY strips and remove intersections with the ground mesh."""
import hashlib
import json
import math
from pathlib import Path
from shapely import make_valid
from shapely.geometry import Polygon,box,mapping
from shapely.ops import unary_union
from terrain_overlay import terrain_mesh,polygons

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/processed'
world=json.loads((OUT/'world_scene.json').read_text());T=world['terrain']
extent=box(T['x0'],T['y0']-(T['ny']-1)*T['step'],T['x0']+(T['nx']-1)*T['step'],T['y0'])
shapes={'asphalt':[],'sidewalk':[],'markings':[]}
for road in world['roads']:
    pts=road['points'];resampled=[]
    for a,b in zip(pts,pts[1:]):
        dist=math.dist(a,b);count=max(1,math.ceil(dist/8))
        resampled.extend([(a[0]+(b[0]-a[0])*i/count,a[1]+(b[1]-a[1])*i/count) for i in range(count)])
    resampled.append(pts[-1]);edges=[];width=road['width_m']
    for i,p in enumerate(resampled):
        a=resampled[max(0,i-1)];b=resampled[min(len(resampled)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
        normal=(-dy/length,dx/length) if length>1e-10 else (0,0)
        edges.append((p,normal))
    for i,((p,n),(q,m)) in enumerate(zip(edges,edges[1:])):
        def strip(lo,hi,group):
            xy=[(p[0]+n[0]*lo,p[1]+n[1]*lo),(q[0]+m[0]*lo,q[1]+m[1]*lo),
                (q[0]+m[0]*hi,q[1]+m[1]*hi),(p[0]+n[0]*hi,p[1]+n[1]*hi)]
            poly=Polygon(xy)
            if not poly.is_valid:poly=make_valid(poly)
            shapes[group].extend(g for g in polygons(poly) if g.area>1e-8)
        strip(-width/2,width/2,'asphalt')
        if road['kind'] in ('primary','secondary','tertiary'):
            strip(-width/2-1.1,-width/2,'sidewalk');strip(width/2,width/2+1.1,'sidewalk')
            if i%3!=2:strip(-.055,.055,'markings')
surface=unary_union(shapes['asphalt']).intersection(extent)
meshes=[]
for name,offset,material in [('asphalt',.11,'아스팔트'),('sidewalk',.22,'보도 추정'),('markings',.111,'추정 도로 중앙선')]:
    geom=surface if name=='asphalt' else unary_union(shapes[name]).intersection(extent)
    if name=='sidewalk':geom=geom.difference(surface)
    if name=='markings':geom=geom.intersection(surface)
    vertices=[];faces=[]
    # Tile large connected networks before10m clipping. This bounds the local
    # polygon complexity instead of intersecting every terrain cell with the
    # entire city-sized road outline.
    for part in polygons(geom):
        x0,y0,x1,y1=part.bounds
        pieces=[part] if (x1-x0)*(y1-y0)<=10000 else (
            part.intersection(box(x,y,x+100,y+100))
            for x in range(math.floor(x0/100)*100,math.ceil(x1/100)*100,100)
            for y in range(math.floor(y0/100)*100,math.ceil(y1/100)*100,100))
        for piece in pieces:
            if piece.area<1e-7:continue
            v,f=terrain_mesh(piece,T,offset);start=len(vertices);vertices.extend(v);faces.extend([[start+i for i in tri] for tri in f])
    meshes.append(dict(kind=name,material=material,vertices=vertices,triangles=faces,
                       xy_area_m2=geom.area,source_xy_geometry=mapping(geom),display_offset_m=offset))
    print('ROAD_SURFACE',name,len(vertices),len(faces),'area',geom.area,flush=True)
report=dict(source_world_sha256=hashlib.sha256((OUT/'world_scene.json').read_bytes()).hexdigest(),
            source_centerlines=len(world['roads']),xy_policy='Same8m resampled strips and widths as existing builder, unioned to remove duplicate faces. No source centerline or building position shifted.',
            vertical_policy='Fixed-diagonal filteredDSM plus same display offsets; no surveyed road elevation claim.',
            limits=['Widths and sidewalks/markings remain source-tagged or existing assumptions.','Ground contact does not validate bridges/tunnels or actual curb/road geometry.','This is a rendering geometry correction, not photo verification of all roads.'],
            surfaces=meshes)
(OUT/'road_surface_meshes.json').write_text(json.dumps(report,ensure_ascii=False))
