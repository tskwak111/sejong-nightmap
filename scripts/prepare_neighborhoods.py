"""Prepare the five requested neighborhoods from public geodata.

Dependencies: pyshp, pyproj, shapely >=2.1. Units are metres in EPSG:5186,
translated to a local origin. No assumed heights or physical light outputs.
"""
import csv
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
import shapefile
from pyproj import Transformer
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon, Point, LineString, box, shape, mapping
from shapely.geometry.polygon import orient
from shapely.ops import transform, unary_union

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw'; OUT=ROOT/'data/processed'
to_map=Transformer.from_crs(4326,5186,always_xy=True).transform
to_wgs=Transformer.from_crs(5186,4326,always_xy=True).transform
ORIGIN=to_map(127.2875,36.6145)
def local(x,y): return [x-ORIGIN[0],y-ORIGIN[1]]
def write(name,data): (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str))
def feature(g,p):return dict(type='Feature',geometry=mapping(transform(to_wgs,g)),properties=p)
def fc(features):return dict(type='FeatureCollection',features=features)

nodes={};ways={}
for path in sorted(RAW.glob('sejong_neighborhoods_*.osm')):
    root=ET.parse(path).getroot()
    for n in root.findall('node'):nodes[n.get('id')]=(float(n.get('lon')),float(n.get('lat')))
    for w in root.findall('way'):ways[w.get('id')]=w
def tags(w):return {t.get('k'):t.get('v') for t in w.findall('tag')}
def coords(w):return [to_map(*nodes[n.get('ref')]) for n in w.findall('nd')]
campuses={key:Polygon(coords(ways[wid])) for key,wid in [('ku','227115256'),('hongik','795312568')]}

# Restaurant anchor coordinates are NAVER POIs independently collected by Aside.
# Building geometry uses the official SHP, not a snapped POI position.
areas=[
 dict(id='ku',name='고려대 세종캠 주변',center=list(to_wgs(*campuses['ku'].centroid.coords[0])),radius_m=750,source='https://www.openstreetmap.org/way/227115256'),
 dict(id='hongik',name='홍익대 세종캠 주변',center=list(to_wgs(*campuses['hongik'].centroid.coords[0])),radius_m=750,source='https://www.openstreetmap.org/way/795312568'),
 dict(id='nongshim',name='농심국제관 뒤쪽 동네',center=[127.2855249,36.6092237],radius_m=450,source='https://map.naver.com/p/entry/place/17732030',location_basis='Aside 에이전트가 확인한 NAVER 장소 POI; 측량점 아님',scope_note='농심국제관을 기준으로 반경450m; 뒤쪽 방향의 정확한 답사 경계는 미지정'),
 dict(id='suki',name='숙이네밥상 쪽 동네',center=[127.2916075,36.608953],radius_m=300,address='조치원읍 원마루길 16-1 / 서창리64-4',source='https://naver.me/5uIYMB7l',location_basis='Aside 에이전트가 확인한 NAVER 장소 POI; 출입구 측량점 아님'),
 dict(id='seochang',name='서창해물칼국수 쪽 동네',center=[127.2906211,36.6070273],radius_m=300,address='조치원읍 내창2길2 / 서창리144-14',source='https://naver.me/FBeXUISx',location_basis='Aside 에이전트가 확인한 NAVER 장소 POI; 출입구 측량점 아님'),
]
for a in areas:a['center_xy']=local(*to_map(*a['center']))
regions={a['id']:(campuses[a['id']].buffer(300) if a['id'] in campuses else Point(to_map(*a['center'])).buffer(a['radius_m'])) for a in areas}
aoi=unary_union(list(regions.values())).convex_hull
# The hull includes the connecting neighborhood between the two campuses.
download_extent=transform(to_map,box(127.276,36.601,127.304,36.629))
assert download_extent.covers(aoi), 'Fetch OSM extent for expanded AOI'
write('neighborhood_areas.geojson',fc([feature(regions[a['id']],a) for a in areas]+[feature(aoi,{'id':'all','name':'전체 연결 구간'})]))

reader=shapefile.Reader(str(RAW/'vworld/AL_D010_36_20261009.shp'),encoding='cp949')
buildings=[]; features=[]; invalid=[]; roofs_checked=0; holes=0
for rec in reader.iterShapeRecords(bbox=aoi.bounds):
    g=shape(rec.shape.__geo_interface__); p=rec.record.as_dict()
    if not g.is_valid:
        invalid.append(p['A1']);continue
    if not aoi.covers(g.representative_point()):continue
    h=p['A16']; h=h if h is not None and math.isfinite(h) and 0<h<300 else None
    membership=[a['id'] for a in areas if regions[a['id']].covers(g.representative_point())]
    props=dict(official_id=p['A1'],name=p['A24'],parcel_address=p['A4']+' '+p['A5'],
               height_m=h,height_raw=p['A16'],levels=p['A26'],dataset_date='2026-10-09',
               record_date=str(p['A22']),areas=membership,source='VWorld GIS건물통합정보, A16 높이(m)')
    features.append(feature(g,props))
    parts=[g] if g.geom_type=='Polygon' else list(g.geoms)
    for idx,poly in enumerate(parts):
        poly=orient(poly,sign=1); rings=[poly.exterior,*poly.interiors]; holes+=len(poly.interiors)
        points=[]; ring_indices=[]
        for ring in rings:
            pts=list(ring.coords)[:-1]; ring_indices.append(list(range(len(points),len(points)+len(pts))));points.extend(pts)
        lookup={tuple(p):i for i,p in enumerate(points)}
        roof=[]
        if h:
            triangles=list(constrained_delaunay_triangles(poly).geoms)
            assert abs(sum(t.area for t in triangles)-poly.area)<max(.001,poly.area*1e-7),p['A1']
            for triangle in triangles:
                roof.append([lookup[tuple(pt)] for pt in list(orient(triangle,sign=1).exterior.coords)[:-1]])
            roofs_checked+=1
        buildings.append(dict(**props,part_index=idx,points=[local(*pt) for pt in points],rings=ring_indices,roof_triangles=roof))
write('neighborhood_buildings.geojson',fc(features))

roads=[];campus_boundaries=[]
for wid,w in ways.items():
    t=tags(w)
    if not t.get('highway') or t.get('area')=='yes':continue
    try:g=LineString(coords(w)).intersection(aoi)
    except KeyError:continue
    if g.is_empty:continue
    lines=[g] if g.geom_type=='LineString' else list(g.geoms) if g.geom_type in ('MultiLineString','GeometryCollection') else []
    for line in lines:
        if line.geom_type=='LineString' and line.length>1:
            roads.append(dict(osm_id=wid,name=t.get('name',''),kind=t['highway'],points=[local(*p) for p in line.coords]))
for key,g in campuses.items():campus_boundaries.append(dict(id=key,points=[local(*p) for p in g.exterior.coords]))

lights=[];raw_light_rows=0;bad_lights=0
light_source=RAW/'aside/sejong-security-lights-source.csv'
if light_source.exists():
    # Preserve all source rows; co-located records become one display marker.
    text=light_source.read_bytes()
    try:decoded=text.decode('utf-8-sig')
    except UnicodeDecodeError:decoded=text.decode('cp949')
    rows=list(csv.DictReader(decoded.splitlines()));groups={}
    for row in rows:
        try:lon,lat=float(row['경도']),float(row['위도'])
        except (ValueError,KeyError):bad_lights+=1;continue
        if not (124<lon<132 and 33<lat<39):bad_lights+=1;continue
        pt=Point(to_map(lon,lat))
        if not aoi.covers(pt):continue
        raw_light_rows+=1
        groups.setdefault((lon,lat),[]).append(row)
    for (lon,lat),records in groups.items():
        pt=Point(to_map(lon,lat))
        lights.append(dict(longitude=lon,latitude=lat,xy=local(*pt.coords[0]),records=records,
                           source_row_count=len(records),areas=[key for key,g in regions.items() if g.covers(pt)],
                           height_m=None,light_output=None,status='location_only; installation/status unverified'))
    write('neighborhood_security_lights.geojson',fc([dict(type='Feature',geometry={'type':'Point','coordinates':[l['longitude'],l['latitude']]},properties={k:v for k,v in l.items() if k not in ('xy','longitude','latitude')}) for l in lights]))

stats={}
for a in areas:
    feats=[f for f in features if a['id'] in f['properties']['areas']]
    stats[a['id']]=dict(name=a['name'],building_records=len(feats),height_records=sum(f['properties']['height_m'] is not None for f in feats),
                       light_rows=sum(l['source_row_count'] for l in lights if a['id'] in l['areas']),
                       unique_light_coordinates=sum(a['id'] in l['areas'] for l in lights))
audit=dict(building_records=len(features),building_parts=len(buildings),height_records=sum(f['properties']['height_m'] is not None for f in features),
           missing_height=sum(f['properties']['height_m'] is None for f in features),courtyards=holes,triangulated_roofs=roofs_checked,
           invalid_geometry_skipped=invalid,light_rows=raw_light_rows,unique_light_coordinates=len(lights),invalid_light_rows=bad_lights,
           lights_source_available=light_source.exists(),regions=stats,region_counts_overlap=True,
           aoi_area_km2=round(aoi.area/1e6,3),bbox_wgs84=transform(to_wgs,aoi).bounds,
           selection='Individual SHP feature representative point in the convex hull of campus boundaries plus300m and requested landmark neighborhoods.',
           source_crs='EPSG:5186',origin_xy=ORIGIN,origin_lonlat=[127.2875,36.6145],
           sources={'buildings':'https://www.vworld.kr/dtmk/dtmk_ntads_s002.do?svcCde=NA&dsId=18&sidoCd=36&fileGbnCd=AL',
                    'roads':'OpenStreetMap API, north/south bbox in raw filenames; ODbL',
                    'security_lights':'https://www.data.go.kr/tcs/dss/selectDpkDetailInfo.do?publicDataDetailPk=uddi%3A23159b59-1abe-481e-9e56-f4ffaed3859f',
                    'security_lights_reference_date':'2026-08-31',
                    'security_lights_sha256':hashlib.sha256(light_source.read_bytes()).hexdigest() if light_source.exists() else None},
           limits='Flat terrain. Roof silhouettes simplified. Unknown heights only outlines. Lamp markers show XY only; no assumed pole height, output or on/off state.')
scene=dict(areas=areas,aoi=[local(*p) for p in aoi.exterior.coords],origin_xy=ORIGIN,buildings=buildings,roads=roads,
           campus_boundaries=campus_boundaries,lights=lights,audit=audit)
write('neighborhood_scene.json',scene);write('neighborhood_audit.json',audit)
print(json.dumps(audit,ensure_ascii=False,indent=2))
