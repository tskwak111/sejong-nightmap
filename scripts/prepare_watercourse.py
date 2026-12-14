"""Recover mapped watercourse centerlines omitted by the polygon-only importer.

Widths, streambed material and water strip are illustrative; not surveyed banks,
water levels or current flow. Source coordinates are never moved. Clip display
skins against mapped buildings, roads, crop parcels and existing water polygons.
"""
import json,math,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
from pyproj import Transformer
from shapely import constrained_delaunay_triangles,make_valid
from shapely.geometry import Polygon,LineString,box,mapping
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parents[1]
WORLD=json.loads((ROOT/'data/processed/world_scene.json').read_text());T=WORLD['terrain'];ox,oy=WORLD['origin_xy']
extent=box(T['x0'],T['y0']-(T['ny']-1)*T['step'],T['x0']+(T['nx']-1)*T['step'],T['y0'])
surface_offset=.065
def polys(g):
    if g.geom_type == 'Polygon':
        yield g
    elif hasattr(g, 'geoms'):
        for part in g.geoms:
            yield from polys(part)


def triangle_mesh(g):
    """Clip each parcel to the terrain's fixed 0→2 diagonal, retaining holes."""
    verts, faces, lookup = [], [], {}
    bx0, by0, bx1, by1 = g.bounds
    step = T['step']
    i0 = max(0, math.floor((bx0-T['x0'])/step))
    i1 = min(T['nx']-2, math.floor((bx1-T['x0'])/step))
    j0 = max(0, math.floor((T['y0']-by1)/step))
    j1 = min(T['ny']-2, math.floor((T['y0']-by0)/step))
    for j in range(j0, j1+1):
        for i in range(i0, i1+1):
            x, y = T['x0']+i*step, T['y0']-j*step
            p = [(x,y), (x,y-step), (x+step,y-step), (x+step,y)]
            zz = [T['values'][j][i], T['values'][j+1][i],
                  T['values'][j+1][i+1], T['values'][j][i+1]]
            for ids in [(0,1,2), (0,2,3)]:
                ground = Polygon([p[k] for k in ids])
                clipped = g.intersection(ground)
                if clipped.area < 1e-8:
                    continue
                for poly in polys(clipped):
                    for tri in constrained_delaunay_triangles(poly).geoms:
                        face = []
                        for xx, yy in list(tri.exterior.coords)[:3]:
                            # Barycentric elevation in the identical ground triangle.
                            x1,y1 = p[ids[0]]; x2,y2 = p[ids[1]]; x3,y3 = p[ids[2]]
                            den = (y2-y3)*(x1-x3)+(x3-x2)*(y1-y3)
                            a = ((y2-y3)*(xx-x3)+(x3-x2)*(yy-y3))/den
                            b = ((y3-y1)*(xx-x3)+(x1-x3)*(yy-y3))/den
                            z = a*zz[ids[0]]+b*zz[ids[1]]+(1-a-b)*zz[ids[2]]+surface_offset
                            key = (round(xx,6), round(yy,6), round(z,6))
                            if key not in lookup:
                                lookup[key] = len(verts); verts.append(key)
                            face.append(lookup[key])
                        # The input ring can be clockwise; use upward normals.
                        a,b,c = [verts[k] for k in face]
                        if (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]) < 0:
                            face.reverse()
                        faces.append(face)
    return verts, faces

raw=ROOT/'data/raw/sejong_terrain_context.osm';tree=ET.parse(raw).getroot();tm=Transformer.from_crs(4326,5186,always_xy=True)
nodes={n.get('id'):[x-y for x,y in zip(tm.transform(float(n.get('lon')),float(n.get('lat'))),(ox,oy))] for n in tree.findall('node')}
farms=json.loads((ROOT/'data/processed/farmland_scene.json').read_text())
exclusions=[make_valid(Polygon(b['points'])).buffer(.2) for b in WORLD['buildings']]
exclusions += [LineString(r['points']).buffer(r['width_m']/2+.15) for r in WORLD['roads']]
exclusions += [make_valid(Polygon(w['points'])) for w in WORLD['water']]
from shapely.geometry import shape
exclusions += [shape(f['display_boundary']) for f in farms['fields']]
mask=unary_union(exclusions);skins=[];sources=[];used_by_kind={}
# These named waterways traverse the model and include the source-photo river.
# Unknown unnamed drains are preserved in raw OSM without inventing their form.
for way in tree.findall('way'):
 tags={x.get('k'):x.get('v') for x in way.findall('tag')}
 if tags.get('name') not in ('내창천','송곡천') or tags.get('waterway') not in ('river','stream'):continue
 refs=[n.get('ref') for n in way.findall('nd')]
 line=LineString([nodes[n] for n in refs]).intersection(extent)
 if line.is_empty:continue
 bed_width=6.0 if tags['waterway']=='river' else 3.0
 source={'id':way.get('id'),'tags':tags,'centerline':mapping(line),'centerline_length_m':line.length,'source_url':'https://www.openstreetmap.org/way/'+way.get('id'),'display_bed_width_m':bed_width,'display_water_width_m':min(1.2,bed_width/3),'width_basis':'illustrative display width; no OSM width tag or bank survey','current_flow_verified':False}
 sources.append(source)
 for kind,width,zoffset in [('streambed',bed_width,.065),('water_strip',source['display_water_width_m'],.075)]:
  surface_offset=zoffset
  poly=make_valid(line.buffer(width/2,cap_style=2,join_style=2)).intersection(extent).difference(mask)
  if kind in used_by_kind:poly=poly.difference(used_by_kind[kind])
  if poly.area<1:continue
  used_by_kind[kind]=unary_union([used_by_kind[kind],poly]) if kind in used_by_kind else poly
  vertices,faces=triangle_mesh(poly)
  assert all(Polygon([vertices[k][:2] for k in face]).area>1e-10 for face in faces)
  assert poly.intersection(mask).area<1e-5
  skins.append({'id':way.get('id')+'-'+kind,'source_id':way.get('id'),'name':tags['name'],'kind':kind,'vertices':vertices,'triangles':faces,'display_boundary':mapping(poly),'area_m2':poly.area,'source_url':source['source_url']})
assert len(sources)==5
from shapely.geometry import shape
for i,a in enumerate(skins):
 for b in skins[i+1:]:
  if a['kind']==b['kind']:assert shape(a['display_boundary']).intersection(shape(b['display_boundary'])).area<1e-6
out={'source_path':str(raw.relative_to(ROOT)),'source_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'origin_xy':WORLD['origin_xy'],'crs':'EPSG:5186 local metres','sources':sources,'skins':skins,'summary':{'mapped_centerline_records':len(sources),'mapped_centerline_length_m':sum(s['centerline_length_m'] for s in sources),'display_triangles':sum(len(s['triangles']) for s in skins),'current_water_extent_verified':False,'numeric_obstacles_changed':False},'limits':['Mapped OSM course only; width/banks/water strip are illustrative and not photographically verified along the full course.','Skins follow unchanged filtered30m DSM; no surveyed water level, channel depth, hydraulic flow or excavation.','Road/building/crop display surfaces take priority; road gaps are not proof that the watercourse physically stops.']}
path=ROOT/'data/processed/watercourse_scene.json';path.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')));print(json.dumps(out['summary']))
