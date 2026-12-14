"""Save a separate editable display-course version, retaining analytic obstacles."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--output',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
source=ROOT/a.source;sha=hashlib.sha256(source.read_bytes()).hexdigest();data=json.loads((ROOT/'data/processed/watercourse_scene.json').read_text())
assert hashlib.sha256((ROOT/data['source_path']).read_bytes()).hexdigest()==data['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source));day=bpy.data.scenes['조치원 · 낮'];night=bpy.data.scenes['조치원 · 밤 (임의 출력)']
sys.path.insert(0,str(ROOT/'scripts'))
from blender_watercourse import install_watercourse
install_watercourse(ROOT,[day,night])
bpy.context.window.scene=day;out=ROOT/a.output;out.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(out));assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
print('WATERCOURSE_DISPLAY_SAVED',len(data['skins']),'meshes',data['summary'],flush=True)
