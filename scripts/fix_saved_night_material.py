"""Bring the saved editable night scene into parity with its preview lighting."""
import bpy,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/resume_20261028';night=bpy.data.scenes['조치원 · 밤 (임의 출력)'];day=bpy.data.scenes['조치원 · 낮'];name='야간 시설 — 공유 도형과 별도 발광';original=bpy.data.collections['05 공개 보안등 및 관측 시설 — 높이 출력 추정'];bulb=bpy.data.materials['임의 조명 발광부']
assert abs(bulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value-.2)<.001
if name not in bpy.data.collections:
 col=bpy.data.collections.new(name);night.collection.children.link(col);m=bulb.copy();m.name='야간 등기구 발광부 — 임의 밝기';m.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=8
 for ob in original.objects:
  copy=ob.copy();col.objects.link(copy)
  for slot in copy.material_slots:
   if slot.material==bulb:slot.link='OBJECT';slot.material=m
 night.view_layers[0].layer_collection.children[original.name].exclude=True
night.camera=bpy.data.objects['돌마루4길 보행 시점'];bpy.context.window.scene=day;bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'jochiwon_world.blend'))
report={'saved_night_fixture_emission_before':.2,'saved_night_fixture_emission_after':8,'day_fixture_emission_unchanged':.2,'geometry_shared':True,'original_day_fixture_layer_excluded_at_night':True,'night_default_camera':'돌마루4길 보행 시점','source_positions_and_light_energy_unchanged':True,'not_measured_brightness':True};(OUT/'night_material_fix.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print('NIGHT_MATERIAL_FIXED',report,flush=True)
