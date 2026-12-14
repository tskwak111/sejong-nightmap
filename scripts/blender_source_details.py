"""Install small directly inspected details, preserving conditional source scale."""
import json
import math
import bpy
from mathutils import Vector


def install_source_details(root, scenes):
    payload=json.loads((root/'data/processed/photo_surface_details.json').read_text())
    name='13 사진 참고 간판 받침과 표면 — 깊이 미측량'
    old=bpy.data.collections.get(name)
    if old:
        for ob in list(old.objects):bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.collections.remove(old)
    collection=bpy.data.collections.new(name)
    for scene in scenes:scene.collection.children.link(collection)
    world=json.loads((root/'data/processed/world_scene.json').read_text())
    bmap={b['official_id']:b for b in world['buildings']}
    profiles=json.loads((root/'data/processed/facade_overrides.json').read_text())
    material=bpy.data.materials.new('사진 참고 석재 간판 받침');material.use_nodes=True
    bs=material.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(.37,.31,.29,1)
    bs.inputs['Roughness'].default_value=.8
    for spec in payload['source_details']:
        building=bmap[spec['official_id_candidate']]
        profile=next(s for s in profiles if s['official_id']==spec['official_id_candidate'] and s['edge']==spec['edge'])
        ground=building['ground_z']+profile.get('ground_offset_m',0)
        p,q=[Vector(building['points'][i]) for i in spec['edge']]
        t=(q-p).normalized();n=Vector((t.y,-t.x));vertices=[]
        for out in (spec['back_outset_m'],spec['front_outset_m']):
            for u,z in spec['wall_polygon_u_z_m']:
                c=p+t*u+n*out;vertices.append((c.x,c.y,ground+z))
        ring=list(range(4));points=spec['wall_polygon_u_z_m']
        signed_area=sum(points[i][0]*points[(i+1)%4][1]-points[(i+1)%4][0]*points[i][1] for i in range(4))
        if signed_area<0:ring.reverse()
        faces=[tuple(reversed(ring)),tuple(i+4 for i in ring)]
        for i,j in zip(ring,ring[1:]+ring[:1]):faces.append((i,j,j+4,i+4))
        mesh=bpy.data.meshes.new(spec['id']);mesh.from_pydata(vertices,[],faces);mesh.materials.append(material);mesh.update()
        ob=bpy.data.objects.new('사진 참고 간판 받침 '+spec['id'],mesh);collection.objects.link(ob)
        ob['provenance']=json.dumps(spec,ensure_ascii=False)
        ob['display_ground_offset_m']=profile.get('ground_offset_m',0)
        modifier=ob.modifiers.new('시각 표현용 모서리','BEVEL');modifier.width=.002;modifier.segments=2

    appearance=payload['material_reference'];a1=appearance['official_id_candidate']
    objects=[ob for ob in bpy.data.collections['03 창문 외장 추정 — 거리뷰 미검증 부분 포함'].objects
             if ob.name.startswith('관측 전면 ') and ob.get('official_id')==a1]
    changed=[]
    for ob in objects:
        for material in ob.data.materials:
            nodes=material.node_tree.nodes;links=material.node_tree.links
            brick=next((v for v in nodes if v.type=='TEX_BRICK'),None)
            bs=nodes.get('Principled BSDF')
            if brick:
                for socket,color in zip(('Color1','Color2','Mortar'),appearance['stone_colors']):brick.inputs[socket].default_value=color
                # World coordinates keep visual grain size stable as the camera moves.
                geom=next(v for v in nodes if v.type=='NEW_GEOMETRY')
                noise=nodes.get('사진 참고 석재 미세결') or nodes.new('ShaderNodeTexNoise');noise.name='사진 참고 석재 미세결'
                noise.inputs['Scale'].default_value=appearance['stone_grain_scale'];noise.inputs['Detail'].default_value=2
                links.new(geom.outputs['Position'],noise.inputs['Vector'])
                ramp=nodes.get('사진 참고 석재 명암') or nodes.new('ShaderNodeValToRGB');ramp.name='사진 참고 석재 명암'
                ramp.color_ramp.elements[0].color=(.60,.60,.60,1);ramp.color_ramp.elements[1].color=(1,1,1,1)
                mix=nodes.get('사진 참고 석재 결 합성') or nodes.new('ShaderNodeMixRGB');mix.name='사진 참고 석재 결 합성';mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.65
                links.new(noise.outputs['Fac'],ramp.inputs[0]);links.new(brick.outputs['Color'],mix.inputs[1]);links.new(ramp.outputs['Color'],mix.inputs[2]);links.new(mix.outputs[0],bs.inputs['Base Color'])
                bump=nodes.get('사진 참고 석재 미세 요철') or nodes.new('ShaderNodeBump');bump.name='사진 참고 석재 미세 요철'
                bump.inputs['Strength'].default_value=.2;bump.inputs['Distance'].default_value=.0004
                previous=next((link.from_socket for link in bs.inputs['Normal'].links),None)
                if previous and previous.node!=bump:links.new(previous,bump.inputs['Normal'])
                links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],bs.inputs['Normal'])
                changed.append(material.name)
            elif material.name.startswith('관측 유리'):
                bs.inputs['Base Color'].default_value=appearance['glass_color'];bs.inputs['Roughness'].default_value=.16
                changed.append(material.name)
            material['appearance_reference']=json.dumps(appearance,ensure_ascii=False)
    frames=bpy.data.collections.get('12 사진 참고 창틀 입체화 — 깊이 미측량')
    if frames:
        for ob in frames.objects:
            if ob.get('official_id_candidate')==a1:
                for material in ob.data.materials:
                    material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=appearance['frame_color']
                    material['appearance_reference']=json.dumps(appearance,ensure_ascii=False)
    summary=dict(observed_sign_brackets=len(payload['source_details']),shader_materials_changed=changed,
                 dimensions_field_measured=False,canonical_identity_promoted=False,
                 source='data/processed/photo_surface_details.json')
    for scene in scenes:scene['photo_surface_detail_json']=json.dumps(summary,ensure_ascii=False)
    return summary
