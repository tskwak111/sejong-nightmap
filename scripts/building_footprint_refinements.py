"""Apply individually reviewed mapped footprints; preserve register micro-geometries.

A register area/height is not a surveyed footprint. Only explicit admitted OSM
polygons backed by local map receipts replace the display shape. No nearest-way
fallback or automatic building creation is performed here.
"""
import copy,json,math
from pathlib import Path
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon,Point
from shapely.geometry.polygon import orient
ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'data/processed/building_footprint_refinements.json'


def apply_footprint_refinements(world,registry_path=REGISTRY):
    registry_path=Path(registry_path)
    if not registry_path.exists():return world
    registry=json.loads(registry_path.read_text());entries=registry['entries']
    ids=[r['official_id'] for r in entries]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate footprint decision')
    if len({r['osm_way_id'] for r in entries})!=len(entries):raise ValueError('One mapped roof cannot become multiple register buildings')
    buildings={b['official_id']:b for b in world['buildings']}
    for row in entries:
        if row['decision']!='admit_mapped_display_footprint':raise ValueError('Unadmitted footprint decision')
        if not (ROOT/row['evidence_receipt']).is_file():raise ValueError('Missing footprint evidence receipt')
        b=buildings[row['official_id']]
        original=b.get('source_footprint_before_refinement') or {k:copy.deepcopy(b[k]) for k in ['points','rings','roof_triangles','center','area_m2','front_edge','osm_match_id','osm_match_iou']}
        if not .075<float(original['area_m2'])<.085:raise ValueError('Expected individually reviewed micro-polygon')
        if math.dist(original['center'],row['source_anchor_xy'])>.002:raise ValueError('Register anchor changed')
        polygon=orient(Polygon(row['mapped_outline_xy']),sign=1)
        if not polygon.is_valid or polygon.area<10:raise ValueError('Invalid mapped footprint')
        if polygon.distance(Point(original['center']))>row['admitted_anchor_distance_m']+.002:raise ValueError('Mapped footprint/anchor mismatch')
        points=[list(p) for p in polygon.exterior.coords[:-1]];lookup={tuple(p):i for i,p in enumerate(points)}
        triangles=[[lookup[tuple(p)] for p in orient(t,1).exterior.coords[:-1]] for t in constrained_delaunay_triangles(polygon).geoms]
        if abs(sum(Polygon([points[i] for i in tri]).area for tri in triangles)-polygon.area)>.001:raise ValueError('Footprint roof area mismatch')
        b['source_footprint_before_refinement']=original
        # Keep original register anchor and height/base datum. A replacement roof
        # is neither a new surveyed centroid nor an independent height validation.
        anchor=original['center'];edges=[]
        for i,p in enumerate(points):
            j=(i+1)%len(points);length=math.dist(p,points[j]);edges.append((length,i,j))
        b.update(points=points,rings=[list(range(len(points)))],roof_triangles=triangles,area_m2=round(polygon.area,3),front_edge=list(max(edges)[1:]),osm_match_id=row['osm_way_id'],osm_match_iou=None,
                 footprint_basis='OSM mapped polygon, individually compared with NAVER satellite; field boundary unverified',footprint_refinement=copy.deepcopy(row))
        if row.get('mapped_name') and not b.get('name'):b['name']=row['mapped_name']
    world['building_footprint_review']={'registry':str(registry_path.relative_to(ROOT)),'admitted_ids':ids,'raw_register_geometry_preserved':True,'official_heights_unchanged':True,'field_boundaries_verified':False,'other_footprints_individually_verified':False}
    world['summary']['mapped_micro_footprints_restored']=len(entries)
    return world
