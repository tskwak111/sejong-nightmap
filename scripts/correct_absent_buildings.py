"""Create a corrected Blender copy; preserve the original and all light poses."""
import bpy, bmesh, json, hashlib, math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/building_verification_20261029'
review = json.loads((ROOT / 'data/processed/building_presence_overrides.json').read_text())
ids = {row['official_id'] for row in review['entries']}
status = json.loads((ROOT / 'overnight_status.json').read_text())
source = ROOT / status['world_file']
destination = OUT / 'jochiwon_verified.blend'
assert source.resolve() != destination.resolve(), 'Original must be preserved'
original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(source))
lights_before = {o.name: (tuple(o.location), tuple(o.rotation_euler), o.data.energy) for o in bpy.data.objects if o.type == 'LIGHT'}
removed = []
for ob in list(bpy.data.objects):
    if ob.get('official_id') in ids:
        assert ob.type != 'LIGHT'
        removed.append({'name': ob.name, 'id': ob['official_id'], 'type': ob.type})
        bpy.data.objects.remove(ob, do_unlink=True)
assert {row['id'] for row in removed} == ids

# The provisional foundation skirts are batched across all buildings. Remove
# only faces on an excluded source edge, leaving other foundations untouched.
old = json.loads((OUT / 'world_scene_before.json').read_text())
edges = Counter()
def xy_key(v): return (float(v[0]), float(v[1]))
def edge_distance(a, b):
    return min(max(math.dist(a[0], b[0]), math.dist(a[1], b[1])),
               max(math.dist(a[0], b[1]), math.dist(a[1], b[0])))
for b in old['buildings']:
    if b['official_id'] not in ids: continue
    for ring in b['rings']:
        for i, j in zip(ring, ring[1:] + ring[:1]):
            edge = tuple(sorted((xy_key(b['points'][i]), xy_key(b['points'][j]))))
            # Blender stores float32 mesh coordinates; do not compare decimal
            # rounding bins across the original double-precision GIS edges.
            key = next((key for key in edges if edge_distance(edge, key) < .002), edge)
            edges[key] += 1
foundation = bpy.data.objects['지형 접합 기초 — 기준고 추정']
mesh = bmesh.new(); mesh.from_mesh(foundation.data)
faces = []; matched_edges = Counter()
for face in mesh.faces:
    pair = tuple(sorted({xy_key(foundation.matrix_world @ v.co) for v in face.verts}))
    if len(pair) != 2: continue
    key = next((key for key in edges if edge_distance(pair, key) < .002), None)
    if key is not None:
        faces.append(face); matched_edges[key] += 1
foundation_removed = len(faces)
assert matched_edges == edges, (matched_edges - edges, edges - matched_edges)
bmesh.ops.delete(mesh, geom=faces, context='FACES')
mesh.to_mesh(foundation.data); mesh.free(); foundation.data.update()
foundation['building_presence_review'] = 'Removed only source-edge skirts of11 map-observed absent buildings'
assert lights_before == {o.name: (tuple(o.location), tuple(o.rotation_euler), o.data.energy) for o in bpy.data.objects if o.type == 'LIGHT'}
assert not any(o.get('official_id') in ids for o in bpy.data.objects)
for scene in bpy.data.scenes:
    scene['building_presence_review'] = json.dumps(review, ensure_ascii=False)
bpy.ops.wm.save_as_mainfile(filepath=str(destination))
assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash
report = {'source': str(source.relative_to(ROOT)), 'source_sha256': original_hash,
          'corrected_blend': str(destination.relative_to(ROOT)), 'removed_objects': removed,
          'excluded_features': len(ids), 'removed_foundation_faces': foundation_removed,
          'all_lights_unchanged': True, 'original_preserved': True}
(OUT / 'correction.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print('PRESENCE_CORRECTED', len(ids), 'features;', len(removed), 'objects;', foundation_removed, 'skirt faces', flush=True)
