"""Read official 2025 FarmMap parcels without treating their vintage as today's survey.

Run with the bundled Python and PYTHONPATH=.runtime/gisdeps. Source geometry,
classification, flight dates and source bytes are kept separately from display mesh.
"""
import collections
import datetime
import hashlib
import json
import math
from pathlib import Path

import shapefile
from pyproj import CRS, Transformer
from shapely import constrained_delaunay_triangles, make_valid
from shapely.geometry import Polygon, box, mapping, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/landcover'
OUT = ROOT / 'data/processed'
WORLD = json.loads((OUT / 'world_scene.json').read_text())
T = WORLD['terrain']
ox, oy = WORLD['origin_xy']
source = next(RAW.glob('*세종*.shp'))
source_crs = CRS.from_wkt(source.with_suffix('.prj').read_text())
to_local_crs = Transformer.from_crs(source_crs, 5186, always_xy=True).transform
to_source_crs = Transformer.from_crs(4326, source_crs, always_xy=True).transform
to_wgs84 = Transformer.from_crs(source_crs, 4326, always_xy=True).transform
bbox_wgs84 = box(127.265, 36.598, 127.305, 36.635)
bbox_source = transform(to_source_crs, bbox_wgs84)
extent = box(T['x0'], T['y0'] - (T['ny']-1)*T['step'],
             T['x0'] + (T['nx']-1)*T['step'], T['y0'])
aoi = Polygon(WORLD['aoi'])
obstacles = [Polygon(b['points']) for b in WORLD['buildings']]
obstacle_index = STRtree(obstacles)
CLASS = {'01': '논', '02': '밭', '03': '과수', '04': '시설', '06': '비경지'}
source_features, fields = [], []
counts, dates, area_by_class = collections.Counter(), collections.Counter(), collections.Counter()
core_counts, core_area = collections.Counter(), collections.Counter()
excluded_noncrop = 0


def polys(g):
    if g.geom_type == 'Polygon':
        yield g
    elif hasattr(g, 'geoms'):
        for part in g.geoms:
            yield from polys(part)


def triangle_mesh(g):
    """Clip each parcel to the terrain's fixed 0→2 diagonal, retaining holes."""
    verts, faces, lookup = [], [], {}
    bx0, by0, bx1, by1 = g.bounds
    step = T['step']
    i0 = max(0, math.floor((bx0-T['x0'])/step))
    i1 = min(T['nx']-2, math.floor((bx1-T['x0'])/step))
    j0 = max(0, math.floor((T['y0']-by1)/step))
    j1 = min(T['ny']-2, math.floor((T['y0']-by0)/step))
    for j in range(j0, j1+1):
        for i in range(i0, i1+1):
            x, y = T['x0']+i*step, T['y0']-j*step
            p = [(x,y), (x,y-step), (x+step,y-step), (x+step,y)]
            zz = [T['values'][j][i], T['values'][j+1][i],
                  T['values'][j+1][i+1], T['values'][j][i+1]]
            for ids in [(0,1,2), (0,2,3)]:
                ground = Polygon([p[k] for k in ids])
                clipped = g.intersection(ground)
                if clipped.area < 1e-8:
                    continue
                for poly in polys(clipped):
                    for tri in constrained_delaunay_triangles(poly).geoms:
                        face = []
                        for xx, yy in list(tri.exterior.coords)[:3]:
                            # Barycentric elevation in the identical ground triangle.
                            x1,y1 = p[ids[0]]; x2,y2 = p[ids[1]]; x3,y3 = p[ids[2]]
                            den = (y2-y3)*(x1-x3)+(x3-x2)*(y1-y3)
                            a = ((y2-y3)*(xx-x3)+(x3-x2)*(yy-y3))/den
                            b = ((y3-y1)*(xx-x3)+(x1-x3)*(yy-y3))/den
                            z = a*zz[ids[0]]+b*zz[ids[1]]+(1-a-b)*zz[ids[2]]+.035
                            key = (round(xx,6), round(yy,6), round(z,6))
                            if key not in lookup:
                                lookup[key] = len(verts); verts.append(key)
                            face.append(lookup[key])
                        # The input ring can be clockwise; use upward normals.
                        a,b,c = [verts[k] for k in face]
                        if (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]) < 0:
                            face.reverse()
                        faces.append(face)
    return verts, faces


reader = shapefile.Reader(str(source), encoding=source.with_suffix('.cpg').read_text().strip())
for sr in reader.iterShapeRecords(bbox=bbox_source.bounds):
    original = shape(sr.shape.__geo_interface__)
    if not original.intersects(bbox_source):
        continue
    props = sr.record.as_dict()
    # Actual interpreted land cover is CLSF_CD; cadastral 지목 can disagree.
    code = props['CLSF_CD']
    assert CLASS[code] == props['CLSF_NM']
    source_features.append(dict(type='Feature', properties=props,
                                geometry=mapping(transform(to_wgs84, original))))
    if code == '06':
        excluded_noncrop += 1
        continue
    absolute = transform(to_local_crs, make_valid(original))
    local = transform(lambda x,y:(x-ox,y-oy), absolute).intersection(extent)
    hits = obstacle_index.query(local, predicate='intersects')
    original_area = local.area
    if len(hits):
        local = local.difference(unary_union([obstacles[int(k)] for k in hits]))
    if local.area < 1:
        continue
    verts, faces = triangle_mesh(local)
    if not faces:
        continue
    record = dict(id=props['ID'], uid=props['UID'], class_code=code,
                  class_name=CLASS[code], source_properties=props,
                  vertices=verts, triangles=faces,
                  display_boundary=mapping(local), display_area_m2=local.area,
                  source_area_in_model_extent_m2=original_area,
                  suppressed_building_overlap_m2=original_area-local.area,
                  core_area_m2=local.intersection(aoi).area,
                  classification_basis='official FarmMap CLSF_CD/CLSF_NM; aerial interpretation',
                  height_basis='Existing filtered30m DSM terrain; no field leveling survey',
                  appearance_basis='Illustrative dry soil/stubble and row shader; crop, season, row direction and spacing unobserved')
    fields.append(record)
    counts[record['class_name']] += 1
    area_by_class[record['class_name']] += local.area
    dates[props['FLIGHT_YMD']] += 1
    if record['core_area_m2'] > 1:
        core_counts[record['class_name']] += 1
        core_area[record['class_name']] += record['core_area_m2']

provenance = dict(provider='농림수산식품교육문화정보원 / 농림축산식품부',
    title='팜맵공간정보 서울 세종 6대광역시 20251231; Sejong subset',
    url='https://www.data.go.kr/data/15104481/fileData.do',
    retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    license='공공데이터포털: 무료, 이용허락범위 제한 없음',
    source_crs_epsg=source_crs.to_epsg(), display_crs_epsg=5186,
    shifted_origin_xy=[ox,oy], bbox_wgs84=list(bbox_wgs84.bounds),
    source_files={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in [RAW/'farmmap_20251231_metros.zip',source,*[source.with_suffix(s) for s in ['.shx','.dbf','.prj','.cpg']],next(RAW.glob('*.xlsx'))]},
    notes=['CLSF is interpreted agricultural class, not cadastral LDCG.',
           'A2025 compilation includes older imagery; original flight/update dates retained per field.',
           'Source polygons retained whole in GeoJSON; model skins clipped at terrain extent and building footprints only.',
           'No invented field subdivisions, irrigation channels, bund heights, greenhouse buildings or individual crops.',
           'Display skins are35mm above fixed-triangulation terrain to prevent z fighting; not surveyed agricultural height.'])
water_meshes=[]
for water in WORLD['water']:
    poly=make_valid(Polygon(water['points'])).intersection(extent)
    if poly.area < 1: continue
    verts,faces=triangle_mesh(poly)
    water_meshes.append(dict(id=water['id'],vertices=verts,triangles=faces,
                             source_url='https://www.openstreetmap.org/way/'+water['id'],
                             display_area_m2=poly.area,
                             boundary_basis='Existing OSM mapped water polygon; not current survey',
                             elevation_basis='Existing filtered DSM, not surveyed river water levels'))
summary = dict(display_parcels=dict(counts), display_area_m2=dict(area_by_class),
    five_area_parcels_intersecting=dict(core_counts), five_area_area_m2=dict(core_area),
    imagery_dates=dict(dates), excluded_noncrop_source_records=excluded_noncrop,
    source_records_in_bbox=len(source_features), mesh_triangles=sum(len(f['triangles']) for f in fields),
    suppressed_building_overlap_m2=sum(f['suppressed_building_overlap_m2'] for f in fields),
    vector_water_polygons=len(water_meshes),
    coverage='All supplied crop-class polygons intersecting terrain extent; not proof of complete current agricultural coverage')
(OUT/'farmland_sources.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=source_features),ensure_ascii=False))
(OUT/'farmland_scene.json').write_text(json.dumps(dict(provenance=provenance,summary=summary,fields=fields,water=water_meshes),ensure_ascii=False))
print(json.dumps(summary,ensure_ascii=False,indent=2))
