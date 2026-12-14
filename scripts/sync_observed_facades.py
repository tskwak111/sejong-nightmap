"""Apply the saved daytime suppression policy to its night-only copies."""
import json
import bpy

def synchronize_observed_facades(day):
    observed=set()
    for ob in bpy.data.objects:
        if not ob.get('provenance'):continue
        identity=json.loads(ob['provenance']).get('official_id')
        if identity:observed.add(identity)
    prefixes=('推定 외관 ','미관측 외관 ')
    suppressed={ob.get('official_id') for ob in day.objects
                if ob.get('official_id') in observed and ob.name.startswith(prefixes) and ob.hide_render}
    changed=[]
    for ob in bpy.data.objects:
        if ob.name in day.objects:continue
        if ob.get('official_id') not in suppressed or not ob.name.startswith(prefixes):continue
        if not ob.hide_render or not ob.hide_viewport:changed.append(ob.name)
        ob.hide_render=True;ob.hide_viewport=True
        ob['visibility_basis']='Same saved suppression as daytime photo-referenced candidate; generic night duplicate must not cover the observed facade.'
    return {'policy':'Mirror existing daytime suppression only; no unreviewed facade or building body removed.','eligibleIds':sorted(suppressed),'changedObjects':changed}

def synchronize_observed_facade_geometry(day,night):
    """Share current reference surfaces when the daytime collection is excluded at night."""
    def enabled(scene):
        objects=set()
        def walk(layer):
            if layer.exclude or layer.collection.hide_render:return
            objects.update(o for o in layer.collection.objects if not o.hide_render)
            for child in layer.children:walk(child)
        walk(scene.view_layers[0].layer_collection)
        return objects
    day_objects=enabled(day)
    surfaces={o for o in day_objects if o.get('provenance') and json.loads(o['provenance']).get('official_id')}
    identities={json.loads(o['provenance'])['official_id'] for o in surfaces}
    def sign(o):return o.type=='FONT' and any(o.name.startswith('관측 간판 '+i) for i in identities)
    desired=surfaces|{o for o in day_objects if sign(o)}
    retired=[]
    for ob in list(night.objects):
        if ob.name in day.objects:continue
        observed=ob.get('provenance') and json.loads(ob['provenance']).get('official_id') in identities
        if not (observed or sign(ob)):continue
        if not ob.hide_render or not ob.hide_viewport:retired.append(ob.name)
        ob.hide_render=True;ob.hide_viewport=True
        ob['visibility_basis']='Current daytime photo-reference surface is shared with night; historical night-only copy retained but suppressed.'
    visible=enabled(night);linked=[]
    collection=None
    for ob in sorted(desired,key=lambda o:o.name):
        if ob in visible:continue
        if collection is None:
            name='사진 참고 외관 — 낮밤 동일 기하 공유'
            collection=bpy.data.collections.get(name)
            if collection is None:collection=bpy.data.collections.new(name)
            if collection.name not in night.collection.children:night.collection.children.link(collection)
        if ob.name not in collection.objects:collection.objects.link(ob);linked.append(ob.name)
    night.view_layers[0].update()
    assert desired<=enabled(night),'A current photo-reference surface remains excluded in the night view layer'
    return {'policy':'Share current visible daytime photo-reference surfaces/signs only; retain source geometry and suppress obsolete night-only copies. No light output or measured state inferred.','linkedObjects':linked,'suppressedHistoricalNightCopies':retired,'currentReferenceSurfaces':len(surfaces),'currentSigns':len(desired-surfaces),'candidateIds':sorted(identities)}
