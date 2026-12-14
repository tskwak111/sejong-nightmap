"""Install source-traceable, explicitly illustrative watercourse display skins."""
import json,hashlib
from pathlib import Path
import bpy

def install_watercourse(root,scenes):
 root=Path(root);path=root/'data/processed/watercourse_scene.json'
 if not path.exists():return None
 data=json.loads(path.read_text())
 assert hashlib.sha256((root/data['source_path']).read_bytes()).hexdigest()==data['source_sha256']
 assert not bpy.data.collections.get('12 OSM 하천 선형 — 폭·수위 미측량')
 col=bpy.data.collections.new('12 OSM 하천 선형 — 폭·수위 미측량')
 for scene in scenes:scene.collection.children.link(col)
 materials={}
 for kind,name,color,roughness in [('streambed','지도 하천 하상 — 재질 추정',(.23,.215,.17),.95),('water_strip','지도 하천 물 띠 — 현재 유량 미확인',(.035,.095,.10),.3)]:
  mat=bpy.data.materials.new(name);mat.use_nodes=True;mat.diffuse_color=(*color,1);bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=roughness;materials[kind]=mat
 for skin in data['skins']:
  mesh=bpy.data.meshes.new(skin['id']);mesh.from_pydata(skin['vertices'],[],skin['triangles']);mesh.update();mesh.materials.append(materials[skin['kind']]);ob=bpy.data.objects.new(skin['name']+' · '+skin['id'],mesh);col.objects.link(ob)
  for k in ('source_id','source_url','kind','area_m2'):ob[k]=skin[k]
  ob['source_sha256']=data['source_sha256'];ob['geometry_basis']='Mapped OSM centerline; illustrative width and terrain-following skin; not measured bank or current water level';ob['numeric_obstacle']=False
 note=bpy.data.texts.new('하천 선형 추가와 실제 측량의 구별');note.write(json.dumps({k:v for k,v in data.items() if k!='skins'},ensure_ascii=False,indent=2))
 for scene in scenes:scene['watercourse_display_summary_json']=json.dumps(data['summary'],ensure_ascii=False)
 return data['summary']
