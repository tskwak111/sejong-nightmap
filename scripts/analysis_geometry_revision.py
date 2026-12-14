"""Identify the exported numerical geometry, including bounded analysis domains."""
import hashlib
import json

GEOMETRY_KEYS=('id','center','size','step','nx','ny','points','normals','cells','routeSamples','visibility')

def analysis_geometry_revision(source_bytes,exporter_bytes,regions):
    digest=hashlib.sha256(b'nightmap-analysis-geometry-v2\0')
    digest.update(hashlib.sha256(source_bytes).digest())
    digest.update(hashlib.sha256(exporter_bytes).digest())
    for region in sorted(regions,key=lambda row:row['id']):
        geometry={key:region.get(key) for key in GEOMETRY_KEYS}
        geometry['mode']=region.get('mode','3d')
        # Mask columns refer to this exact order of emitter identities/positions.
        geometry['lightColumns']=[{'id':light['id'],'position':light['position']} for light in region['lights']]
        digest.update(json.dumps(geometry,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    return digest.hexdigest()[:20]
