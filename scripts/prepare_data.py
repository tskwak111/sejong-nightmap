"""Audit the downloaded sources; export OSM records without inventing heights."""
import csv
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/processed'
OUT.mkdir(parents=True, exist_ok=True)
BBOX = (127.282, 36.602, 127.299, 36.615)
SAMPLE = (127.2904, 36.6057, 127.2932, 36.6074)
ORIGIN = (127.2918, 36.60655)

def inside(x, y, b):
    return b[0] <= x <= b[2] and b[1] <= y <= b[3]

def local(x, y):
    # WGS84 ellipsoid -> local tangent plane (east, north), sea-level origin.
    def xyz(lon, lat):
        lon, lat = map(math.radians, (lon, lat))
        n = 6378137 / math.sqrt(1 - 0.00669437999014 * math.sin(lat)**2)
        return n*math.cos(lat)*math.cos(lon), n*math.cos(lat)*math.sin(lon), n*(1-0.00669437999014)*math.sin(lat)
    a, b = xyz(x, y), xyz(*ORIGIN)
    dx, dy, dz = [a[i]-b[i] for i in range(3)]
    lo, la = map(math.radians, ORIGIN)
    return [-math.sin(lo)*dx + math.cos(lo)*dy,
            -math.sin(la)*math.cos(lo)*dx-math.sin(la)*math.sin(lo)*dy+math.cos(la)*dz]

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

def feature(kind, coords, props):
    return dict(type='Feature', geometry=dict(type=kind, coordinates=coords), properties=props)

def fc(features):
    return dict(type='FeatureCollection', attribution='© OpenStreetMap contributors',
                license='https://opendatacommons.org/licenses/odbl/1-0/', features=features)

root = ET.parse(ROOT/'data/raw/ku_sejong_osm.osm').getroot()
nodes = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.findall('node')}
buildings, roads = [], []
skipped = []
for way in root.findall('way'):
    tags = {t.get('k'): t.get('v') for t in way.findall('tag')}
    refs = [n.get('ref') for n in way.findall('nd')]
    if not refs or any(r not in nodes for r in refs):
        continue
    coords = [nodes[r] for r in refs]
    if 'building' in tags:
        if refs[0] != refs[-1] or len(set(refs)) < 3:
            skipped.append(way.get('id'))
            continue
        cx, cy = [sum(p[i] for p in coords[:-1])/len(coords[:-1]) for i in (0, 1)]
        if not inside(cx, cy, BBOX):
            continue
        raw = tags.get('height', '')
        valid = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*(?:m)?\s*', raw)
        height = float(valid[1]) if valid and 0 < float(valid[1]) < 300 else None
        props = dict(osm_id=way.get('id'), name=tags.get('name', tags.get('name:ko', '')),
                     height_m=height, height_raw=raw, height_status='osm_record_unverified' if height else 'missing',
                     height_source=tags.get('source:height', ''), levels=tags.get('building:levels', ''),
                     longitude=cx, latitude=cy, osm_timestamp=way.get('timestamp'),
                     source_url='https://www.openstreetmap.org/way/'+way.get('id'), tags=tags)
        buildings.append(feature('Polygon', [coords], props))
    if 'highway' in tags:
        roads.append(feature('LineString', coords, dict(osm_id=way.get('id'), tags=tags)))

sample = [b for b in buildings if inside(b['properties']['longitude'], b['properties']['latitude'], SAMPLE)]
# A road may cross the sample with both end points outside. Keep intersecting segments.
def clip_segment(p, q, bounds):
    dx, dy = q[0]-p[0], q[1]-p[1]
    t0, t1 = 0., 1.
    for v, w in [(-dx,p[0]-bounds[0]), (dx,bounds[2]-p[0]), (-dy,p[1]-bounds[1]), (dy,bounds[3]-p[1])]:
        if v == 0:
            if w < 0: return None
        elif v < 0: t0 = max(t0, w/v)
        else: t1 = min(t1, w/v)
        if t0 > t1: return None
    return [[p[0]+t*dx, p[1]+t*dy] for t in (t0,t1)]

sample_roads = []
for r in roads:
    pts = r['geometry']['coordinates']
    for p, q in zip(pts, pts[1:]):
        clipped = clip_segment(p, q, SAMPLE)
        if clipped: sample_roads.append(feature('LineString', clipped, r['properties']))

lamps = list(csv.DictReader((ROOT/'data/raw/sejong_streetlights_20260831.csv').open(encoding='cp949')))
valid_lamps, bad_lamps = [], []
for row in lamps:
    try:
        x, y = float(row['경도']), float(row['위도'])
        assert 124 < x < 132 and 33 < y < 39
        valid_lamps.append((x, y, row))
    except (ValueError, AssertionError): bad_lamps.append(row)
campus_lamps = [r for x,y,r in valid_lamps if inside(x,y,BBOX)]
joch = [r for r in lamps if '조치원' in r['소재지지번주소']]
for name, rows in [('joch iwon'.replace(' ', '')+'_streetlights.csv', joch), ('campus_streetlights.csv', campus_lamps)]:
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=lamps[0].keys());w.writeheader();w.writerows(rows)

for name, data in [('campus_buildings.geojson', fc(buildings)), ('sample_buildings.geojson', fc(sample)), ('sample_roads.geojson', fc(sample_roads))]:
    write_json(OUT/name, data)
with (OUT/'sample_buildings.csv').open('w',encoding='utf-8-sig',newline='') as f:
    fields=['osm_id','name','height_m','height_status','height_source','levels','longitude','latitude','osm_timestamp','source_url']
    w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(b['properties'] for b in sample)

model = dict(origin_lon_lat=ORIGIN, sample_bbox=SAMPLE, units='metres', terrain='flat; not measured',
             buildings=[dict(**b['properties'], points=[local(*p) for p in b['geometry']['coordinates'][0][:-1]]) for b in sample],
             road_segments=[[local(*p) for p in r['geometry']['coordinates']] for r in sample_roads],
             streetlights=[], streetlights_status='missing in downloaded sources; do not infer physical absence')
write_json(OUT/'sample_scene.json', model)
audit=dict(retrieved_date_kst='2026-10-27', campus_bbox=BBOX, sample_bbox=SAMPLE,
           campus_building_selection='centroid of closed OSM building ways; multipolygon relations not reconstructed',
           buildings=len(buildings), buildings_with_height=sum(b['properties']['height_m'] is not None for b in buildings),
           sample_buildings=len(sample), sample_with_height=sum(b['properties']['height_m'] is not None for b in sample),
           sample_missing_height=sum(b['properties']['height_m'] is None for b in sample),
           lamp_rows=len(lamps), lamp_invalid_coordinates=len(bad_lamps), jochiwon_lamp_rows=len(joch),
           campus_lamp_rows=len(campus_lamps), osm_lamp_nodes=sum(any(t.get('k')=='highway' and t.get('v')=='street_lamp' for t in n.findall('tag')) and inside(*nodes[n.get('id')],BBOX) for n in root.findall('node')),
           lamp_latitude_range=[min(y for x,y,r in valid_lamps),max(y for x,y,r in valid_lamps)],
           source_files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in (ROOT/'data/raw').iterdir() if p.is_file()},
           vworld_status='SHP download requires user login; not downloaded',
           simulation_status='geometry prototype only; no lux prediction or installed streetlights')
write_json(OUT/'audit.json',audit)
assert len(sample)==audit['sample_with_height']+audit['sample_missing_height']
assert all(len(b['points'])>=3 for b in model['buildings'])
print(json.dumps(audit,ensure_ascii=False,indent=2))
