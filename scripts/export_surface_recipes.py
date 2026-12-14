"""Preserve native procedural recipes; no photographs or measured-joint claim."""
import argparse,bpy,json,hashlib,sys,re
from pathlib import Path
R=Path(__file__).resolve().parents[1]

def write_surface_recipes(source,output,geometry_revision):
 source=Path(source);source=source if source.is_absolute() else R/source
 output=Path(output);output=output if output.is_absolute() else R/output
 # A staged native file may contain a newly reviewed wall before its profile
 # registry is published. Bind recipes to that file's embedded source profiles.
 ids={json.loads(ob['provenance']).get('official_id') for ob in bpy.data.objects if ob.get('provenance')};recipes={}
 for m in bpy.data.materials:
  if not m.name.startswith('관측 벽돌 참고 ') or not m.use_nodes:continue
  match=re.search(r'\d{28}',m.name)
  if not match or match[0] not in ids:continue
  brick=next((n for n in m.node_tree.nodes if n.type=='TEX_BRICK'),None)
  if not brick:continue
  axis=next((list(n.inputs[1].default_value[:2]) for n in m.node_tree.nodes if n.type=='VECT_MATH' and n.operation=='DOT_PRODUCT'),[1,0]);scale=float(brick.inputs['Scale'].default_value)
  row={'buildingId':match[0],'kind':'source_procedural_brick_shader','worldXYAxis':axis,'widthM':float(brick.inputs['Brick Width'].default_value)/scale,'rowHeightM':float(brick.inputs['Row Height'].default_value)/scale,'mortarM':float(brick.inputs['Mortar Size'].default_value)/scale,'offsetFraction':float(brick.offset),'offsetFrequency':int(brick.offset_frequency),'color1Linear':list(brick.inputs['Color1'].default_value[:3]),'color2Linear':list(brick.inputs['Color2'].default_value[:3]),'mortarLinear':list(brick.inputs['Mortar'].default_value[:3]),'dimensionsFieldMeasured':False,'individualBrickLayoutObserved':False}
  assert row['widthM']>0 and row['rowHeightM']>0 and len(axis)==2
  recipes['WEB '+m.name]=row
 out={'version':1,'sourceBlend':str(source.relative_to(R)),'sourceSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'geometryRevision':geometry_revision,'kind':'Display-only native procedural facade recipe; observed material category, assumed joints/colors/dimensions; no photo texture or extra light output','recipes':recipes,'fieldCalibrated':False,'numericLightingChanged':False}
 output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');return out

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--output',required=True);p.add_argument('--data-dir',default='simulator/data');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);source=(R/a.source).resolve()
 manifest=json.load(open(R/a.data_dir/'manifest.json'))
 assert (R/manifest['sourceBlend']).resolve()==source,'Export numerical data for this source first, then choose its --data-dir.'
 assert manifest['surfaceDetail']['sourceSha256']==hashlib.sha256(source.read_bytes()).hexdigest(),'Source changed since numerical export; export again before binding materials.'
 revision=manifest['geometryRevision'];bpy.ops.wm.open_mainfile(filepath=str(source))
 out=write_surface_recipes(source,a.output,revision);print('EXPORTED_NATIVE_SURFACE_RECIPES',len(out['recipes']),'UNIQUE_BUILDINGS',len({r['buildingId'] for r in out['recipes'].values()}))
