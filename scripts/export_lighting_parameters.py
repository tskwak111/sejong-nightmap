"""Export the saved, editable Blender light parameters without changing the model.

This is a snapshot for subsequent control UI work, not live telemetry or a
dashboard API. Radiant power is deliberately separate from electrical W/lumens.
"""
import argparse
import json
import math
import sys
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
status=json.loads((ROOT/'overnight_status.json').read_text())
p=argparse.ArgumentParser();p.add_argument('--source-blend');p.add_argument('--world-scene',default='data/processed/world_scene.json');p.add_argument('--output',default='data/processed/lighting_parameter_snapshot.json');opt=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
source_blend=opt.source_blend or status['world_file']
bpy.ops.wm.open_mainfile(filepath=str(ROOT/source_blend))
world=json.loads((ROOT/opt.world_scene).read_text())
fixtures={f['id']:f for f in world['fixtures']}
buildings={b['official_id']:b for b in world['buildings']}
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text())
collection=bpy.data.collections['06 야간 가상 광원 — 실측 조도 아님']
records=[]
for ob in sorted(collection.objects,key=lambda ob:ob.name):
    lamp=ob.data
    assert ob.type=='LIGHT' and lamp.type=='SPOT'
    a1=ob.get('source_building_candidate')
    if a1:
        spec=next(s for s in profiles if s['official_id']==a1 and s.get('sign_lights'))
        index=int(ob.name.rsplit(' ',1)[-1])-1
        fixture=spec['sign_lights'][index]
        ground=buildings[a1]['ground_z']+spec.get('ground_offset_m',0)
        identity=f'{a1}/sign-light-{index+1}'
        support_id=None
        support_height=None
        head_height=fixture['z']
        height_basis='conditional_photo_estimate_not_field_survey'
        photo_source=spec.get('dimension_fit',{}).get('source')
    else:
        support_id=ob.get('source_support_id') or ob.name.removesuffix(' 가정 광원')
        fixture=fixtures[support_id]
        head_index=int(ob.get('source_head_index',1))
        ground=fixture['ground_z'];identity=support_id+'/modeled-head-'+str(head_index)
        utility=fixture.get('installation_type')=='한전주' or fixture['kind']=='utility_pole'
        modeled_height=fixture.get('height_m',8.0 if utility else 6.0)
        support_height=None if fixture.get('installation_type')=='건축물' else modeled_height
        head_height=6.0 if utility else modeled_height
        height_basis='unverified_builder_default_head_height'
        if fixture.get('lamp_heads'):
            head=next(h for h in fixture['lamp_heads'] if h['index']==head_index)
            head_height=head['center_height_m'];height_basis=fixture['height_basis']
        photo_source=next((r.get('local_image') for r in fixture.get('source_records',[]) if r.get('local_image')),None)
    records.append(dict(id=identity,blender_object=ob.name,blender_light_data=lamp.name,
        source_support_id=support_id,source_building_candidate=a1,
        world_position_m=list(ob.location),render_origin_height_above_model_ground_m=ob.location.z-ground,
        model_support_top_height_m=support_height,model_head_center_height_m=head_height,
        height_basis=height_basis,height_field_verified=False,photo_source=photo_source,
        observed_on=None,observed_on_recorded_at=None,simulation_enabled=lamp.energy>0,
        render_radiant_power_w=lamp.energy,electrical_input_w=None,luminous_flux_lm=None,
        ies_file=None,beam_angle_deg=math.degrees(lamp.spot_size),beam_blend=lamp.spot_blend,
        color_linear_rgb=list(lamp.color),aim_euler_rad=list(ob.rotation_euler),
        physical_head_count_verified=False,point_is_modeled_light_origin=True,
        photo_geometry_fit=fixture.get('photo_geometry_fit') if support_id else None))

# Native Blender power accepts fractional values. Restore all values; do not
# save this temporary check as an assumed field state or a new model baseline.
checked=[]
for ob in [collection.objects[0],next(ob for ob in collection.objects if ob.get('source_building_candidate'))]:
    old=ob.data.energy
    try:
        ob.data.energy=0;assert ob.data.energy==0
        ob.data.energy=old*.1234;assert abs(ob.data.energy-old*.1234)<.00001
        checked.append(ob.name)
    finally:ob.data.energy=old
expected_supports={f['id']+'/modeled-head-'+str(h['index']) for f in fixtures.values() if f['kind']!='utility_pole' for h in (f.get('lamp_heads') or [{'index':1}])}
assert len({r['id'] for r in records})==len(records)
assert {r['id'] for r in records if r['source_support_id']}==expected_supports
snapshot=dict(source_blend=source_blend,kind='model_parameter_snapshot_not_live_api',
    radiant_power_is_not_electrical_power=True,absolute_photometric_calibration=False,
    dashboard_implemented=False,physical_device_connection=False,
    native_fractional_power_edit_checked=checked,
    emissive_mesh_on_off_coupling_implemented=False,
    scene_display_settings={s.name:dict(exposure=s.view_settings.exposure,view_transform=s.view_settings.view_transform)
                            for s in bpy.data.scenes},
    luminaires=records)
path=ROOT/opt.output
path.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n')
print('EXPORTED_EDITABLE_LIGHT_PARAMETERS',len(records),'conditional_heights',sum(r['height_basis'].startswith('conditional') for r in records),
      'unknown_field_heights',sum(not r['height_field_verified'] for r in records),flush=True)
