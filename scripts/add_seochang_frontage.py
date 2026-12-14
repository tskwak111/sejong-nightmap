"""Candidate wall reconstruction from the new restaurant photographs.

The7.9m/20.404m scale is conditional on the candidate GIS association, not
photogrammetric survey. The partly occluded base and left top are extrapolated.
"""
import copy
import json
import math
import shutil
from pathlib import Path
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/remaining_scope_20261028'
path=ROOT/'data/processed/facade_overrides.json'
backup=OUT/'facade_overrides_before_remaining.json'
if not backup.exists():shutil.copyfile(path,backup)
profiles=json.loads(backup.read_text())
world=json.loads((ROOT/'data/processed/world_scene.json').read_text())
a1='1992225936733451393200000000'
b=next(x for x in world['buildings'] if x['official_id']==a1)
assert b['height_basis']=='official_A16' and b['height_m']==7.9
files={r['source_relative']:r['local_file'] for r in json.loads((ROOT/'data/raw/aside/overnight/source_manifest.json').read_text())['files']}
folder='proposals/remaining-scope-20261028/'
photo=files[folder+'seo-south-longwall-far-original.png']
source_manifest=json.loads((ROOT/files[folder+'manifest.json']).read_text())
record=copy.deepcopy(next(x for x in source_manifest['building_candidates'] if x.get('name')=='서창해물칼국수'))
record.update(id='SEO-SOUTH-20261028-CANDIDATE',building_id=None,direction_deg=None,
              local_image=photo,local_source_record=files[folder+'manifest.json'])
review=files[folder+'seo-independent-review.v1.json']
edge=[4,0];p,q=[b['points'][i] for i in edge];W=math.dist(p,q);H=b['height_m']
# Coordinates in the displayed1996×1248 inspection of the2880×1800 original.
# TL is a reference plane at candidate7.9m, extrapolated above the lower left
# wing. BL is partly hidden by cars. They are explicitly not surveyed points.
quad=np.float32([[884,503],[1390,440],[1418,704],[894,693]])
matrix=cv2.getPerspectiveTransform(quad,np.float32([[0,H],[W,H],[W,0],[0,0]]))
def rect(box):
    x0,y0,x1,y1=box
    coords=cv2.perspectiveTransform(np.float32([[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]]),matrix)[0]
    lo=coords.min(0);hi=coords.max(0)
    return dict(x_fraction=float((hi[0]+lo[0])/2/W),z=float((hi[1]+lo[1])/2),
                width_fraction=float((hi[0]-lo[0])/W),height=float(hi[1]-lo[1]),source_roi_display_px=box)
def window(box,**kw):return dict(rect(box),**kw)
def sign(text,box,**kw):return dict(text=text,**rect(box),**kw)
def panel(lo,hi,**kw):return dict(z0=lo,z1=hi,material='color',**kw)
base=dict(official_id=a1,edge=edge,name='서창해물칼국수·사나포차 · 남측 후보 간판벽',
    render_id='seochang_restaurant_south',integration_round='remaining_scope_20261028',
    photo_record=record,candidate_status_preserved=True,identity_status='manual_candidate_wall_alignment_only',
    dimension_basis='Candidate GIS south width20.404m/max A16 height7.9m scales a manually rectified photo. Occluded base/left reference top extrapolated; systematic error unquantified; not field measured.',
    photo_fit=dict(reference_quad_display_px=quad.tolist(),display_size=[1996,1248],native_size=[2880,1800],
                   reference_width_m=W,reference_height_m=H,homography_display_px_to_u_z=matrix.tolist(),
                   extrapolated_reference_corners=['top_left','bottom_left'],independent_metric_validation=False),
    photo_redistribution_rights='NAVER reuse rights not established; material and geometry motifs only; no whole-photo facade texture.',
    local_mapping_review=dict(decision='usable_candidate_observed_wall',independent_review=False,
        method='Direct local inspection of address map, two street viewpoints and candidate official polygon. Long south road-facing row is plausible; canonical ID and exact photo endpoints remain unconfirmed.',
        source_images=[photo,files[folder+'seo-address-map-original.png'],files[folder+'seo-sign-address-detail-original.png']],
        independent_source_review=review,selected_edge=edge,
        rejected_earlier_interpretation='East short7.465m edge is not adopted as restaurant sign wall.'),
    suppress_base_panel=True,base_color_estimate=[.38,.40,.39],frame_color=[.11,.09,.075],glass_color=[.055,.16,.19],
    panels=[dict(z0=0,z1=6.7,material='light_brick',brick_colors=[[.56,.57,.54,1],[.43,.46,.44,1],[.26,.28,.27,1]]),
            panel(6.7,7.9,color=[.59,.60,.56],x_fraction=.73,width_fraction=.54)],
    windows=[window(box,divisions=div) for box,div in [
        ([907,563,952,596],2),([960,559,1010,591],2),
        ([1098,532,1143,573],2),([1156,520,1238,568],3),([1254,509,1310,560],2),
        ([908,643,968,680],3),([1091,627,1176,688],4),([1268,617,1315,689],2)]],
    vertical_bands=[dict(x_fraction=x,width_fraction=width,z0=0,z1=height,color=[.075,.085,.085])
                    for x,width,height in [(.01,.02,6.7),(.34,.025,6.7),(.41,.065,7.9),(.985,.03,7.9)]],
    signs=[sign('서창해물칼국수',[900,604,1018,630],font_size=.76,background=True,background_color=[.83,.81,.73],text_color=[.08,.075,.055]),
           sign('(주)다인토건',[903,525,964,553],font_size=.57,background=True,background_color=[.045,.09,.31]),
           sign('사 나 포 차',[1158,577,1324,609],font_size=.72,background=True,background_color=[.87,.84,.77],text_color=[.055,.065,.045]),
           sign('족도니 보쌈·족발 전문점',[1154,466,1318,506],font_size=.59,background=True,background_color=[.85,.81,.76],text_color=[.35,.055,.055]),
           sign('2',[1022,662,1030,674],font_size=.14,background=True,background_color=[.035,.055,.19])],
    # Use the same photographic skyline interpretation through the provisional
    # mass. Its hidden rear extent is unobserved and kept explicitly conditional.
    roof_step=dict(edge=[0,4],u_break_fraction=.56,main_top_m=6.7,
                   basis='Candidate photo skyline: lower west wing ~6.7m after conditional rectification; east maximum keeps official7.9m. Hidden rear extent assumed.'),
    roof_solar_arrays=[dict(x_fraction=.20,width_fraction=.35,setback_m=4.3,depth_m=6.4,z_front_m=6.9,z_back_m=8.0),
                       dict(x_fraction=.76,width_fraction=.46,setback_m=4.3,depth_m=6.4,z_front_m=8.0,z_back_m=8.85)],
    roof_solar_basis='Two canopy/array groups visible in new street and satellite originals. Footprint proportions approximate candidate GIS roof; setback/depth/tilt/height of accessory supports unmeasured. No individual cell count or output claimed. A16=7.9m retained for building body; these separate roof accessories can extend above it.',
    unobserved_scope='All identity/endpoints conditional. Lower west skyline6.7m is photo/GIS-based estimate, not survey; rear extension unknown. Roof array groups observed, support geometry/height/tilt and cell count unmeasured. No storefront lighting inferred from daytime photos.',
    camera_center=[(p[0]+q[0])/2,(p[1]+q[1])/2],camera_distance=11,camera_tangent_offset=9,
    camera_z=5.1,camera_target_z=4.5,camera_scale=29,night_preview=True)
# Dark staircase doors and the visibly closed shop shutter are opaque, not
# invented luminous glass. Positions share the same conditional photo plane.
for box,color in [([1021,635,1067,686],[.035,.04,.04]),([1192,622,1256,692],[.58,.57,.52])]:
    v=rect(box);base['panels'].append(panel(v['z']-v['height']/2,v['z']+v['height']/2,
        x_fraction=v['x_fraction'],width_fraction=v['width_fraction'],color=color,out=.22))

west=copy.deepcopy(base);west.update(edge=[3,4],name='서창해물칼국수 · 서측 회색 빈벽 후보',render_id='seochang_restaurant_west',
    suppress_base_panel=False,observed_z_max_m=6.7,roof_step=base['roof_step'],
    panels=[dict(z0=0,z1=6.7,material='light_brick',brick_colors=[[.55,.56,.54,1],[.45,.46,.44,1],[.28,.29,.27,1]]),
            panel(5.5,6.7,color=[.59,.60,.57]),panel(2.65,3.3,color=[.57,.58,.55])],
    windows=[dict(x_fraction=.28,z=4.55,width_fraction=.19,height=1.5,divisions=2),
             dict(x_fraction=.76,z=4.55,width_fraction=.16,height=1.5,divisions=1)],
    signs=[],vertical_bands=[],camera_distance=8,camera_tangent_offset=0,camera_scale=17,
    dimension_basis='Candidate GIS west width9.524m; motifs read from close original. Window placement and lower-wing6.7m conditional estimates, not absolute photographic survey.',
    unobserved_scope='Candidate west short blank wall with two upper windows only. Base partly occluded, rear and canopy not modeled; exact dimensions unknown.')
wp,wq=[b['points'][i] for i in west['edge']]
west.update(camera_center=[(wp[0]+wq[0])/2,(wp[1]+wq[1])/2],camera_distance=4,camera_tangent_offset=10)
west['photo_record']=dict(record,local_image=files[folder+'seo-front-south-pole-original.png'])
west.pop('roof_solar_arrays',None);west.pop('roof_solar_basis',None)
west['local_mapping_review']=dict(base['local_mapping_review'],selected_edge=[3,4],independent_review=False)
west.pop('photo_fit',None)
T=world['terrain'];offset=0
for spec in [base,west]:
    # Display only: retain original official body height and source centroid.
    spec.update(ground_offset_m=offset,ground_offset_basis='Raw existing filtered DSM centroid retained; surveyed ground level unavailable.')
    profiles.append(spec)
assert len(profiles)==63
path.write_text(json.dumps(profiles,ensure_ascii=False,indent=2)+'\n')
(OUT/'seochang_photo_fit.json').write_text(json.dumps(dict(candidate_A1=a1,reference=base['photo_fit'],
    source=photo,canonical_identity_promoted=False,field_survey=False),ensure_ascii=False,indent=2))
print('ADDED_CANDIDATE_RESTAURANT_WALLS',a1,'south_width',W,'official_height',H)
