"""Admit explicitly reviewed photo geometry without changing raw source rows."""
import copy
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def apply_fixture_photo_refinements(world):
    path = ROOT / 'data/processed/fixture_photo_refinements.json'
    if not path.exists():
        return world
    registry = json.loads(path.read_text())
    assert math.dist(registry['origin_xy'], world['origin_xy']) < .000001
    fixtures = {f['id']: f for f in world['fixtures']}
    terrain = world['terrain']

    def ground(x, y):
        c = max(0, min(terrain['nx'] - 1.00001, (x-terrain['x0'])/terrain['step']))
        r = max(0, min(terrain['ny'] - 1.00001, (terrain['y0']-y)/terrain['step']))
        i, j = int(c), int(r); fx, fy = c-i, r-j; g = terrain['values']
        return (g[j][i]*(1-fx)+g[j][i+1]*fx)*(1-fy)+(g[j+1][i]*(1-fx)+g[j+1][i+1]*fx)*fy

    admitted = []
    for fit in registry['refinements']:
        identity = fit['id']
        # Public source identity must never be inferred by nearest-point snapping.
        assert identity.startswith('streetview-') and identity in fixtures
        assert fit['decision'] == 'conditional_multiview_photo_geometry'
        assert not fit['height_field_verified'] and not fit['absolute_coordinate_accuracy_verified']
        assert len({f['pano'] for f in fit['pixels_and_camera_gps']}) >= 3
        assert (ROOT / fit['source_receipt']).exists()
        assert fit['photo_observed_head_count'] == len(fit['heads'])
        f = fixtures[identity]
        if 'pre_photo_refinement' not in f:
            f['pre_photo_refinement'] = {k: copy.deepcopy(f.get(k)) for k in
                ('xy','ground_z','height_m','height_basis','position_basis','uncertainty_m')}
        f.update(xy=fit['base_xy'], ground_z=ground(*fit['base_xy']), height_m=fit['support_height_m'],
                 height_basis=fit['height_basis'], position_basis=fit['position_basis'],
                 uncertainty_m=fit['uncertainty_m'], lamp_heads=copy.deepcopy(fit['heads']),
                 photo_geometry_fit=copy.deepcopy(fit))
        admitted.append(identity)
    world['summary']['conditional_photo_refined_fixtures'] = admitted
    styled=[]
    for fit in registry.get('style_refinements',[]):
        identity=fit['id'];assert identity.startswith('streetview-') and identity in fixtures
        assert fit['style_only'] and not fit['numeric_pose_admitted'] and not fit['height_field_verified']
        f=fixtures[identity];assert math.dist(f['xy'],fit['base_xy'])<1e-8
        assert f['height_m']==fit['support_height_m']
        f['photo_style_fit']=copy.deepcopy(fit);f['lamp_heads']=copy.deepcopy(fit['heads'])
        f['height_basis']=fit['height_basis'];styled.append(identity)
    world['summary']['photo_style_only_fixtures']=styled
    world['summary']['photo_refinement_is_field_measurement'] = False
    if registry.get('detail_region_overrides'):
        world['detail_region_overrides'] = copy.deepcopy(registry['detail_region_overrides'])
    return world
