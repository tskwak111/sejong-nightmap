"""Apply conditional photo estimates and source-traced design to two walls."""
import copy
import json
import shutil
from pathlib import Path
import cv2
import numpy as np
from shapely import Polygon, make_valid, constrained_delaunay_triangles

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/dimension_fit_20261028'
path=ROOT/'data/processed/facade_overrides.json';backup=OUT/'facade_overrides_before_fit.json'
if not backup.exists():shutil.copyfile(path,backup)
profiles=json.loads(backup.read_text());report=json.loads((OUT/'photo_measurements.json').read_text())
hand=next(p for p in profiles if p['official_id']=='2003226185913452493500000000')
chaeum=next(p for p in profiles if p['official_id']=='2014226164123452450900000000')
def color(lo,hi,rgb,**kw):return dict(z0=lo,z1=hi,material='color',color=rgb,**kw)
def rect(points):
    q=np.array(points);return dict(x=float(q[:,0].mean()),z=float(q[:,1].mean()),w=float((np.linalg.norm(q[1]-q[0])+np.linalg.norm(q[2]-q[3]))/2),h=float((np.linalg.norm(q[3]-q[0])+np.linalg.norm(q[2]-q[1]))/2))
def window(x,z,w,h,width,**kw):return dict(x_fraction=x/width,z=z,width_fraction=w/width,height=h,**kw)

h=report['hand'];W=h['known_gis_width_m'];sign=rect(h['metrics']['sign']);x0=sign['x']-sign['w']/2;x1=x0+sign['w'];z0=sign['z']-sign['h']/2;z1=z0+sign['h']
# Trace visible ink into editable planar triangles; no photograph is applied as
# a whole-facade texture. Masks/contours are source-analysis intermediates only.
im=cv2.imread(str(ROOT/h['source']));q=np.array(h['source_pixels']['sign'],np.float32)
aw,ah=1250,278;A=cv2.getPerspectiveTransform(q,np.array([[0,0],[aw,0],[aw,ah],[0,ah]],np.float32));patch=cv2.warpPerspective(im,A,(aw,ah))
hsv=cv2.cvtColor(patch,cv2.COLOR_BGR2HSV);H,S,V=cv2.split(hsv)
masks=[('red',(((H<14)|(H>150))&(S>75)&(V>70)),[.52,.018,.05]),
       ('black',((V<115)&(S<150)),[.018,.012,.022]),
       ('brown',((H>=7)&(H<22)&(S>65)&(V<200)&(V>75)),[.38,.19,.095]),
       ('gold',((H>=15)&(H<42)&(S>100)&(V>145)),[.64,.43,.025])]
layers=[]
for name,mask,palette in masks:
    contours,tree=cv2.findContours((mask.astype(np.uint8)*255),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE);triangles=[]
    if tree is None:continue
    for i,c in enumerate(contours):
        if tree[0,i,3]>=0 or cv2.contourArea(c)<25:continue
        shell=cv2.approxPolyDP(c,.7,True).reshape(-1,2)
        if len(shell)<3:continue
        holes=[];child=tree[0,i,2]
        while child>=0:
            hole=cv2.approxPolyDP(contours[child],.6,True).reshape(-1,2)
            if len(hole)>=3:holes.append(hole)
            child=tree[0,child,0]
        polygon=make_valid(Polygon(shell,holes))
        for tri in constrained_delaunay_triangles(polygon).geoms:
            points=np.asarray(tri.exterior.coords)[:3]
            triangles.append([[round(float(x/aw),6),round(float(1-y/ah),6)] for x,y in points])
    layers.append(dict(name=name,color=palette,triangles=triangles))
artpath=ROOT/'data/processed/handoryeong_source_sign_art.json'
artpath.write_text(json.dumps(dict(source=h['source'],source_month='2025-04',method='Visible ink contours traced from source pixels; editable flat geometry, not whole-photo texture. Color appearance reference, not measured reflectance.',layers=layers),ensure_ascii=False)+'\n')
hand['panels']=[dict(z0=0,z1=13.0,material='stone_tiles',tile_width_m=.80,tile_row_height_m=.72,tile_offset=0,tile_colors=[[.42,.34,.33,1],[.40,.32,.31,1],[.30,.27,.27,1]],joint_bump_m=.002)]
hand['frame_color']=[.12,.13,.12];hand['glass_color']=[.055,.14,.16];hand['windows']=[]
for key in ('ground_window_left','ground_window_right'):
    r=rect(h['metrics'][key]);hand['windows'].append(window(r['x'],r['z'],r['w']-.12,r['h']-.12,W,divisions=2,grille=dict(columns=8 if 'right' in key else 6,rows=8,color=[.30,.32,.23],bar_m=.012)))
for x,width in ((1.65,3.2),(6.0,3.9)):
    hand['windows'].append(window(x,6.42,width,2.10,W,divisions=2,grille=dict(columns=8,rows=7,color=[.30,.32,.23],bar_m=.012)))
# Extra visible row transferred from the upper screenshot by the same-pano
# rotation homography. These rounded rectangles remain approximate annotations.
for x,width in ((.48,.85),(2.80,1.20),(4.40,1.20),(7.45,1.90)):
    hand['windows'].append(window(x,11.55,width,1.65,W,divisions=2,trim=dict(color=[.25,.24,.22],projection_m=.12,extra_width_m=.25,height_m=.13)))
hand['signs']=[dict(text='',x_fraction=sign['x']/W,z=sign['z'],width_fraction=sign['w']/W,height=sign['h'],background=True,background_color=[.70,.68,.74],outset_m=.20),copy.deepcopy(hand['signs'][1])]
hand['sign_art']=dict(file=str(artpath.relative_to(ROOT)),bounds_m=[x0,z0,x1,z1],outset_m=.205,basis='Source ink contour geometry preserving visible letters/red emblem; board offset3cm relative to cladding remains an unmeasured display assumption.')
fit=h['bracket_fit'];hand['sign_lights']=[]
for x,z in h['metrics']['lamp_mounts']:
    hand['sign_lights'].append(dict(x_fraction=x/W,mount_z=z,z=z+fit['rise_m'],outset_m=.17+fit['depth_m'],head_dimensions_m=[fit['head_width_m'],.18,.055],energy_w=15,
      dimension_basis='Conditional common-bracket perspective fit to five photographed heads; thickness/short dimension/tilt still unmeasured.'))
hand.update(observed_z_max_m=13.0,camera_z=6.5,camera_target_z=6.5,camera_scale=23.0,
    dimension_fit_version='photo_fit_20261028',dimension_fit=h,
    dimension_basis='Known candidate GIS wall8.6018m plus orthogonal window vanishing points and an approximate grass-covered ground reference. Conditional photo estimate, not survey. A16 max17.7m retained.',
    unobserved_scope='Source-derived/annotated south wall below13m. Upper roof and other walls remain provisional. Camera model and exact GIS/photo edge match unverified; sign-light short dimension/thickness/tilt and hidden attachments unknown.')

c=report['chaeum'];W=c['known_gis_width_m'];height=c['official_max_height_m']
chaeum.update(observed_z_max_m=height,dimension_fit_version='photo_fit_20261028',dimension_fit=c,
    suppress_base_panel=True,
    dimension_basis='Conditional perspective rectification tied to candidate GIS16.5995m width and maximum A16 15.35m; base/top-right extrapolated. Not field measurement.',
    unobserved_scope='Visible front design tied to a conditional reference rectangle. Rear/setback/terrace depth and structural section unobserved; original A16 maximum retained. Highest visible point/A16 correspondence not independently verified.')
chaeum['windows']=[]
for i,r in enumerate(c['windows']):
    x,z=r['center'];chaeum['windows'].append(window(x,z,r['width']*.83,r['height']*.73,W,divisions=2,
       grille=dict(columns=4,rows=3,color=[.29,.30,.25],bar_m=.010) if i in (0,3,7,11) else dict(columns=2,rows=1,color=[.40,.41,.39],bar_m=.01),
       trim=dict(color=[.28,.25,.22],projection_m=.13,extra_width_m=.24,height_m=.13)))
    if i%4 in (0,1,2):chaeum['windows'][-1].update(curtain_fraction=.32 if i%4!=2 else .20,curtain_side='right',curtain_color=[.24,.30,.30])
for x in (5.6,8.6,11.8,15.0):chaeum['windows'].append(window(x,12.57,1.85,.45,W,divisions=2,horizontal_divisions=3,mullion_width_m=.035))
chaeum['panels']=[dict(z0=2.9,z1=13.2,material='stone_tiles',tile_width_m=.86,tile_row_height_m=.63,tile_offset=0,tile_colors=[[.53,.49,.46,1],[.51,.47,.45,1],[.39,.36,.34,1]]),
    color(13.2,height,[.53,.49,.46],x_fraction=.12,width_fraction=.24),color(2.9,3.65,[.095,.075,.075])]
# Frame the real through-opening; two visible intermediate columns are visual
# front supports, without inventing a surveyed interior floor plan.
for x,w in ((.035,.07),(.975,.05),(.29,.045),(.57,.045),(.80,.045)):
    chaeum['panels'].append(color(0,2.9,[.095,.075,.075],x_fraction=x,width_fraction=w))
chaeum['vertical_bands']=[dict(x_fraction=x/W,width_fraction=ww/W,z0=3.65,z1=13.2 if x>4 else height,color=[.44,.29,.27],out=.18) for x,ww in ((2.95,1.85),(5.30,2.05),(9.45,2.10),(14.40,2.20))]
chaeum['ground_opening']['height_m']=2.9
chaeum['ground_opening']['basis']+=' Photo-rectified opening height rounded to2.9m, conditional on extrapolated base/reference height.'
chaeum['roof_step']=dict(edge=chaeum['edge'],u_break_fraction=.24,main_top_m=13.2,
    basis='Front skyline read from rectified photo: left tower retains official15.35m max, remaining front13.2m. Cut extends through provisional mass; rear extent not observed.')
chaeum['roof_terraces']=[dict(x_fraction=.48,width_fraction=.48,setback_m=1.4,depth_m=1.6,z0=13.25,z1=15.05,color=[.22,.09,.055],brick_pattern=True,
    basis='Visible brick/awning upper-front structure; setback/depth estimated, rear unobserved.')]
chaeum['signs']=[dict(text='채움빌리지',x_fraction=.52,z=3.24,width_fraction=.22,height=.30,font_size=.24,background=False,text_color=[.52,.37,.12])]
chaeum.update(frame_color=[.37,.38,.35],glass_color=[.085,.13,.14],camera_z=7.9,camera_target_z=7.9,camera_scale=27.5)

path.write_text(json.dumps(profiles,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'updated_walls':2,'hand_sign_size_m':[sign['w'],sign['h']],'lamp_mount_heights_m':[p['mount_z'] for p in hand['sign_lights']],'lamp_head_heights_m':[p['z'] for p in hand['sign_lights']],'head_width_m':fit['head_width_m'],'head_standoff_m':fit['depth_m'],'chaeum_window_panels':len(chaeum['windows']),'sign_art_triangles':sum(len(l['triangles']) for l in layers),'official_heights_unchanged':True},ensure_ascii=False,indent=2))
