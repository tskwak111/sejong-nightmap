"""Export the downloaded VWorld SHP without filling missing heights.

Requires pyshp, pyproj, shapely. Original SHP is EPSG:5186; output GeoJSON
is WGS84. OSM spatial matches are advisory labels, never height substitutes.
"""
import csv
import hashlib
import json
import math
from pathlib import Path

import shapefile
from pyproj import CRS, Transformer
from shapely.geometry import box, shape, mapping
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/vworld'
OUT = ROOT / 'data/processed'
SOURCE = 'https://www.vworld.kr/dtmk/dtmk_ntads_s002.do?svcCde=NA&dsId=18&sidoCd=36&fileGbnCd=AL'
BBOX = (127.282, 36.602, 127.299, 36.615)
SAMPLE = (127.2904, 36.6057, 127.2932, 36.6074)
ORIGIN = (127.2918, 36.60655)


def write(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def local(lon, lat):
    def ecef(lon, lat):
        lo, la = map(math.radians, (lon, lat))
        n = 6378137 / math.sqrt(1 - 0.00669437999014 * math.sin(la)**2)
        return (n*math.cos(la)*math.cos(lo), n*math.cos(la)*math.sin(lo),
                n*(1-0.00669437999014)*math.sin(la))
    d = [a-b for a, b in zip(ecef(lon, lat), ecef(*ORIGIN))]
    lo, la = map(math.radians, ORIGIN)
    return [-math.sin(lo)*d[0]+math.cos(lo)*d[1],
            -math.sin(la)*math.cos(lo)*d[0]-math.sin(la)*math.sin(lo)*d[1]+math.cos(la)*d[2]]


shp = RAW / 'AL_D010_36_20261009.shp'
crs = CRS.from_wkt(shp.with_suffix('.prj').read_text())
# Vendor WKT uses east/north axis labels unlike EPSG's north/east labels.
# Check the actual projection parameters and ellipsoid, then always use XY.
expected = CRS.from_epsg(5186)
assert {p.name: p.value for p in crs.coordinate_operation.params} == {p.name: p.value for p in expected.coordinate_operation.params}
assert abs(crs.ellipsoid.inverse_flattening - expected.ellipsoid.inverse_flattening) < 1e-9
to_wgs = Transformer.from_crs(crs, 4326, always_xy=True).transform
to_map = Transformer.from_crs(4326, crs, always_xy=True).transform
query_bounds = transform(to_map, box(*BBOX)).bounds
reader = shapefile.Reader(str(shp), encoding='cp949')
campus, sample, sample_metric = [], [], []
invalid_geometry = []
for record in reader.iterShapeRecords(bbox=query_bounds):
    geom = shape(record.shape.__geo_interface__)
    attrs = record.record.as_dict()
    if not geom.is_valid:
        invalid_geometry.append(attrs['A1'])
        continue
    wgs = transform(to_wgs, geom)
    point = wgs.representative_point()
    if not box(*BBOX).covers(point):
        continue
    raw_height = attrs['A16']
    valid_height = raw_height is not None and math.isfinite(raw_height) and 0 < raw_height < 300
    props = dict(
        official_id=attrs['A1'], source_shape_id=attrs['A0'],
        name=attrs['A24'], building_part_name=attrs['A25'],
        parcel_address=(attrs['A4']+' '+attrs['A5']).strip(),
        height_m=raw_height if valid_height else None, height_raw=raw_height,
        height_status='official_register_record' if valid_height else 'missing_or_zero',
        levels=attrs['A26'], basement_levels=attrs['A27'], use=attrs['A9'],
        longitude=point.x, latitude=point.y, source_url=SOURCE,
        dataset_date='2026-10-09', record_date=str(attrs['A22']),
        source_attributes=attrs,
    )
    feat = dict(type='Feature', geometry=mapping(wgs), properties=props)
    campus.append(feat)
    if box(*SAMPLE).covers(point):
        sample.append(feat)
        sample_metric.append(geom)

# Match shapes only to compare recorded heights and provide familiar names.
osm = json.loads((OUT/'sample_buildings.geojson').read_text())['features']
comparisons = []
for feature in osm:
    geom = transform(to_map, shape(feature['geometry']))
    overlaps = [(geom.intersection(g).area/geom.union(g).area, i)
                for i, g in enumerate(sample_metric) if geom.intersects(g)]
    score, idx = max(overlaps, default=(0, None))
    p = feature['properties']
    match = sample[idx]['properties'] if idx is not None and score >= .5 else None
    row = dict(osm_id=p['osm_id'], osm_name=p['name'], osm_height_m=p['height_m'],
               official_id=match['official_id'] if match else '',
               official_height_m=match['height_m'] if match else None,
               footprint_iou=round(score, 4), status='spatial_match' if match else 'unmatched')
    if match and p['height_m'] is not None and match['height_m'] is not None:
        row['height_difference_m'] = round(match['height_m']-p['height_m'], 5)
    comparisons.append(row)
    if match:
        match.setdefault('osm_matches', []).append(row)

for name, features in [('vworld_campus_buildings.geojson', campus), ('vworld_sample_buildings.geojson', sample)]:
    write(name, dict(type='FeatureCollection', attribution='국토교통부 / 브이월드 GIS건물통합정보',
                     license='CC BY (VWorld dataset listing)', features=features))
write('vworld_osm_comparison.json', comparisons)
with (OUT/'vworld_sample_buildings.csv').open('w', encoding='utf-8-sig', newline='') as f:
    fields=['official_id','name','parcel_address','height_m','height_status','levels','longitude','latitude','dataset_date','source_url']
    writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader()
    writer.writerows(feat['properties'] for feat in sample)

model = []
holes = 0
for feat in sample:
    geom = shape(feat['geometry']); p=feat['properties']
    parts = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
    for idx, part in enumerate(parts):
        holes += len(part.interiors)
        # Fail explicitly if a future sample requires courtyard roof triangulation.
        assert not part.interiors, 'Courtyard support required: '+p['official_id']
        names=[m['osm_name'] for m in p.get('osm_matches',[]) if m['osm_name']]
        model.append(dict(**p, display_name=p['name'] or (names[0] if names else p['parcel_address']),
                          part_index=idx, points=[local(*pt) for pt in list(part.exterior.coords)[:-1]]))
original = json.loads((OUT/'sample_scene.json').read_text())
scene=dict(origin_lon_lat=ORIGIN, sample_bbox=SAMPLE, units='metres', terrain='flat; unmeasured',
           source_type='vworld', buildings=model, road_segments=original['road_segments'],
           streetlights=[], streetlights_status='reference data collection pending; not physical absence')
write('vworld_sample_scene.json',scene)
audit=dict(dataset_date='2026-10-09',retrieved_date='2026-10-27',source_url=SOURCE,
           source_crs='EPSG:5186',geojson_crs='EPSG:4326',dbf_encoding='cp949',
           selection='representative interior point within bbox; individual SHP feature records, not household count',
           campus_bbox=BBOX,sample_bbox=SAMPLE,all_sejong_records=len(reader),
           campus_records=len(campus),campus_height_records=sum(f['properties']['height_m'] is not None for f in campus),
           sample_records=len(sample),sample_height_records=sum(f['properties']['height_m'] is not None for f in sample),
           sample_missing_height=sum(f['properties']['height_m'] is None for f in sample),
           sample_model_parts=len(model),sample_courtyards=holes,skipped_invalid_geometry_ids=invalid_geometry,
           osm_spatial_matches=sum(m['status']=='spatial_match' for m in comparisons),
           osm_height_comparisons=sum('height_difference_m' in m for m in comparisons),
           osm_height_disagreements=[m for m in comparisons if abs(m.get('height_difference_m',0))>.01],
           raw_zip_sha256=hashlib.sha256(shp.with_suffix('.zip').read_bytes()).hexdigest(),
           limitation='Register attributes and mapped footprints; no field survey, roof/facade detail or terrain.')
write('vworld_audit.json',audit)
print(json.dumps(audit,ensure_ascii=False,indent=2))
