"""Reuse whole-world conflict checks on an explicitly versioned export. Read-only sources."""
import argparse,base64,json,math,collections,time
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon, Point, LineString, shape
from shapely.strtree import STRtree
from shapely.ops import unary_union
from shapely.validation import explain_validity
from pyproj import Transformer
from scipy.ndimage import map_coordinates
from photo_roof_geometry import local_point,top_height

p=argparse.ArgumentParser();p.add_argument('--world-scene',default='data/processed/world_scene.json');p.add_argument('--farmland-scene',default='data/processed/farmland_scene.json');p.add_argument('--snapshot',default='data/processed/lighting_parameter_snapshot.json');p.add_argument('--data-dir',default='simulator/data');p.add_argument('--output',required=True);opt=p.parse_args()
R=Path(__file__).resolve().parents[1];w=json.loads((R/opt.world_scene).read_text());fdata=json.loads((R/opt.farmland_scene).read_text());snapshot=json.loads((R/opt.snapshot).read_text());roads_data=json.loads((R/'data/processed/road_surface_meshes.json').read_text());all_data=json.loads((R/opt.data_dir/'all.json').read_text());origin=w['origin_xy'];transformer=Transformer.from_crs(5186,4326,always_xy=True)
def geo(p):return [round(v,8) for v in transformer.transform(p[0]+origin[0],p[1]+origin[1])]
def pb(b):
 pts=b['points'];rings=b['rings'];return Polygon([pts[i] for i in rings[0]],[[pts[i] for i in r] for r in rings[1:]])
def desc(b):return {'id':b['official_id'],'part':b.get('part_index'),'address':b.get('parcel_address'),'xy':list(map(lambda x:round(x,3),b['center'])),'lonlat':geo(b['center']),'height_m':b['display_height_m'],'ground_z':b['ground_z'],'height_basis':b['height_basis']}
bs=w['buildings'];polys=[pb(b) for b in bs];invalid=[{'building':desc(b),'reason':explain_validity(p)} for b,p in zip(bs,polys) if not p.is_valid or p.area<=0];assert not invalid, invalid[:2]
print('VALID_BUILDINGS',len(bs),flush=True)
tree=STRtree(polys);collisions=[]
for i,p in enumerate(polys):
 for k in tree.query(p,predicate='intersects'):
  j=int(k)
  if j<=i:continue
  q=polys[j];area=p.intersection(q).area
  if area<.25:continue
  b,c=bs[i],bs[j];z=max(b['ground_z'],c['ground_z']);zmax=min(b['ground_z']+b['display_height_m'],c['ground_z']+c['display_height_m']);
  if zmax<=z:continue
  collisions.append({'first':desc(b),'second':desc(c),'area_m2':round(area,3),'smaller_coverage':round(area/min(p.area,q.area),4),'iou':round(area/p.union(q).area,4),'estimated_z_overlap_m':round(zmax-z,2),'same_id':b['official_id']==c['official_id']})
collisions.sort(key=lambda x:(-x['smaller_coverage'],-x['area_m2']))
print('BUILDING_OVERLAPS',len(collisions),flush=True)

fac=w['fixtures'];support_tree=STRtree([Point(v['xy']) for v in fac]);duplicates=[]
for i,a in enumerate(fac):
 for k in support_tree.query(Point(a['xy']).buffer(2),predicate='intersects'):
  j=int(k)
  if j<=i:continue
  b=fac[j];d=math.dist(a['xy'],b['xy']);
  if d>2:continue
  duplicates.append({'a':a['id'],'b':b['id'],'a_source':a.get('source'),'b_source':b.get('source'),'a_position_basis':a.get('position_basis'),'b_position_basis':b.get('position_basis'),'a_type':a.get('installation_type'),'b_type':b.get('installation_type'),'distance_m':round(d,4),'lonlat':geo(a['xy'])})
duplicates.sort(key=lambda x:x['distance_m'])
T=w['terrain'];grid=np.array(T['values']);ox=T['x0'];oy=T['y0'];step=T['step']
def ground(x,y):return float(map_coordinates(grid,[[(oy-y)/step],[(x-ox)/step]],order=1,mode='nearest')[0])
fixture_by_id={f['id']:f for f in fac};heads=snapshot['luminaires'];head_ids=[l['id'] for l in heads];lights_in=[];underground=[]
for l in heads:
 x,y,z=l['world_position_m'];g=ground(x,y);source=fixture_by_id.get(l['source_support_id'],{});delta=z-g
 if delta<-.1:underground.append({'id':l['id'],'ground_z_interpolated':round(g,2),'head_z':round(z,2),'difference_m':round(delta,2),'lonlat':geo((x,y)),'support_type':source.get('installation_type')})
 p=Point(x,y)
 for k in tree.query(p,predicate='within'):
  i=int(k);b=bs[i];dist=p.distance(polys[i].boundary);roof=b.get('photo_roof_proxy');height=top_height(roof,*local_point(roof,(x,y))) if roof else b['display_height_m'];head_below_roof=z<b['ground_z']+height-.1;head_above_base=z>b['ground_z']-.2
  if not(head_below_roof and head_above_base):continue
  lights_in.append({'id':l['id'],'source_support_id':l['source_support_id'],'attachment':source.get('installation_type'),'source':source.get('source'),'position_basis':source.get('position_basis'),'sign_head':l['source_building_candidate'] is not None,'head_z':round(z,2),'ground_z_interp':round(g,2),'inside_depth_m':round(dist,2),'building':desc(b),'lonlat':geo((x,y))})
lights_in.sort(key=lambda x:-x['inside_depth_m'])
print('SUPPORT_NEARBY',len(duplicates),'HEADS_IN_MASS',len(lights_in),'BELOW_GROUND',len(underground),flush=True)

# Compare native road-overlay polygons with farmland display boundaries: native
# roads sit .11 m above terrain, and farm skin .035 m, so intersections are
# horizontally shared but road normally draws on top. They are not automatically
# erroneous and cannot prove a real-world overlap from assumed road widths.
fields=fdata['fields'];field_shapes=[shape(f['display_boundary']) for f in fields];ftree=STRtree(field_shapes);road_shapes={a['kind']:shape(a['source_xy_geometry']) for a in roads_data['surfaces']};road_parts=[p for surf in road_shapes.values() for p in (list(surf.geoms) if hasattr(surf,'geoms') else [surf]) if p.area>.01];road_tree=STRtree(road_parts);farm_road=[];farm_building=[]
for i,(f,p) in enumerate(zip(fields,field_shapes)):
 br=tree.query(p,predicate='intersects')
 if len(br):
  ints=unary_union([polys[int(j)] for j in br]).intersection(p).area
  if ints>.01:farm_building.append({'id':f['id'],'class':f['class_name'],'area_m2':round(ints,3),'center_lonlat':geo((p.centroid.x,p.centroid.y))})
 rr=road_tree.query(p,predicate='intersects')
 if len(rr):
  a=unary_union([road_parts[int(j)] for j in rr]).intersection(p).area
  if a>1:farm_road.append({'id':f['id'],'class':f['class_name'],'area_m2':round(a,2),'ratio':round(a/p.area,3),'center_lonlat':geo((p.centroid.x,p.centroid.y))})
farm_road.sort(key=lambda x:-x['area_m2']);farm_building.sort(key=lambda x:-x['area_m2'])
print('FARM_BUILDING',len(farm_building),'FARM_ROAD',len(farm_road),flush=True)

roads=w['roads'];road_hits=[]
for road in roads:
 if len(road['points'])<2:continue
 line=LineString(road['points']);hits=tree.query(line,predicate='intersects')
 for k in hits:
  i=int(k);length=line.intersection(polys[i]).length
  if length<3:continue
  b=bs[i];road_hits.append({'road_id':road['id'],'road_name':road.get('name'),'road_kind':road['kind'],'width_m':road['width_m'],'width_basis':road['width_basis'],'bridge':road.get('bridge'),'tunnel':road.get('tunnel'),'centerline_inside_building_m':round(length,2),'building':desc(b)})
road_hits.sort(key=lambda x:-x['centerline_inside_building_m'])
print('ROAD_CENTERLINE_INSIDE_BUILDINGS',len(road_hits),flush=True)

out={'scope':'Current modeled geometry; no onsite or imagery validation. Pairwise intersections are candidates, not automatic deletion.','source_files':[opt.world_scene,opt.farmland_scene,opt.snapshot,'data/processed/road_surface_meshes.json',str(Path(opt.data_dir)/'all.json')],'counts':{'buildings':len(bs),'invalid_building_polygons':len(invalid),'overlapping_building_pairs_gt_025m2_with_vertical_overlap':len(collisions),'building_pairs_iou_gt_09':sum(x['iou']>.9 for x in collisions),'unique_official_ids':len(set(b['official_id'] for b in bs)),'fixture_supports':len(fac),'supports_within_2m_pairs':len(duplicates),'supports_within_025m_pairs':sum(x['distance_m']<=.25 for x in duplicates),'modeled_lights':len(heads),'unique_modeled_light_ids':len(set(head_ids)),'light_heads_inside_modeled_mass':len(lights_in),'light_heads_inside_mass_excluding_sign_or_building_mount':sum(not x['sign_head'] and x['attachment']!='건축물' for x in lights_in),'light_heads_below_interpolated_ground':len(underground),'farm_fields':len(fields),'farm_fields_intersecting_buildings_gt_001m2':len(farm_building),'farm_fields_intersecting_road_strips_gt_1m2':len(farm_road),'road_building_centerline_crossings_gt_3m':len(road_hits)},'building_collisions':collisions,'support_nearby':duplicates,'heads_inside_buildings':lights_in,'heads_below_ground':underground,'farm_building_intersections':farm_building,'farm_road_intersections':farm_road,'road_centerlines_inside_buildings':road_hits,'interpretation':['Building parts, shared walls, overhangs, road width assumptions and utility/building-mounted lights can produce valid intersections.','','Farm skins are .035m above DSM; asphalt is .11m and sidewalk .22m, so horizontal overlap usually renders road above field.','Light and building coordinates/height may be approximate; any physical relocation requires stronger evidence.','No source data changed and no current real-world existence is asserted.']}
native_by_id={h['id']:h for h in heads}
for row in lights_in:
    row['head_local_xyz_m']=native_by_id[row['id']]['world_position_m']
    source=fixture_by_id.get(row['source_support_id'],{});row['support_local_xy_m']=source.get('xy')
    row['support_records']=[{'facility_label':r.get('보안등위치명'),'source_address':r.get('소재지지번주소'),'installation_type':r.get('설치형태')} for r in source.get('source_records',[])]
# Current visibility is tied to the current head IDs, not a support-only index.
bits=np.unpackbits(np.frombuffer(base64.b64decode(all_data['visibility']),dtype=np.uint8),bitorder='little');n=len(all_data['points']);idx={l['id']:j for j,l in enumerate(all_data['lights'])}
for row in lights_in:
    j=idx[row['id']];row['visible_samples']=int(bits[j*n:(j+1)*n].sum());row['visible_fraction']=row['visible_samples']/n
out['counts']['inside_fixture_visibility']={'eligible_inside_lights':len(lights_in),'entire_all_area_road_grid_occluded':sum(x['visible_samples']==0 for x in lights_in)}
out['register_micro_footprints_remaining']=[{'id':b['official_id'],'area_m2':b['area_m2'],'height_m':b['display_height_m'],'source_address':b['parcel_address']} for b in bs if .075<b['area_m2']<.085]
out['building_footprint_review']=w.get('building_footprint_review')
manifest=json.loads((R/opt.data_dir/'manifest.json').read_text());out['dataset_id']=manifest['datasetId'];out['geometry_revision']=manifest['geometryRevision']
path=R/opt.output;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out['counts'],ensure_ascii=False,indent=2),flush=True)
