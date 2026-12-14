"""Bounded wall motifs from locally inspected NAVER originals, not full phototextures."""
import copy
import json
import math
import shutil
from pathlib import Path

from shapely.geometry import Point, Polygon
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/evening_20261028'
OUT.mkdir(exist_ok=True)
target = ROOT / 'data/processed/facade_overrides.json'
backup = OUT / 'facade_overrides_before_evening.json'
if not backup.exists():
    shutil.copyfile(target, backup)
profiles = json.loads(target.read_text())
world = json.loads((ROOT / 'data/processed/world_scene.json').read_text())
buildings = {b['official_id']: b for b in world['buildings']}
records = {r['id']: r for r in json.loads((ROOT / 'data/processed/streetview_observations.json').read_text())['facades']}
manifest = json.loads((ROOT / 'data/raw/aside/overnight/source_manifest.json').read_text())
files = {r['source_relative']: r['local_file'] for r in manifest['files']}


def panel(lo, hi, material='color', **kw):
    return dict(z0=lo, z1=hi, material=material, **kw)


def window(x, z, width, height, **kw):
    return dict(x_fraction=x, z=z, width_fraction=width, height=height, **kw)


def sign(text, x, z, width, height, **kw):
    return dict(text=text, x_fraction=x, z=z, width_fraction=width, height=height, **kw)


specs = []
for record_id, a1, edge, name, cap, images in [
    ('HI-B-karadium-346-17', '2012225494813462725900000000', [4, 5], '카라디움 · 섭골골목길6 후보 하부벽', 11.4,
     ['identified/hongik-karadium-pole-followup-0150/facade-original.png', 'identified/hongik-karadium-pole-followup-0150/map-original.png', 'identified/hongik-karadium-20261028/naver-place-map.png']),
    ('HI-B-51-super', '1995225550463470113800000000', [5, 0], '수정슈퍼 · 토골고개길51 나동 후보벽', 6.2,
     ['identified/hongik/super_front_original.png', 'identified/hongik/map_address51.png', 'identified/hongik/address_search_51.png']),
]:
    record = copy.deepcopy(records[record_id])
    assert not record.get('mapping_hold'), 'Do not silently override source holds'
    b = buildings[a1]
    cap = min(cap, b['display_height_m'])
    a, c = [b['points'][i] for i in edge]
    width = math.dist(a, c)
    t = [(c[i] - a[i]) / width for i in (0, 1)]
    n = [t[1], -t[0]]
    center = [(a[i] + c[i]) / 2 for i in (0, 1)]
    local_images = [files[ref] for ref in images]
    spec = dict(
        official_id=a1, name=name, edge=edge, photo_record=record,
        candidate_status_preserved=True, identity_status='manual_candidate_wall_alignment_only',
        integration_round='evening_20261028', observed_z_max_m=cap,
        photo_redistribution_rights='NAVER reuse rights not established; geometry/material motifs only, no whole-photo texture.',
        dimension_basis='Visible motifs and dimensions visually estimated. Existing '+b['height_basis']+' body height retained; no survey/legal identity claim.',
        local_mapping_review=dict(
            decision='usable_candidate_observed_wall', independent_review=False,
            method='Codex directly inspected source pixels, address map and corresponding official footprint road side.',
            source_images=local_images,
            selected_edge=edge, normal_deg=math.degrees(math.atan2(n[0], n[1])) % 360,
            caveat='Candidate building and selected wall only. Source canonical/candidate IDs unchanged; not a new independent field observation.',
        ),
        panels=[], windows=[], signs=[], frame_color=[.73,.73,.69],
        glass_color=[.055,.13,.15], base_color_estimate=[.43,.38,.32],
        unobserved_scope='Hidden walls, interior, rear roof and exact dimensions remain provisional.',
    )
    if record_id == 'HI-B-karadium-346-17':
        assert 6 < width < 7
        spec.update(
            panels=[panel(0, 3.0, color=[.045,.04,.04]), panel(3.0, cap, 'light_brick'),
                    panel(3.0, cap, color=[.22,.21,.20], x_fraction=.52, width_fraction=.52)],
            ground_opening=dict(u0=.18, u1=.89, height_m=2.65, depth_m=4.0,
                                basis='Photographed open piloti; opening dimensions/depth estimated, rear exit and residential entry unobserved.'),
            windows=[window(.52, zz, .38, .58, divisions=2) for zz in (4.7, 7.45, 10.15)],
            signs=[sign('카 라 디 움', .52, 2.96, .64, .38, font_size=.30, background=False, text_color=[.53,.39,.13])],
            night_preview=True,
            unobserved_scope='Only central south candidate frontage up to11.4m. Right recessed wall and left adjacent building excluded. Visible gable/roof geometry not reconstructed; original provisional roof and official12.6m max body height retained. Piloti interior depth is assumed.',
        )
        # Clip cladding to leave the photographed parking opening genuinely open.
        part = spec['panels'][0]
        spec['panels'] = [panel(0, 2.65, color=part['color'], x_fraction=.09, width_fraction=.18),
                          panel(0, 2.65, color=part['color'], x_fraction=.945, width_fraction=.11),
                          panel(2.65, 3.0, color=part['color'])] + spec['panels'][1:]
    else:
        assert 4 < width < 5
        spec.update(
            panels=[panel(0, cap, 'mixed_brick', brick_colors=[[.29,.13,.09,1],[.17,.09,.07,1],[.62,.59,.53,1]]),
                    panel(5.6, cap, color=[.79,.78,.71]),
                    panel(.45, .88, color=[.035,.18,.055], x_fraction=.50, width_fraction=.82)],
            windows=[window(.52, 1.58, .79, 2.15, divisions=4), window(.50, 4.5, .69, 1.35, divisions=4)],
            signs=[sign('수정슈퍼', .53, .76, .54, .22, font_size=.18, background=False),
                   sign('51', .055, 2.42, .10, .24, font_size=.16, background=True, background_color=[.03,.055,.19])],
            awnings=[dict(x_fraction=.50, z=3.20, width_fraction=1.04, depth_m=.85,
                          drop_m=.55, color=[.20,.29,.21], shape='curved')],
            unobserved_scope='East short wall of the small na-dong is a tentative photo/map association. Other same-parcel building excluded. A16 missing;6.2m is official2floors times3.1m estimate. Awning depth/curvature and shop divisions estimated; rear and roof top unseen.',
        )

    terrain = world['terrain']
    def height(x, y):
        xx=max(0,min(terrain['nx']-1.0001,(x-terrain['x0'])/terrain['step']))
        yy=max(0,min(terrain['ny']-1.0001,(terrain['y0']-y)/terrain['step']))
        i,j=int(xx),int(yy); fx,fy=xx-i,yy-j; g=terrain['values']
        return g[j][i]*(1-fx)*(1-fy)+g[j][i+1]*fx*(1-fy)+g[j+1][i]*(1-fx)*fy+g[j+1][i+1]*fx*fy
    offset=round(min(1.5,max(0,max(height(center[0]+n[0]*d,center[1]+n[1]*d)-b['ground_z']+.15 for d in (.25,1,2)))),2)
    spec.update(ground_offset_m=offset, ground_offset_basis='Provisional DSM road-clearance display estimate; original centroid DSM/height retained, not surveyed.')
    camera_height=b['ground_z']+offset+b['display_height_m']*.52
    distance=next((d for d in (3,2,1,.6) if not any(Polygon(v['points']).covers(Point(center[0]+n[0]*d,center[1]+n[1]*d)) and v['ground_z']<camera_height<v['ground_z']+v['display_height_m'] for v in world['buildings'])),.6)
    spec.update(camera_center=center, camera_distance=distance, camera_tangent_offset=0,
                camera_z=b['display_height_m']*.52, camera_target_z=b['display_height_m']*.52,
                camera_scale=max(b['display_height_m']*1.9,width*1.35))
    specs.append(spec)

# New source collected in this resumed evening pass, with address/map pixels
# directly inspected locally. Keep the source's null canonical identity.
source_rel='proposals/seop83-new-20261028/manual-wall-candidate.v1.json'
record=json.loads((ROOT/files[source_rel]).read_text())
b=buildings[record['GIS_A1_candidate']]
transform=Transformer.from_crs(4326,5186,always_xy=True)
coords=[[v-o for v,o in zip(transform.transform(*p),world['origin_xy'])] for p in record['selected_edge_WGS84']]
edges=[(i,j) for ring in b['rings'] for i,j in zip(ring,ring[1:]+ring[:1])]
def error(edge):
    p,q=[b['points'][i] for i in edge]
    return min(math.dist(p,coords[0])+math.dist(q,coords[1]), math.dist(p,coords[1])+math.dist(q,coords[0]))
edge=min(edges,key=error)
assert error(edge)<.1
a,c=[b['points'][i] for i in edge]; width=math.dist(a,c)
t=[(c[i]-a[i])/width for i in (0,1)]; n=[t[1],-t[0]]; center=[(a[i]+c[i])/2 for i in (0,1)]
record.update(source_file=source_rel, local_image=files['proposals/seop83-new-20261028/street-full.png'], local_source_record=files[source_rel])
seop=dict(
    official_id=b['official_id'], name='본한식뷔페·킴스커피 · 섭골83 후보 점포벽', edge=list(edge),
    integration_round='evening_20261028', candidate_status_preserved=True,
    identity_status='manual_candidate_wall_alignment_only', photo_record=record,
    dimension_basis='Official A16 10.3m retained; window/panel/sign proportions visually estimated, not field measured.',
    photo_redistribution_rights='NAVER reuse rights not established; geometry/material motifs only, no whole-photo texture.',
    unobserved_scope='Only short east candidate store frontage. Long alley wall, roof top and stepped parapet dimensions are unobserved/unmodeled; remaining geometry provisional. Han-doryeong name not observed and not added.',
    observed_z_max_m=10.3, frame_color=[.045,.045,.05], glass_color=[.065,.20,.24],
    base_color_estimate=[.12,.115,.12], panels=[panel(0,10.3,color=[.075,.07,.08])],
    windows=[window(.50,1.42,.86,2.35,divisions=3),
             window(.23,6.5,.24,4.35,divisions=1,horizontal_divisions=3),
             window(.66,6.8,.58,5.5,divisions=1,horizontal_divisions=2)],
    signs=[sign("Kim's Coffee",.47,2.92,.85,.45,font_size=.28,background=False),
           sign('본 한식뷔페&돈까스 2F',.63,3.65,.68,.52,font_size=.19,background=True,background_color=[.78,.70,.63],text_color=[.27,.055,.055])],
    siding=dict(z0=2.65,z1=3.25,spacing=.18),
    camera_center=center,camera_distance=2.0,camera_tangent_offset=0,
    camera_z=5.35,camera_target_z=5.35,camera_scale=19.8,night_preview=True,
    local_mapping_review=dict(decision='usable_candidate_observed_wall',independent_review=False,
      method='Codex directly inspected new street-full and address-map originals; the short east GIS edge reproduces supplied endpoints within0.1m.',
      source_images=[record['local_image'],files['proposals/seop83-new-20261028/address-map.png']],
      source_record=files[source_rel],edge_error_m=error(edge),selected_edge=list(edge),
      caveat='Tentative visual photo/address-map/GIS association, not survey or legal identity confirmation.'),
)
terrain=world['terrain']
offset=round(min(1.5,max(0,max(height(center[0]+n[0]*d,center[1]+n[1]*d)-b['ground_z']+.15 for d in (.25,1,2)))),2)
seop.update(ground_offset_m=offset, ground_offset_basis='Provisional DSM road-clearance display estimate; raw centroid DSM and A16 retained, not surveyed.')
specs.append(seop)

for folder in ('handoryeong29-new-20261028','chaeum27-new-20261028'):
    source_rel='proposals/'+folder+'/manual-wall-candidate.v1.json'
    record=json.loads((ROOT/files[source_rel]).read_text());b=buildings[record['GIS_A1_candidate']]
    coords=[[v-o for v,o in zip(transform.transform(*p),world['origin_xy'])] for p in record['selected_edge_WGS84']]
    edges=[(i,j) for ring in b['rings'] for i,j in zip(ring,ring[1:]+ring[:1])]
    edge=min(edges,key=error);assert error(edge)<.1
    a,c=[b['points'][i] for i in edge];width=math.dist(a,c)
    t=[(c[i]-a[i])/width for i in (0,1)];n=[t[1],-t[0]];center=[(a[i]+c[i])/2 for i in (0,1)]
    record.update(source_file=source_rel,local_source_record=files[source_rel],local_image=files['proposals/'+folder+'/street-new.png'])
    spec=dict(
      official_id=b['official_id'],name=('한도령본가추어탕 · 돌마루5길29 후보 하부벽' if folder.startswith('handoryeong') else '채움빌리지 · 돌마루5길27 후보 주차벽'),
      integration_round='evening_20261028',edge=list(edge),candidate_status_preserved=True,
      identity_status='manual_candidate_wall_alignment_only',photo_record=record,
      dimension_basis='Official A16 retained; all referenced divisions, mounting heights, opening depths and sign dimensions visually estimated.',
      photo_redistribution_rights='NAVER reuse rights not established; geometry/material motifs only, no whole-photo texture.',
      panels=[],windows=[],signs=[],frame_color=[.25,.26,.24],glass_color=[.045,.13,.14],base_color_estimate=[.57,.53,.47],
      local_mapping_review=dict(decision='usable_candidate_observed_wall',independent_review=False,
        method='Codex directly inspected new street/address-map pixels, separate adjacent footprints and selected road wall.',
        source_images=[record['local_image'],files['proposals/'+folder+'/map-new.png']],source_record=files[source_rel],edge_error_m=error(edge),selected_edge=list(edge),
        caveat='Tentative visual photo/map/GIS association, not survey or legal identity confirmation.'),
    )
    if folder.startswith('handoryeong'):
        cap=7.8
        spec.update(observed_z_max_m=cap,
          panels=[panel(0,cap,'stone_tiles',tile_width_m=.8,tile_row_height_m=.55,tile_colors=[[.55,.49,.43,1],[.49,.44,.39,1],[.35,.32,.29,1]])],
          windows=[window(x,zz,ww,hh,divisions=dd,horizontal_divisions=5) for x,ww,dd in ((.20,.29,4),(.65,.49,6)) for zz,hh in ((1.55,1.65),(5.70,2.15))],
          signs=[sign('한도령 本家 추어탕',.48,3.62,.82,1.02,font_size=.43,background=True,background_color=[.83,.80,.74],text_color=[.075,.07,.08]),
                 sign('29',.96,1.65,.065,.22,font_size=.13,background=True,background_color=[.16,.07,.08])],
          sign_lights=[dict(x_fraction=x,z=4.35,energy_w=15) for x in (.12,.28,.44,.60,.76)],
          night_preview=True,
          unobserved_scope='Only photographed lower7.8m of south sign/window wall. Upper part of official17.7m body, roof and other walls provisional. Five visible sign floodlights referenced; positions/dimensions and15W outputs assumed, not new ground facilities.',
        )
    else:
        cap=11.8
        spec.update(observed_z_max_m=cap,
          panels=[panel(0,3.0,'stone_tiles',tile_colors=[[.10,.07,.07,1],[.08,.055,.055,1],[.13,.11,.10,1]]),
                  panel(3.0,cap,'stone_tiles',tile_width_m=.9,tile_row_height_m=.58,tile_colors=[[.68,.63,.57,1],[.63,.58,.52,1],[.48,.45,.41,1]])],
          vertical_bands=[dict(x_fraction=x,width_fraction=.14,z0=3.0,z1=cap,color=[.50,.31,.25]) for x in (.12,.54,.91)],
          windows=[window(x,zz,.16,1.15,divisions=2,guard_rails=True) for x in (.31,.74) for zz in (4.45,7.45,10.45)],
          ground_opening=dict(mode='through',u0=.08,u1=.94,height_m=2.65,
            basis='Photo shows open piloti and rear park through the opening. Straight through-sweep, width/height/internal layout estimated; residential entry not observed.'),
          unobserved_scope='Only south parking wall below11.8m; uppermost part of15.35m official mass, roof, residential entry and exact interior layout provisional. Name/27 plate unreadable in photo, no lettering invented. Through-passage is a simple geometric approximation.',
        )
        for x in (.36,.66):spec['panels'].append(panel(0,2.65,color=[.095,.07,.07],x_fraction=x,width_fraction=.055))
        parts=[];opening=spec['ground_opening']
        for part in spec['panels']:
            if part.get('width_fraction',1)!=1 or part['z0']>=2.65:parts.append(part);continue
            for x,w in ((.04,.08),(.97,.06)):
                side=copy.deepcopy(part);side.update(x_fraction=x,width_fraction=w,z1=min(part['z1'],2.65));parts.append(side)
            if part['z1']>2.65:
                top=copy.deepcopy(part);top['z0']=2.65;parts.append(top)
        spec['panels']=parts
    offset=round(min(1.5,max(0,max(height(center[0]+n[0]*d,center[1]+n[1]*d)-b['ground_z']+.15 for d in (.25,1,2)))),2)
    spec.update(ground_offset_m=offset,ground_offset_basis='Provisional DSM road-clearance display estimate; raw centroid DSM/A16 retained, not surveyed.',
      camera_center=center,camera_distance=2.0,camera_tangent_offset=0,camera_z=cap*.52,camera_target_z=cap*.52,
      camera_scale=max(cap*1.9,width*1.2))
    specs.append(spec)

ids={s['official_id'] for s in specs}
profiles=[p for p in profiles if p.get('integration_round')!='evening_20261028']+specs
target.write_text(json.dumps(profiles,ensure_ascii=False,indent=2)+'\n')
(OUT/'new_frontage_ids.json').write_text(json.dumps(sorted(ids),indent=2)+'\n')
print('Saved',len(specs),'new candidate wall references;',len(profiles),'total profiles')
