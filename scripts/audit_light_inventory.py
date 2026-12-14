"""Reconcile every raw fixture record, source anchor and saved modeled emitter.

Read-only for source/model/runtime data. Writes audit evidence and CSV ledgers.
Requires the existing GIS runtime (pyproj, shapely). No surveyed accuracy claim.
"""
import argparse
import base64
import collections
import csv
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pyproj import Transformer
from shapely.geometry import Point, Polygon, shape
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--data-dir',default='simulator/data');parser.add_argument('--world-scene',default='data/processed/world_scene.json');parser.add_argument('--snapshot',default='data/processed/lighting_parameter_snapshot.json');parser.add_argument('--native',default='output/light_inventory_20261029/native-inventory.json');parser.add_argument('--output-dir',default='output/light_inventory_20261029');opt=parser.parse_args()
OUT = ROOT / opt.output_dir
OUT.mkdir(parents=True, exist_ok=True)
errors = []


def load(path):
    return json.loads((ROOT / path).read_text())


def check(condition, message):
    if not condition:
        errors.append(message)


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def write_csv(name, records):
    if not records:
        return
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


world = load(opt.world_scene)
old = load('data/processed/neighborhood_scene.json')
manifest = load(opt.data_dir+'/manifest.json')
snapshot = load(opt.snapshot)['luminaires']
native = load(opt.native)
origin = world['origin_xy']
tm = Transformer.from_crs(4326, 5186, always_xy=True)
wg = Transformer.from_crs(5186, 4326, always_xy=True)
aoi = Polygon(world['aoi'])
area_geo = load('data/processed/neighborhood_areas.geojson')['features']
area_shapes = {f['properties']['id']: shape(f['geometry']) for f in area_geo}
check(math.isclose(aoi.area, Polygon(old['aoi']).area, abs_tol=.001), 'AOI changed between stages')
fixtures = {f['id']: f for f in world['fixtures']}
check(len(fixtures) == len(world['fixtures']), 'Duplicate fixture IDs')
public = {k: v for k, v in fixtures.items() if k.startswith('public-security-')}
public_by_coord = {}
for f in public.values():
    coords = {(float(r['경도']), float(r['위도'])) for r in f['source_records']}
    check(len(coords) == 1, f'{f["id"]}: multiple coordinates in one group')
    coord = next(iter(coords))
    check(coord not in public_by_coord, f'{f["id"]}: repeated coordinate group')
    public_by_coord[coord] = f

raw_sources = {}
selected = {}
for path, encoding, kind in [
    ('data/raw/aside/sejong-security-lights-source.csv', 'utf-8-sig', 'security'),
    ('data/raw/sejong_streetlights_20260831.csv', 'cp949', 'streetlight'),
]:
    rows = list(csv.DictReader((ROOT / path).read_text(encoding=encoding).splitlines()))
    included, invalid = [], []
    for line, row in enumerate(rows, 2):
        try:
            lon, lat = float(row['경도']), float(row['위도'])
            valid = math.isfinite(lon) and math.isfinite(lat) and 124 < lon < 132 and 33 < lat < 39
            if not valid:
                raise ValueError('coordinate range')
        except (ValueError, KeyError):
            invalid.append(line)
            continue
        x, y = tm.transform(lon, lat)
        if aoi.covers(Point(x - origin[0], y - origin[1])):
            included.append((line, row))
    selected[kind] = included
    raw_sources[kind] = {'path': path, 'sha256': sha(path), 'totalRows': len(rows),
                         'invalidCoordinateLines': invalid, 'selectedAOIRows': len(included)}

security_rows = selected['security']
groups = collections.defaultdict(list)
for line, row in security_rows:
    groups[(float(row['경도']), float(row['위도']))].append((line, row))
check(set(groups) == set(public_by_coord), 'Public coordinate missing/extra in world')
serialized = lambda rows: collections.Counter(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows)
check(serialized([r for _, r in security_rows]) == serialized([r for f in public.values() for r in f['source_records']]),
      'Raw public rows lost/altered/added in model provenance')
old_by_coord = {(l['longitude'], l['latitude']): l for l in old['lights']}
geo = load('data/processed/neighborhood_security_lights.geojson')['features']
geo_by_coord = {tuple(f['geometry']['coordinates']): f for f in geo}
check(set(groups) == set(old_by_coord) == set(geo_by_coord), 'Processed public coordinate set mismatch')
max_projection_error = 0
for coord, entries in groups.items():
    f = public_by_coord[coord]
    expected = [v - o for v, o in zip(tm.transform(*coord), origin)]
    max_projection_error = max(max_projection_error, math.dist(expected, f['xy']))
    check(math.dist(expected, f['xy']) < .000001, f'{f["id"]}: source anchor projection drift')
    check(math.dist(expected, old_by_coord[coord]['xy']) < .000001, f'{f["id"]}: old anchor projection drift')
    check(serialized([r for _, r in entries]) == serialized(geo_by_coord[coord]['properties']['records']),
          f'{f["id"]}: GeoJSON source row mismatch')

all_data = load(opt.data_dir+'/all.json')
all_lights = {l['id']: l for l in all_data['lights'] if not l['virtual']}
snap_by_id = {l['id']: l for l in snapshot}
native_lights = {l['object']: l for l in native['luminaires']}
check(len(snapshot) == len(snap_by_id), 'Snapshot duplicate light IDs')
check(set(all_lights) == set(snap_by_id), 'Snapshot/full web light ID mismatch')
check(len(native_lights) == len(native['luminaires']), 'Native duplicate light objects')
check(set(native_lights) == {l['blender_object'] for l in snapshot}, 'Native/snapshot light set mismatch')
expected_support_lights = {f['id'] + '/modeled-head-'+str(h['index']) for f in fixtures.values() if f['kind'] != 'utility_pole' for h in (f.get('lamp_heads') or [{'index':1}])}
actual_support_lights = {l['id'] for l in snapshot if l['source_support_id']}
check(expected_support_lights == actual_support_lights, 'Unexpected omitted or added support-mounted emitter')
max_native_error = max_snapshot_error = max_head_offset_error = 0
for identity, l in all_lights.items():
    s = snap_by_id[identity]
    n = native_lights[s['blender_object']]
    max_native_error = max(max_native_error, math.dist(l['position'], n['position']))
    max_snapshot_error = max(max_snapshot_error, math.dist(l['position'], s['world_position_m']))
    check(math.dist(l['position'], n['position']) < .000001, identity + ': native/web drift')
    check(math.dist(l['position'], s['world_position_m']) < .000001, identity + ': snapshot/web drift')
    support = s['source_support_id']
    if support:
        f = fixtures[support]
        reach = .5 if f.get('installation_type') == '건축물' else 1.15
        dx, dy = f.get('arm_xy', [1, 0])
        expected = next(h['xy'] for h in f['lamp_heads'] if h['index']==int(identity.rsplit('-',1)[-1])) if f.get('lamp_heads') else [f['xy'][0] + dx * reach, f['xy'][1] + dy * reach]
        max_head_offset_error = max(max_head_offset_error, math.dist(l['position'][:2], expected))
        check(math.dist(l['position'][:2], expected) < .001, identity + ': unexplained arm displacement')
    check(n['parent'] is None and n['type'] == 'LIGHT', identity + ': unexpected native hierarchy')

native_fixtures = {r['id']: r for r in native['fixtures']}
check(set(native_fixtures) == set(fixtures), 'Native/world fixture ID mismatch')
for f in fixtures.values():
    n = native_fixtures[f['id']]
    check(n['exists'] and n.get('xy_error_m', math.inf) < .001, f'{f["id"]}: native support anchor drift')
    if f.get('source_records'):
        check(serialized(json.loads(n['source_records_json'])) == serialized(f['source_records']), f'{f["id"]}: native provenance drift')

overview = load(opt.data_dir+'/overview.json')
check({l['id'] for l in overview['lights']} == set(all_lights), 'Overview light set mismatch')
check(all(math.dist(l['position'], all_lights[l['id']]['position']) < .000001 for l in overview['lights']), 'Overview coordinate drift')
regions = []
all_region_ids = set()
for r in manifest['regions']:
    data = load(opt.data_dir+f'/{r["id"]}.json')
    real = [l for l in data['lights'] if not l['virtual']]
    virtual = [l for l in data['lights'] if l['virtual']]
    all_region_ids.update(l['id'] for l in data['lights'])
    check(len({l['id'] for l in data['lights']}) == len(data['lights']), r['id'] + ': repeated IDs')
    check(len(data['lights']) == r['lights'], r['id'] + ': manifest count mismatch')
    cx, cy = r['center']; sx, sy = r['size']
    expected = set(all_lights) if r['id'] == 'all' else {
        l['id'] for l in all_lights.values()
        if math.hypot(max(0, abs(l['position'][0]-cx)-sx/2), max(0, abs(l['position'][1]-cy)-sy/2)) <= 100}
    check({l['id'] for l in real} == expected, r['id'] + ': incorrect detailed tile inclusion')
    for l in real:
        check(l == all_lights[l['id']], r['id'] + ': inconsistent emitter data ' + l['id'])
    regions.append({'id': r['id'], 'name': r['name'], 'modeledExistingEmitters': len(real), 'virtualCandidates': len(virtual),
                    'publicRepresentativeEmitters': sum((l.get('supportId') or '').startswith('public-security-') for l in real)})
check(all_region_ids == set(manifest['lightIds']), 'Manifest full light registry mismatch')
check(all(math.isfinite(v) for l in all_lights.values() for v in l['position']), 'Nonfinite modeled coordinate')

# Every photo observation has a documented disposition. Replaced component
# summaries and aliases must not become extra poles or invented lamp heads.
observations = load('data/processed/streetview_observations.json')['fixtures']
positioned = {r['id']: r for r in world['observed_fixtures']}
held_or_unlocated = {r['id']: r for r in world['unpositioned_observations']}
aliases = {r['id']: r for r in world['aliased_observations']}
check(len(observations) == len({r['id'] for r in observations}), 'Photo observation duplicate IDs')
check({r['id'] for r in observations} == set(positioned) | set(held_or_unlocated) | set(aliases), 'Photo observation disposition missing')
model_observations = collections.defaultdict(list)
for f in fixtures.values():
    for row in f.get('source_records', []) + f.get('candidate_streetview_observations', []):
        if row.get('id'):
            model_observations[row['id']].append(f['id'])
replaced = {r['duplicate_of'] for r in positioned.values() if r.get('duplicate_of') and r.get('related_id') in positioned}
for identity in positioned:
    check(identity in replaced or len(model_observations[identity]) == 1, identity + ': photo observation model admission mismatch')
for identity in held_or_unlocated:
    check(not model_observations[identity], identity + ': held/unlocated photo admitted')
for identity in aliases:
    check(not model_observations[identity], identity + ': alias became extra modeled fixture')

# Confirm the one OSM point against the actual raw node and mark AOI membership.
osm_nodes = {n.get('id'): n for n in ET.parse(ROOT/'data/raw/sejong_terrain_context.osm').getroot().findall('node')}
osm_rows = []
for f in fixtures.values():
    if not f['id'].startswith('osm-'):
        continue
    node = osm_nodes[f['id'][4:]]
    coord = (float(node.get('lon')), float(node.get('lat')))
    expected = [v-o for v,o in zip(tm.transform(*coord), origin)]
    check(math.dist(expected, f['xy']) < .000001, f['id'] + ': OSM node coordinate drift')
    osm_rows.append({'id': f['id'], 'longitude': coord[0], 'latitude': coord[1], 'insideRequestedAOI': aoi.covers(Point(f['xy']))})

polygons = [Polygon([b['points'][i] for i in b['rings'][0]], [[b['points'][i] for i in ring] for ring in b['rings'][1:]]) for b in world['buildings']]
tree = STRtree(polygons)
inside_anchors = []
for f in fixtures.values():
    point = Point(f['xy'])
    containing = [int(i) for i in tree.query(point) if polygons[int(i)].contains(point)]
    if containing:
        inside_anchors.append({'id': f['id'], 'installationType': f.get('installation_type', ''), 'buildingIds': [world['buildings'][i]['official_id'] for i in containing]})

source_ledger = []
inside_anchor_ids = {r['id'] for r in inside_anchors}
zero_visibility_ids = set()
n_points = len(all_data['points'])
visibility = base64.b64decode(all_data['visibility'])
for j, l in enumerate(all_data['lights']):
    if not l['virtual'] and not any((visibility[(j*n_points+i)//8] >> ((j*n_points+i)%8)) & 1 for i in range(n_points)):
        zero_visibility_ids.add(l['id'])
for coord, entries in groups.items():
    f = public_by_coord[coord]; identity = f['id']+'/modeled-head-1'; head = all_lights[identity]
    for line, row in entries:
        source_ledger.append({'raw_line': line, 'source_facility_label': row['보안등위치명'], 'reported_installation_count': row['설치개수'],
            'longitude': coord[0], 'latitude': coord[1], 'installation_type': row['설치형태'],
            'address': row['소재지도로명주소'] or row['소재지지번주소'], 'modeled_support_id': f['id'], 'modeled_emitter_id': identity,
            'rows_at_same_coordinate': len(entries), 'source_anchor_x_m': f['xy'][0], 'source_anchor_y_m': f['xy'][1],
            'model_light_x_m': head['position'][0], 'model_light_y_m': head['position'][1],
            'source_anchor_in_2d_building_footprint': f['id'] in inside_anchor_ids,
            'modeled_head_zero_visible_road_samples': identity in zero_visibility_ids,
            'actual_individual_position_verified': False, 'physical_count_verified': False})
write_csv('public-source-all-rows.csv', source_ledger)
emitter_ledger = []
for identity, l in all_lights.items():
    sid = l.get('supportId'); f = fixtures.get(sid); sx, sy = f['xy'] if f else (None, None)
    lon, lat = wg.transform(l['position'][0]+origin[0], l['position'][1]+origin[1])
    raw_anchor = f.get('pre_photo_refinement',{}).get('xy', f['xy']) if f else None
    source_lon, source_lat = wg.transform(raw_anchor[0]+origin[0], raw_anchor[1]+origin[1]) if f else (None, None)
    support_lon, support_lat = wg.transform(sx+origin[0], sy+origin[1]) if f else (None, None)
    kind = 'public_security_representative' if (sid or '').startswith('public-security-') else 'osm_mapped_point' if (sid or '').startswith('osm-') else 'manual_photo_candidate' if sid else 'conditional_photo_sign_light'
    emitter_ledger.append({'id':identity,'kind':kind,'support_id':sid,'source_longitude':source_lon,'source_latitude':source_lat,
        'head_longitude':lon,'head_latitude':lat,'modeled_support_longitude':support_lon,'modeled_support_latitude':support_lat,'head_x_m':l['position'][0],'head_y_m':l['position'][1],'head_z_m':l['position'][2],
        'model_head_height_m':l['height'],'field_height_verified':False,'individual_position_verified':False,
        'represented_public_rows':f.get('source_row_count',0) if f else 0})
write_csv('modeled-emitter-all-coordinates.csv', emitter_ledger)

requested_areas = []
for area in world['areas']:
    g = area_shapes[area['id']]
    entries = [row for _, row in security_rows if g.covers(Point(float(row['경도']), float(row['위도'])))]
    requested_areas.append({'id':area['id'],'name':area['name'],'publicSourceRows':len(entries),
        'publicUniqueCoordinateGroups':len({(r['경도'],r['위도']) for r in entries}), 'countsOverlapOtherAreas':True})

coincident = [{'longitude': c[0], 'latitude':c[1], 'supportId':public_by_coord[c]['id'], 'sourceRows':len(entries),
    'facilityLabels':[r['보안등위치명'] for _,r in entries], 'physicalCountVerified':False} for c,entries in groups.items() if len(entries)>1]
count_sum = sum(int(row['설치개수']) for _,row in security_rows)
summary = {'publicSourceRows':len(security_rows),'publicUniqueFacilityLabels':len({r['보안등위치명'] for _,r in security_rows}),
    'publicReportedInstallations':count_sum,'publicUniqueCoordinates':len(groups),'coLocatedSourceGroups':len(coincident),
    'publicRowsBeyondOnePerCoordinate':len(security_rows)-len(groups),'modeledPublicEmitters':len(public),
    'modeledOsmEmitters':sum(l['kind']=='osm_mapped_point' for l in emitter_ledger),
    'modeledPhotoCandidateEmitters':sum(l['kind']=='manual_photo_candidate' for l in emitter_ledger),
    'modeledPhotoSignEmitters':sum(l['kind']=='conditional_photo_sign_light' for l in emitter_ledger),
    'modeledExistingEmitters':len(all_lights),'modeledFixtureAssemblies':len(fixtures),
    'uniqueModeledHeadCoordinates':len({tuple(l['position']) for l in all_lights.values()}),
    'poleOnlyPhotoCandidatesWithoutLight':sum(f['kind']=='utility_pole' for f in fixtures.values()),
    'photoObservationRows':len(observations),'photoUnlocatedOrHeldRows':len(held_or_unlocated),'photoAliasRows':len(aliases),
    'photoPositionedSourceRows':len(positioned),'photoReplacedCompositeSummaries':len(replaced),
    'verifiedIndividualActualLampPositions':0,'verifiedCurrentPhysicalLampCount':None,
    'zeroVisibilityModeledEmitters':len(zero_visibility_ids),
    'wholeMapVirtualCandidates':sum(l['virtual'] for l in all_data['lights']),
    'virtualCandidateIdsAcrossAllTiles':len(all_region_ids-set(all_lights)),
    'sourceAnchorsInsideBuildingFootprints':len(inside_anchors),'streetlightSeparateDatasetRowsInAOI':len(selected['streetlight'])}
report = {'checkedAt':datetime.now(ZoneInfo('Asia/Seoul')).isoformat(), 'datasetId':manifest['datasetId'],
    'geometryRevision':manifest['geometryRevision'], 'scope':'All saved source rows and modeled coordinates in the existing five-area AOI; source/copy integrity, not a field census.',
    'summary':summary,'rawSources':raw_sources,'requestedAreas':requested_areas,'detailedTileCounts':regions,
    'maxErrorsM':{'publicProjection':max_projection_error,'nativeVsWeb':max_native_error,'snapshotVsWeb':max_snapshot_error,
        'headArmExpected':max_head_offset_error,'nativeSourceAnchor':max(r.get('xy_error_m',math.inf) for r in native['fixtures'])},
    'coLocatedGroups':coincident,'sourceAnchorsInsideBuildingFootprints':inside_anchors,'osmContextPoints':osm_rows,
    'emitterInventory':emitter_ledger,
    'checksPassed':not errors,'errors':errors,'nativeSourceUnchanged':native['source_unchanged'],
    'limitations':[f'{count_sum} reported installations are source records, not independently confirmed current physical assets.',
        'Co-located distinct labels were reduced to one representative modeled emitter, not confirmed duplicate physical lamps.',
        'No source coordinate moved, no additional measured height, no individual all-lamp streetview verification.',
        'Generic modeled luminous-head XY is offset .5m or1.15m from source anchor by an assumed arm; admitted photo-refined heads use explicitly stored relative poses.',
        'Detail tiles include surrounding emitters within100m; overlapping area and tile counts must not be summed.',
        'Zero rows in the separate public streetlight CSV does not establish zero actual campus streetlights.'],
    'files':{'sourceRows':'public-source-all-rows.csv','modeledHeadCoordinates':'modeled-emitter-all-coordinates.csv','native':opt.native}}
(OUT/'inventory-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'summary':summary,'requestedAreas':requested_areas,'detailedTileCounts':regions,'maxErrorsM':report['maxErrorsM'],'checksPassed':not errors,'errors':errors},ensure_ascii=False,indent=2))
if errors:
    raise SystemExit('Fixture reconciliation failed; see inventory-audit.json')
