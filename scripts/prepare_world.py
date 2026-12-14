"""Prepare terrain, complete building masses, roads and public fixtures.
Official, OSM, street-view observation, and guessed attributes stay distinct.
"""
import json, math, hashlib, csv, re
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
import numpy as np
import rasterio
from rasterio.warp import reproject,Resampling
from rasterio.transform import from_origin
from rasterio.features import rasterize
from scipy.ndimage import grey_opening,gaussian_filter,map_coordinates
from shapely.geometry import Polygon,Point,LineString,box,mapping
from shapely.ops import transform
from shapely.strtree import STRtree
from shapely import constrained_delaunay_triangles
from shapely.geometry.polygon import orient
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw';OUT=ROOT/'data/processed'
old=json.loads((OUT/'neighborhood_scene.json').read_text());ox,oy=old['origin_xy']
tm=Transformer.from_crs(4326,5186,always_xy=True).transform
wg=Transformer.from_crs(5186,4326,always_xy=True).transform
bounds=transform(tm,box(127.265,36.598,127.305,36.635)).bounds
step=10.;xmin=math.floor(bounds[0]/step)*step;ymax=math.ceil(bounds[3]/step)*step
nx=math.ceil((bounds[2]-xmin)/step)+1;ny=math.ceil((ymax-bounds[1])/step)+1
aff=from_origin(xmin,ymax,step,step)
dem=RAW/'terrain/copernicus_glo30_N36_E127.tif'
with rasterio.open(dem) as src:
 assert src.crs.to_epsg()==4326
 elev=np.zeros((ny,nx),dtype='float32')
 reproject(rasterio.band(src,1),elev,src_transform=src.transform,src_crs=src.crs,dst_transform=aff,dst_crs='EPSG:5186',resampling=Resampling.bilinear)
 assert np.isfinite(elev).all() and 0<float(elev.min())<float(elev.max())<1000
# Copernicus is a surface model, not bare earth. Opening reduces roof/tree
# bumps for the provisional ground. This does not recover surveyed terrain.
ground=gaussian_filter(grey_opening(elev,size=(5,5)),.9).astype('float32')
zdatum=float(np.percentile(ground,5))
def z_at(x,y):
 col=(x+ox-xmin)/step-.5;row=(ymax-(y+oy))/step-.5
 return float(map_coordinates(ground,[[row],[col]],order=1,mode='nearest')[0])-zdatum
terrain=dict(x0=xmin+step*.5-ox,y0=ymax-step*.5-oy,step=step,nx=nx,ny=ny,z_datum_m=zdatum,values=(ground-zdatum).round(3).tolist(),
 source='Copernicus DEM GLO-30 2021 release; DSM, nominal30m; filtered provisional ground resampled10m',
 license='Copernicus DEM license; source data European Union, ESA/Airbus',
 source_url='https://registry.opendata.aws/copernicus-dem/',
 source_sha256=hashlib.sha256(dem.read_bytes()).hexdigest(),
 note='10m mesh does not increase source resolution. 5x5 morphological opening plus Gaussian smoothing removes some surface bumps; no surveyed bare-earth accuracy.')

root=ET.parse(RAW/'sejong_terrain_context.osm').getroot();nodes={};node_tags={}
for n in root.findall('node'):
 nid=n.get('id');nodes[nid]=[x-y for x,y in zip(tm(float(n.get('lon')),float(n.get('lat'))),(ox,oy))]
 node_tags[nid]={t.get('k'):t.get('v') for t in n.findall('tag')}
ways=[]
for w in root.findall('way'):
 tags={t.get('k'):t.get('v') for t in w.findall('tag')}
 try:pts=[nodes[n.get('ref')] for n in w.findall('nd')]
 except KeyError:continue
 ways.append(dict(id=w.get('id'),tags=tags,points=pts,refs=[n.get('ref') for n in w.findall('nd')]))
roads=[];green=[];osm_buildings=[];water=[];osm_fixtures=[]
for w in ways:
 t=w['tags'];pts=w['points']
 if t.get('highway') and t.get('area')!='yes' and len(pts)>1:
  width=None
  if t.get('width'):
   try:width=float(t['width'].replace('m','').strip())
   except ValueError:pass
  if width is not None and not .4<width<50:width=None
  guessed={'trunk':16,'primary':14,'secondary':11,'tertiary':8,'residential':5,'unclassified':5,'service':3.5,'footway':1.8,'path':1.4,'steps':1.8,'cycleway':2.5,'track':2.5,'pedestrian':3}
  roads.append(dict(id=w['id'],name=t.get('name',''),kind=t['highway'],width_m=width or guessed.get(t['highway'],5),width_basis='OSM width tag' if width else 'assumed by road class',points=pts,
   surface=t.get('surface',''),bridge=t.get('bridge',''),tunnel=t.get('tunnel','')))
 closed=len(pts)>3 and w['refs'][0]==w['refs'][-1]
 if closed and (t.get('landuse') in ('forest','grass','meadow','orchard','farmland','recreation_ground') or t.get('natural') in ('wood','scrub','grassland') or t.get('leisure') in ('park','pitch','garden')):
  poly=Polygon(pts)
  if poly.is_valid:green.append(dict(id=w['id'],kind=t.get('natural') or t.get('landuse') or t.get('leisure'),points=pts[:-1]))
 if closed and (t.get('natural')=='water' or t.get('water')):
  poly=Polygon(pts)
  if poly.is_valid:water.append(dict(id=w['id'],points=pts[:-1]))
 if closed and t.get('building'):
  poly=Polygon(pts)
  if not poly.is_valid:continue
  height=None;levels=None
  try:levels=int(float(t.get('building:levels','')))
  except ValueError:pass
  try:height=float(re.sub('[^0-9.]','',t.get('height','')))
  except ValueError:pass
  osm_buildings.append(dict(id=w['id'],poly=poly,height=height,levels=levels,tags=t))
for nid,t in node_tags.items():
 if t.get('power')=='pole' or t.get('highway')=='street_lamp':
  xy=nodes[nid]
  osm_fixtures.append(dict(id='osm-'+nid,kind='utility_pole' if t.get('power')=='pole' else 'streetlight',xy=xy,ground_z=z_at(*xy),source='OpenStreetMap node/'+nid,position_basis='OSM mapped point',uncertainty_m=None,tags=t))
polys=[b['poly'] for b in osm_buildings];tree=STRtree(polys)
road_geoms=[LineString(r['points']) for r in roads];roadtree=STRtree(road_geoms)

# OSM bbox responses contain complete ways that can extend beyond the request.
# Keep the context inside the actual terrain extent, including vegetation.
context=transform(lambda x,y:(x-ox,y-oy),transform(tm,box(127.265,36.598,127.305,36.635)))
clipped_roads=[]
for r in roads:
 g=LineString(r['points']).intersection(context)
 lines=[g] if g.geom_type=='LineString' else list(g.geoms) if hasattr(g,'geoms') else []
 for line in lines:
  if line.geom_type=='LineString' and line.length>1:clipped_roads.append(dict(r,points=[list(p) for p in line.coords]))
roads=clipped_roads
def clipped_areas(areas):
 result=[]
 for a in areas:
  poly=Polygon(a['points']).intersection(context)
  parts=[poly] if poly.geom_type=='Polygon' else list(poly.geoms) if hasattr(poly,'geoms') else []
  for part in parts:
   if part.geom_type=='Polygon' and part.area>1:result.append(dict(a,points=[list(p) for p in list(part.exterior.coords)[:-1]]))
 return result
green=clipped_areas(green);water=clipped_areas(water)
road_geoms=[LineString(r['points']) for r in roads];roadtree=STRtree(road_geoms)

buildings=[];height_basis=Counter()
for b in old['buildings']:
 pts=b['points'];rings=b['rings'];poly=Polygon([pts[i] for i in rings[0]],[[pts[i] for i in ring] for ring in rings[1:]])
 p=poly.representative_point();area=poly.area
 match=None;best=0
 for idx in tree.query(poly):
  op=polys[idx];intersection=poly.intersection(op).area
  iou=intersection/(poly.area+op.area-intersection)
  if iou>max(.5,best):best=iou;match=osm_buildings[idx]
 if b['height_m']:
  h=b['height_m'];basis='official_A16';levels=b['levels'] or max(1,round(h/3.1))
 elif b['levels']:
  levels=b['levels'];h=levels*3.1;basis='estimated_official_levels_times_3.1m'
 elif match and match['height'] and 0<match['height']<200:
  h=match['height'];levels=match['levels'] or max(1,round(h/3.1));basis='OSM_height_spatial_match'
 elif match and match['levels']:
  levels=match['levels'];h=levels*3.1;basis='estimated_OSM_levels_times_3.1m'
 else:
  h=1.8 if area<5 else 3 if area<30 else 4.2 if area<90 else 7 if area<180 else 9.3
  levels=max(1,round(h/3.1));basis='assumed_mass_by_footprint_area_unverified'
 triangles=b['roof_triangles']
 if not triangles:
  lookup={tuple(pt):i for i,pt in enumerate(pts)};triangles=[]
  for tri in constrained_delaunay_triangles(poly).geoms:
   triangles.append([lookup[tuple(pt)] for pt in list(orient(tri,1).exterior.coords)[:-1]])
  assert abs(sum(Polygon([pts[i] for i in tri]).area for tri in triangles)-poly.area)<max(.001,poly.area*1e-7)
 nearest=int(roadtree.nearest(p));road=road_geoms[nearest]
 nearpt=road.interpolate(road.project(p));outward=np.array((nearpt.x-p.x,nearpt.y-p.y))
 edges=[]
 for i,j in zip(rings[0],rings[0][1:]+rings[0][:1]):
  diff=np.array(pts[j])-np.array(pts[i]);length=np.linalg.norm(diff)
  if length<.5:continue
  n=np.array((diff[1],-diff[0]))/length
  score=float(np.dot(n,outward)/(np.linalg.norm(outward)+.001))
  edges.append((score*min(length,12),i,j))
 front=list(max(edges)[1:]) if edges else rings[0][:2]
 ob=dict(b);ob.update(display_height_m=round(h,3),height_basis=basis,display_levels=int(levels),area_m2=round(area,3),
  ground_z=z_at(p.x,p.y),center=[p.x,p.y],roof_triangles=triangles,front_edge=front,
  osm_match_id=match['id'] if match else None,osm_match_iou=round(best,4),facade_basis='procedural provisional, not observed',
  facade_color=match['tags'].get('building:colour') if match else None,
  roof_shape=match['tags'].get('roof:shape','flat') if match else 'flat')
 buildings.append(ob);height_basis[basis]+=1

fixtures=[]
for i,l in enumerate(old['lights']):
 types=Counter(r.get('설치형태','') for r in l['records']);typ=types.most_common(1)[0][0]
 x,y=l['xy'];p=Point(x,y);road=road_geoms[int(roadtree.nearest(p))];q=road.interpolate(road.project(p))
 dx,dy=q.x-x,q.y-y;length=math.hypot(dx,dy)
 if length<.1:dx,dy,length=1.,0.,1.
 fixtures.append(dict(id='public-security-'+str(i+1),kind='security_light',xy=l['xy'],ground_z=z_at(x,y),
   installation_type=typ,source='세종특별자치시 보안등정보 2026-08-31',source_records=l['records'],source_row_count=l['source_row_count'],
   position_basis='official public CSV; co-located rows represented together; physical count unverified',height_m=8 if typ=='한전주' else 5.5 if typ=='전용주' else 3.5,
   height_basis='assumed until field/photographic verification',arm_xy=[dx/length,dy/length],arm_basis='assumed toward nearest OSM road',
   energy_w=75,energy_basis='user-authorized illustrative Blender radiant-power assumption; not measured lumens/lux',color_temperature_K=3500,
   current_state='assumed_on',uncertainty_m=None))
fixtures.extend(osm_fixtures)

land_shapes=[];vegetation=[];seen_plants=set();building_tree=STRtree([Polygon(b['points']) for b in buildings])
for g in green:
 poly=Polygon(g['points']);kind=g['kind'];code=1 if kind in ('forest','wood','scrub') else 3 if kind in ('farmland','orchard') else 2
 absolute=transform(lambda x,y:(x+ox,y+oy),poly);land_shapes.append((mapping(absolute),code))
 if kind not in ('forest','wood','scrub','park','orchard'):continue
 spacing=18 if kind in ('forest','wood') else 24
 bx0,by0,bx1,by1=poly.bounds
 for ix in range(math.floor(bx0/spacing),math.ceil(bx1/spacing)):
  for iy in range(math.floor(by0/spacing),math.ceil(by1/spacing)):
   seed=int(hashlib.sha256(f'{g["id"]}-{ix}-{iy}'.encode()).hexdigest()[:8],16)
   x=(ix+.15+(seed%70)/100)*spacing;y=(iy+.15+((seed//100)%70)/100)*spacing;p=Point(x,y)
   cell=(round(x/5),round(y/5))
   if cell in seen_plants or not poly.contains(p):continue
   if len(building_tree.query(p.buffer(4))):continue
   nr=int(roadtree.nearest(p))
   if road_geoms[nr].distance(p)<roads[nr]['width_m']/2+3:continue
   seen_plants.add(cell);vegetation.append(dict(x=x,y=y,z=z_at(x,y),height=5+(seed%65)/10,variant=seed%4,source_osm_area=g['id']))
for g in water:land_shapes.append((mapping(transform(lambda x,y:(x+ox,y+oy),Polygon(g['points']))),4))
terrain['landcover']=rasterize(land_shapes,out_shape=(ny,nx),transform=aff,fill=0,dtype='uint8').tolist()

# Import only observations with explicit fixture positions; panorama points stay out.
observed=[];unpositioned=[];alias_only=[]
observation_path=OUT/'streetview_observations.json'
if observation_path.exists():
 for row in json.loads(observation_path.read_text())['fixtures']:
  if row.get('mapping_hold',{}).get('active'):unpositioned.append(row);continue
  if row.get('support_alias') and row['support_alias']['anchor_id']!=row.get('id'):alias_only.append(row);continue
  try:lon,lat=float(row.get('lon','')),float(row.get('lat',''))
  except (TypeError,ValueError):unpositioned.append(row);continue
  if not(127.265<lon<127.305 and 36.598<lat<36.635):continue
  basis=row.get('position_basis','')
  if not basis or 'camera only' in basis.lower() or 'panorama_position' in basis.lower():continue
  x,y=tm(lon,lat);x-=ox;y-=oy
  observed.append(dict(row,xy=[x,y],ground_z=z_at(x,y)))
# Explicitly related pole/lamp components are one support assembly, not three
# facilities after a source record is split. Preserve every raw row as evidence.
by_id={r.get('id'):r for r in observed};replaced={r.get('duplicate_of') for r in observed if r.get('duplicate_of') and r.get('related_id') in by_id}
effective_observed=[];consumed=set()
for row in observed:
 rid=row.get('id')
 if rid in replaced or rid in consumed:continue
 other=by_id.get(row.get('related_id'))
 if other and {row['kind'],other['kind']}=={'utility_pole','streetlight'} and math.dist(row['xy'],other['xy'])<.1:
  lamp=row if row['kind']=='streetlight' else other
  combined=dict(lamp,id=row.get('duplicate_of') or rid,installation_type='한전주',source_component_observations=[row,other],related_component_ids=[rid,other['id']])
  effective_observed.append(combined);consumed.update((rid,other['id']))
 else:effective_observed.append(row)
# Do not conflate unrelated observations and public objects without evidence.
for row in effective_observed:
 kind=row.get('kind')
 if kind not in ('utility_pole','streetlight','security_light'):continue
 x,y=row['xy'];nearest=min(fixtures,key=lambda f:math.dist(f['xy'],[x,y])) if fixtures else None
 distance=math.dist(nearest['xy'],[x,y]) if nearest else 9999
 matches_attachment=kind=='utility_pole' and nearest and nearest.get('installation_type')=='한전주'
 matches_light=kind=='security_light' and nearest and nearest['kind']=='security_light'
 # A nearby observation becomes evidence on the existing mapped object instead
 # of a second invented light. The match is a candidate, not confirmed identity.
 if distance<6 and (matches_attachment or matches_light):
  nearest.setdefault('candidate_streetview_observations',[]).append(row);continue
 attachment=row.get('installation_type')=='한전주' or '전주 부착' in row.get('notes','')
 try:height=float(row.get('height_estimate_m') or (8 if kind=='utility_pole' or attachment else 6))
 except (ValueError,TypeError):height=8 if kind=='utility_pole' else 6
 if not math.isfinite(height) or not 2<height<25:height=8 if kind=='utility_pole' else 6
 p=Point(x,y);road=road_geoms[int(roadtree.nearest(p))];q=road.interpolate(road.project(p));dx,dy=q.x-x,q.y-y;length=math.hypot(dx,dy)
 if length<.1:dx,dy,length=1,0,1
 fixtures.append(dict(id='streetview-'+str(row.get('id',len(fixtures))),kind=kind,xy=[x,y],ground_z=row['ground_z'],height_m=height,
  installation_type='한전주' if attachment else '거리뷰 관측 전주' if kind=='utility_pole' else '거리뷰 관측 조명',source='NAVER streetview observation',source_records=row.get('source_component_observations') or [row],
  position_basis=row['position_basis'],uncertainty_m=row.get('uncertainty_m'),height_basis='photographic estimate or default; not measured',
  arm_xy=[dx/length,dy/length],arm_basis='assumed toward road unless separately modeled',energy_w=75,energy_basis='user-authorized illustrative assumption',current_state='assumed_on',
  related_component_ids=row.get('related_component_ids',[]),possible_duplicate_with=nearest['id'] if distance<15 else None))
summary=dict(building_footprints=len(buildings),height_basis=dict(height_basis),public_security_positions=len(old['lights']),osm_fixtures=len(osm_fixtures),
 observed_positioned_rows=len(observed),observed_support_assemblies=len(effective_observed),observed_unpositioned_rows=len(unpositioned),
 alias_observations_not_separate_geometry=len(alias_only),
 source_held_facilities=[dict(id=r.get('id'),hold=r['mapping_hold']) for r in unpositioned if r.get('mapping_hold',{}).get('active')],
 terrain_elevation_min=float(ground.min()),terrain_elevation_max=float(ground.max()),terrain_source_resolution_m=30,terrain_mesh_spacing_m=10,
 vegetation_polygons=len(green),procedural_tree_instances=len(vegetation),road_segments=len(roads),water_polygons=len(water),
 limitations=['Ground is filtered30m DSM, not surveyed bare-earth terrain.','Unknown heights and most facades are provisional estimates.','Lamp height, arm direction, output and state are assumed.','OSM road widths are frequently assumed.','Vegetation instances within mapped polygons are procedural, not surveyed trees.'])
world=dict(origin_xy=old['origin_xy'],areas=old['areas'],aoi=old['aoi'],terrain=terrain,buildings=buildings,roads=roads,green=green,water=water,
 fixtures=fixtures,observed_fixtures=observed,unpositioned_observations=unpositioned,aliased_observations=alias_only,vegetation=vegetation,summary=summary)
from building_presence import apply_presence
world,_=apply_presence(world)
from building_footprint_refinements import apply_footprint_refinements
world=apply_footprint_refinements(world)
from fixture_photo_refinements import apply_fixture_photo_refinements
world=apply_fixture_photo_refinements(world)
(OUT/'world_scene.json').write_text(json.dumps(world,ensure_ascii=False,separators=(',',':')))
(OUT/'world_audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False,indent=2))
