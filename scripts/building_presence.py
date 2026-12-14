"""Apply individually reviewed presence decisions without changing raw GIS."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERRIDES = ROOT / 'data/processed/building_presence_overrides.json'


def apply_presence(world, review_path=OVERRIDES):
    review_path = Path(review_path)
    if not review_path.is_absolute():
        review_path = ROOT / review_path
    if not review_path.exists():
        return world, []
    review = json.loads(review_path.read_text())
    entries = review['entries']
    ids = {row['official_id'] for row in entries}
    actions = {'exclude_current', 'withhold_source_position_mass'}
    if len(ids) != len(entries) or any(row['action'] not in actions for row in entries):
        raise ValueError('Presence decisions must be unique explicit reviewed mass IDs')
    if not (ROOT / review['evidence_receipt']).is_file():
        raise ValueError('Missing source receipt for building presence decisions')
    for entry in entries:
        if entry.get('evidence_receipt') and not (ROOT / entry['evidence_receipt']).is_file():
            raise ValueError('Missing individual source-position review receipt')
    excluded = [b for b in world['buildings'] if b['official_id'] in ids]
    world['buildings'] = [b for b in world['buildings'] if b['official_id'] not in ids]
    world['building_presence_review'] = {
        'review': str(review_path.relative_to(ROOT)),
        'excluded_ids': sorted(ids),
        'source_position_masses_withheld': sorted(row['official_id'] for row in entries if row['action']=='withhold_source_position_mass'),
        'basis': 'Individual imagery comparison at source positions; no parcel-wide deletion, verified physical identity, current legal status or demolition date.',
        'other_buildings_current_presence_verified': False,
    }
    world['summary']['building_footprints'] = len(world['buildings'])
    world['summary']['height_basis'] = dict(Counter(b['height_basis'] for b in world['buildings']))
    world['summary']['current_absent_source_features_excluded'] = sum(row['action']=='exclude_current' for row in entries)
    world['summary']['source_position_masses_withheld'] = sum(row['action']=='withhold_source_position_mass' for row in entries)
    world['summary']['model_display_masses_excluded'] = len(ids)
    return world, excluded


if __name__ == '__main__':
    path = ROOT / 'data/processed/world_scene.json'
    world, excluded = apply_presence(json.loads(path.read_text()))
    if excluded:
        archive = ROOT / 'data/processed/building_presence_withheld.json'
        previous = json.loads(archive.read_text()).get('source_records', []) if archive.exists() else []
        records = {record['official_id']: record for record in previous}
        records.update((record['official_id'], record) for record in excluded)
        archive.write_text(json.dumps({'source_records': list(records.values()), 'review': str(OVERRIDES.relative_to(ROOT))}, ensure_ascii=False, indent=2) + '\n')
    path.write_text(json.dumps(world, ensure_ascii=False, separators=(',', ':')))
    (ROOT / 'data/processed/world_audit.json').write_text(json.dumps(world['summary'], ensure_ascii=False, indent=2) + '\n')
    print('BUILDING_PRESENCE', len(world['buildings']), 'active;', len(excluded), 'newly withheld')
