"""Install editable official FarmMap skins into an existing or newly built world."""
import json
import math
from pathlib import Path

import bmesh
import bpy


def install_farmland(root, scenes):
    path = Path(root) / 'data/processed/farmland_scene.json'
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    # Match the terrain triangles used by the clipped parcel skins, without
    # moving original DSM vertices or changing its elevation source.
    terrain = bpy.data.objects.get('Copernicus DSM 필터링 지형')
    if terrain and any(len(p.vertices) == 4 for p in terrain.data.polygons):
        bm = bmesh.new(); bm.from_mesh(terrain.data)
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method='FIXED')
        bm.to_mesh(terrain.data); bm.free(); terrain.data.update()
        terrain['triangulation_basis'] = 'Fixed loop0→2 diagonal matching FarmMap terrain-conforming skins; vertices unchanged'
    collection = bpy.data.collections.new('10 공식 팜맵 농경지 — 필지별 촬영연도 보존')
    for scene in scenes:
        scene.collection.children.link(collection)
    colors = {'01':(.31,.285,.15), '02':(.19,.125,.065),
              '03':(.23,.245,.11), '04':(.28,.26,.20)}
    mats = {}
    for code,color in colors.items():
        cls = {'01':'논','02':'밭','03':'과수','04':'시설'}[code]
        mat = bpy.data.materials.new('공식 분류 '+cls+' — 계절·작물·고랑 모양 추정')
        mat.use_nodes = True; mat.diffuse_color = (*color,1)
        nodes=mat.node_tree.nodes; links=mat.node_tree.links
        bs=nodes.get('Principled BSDF'); bs.inputs['Roughness'].default_value=.96
        bs.inputs['Base Color'].default_value=(*color,1)
        coords=nodes.new('ShaderNodeTexCoord')
        mapping=nodes.new('ShaderNodeMapping'); links.new(coords.outputs['Generated'],mapping.inputs['Vector'])
        # Generated coordinates vary per parcel; this is a visual row convention,
        # not evidence of crop orientation or measured agricultural rows.
        noise=nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=28
        links.new(mapping.outputs['Vector'],noise.inputs['Vector'])
        ramp=nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color=(*(v*.70 for v in color),1)
        ramp.color_ramp.elements[1].color=(*(min(v*1.35,1) for v in color),1)
        links.new(noise.outputs['Fac'],ramp.inputs[0]); links.new(ramp.outputs['Color'],bs.inputs['Base Color'])
        bump=nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.27
        bump.inputs['Distance'].default_value=.035
        if code=='02':
            wave=nodes.new('ShaderNodeTexWave');wave.wave_type='BANDS';wave.bands_direction='X'
            wave.inputs['Scale'].default_value=35;wave.inputs['Distortion'].default_value=.8
            links.new(mapping.outputs['Vector'],wave.inputs['Vector']);links.new(wave.outputs['Fac'],bump.inputs['Height'])
        else:
            links.new(noise.outputs['Fac'],bump.inputs['Height'])
        links.new(bump.outputs['Normal'],bs.inputs['Normal'])
        mats[code]=mat
    for f in data['fields']:
        mesh=bpy.data.meshes.new('팜맵 '+f['id'])
        mesh.from_pydata(f['vertices'],[],f['triangles']);mesh.update()
        mesh.materials.append(mats[f['class_code']])
        ob=bpy.data.objects.new(f['class_name']+' · '+f['id'],mesh);collection.objects.link(ob)
        for k in ['id','uid','class_code','class_name','display_area_m2',
                  'suppressed_building_overlap_m2','core_area_m2','classification_basis','height_basis','appearance_basis']:
            ob[k]=f[k]
        ob['source_properties_json']=json.dumps(f['source_properties'],ensure_ascii=False)
        ob['source_url']=data['provenance']['url']
        ob['source_sha256']=data['provenance']['source_files'][next(k for k in data['provenance']['source_files'] if k.endswith('.shp'))]
    if data.get('water'):
        # Replace the coarse10m blue landcover stair steps with the actual
        # mapped polygon outline. The source elevation remains unchanged.
        if terrain:
            for p in terrain.data.polygons:
                if p.material_index==4:p.material_index=0
        waters=bpy.data.collections.new('11 OSM 실제 수면 경계 — 수위 미측량')
        for scene in scenes:scene.collection.children.link(waters)
        mat=bpy.data.materials.get('OSM 수면')
        for w in data['water']:
            mesh=bpy.data.meshes.new('수면 '+w['id']);mesh.from_pydata(w['vertices'],[],w['triangles']);mesh.update()
            if mat:mesh.materials.append(mat)
            ob=bpy.data.objects.new('OSM 수면 · '+w['id'],mesh);waters.objects.link(ob)
            for key in ['id','source_url','display_area_m2','boundary_basis','elevation_basis']:ob[key]=w[key]
    # Suppress procedural forest instances where the more detailed official
    # source maps non-orchard cultivated land. Do not replace them with invented
    # individual crops or orchard trees.
    removed=[]
    cultivated=[f for f in data['fields'] if f['class_code'] in ('01','02','04')]
    # Blender BVH avoids a Shapely dependency in Blender's separate Python.
    from mathutils.bvhtree import BVHTree
    vertices=[];faces=[]
    for f in cultivated:
        start=len(vertices);vertices.extend(f['vertices'])
        faces.extend(tuple(start+i for i in tri) for tri in f['triangles'])
    bvh=BVHTree.FromPolygons(vertices,faces,all_triangles=True) if vertices else None
    plants=bpy.data.collections.get('07 OSM 녹지 내 추정 수목')
    if plants and bvh:
        for ob in list(plants.objects):
            hit=bvh.ray_cast((ob.location.x,ob.location.y,1000),(0,0,-1))
            if hit[0] is not None:
                removed.append(ob.name);bpy.data.objects.remove(ob,do_unlink=True)
    summary=dict(data['summary'],suppressed_procedural_trees_on_official_fields=len(removed),
                 modeled_irrigation_channels=0,photo_verified_bund_heights=0)
    for scene in scenes:
        scene['farmland_summary_json']=json.dumps(summary,ensure_ascii=False)
    note=bpy.data.texts.new('농경지 실제 경계와 미관측 부분')
    note.write(json.dumps(dict(provenance=data['provenance'],summary=summary,
                             suppressed_procedural_tree_names=removed),ensure_ascii=False,indent=2))
    print('FARMLAND_INSTALLED',summary,flush=True)
    return summary
