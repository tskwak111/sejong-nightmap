"""A locally inspected candidate main frontage, preserving all earlier profiles.

The source's unresolved canonical/metric association remains unresolved. This
profile is an explicit visual candidate, not promotion of the source record.
"""
import copy
import json
import math
from pathlib import Path
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/rigorous_20261028'
path=ROOT/'data/processed/facade_overrides.json'
profiles=json.loads(path.read_text());old=[s for s in profiles if not s.get('render_id','').startswith('sejong_broadcast_')]
backup=OUT/'facade_overrides_before_broadcast.json'
if not backup.exists():backup.write_text(json.dumps(old,ensure_ascii=False,indent=2)+'\n')
world=json.loads((ROOT/'data/processed/world_scene.json').read_text())
a1='2012225838623450372500000000';b=next(b for b in world['buildings'] if b['official_id']==a1)
assert b['height_basis']=='official_A16' and b['height_m']==22.7
files={r['source_relative']:r['local_file'] for r in json.loads((ROOT/'data/raw/aside/overnight/source_manifest.json').read_text())['files']}
folder='proposals/rigorous-photo-20261028/'
source_manifest=files[folder+'manifest.json']
record=copy.deepcopy(next(x for x in json.loads((ROOT/source_manifest).read_text())['buildings'] if x.get('id')=='seochang-1433-20261028'))
photo=files[folder+'seochang-1433/crossroad-view1-original.png']
record.update(local_image=photo,local_source_record=source_manifest)
edge=[1,2];p,q=[b['points'][i] for i in edge];W=math.dist(p,q);H=b['height_m']
quad=np.float32([[567,299],[786,313],[753,789],[504,793]])
M=cv2.getPerspectiveTransform(quad,np.float32([[0,H],[W,H],[W,0],[0,0]]))
def rect(box):
    x0,y0,x1,y1=box
    points=cv2.perspectiveTransform(np.float32([[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]]),M)[0]
    lo=points.min(0);hi=points.max(0)
    return dict(x_fraction=float((lo[0]+hi[0])/2/W),z=float((lo[1]+hi[1])/2),
                width_fraction=float((hi[0]-lo[0])/W),height=float(hi[1]-lo[1]),source_roi_display_px=box)
def panel(box,color,out=.18):
    v=rect(box)
    return dict(z0=v['z']-v['height']/2,z1=v['z']+v['height']/2,x_fraction=v['x_fraction'],
                width_fraction=v['width_fraction'],material='color',color=color,out=out,source_roi_display_px=box)
windows=[]
for box,div in [([570,362,765,405],5),([561,418,762,441],5),([546,525,754,568],5),
                ([543,574,749,583],5),([536,607,743,659],5),([528,669,739,695],5),
                ([532,715,681,787],3),([705,716,737,785],1)]:
    windows.append(dict(rect(box),divisions=div))
signs=[]
for text,box,size,bg,fg in [
    ('세 종 방 송',[574,300,778,326],.58,[.65,.62,.54],[.12,.09,.065]),
    ('秀',[545,444,751,519],1.15,[.82,.79,.72],[.23,.20,.17]),
    ('임  대\n1·2·3·5층\n(20평·53평)',[576,715,680,784],.60,[.76,.66,.045],[.025,.12,.48])]:
    signs.append(dict(text=text,**rect(box),font_size=size,background=True,background_color=bg,text_color=fg))
signs.append(dict(text='스터디카페',**rect([596,493,744,515]),font_size=.48,background=False,text_color=[.23,.20,.17]))
panels=[dict(z0=0,z1=H,material='color',color=[.055,.065,.085]),
        panel([504,700,751,793],[.31,.095,.095]),panel([567,299,786,329],[.65,.62,.54])]
for box in [[557,405,772,416],[543,570,758,575],[530,660,747,669],[521,695,750,701]]:
    panels.append(panel(box,[.13,.14,.15],out=.33))
# Light upper strips are visibly opaque/blinded; not invented luminous windows.
for box in [[572,364,763,374],[537,609,742,620]]:
    panels.append(panel(box,[.43,.47,.45],out=.245))
spec=dict(official_id=a1,edge=edge,name='세종방송 · 교차로 남측 후보 정면',render_id='sejong_broadcast_south_candidate',
    integration_round='rigorous_20261028',photo_record=record,candidate_status_preserved=True,
    neutral_unobserved_remainder=True,
    identity_status='manual_candidate_wall_alignment_only',canonical_identity_promoted=False,
    local_mapping_review=dict(decision='usable_candidate_partial_main_wall',independent_review=False,
        method='Direct local inspection of two independent-pano originals, address map and15vertex official outline. Roof name and junction arrangement identify a plausible main south face;10.153m main edge chosen locally. The source reviewer did not establish endpoints; this separate interpretation remains candidate.',
        selected_edge=edge,source_images=[photo,files[folder+'seochang-1433/crossroad-view2-original.png'],files[folder+'seochang-1433/address-original.png']],
        source_canonical_hold_released=False),
    dimension_basis='Candidate GIS main south width10.153m and maximum A16 22.7m scale a manually annotated reference rectangle. Lower-left base occluded/extrapolated, roof-height correspondence and camera unverified. Conditional visualization, not field or multi-view metric survey.',
    photo_fit=dict(reference_quad_display_px=quad.tolist(),display_size=[1996,1248],native_size=[2880,1800],reference_width_m=W,
                   reference_height_m=H,image_to_wall=M.tolist(),base_partly_extrapolated=True,field_survey=False),
    photo_redistribution_rights='NAVER reuse rights unknown; material/geometry motifs, no whole-photo facade texture.',
    unobserved_scope='Main south face only. White eastern tower, louvers on other planes, side/rear walls and roof depth remain provisional. Visible-pane divisions are manual visual interpretations, not certified complete window counts. Sign wording is limited to legible main titles; no night illumination observed.',
    suppress_base_panel=True,panels=panels,windows=windows,signs=signs,vertical_bands=[],
    frame_color=[.09,.11,.13],glass_color=[.035,.085,.12],base_color_estimate=[.055,.065,.085],
    observed_z_max_m=H,ground_offset_m=0,ground_offset_basis='Existing filtered DSM centroid retained; ground level unsurveyed.',
    camera_center=[(p[0]+q[0])/2,(p[1]+q[1])/2],camera_distance=19,camera_tangent_offset=3,
    camera_z=11.8,camera_target_z=11.8,camera_scale=28,night_preview=True)
extras=[]
for render_id,indices,name in [
    ('sejong_broadcast_east_louvers',[2,3],'세종방송 · 동측 루버 후보면'),
    ('sejong_broadcast_tower_glass',[5,6],'세종방송 · 타워 세로 유리 후보면'),
    ('sejong_broadcast_tower_stone',[6,7],'세종방송 · 타워 석재 후보면')]:
    side=copy.deepcopy(spec);side.update(render_id=render_id,edge=indices,name=name,panels=[],windows=[],signs=[],night_preview=False)
    side.pop('photo_fit',None)
    side['local_mapping_review'].update(selected_edge=indices,
        method='Separate local candidate interpretation from directly viewed two-pano originals and official outline topology. Main east return[2,3] plausibly carries louvers; narrow south[5,6] and southeast tower[6,7] plausibly carry vertical glass/cream stone. No canonical identity or source HOLD promotion; corner mapping not independently surveyed.')
    side['dimension_basis']='Same official22.7m body and candidate GIS edge width retained. Louver/tower motif fractions, setback correspondence, component sections and depths are visual estimates from two original images, not measured sizes.'
    side['unobserved_scope']='Candidate front/east planes only. Exact corner mapping, louver count/sections, tile joint dimensions and hidden rear are unverified. No photo-certified component heights or field survey.'
    a,c=[b['points'][i] for i in indices];side['camera_center']=[(a[0]+c[0])/2,(a[1]+c[1])/2];side['camera_scale']=39
    if 'louvers' in render_id:
        side['panels']=[dict(z0=0,z1=H,material='color',color=[.025,.035,.055])]
        side['louver_groups']=[dict(x_fraction=.52,width_fraction=.82,z0=z0,z1=z1,slats=8,
            color=[.56,.58,.56],slat_height_m=.07,depth_m=.12,
            basis='Five stacked silver grille/louver groups visible in source. Eight horizontal bars per group are a visual interpretation; section/depth not measured.')
            for z0,z1 in [(3.7,5.5),(7.0,9.4),(11.4,14.0),(15.7,18.2),(20.0,22.2)]]
        side['windows']=[dict(x_fraction=.5,z=1.7,width_fraction=.7,height=3.2,divisions=2)]
    elif 'glass' in render_id:
        side['panels']=[dict(z0=0,z1=H,material='color',color=[.10,.13,.16])]
        side['windows']=[dict(x_fraction=.5,z=10.9,width_fraction=.91,height=20.7,divisions=1,horizontal_divisions=10)]
    else:
        side['panels']=[dict(z0=0,z1=H,material='stone_tiles',tile_width_m=.65,tile_row_height_m=.65,tile_offset=0,
                            tile_colors=[[.65,.63,.59,1],[.61,.59,.56,1],[.43,.42,.4,1]])]
        for z in (4.3,8.8,13.3,17.8):side['panels'].append(dict(z0=z,z1=z+.3,material='color',color=[.45,.29,.26],out=.19))
        side['panels'].append(dict(z0=22.0,z1=H,material='color',color=[.36,.23,.09],out=.24))
        side['decorations']=[dict(shape='diamond',x_fraction=x,width_fraction=.09,z=z,height=.45,color=[.33,.28,.26])
            for x,z in [(.27,21.25),(.5,21.25),(.73,21.25),(.5,16.0),(.5,11.5),(.5,7.0)]]
    extras.append(side)
profiles=old+[spec]+extras
assert len(profiles)==len(old)+4 and all(s in profiles for s in old)
path.write_text(json.dumps(profiles,ensure_ascii=False,indent=2)+'\n')
(OUT/'sejong_broadcast_candidate_fit.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n')
print('ADDED_PARTIAL_CANDIDATE',a1,'width',W,'official_height_preserved',H,'profiles',len(profiles))
