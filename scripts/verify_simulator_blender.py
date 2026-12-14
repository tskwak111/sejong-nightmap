"""Focused saved-file parity checks; never saves modified test state."""
import json,math
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'output/lighting_controls_20261029';snapshot=json.loads((ROOT/'data/processed/lighting_parameter_snapshot.json').read_text())
reports=[]
for name in ['baseline','one-off','virtual']:
    bpy.ops.wm.open_mainfile(filepath=str(folder/f'nightmap-{name}.blend'))
    night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];bpy.context.window.scene=night;bpy.context.view_layer.update()
    scenario=json.loads((folder/f'dashboard-{name if name!="one-off" else "one-off"}.json').read_text());controls={r['id']:r for r in scenario['lights']};changed=[]
    for row in snapshot['luminaires']:
        identity=row['id'];ob=bpy.data.objects[row['blender_object']];c=controls.get(identity)
        expected=row['render_radiant_power_w']*(c['powerPercent']/100 if c and c['enabled'] else 0 if c else 1)
        assert abs(ob.data.energy-expected)<1e-4,(name,identity,ob.data.energy,expected)
        assert (ob.location-Vector(row['world_position_m'])).length<1e-5,(name,identity,'position changed')
        if c:
            a=math.radians(c['azimuth']);t=math.radians(c['tilt']);expected_axis=Vector((math.sin(a)*math.sin(t),math.cos(a)*math.sin(t),-math.cos(t)))
            assert (ob.rotation_euler.to_quaternion()@Vector((0,0,-1))-expected_axis).length<1e-5
            assert abs(math.degrees(ob.data.spot_size)-c['beam'])<1e-4
        mat=bpy.data.materials['나이트맵 발광 연동 '+identity];driver=mat.node_tree.animation_data.drivers[0].driver;assert driver.is_valid
        strength=mat.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value
        assert abs(strength-8*ob.data.energy/row['render_radiant_power_w'])<1e-4
        if expected==0:changed.append(identity)
    sample=snapshot['luminaires'][0];ob=bpy.data.objects[sample['blender_object']];old=ob.data.energy;mat=bpy.data.materials['나이트맵 발광 연동 '+sample['id']];socket=mat.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for power in [0,37.875]:
        ob.data.energy=power;bpy.context.view_layer.update();assert abs(socket.default_value-8*power/sample['render_radiant_power_w'])<1e-5
    ob.data.energy=old
    reports.append(dict(file=name,existingSourcesChecked=335,sourcePositionsPreserved=True,nativeFractionalAndOffEmissionDriver=True,off=changed,fixedExposure=night.view_settings.exposure))
(folder/'blender-parity.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
print('BLENDER_SCENARIO_PARITY_PASSED',json.dumps(reports,ensure_ascii=False),flush=True)
