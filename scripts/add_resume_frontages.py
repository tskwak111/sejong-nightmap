"""Authored partial wall references from individually inspected source photos.
This is not photogrammetry; candidate IDs and unobserved parts remain explicit.
"""
import json,math,copy,shutil
from pathlib import Path
from shapely.geometry import Polygon,Point
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/resume_20261028';OUT.mkdir(exist_ok=True)
p=ROOT/'data/processed/facade_overrides.json';profiles=json.loads(p.read_text());backup=OUT/'facade_overrides_round10.json'
if not backup.exists():shutil.copyfile(p,backup)
world=json.loads((ROOT/'data/processed/world_scene.json').read_text());buildings={b['official_id']:b for b in world['buildings']};rows=json.loads((ROOT/'data/processed/resume_pending_frontages.json').read_text());manifest=json.loads((ROOT/'data/raw/aside/overnight/source_manifest.json').read_text());files={r['source_relative']:r['local_file'] for r in manifest['files']}
def panel(a,b,mat='mixed_brick',x=.5,w=1,**kw):return dict(z0=a,z1=b,material=mat,x_fraction=x,width_fraction=w,**kw)
def color(a,b,rgb,x=.5,w=1):return panel(a,b,'color',x,w,color=rgb)
def win(x,z,w,h,**kw):return dict(x_fraction=x,z=z,width_fraction=w,height=h,**kw)
def sign(text,x,z,w=.5,h=.5,fs=.26,bg=False,**kw):return dict(text=text,x_fraction=x,z=z,width_fraction=w,height=h,font_size=fs,background=bg,**kw)
def vertical(text,x,z,fs=.30,col=(.85,.83,.75)):return sign('\n'.join(text),x,z,.18,len(text)*fs*1.3,fs,text_color=col)
stone=(.53,.49,.45);red=(.36,.115,.065);cream=(.64,.59,.51);dark=(.09,.085,.075)
specs=[]
for idx,r in enumerate(rows):
 ident=r['official_building_id_candidate'];b=buildings[ident];H=b['display_height_m'];W=r['model_width_m'];photo=copy.deepcopy(r);review_rel=str(Path(r['source_file']).parent/r['independent_review_file']);photo['local_review_file']=files[review_rel];photo['model_reference_images']=[r['local_image']]
 for k in list(photo):
  if k.startswith('model_') and k!='model_reference_images':photo.pop(k)
 s=dict(official_id=ident,name=r['name']+' · 후보벽 정합',edge=r['model_edge'],photo_record=photo,candidate_status_preserved=True,identity_status='manual_candidate_wall_alignment_only',verified_scope=r['matching_review']['scope'],dimension_basis='Visually estimated facade dimensions/placement only; official A16 body height retained. No survey or legal registry confirmation.',unobserved_scope='Only the bounded referenced wall; hidden lower/upper portions, rear, roof and exact divisions remain provisional. '+r['matching_review']['scope'],photo_redistribution_rights='NAVER reuse rights not established; geometry/material motifs only, no whole-photo texture.',panels=[],windows=[],signs=[],frame_color=[.18,.17,.15],glass_color=[.045,.11,.13],base_color_estimate=list(cream))
 s['observed_z_max_m']=min(H,6.5)
 if idx==0:
  s.update(name='세종캠퍼스공인중개사·아리랑PC · 신안25-1 후보벽',observed_z_max_m=H,base_color_estimate=[.49,.20,.12],panels=[color(0,H,(.49,.20,.12))],windows=[win(.24,1.5,.36,2.1),win(.58,1.35,.14,2.3),win(.86,1.4,.16,2.1),win(.20,5.5,.20,1.8),win(.48,5.35,.09,.8),win(.63,6.4,.13,1.25),win(.70,4.65,.09,.5),win(.87,5.3,.13,1.2)],signs=[sign('세종캠퍼스공인중개사',.25,3.3,.45,.90,.33,True,background_color=[.83,.63,.015],text_color=[.02,.10,.40]),sign('아리랑PC',.86,3.05,.18,.65,.29,True,background_color=[.65,.075,.22]),sign('25-1',.49,1.8,.06,.24,.15,True,background_color=[.015,.055,.17])])
 elif idx==1:
  s.update(name='GS25 · 은하수 신안31 후보벽',observed_z_max_m=8.1,panels=[panel(0,8.1,'stone_tiles',tile_width_m=.85,tile_row_height_m=.65),color(2.7,3.5,(.12,.10,.14)),color(4.05,4.22,(.32,.22,.17)),color(7.05,7.22,(.32,.22,.17))],windows=[win(.50,1.4,.87,2.2,divisions=6),win(.24,5.5,.31,1.45),win(.71,5.5,.31,1.45)],signs=[sign('GS25',.28,3.35,.22,.55,.39,False,text_color=[.12,.45,.62])],awnings=[dict(x_fraction=.50,z=2.9,width_fraction=.94,depth_m=.55,drop_m=.1,color=[.12,.13,.18])]);s['signs'].append(sign('',.68,3.2,.37,.2,.1,True,background_color=[.015,.31,.49]))
 elif idx in (2,3):
  top=min(H,8.5);base=(.46,.25,.22) if idx==2 else (.075,.065,.065)
  s.update(name=('조은빌 · 신안32-6' if idx==2 else '미라클빌리지 · 신안32-3')+' 후보벽',observed_z_max_m=top,panels=[color(0,3.15,base),panel(3.15,top,'light_brick')],base_color_estimate=[.61,.57,.51],ground_opening=dict(u0=.06,u1=.94,height_m=2.65,depth_m=4.0,floor_color=[.035,.19,.09] if idx==2 else [.16,.16,.14],basis='Photographed piloti opening; depth, columns and floor extent visually estimated, interior/residential entry unobserved.'))
  for xx in (.24,.72):
   for zz in (4.4,7.2):s['windows'].append(win(xx,zz,.20,1.5,guard_rails=idx==2))
  if idx==2:
   for zz in (4.5,7.25):s['windows'].append(win(.48,zz,.065,.8))
   s['balconies']=[dict(x_fraction=x,z=z,width_fraction=.23,depth_m=.16,rail_height_m=.6) for x in (.24,.72) for z in (3.72,6.52)]
  s['signs']=[sign('조은빌' if idx==2 else 'Miracle Village',.50,2.91,.43,.5,.32,False,text_color=[.54,.42,.20])]
  if idx==2:s['signs'].append(sign('32-6',.97,1.2,.055,.25,.14,True,background_color=[.02,.04,.11]))
  s['panels'] += [color(0,2.65,base,.48,.065)]
 elif idx in (4,8):
  s.update(name=('무궁화타운C · 안터20-6' if idx==4 else '시그마타운 · 안터20-4')+' 후보 부분벽',observed_z_max_m=min(H,8.1),panels=[panel(0,min(H,8.1))],base_color_estimate=list(red),frame_color=[.73,.72,.67],windows=[win(.23 if idx==4 else .82,2.2,.32,1.15),win(.23 if idx==4 else .82,4.9,.32,1.15)],signs=[vertical('무궁화타운C' if idx==4 else '시그마타운',.62 if idx==4 else .25,7.6,.34)])
  s['height_photo_discrepancy']='Photo has more vertically separated bays than official A26=3. Only lower window motifs and name are referenced. Full photograph is not scaled into official height; additional storeys/roof/identity-height consistency unresolved.'
  for zz in (1.25,3.7,6.3):s['panels'].append(color(zz,zz+.16,(.14,.095,.075)))
 elif idx==5:
  s.update(name='포인세티아 · 신안30 후보벽',observed_z_max_m=8.4,panels=[panel(0,2.9,'stone_tiles'),panel(3.5,8.4)],ground_opening=dict(u0=.12,u1=.95,height_m=2.65,depth_m=4,basis='Photographed parking opening, dimensions/internal depth estimated; no residential entry claim.'),signs=[sign('포인세티아',.5,3.2,.60,.55,.40,False,text_color=[.12,.12,.12])],windows=[win(x,z,.27,1.5,guard_rails=True) for x in (.27,.73) for z in (4.7,7.45)],balconies=[dict(x_fraction=x,z=z,width_fraction=.29,depth_m=.2,rail_height_m=.65) for x in (.27,.73) for z in (4.0,6.75)],base_color_estimate=list(red))
 elif idx==6:
  # GIS10.45m/2floor and the low photographed shop do not establish a full-height facade.
  s.update(name='한솔마트 · 섭골65 후보 하부벽',observed_z_max_m=6.0,panels=[panel(0,6.0,'stone_tiles',tile_width_m=1.1,tile_row_height_m=.55)],windows=[win(.5,1.35,.90,2.1,divisions=10),win(.32,4.1,.23,.65,divisions=4),win(.76,4.1,.18,.65,divisions=4)],signs=[sign('한솔마트',.30,3.10,.55,.65,.42,True,background_color=[.78,.78,.73],text_color=[.48,.015,.025]),sign('LOTTE Super',.76,3.1,.31,.65,.34,True,background_color=[.015,.26,.095]),sign('Billiards Club\nMANIA',.11,5.2,.13,.8,.22,True,background_color=[.62,.61,.55],text_color=[.12,.10,.12])],awnings=[dict(x_fraction=.50,z=2.65,width_fraction=.94,depth_m=.75,drop_m=.25,color=[.015,.22,.18])],base_color_estimate=[.5,.51,.49]);s['height_photo_discrepancy']='Only the low shop wall is referenced; official10.45m body/A26=2 retained. Upper mass and exact roof not photographically established.'
 elif idx==7:
  s.update(name='세종공감·로망미용실 · 섭골66 후보벽',observed_z_max_m=min(H,9.0),panels=[panel(0,min(H,9.0),'stone_tiles',tile_width_m=.75,tile_row_height_m=.52)],windows=[win(.32,1.6,.36,2.1,divisions=3),win(.79,1.6,.29,2.1,divisions=2),win(.32,4.4,.34,1.8,divisions=3),win(.79,4.4,.29,1.8,divisions=3),win(.32,7.4,.34,1.6,divisions=3),win(.79,7.4,.29,1.6,divisions=3)],signs=[sign('세종공감 공인중개사',.5,2.95,.96,.60,.33,True,background_color=[.55,.015,.035],text_color=[.93,.78,.22]),sign('로망 미용실',.5,5.8,.85,.55,.37,True,background_color=[.15,.13,.13])],base_color_estimate=[.48,.46,.42])
 elif idx==9:
  s.update(name='그린하우스 · 모과나무6길5 후보 상부벽',observed_z_min_m=2.3,observed_z_max_m=H,panels=[panel(2.3,H)],windows=[win(.82,4.65,.16,3.5,shape='arch',divisions=1)],signs=[vertical('그린하우스',.48,6.5,.35,(.69,.45,.025))],base_color_estimate=list(red));s['unobserved_scope']+=' Lower2.3m is outside the photo; no entrance/address/plinth reconstruction from that photo.'
 elif idx==10:
  s.update(name='그린원룸 · 모과나무6길7 후보벽',observed_z_max_m=H,panels=[panel(.6,H),color(0,.6,(.38,.36,.32)),color(.325,2.475,(.69,.69,.65),.91,.12)],windows=[win(.10,4.45,.15,2.15,divisions=2)],signs=[vertical('그린원룸',.28,5.55,.34,(.68,.44,.015)),sign('7',.27,1.45,.07,.25,.15,True,background_color=[.12,.055,.13])],base_color_estimate=list(red));s['unobserved_scope']+=' White photographed panel is opaque and represented geometrically; residential function unverified. Alley entrance on a different plane is not reconstructed here.'
 elif idx==11:
  s.update(name='래미안C · 모과나무5길18 후보 창벽',observed_z_max_m=min(H,8.8),panels=[panel(0,min(H,8.8))],windows=[win(x,z,.115,1.25,divisions=2,guard_rails=z<3) for x in (.13,.48,.83) for z in (1.55,4.45,7.35)],air_conditioners=[dict(x_fraction=x,z=z) for x,z in ((.26,2.8),(.61,2.8),(.69,5.6))],base_color_estimate=list(red));s['signs']=[] # C동 name is on a separate unreviewed end wall.
 elif idx==12:
  s.update(name='래미안 · 모과나무7길9 후보 부분벽',observed_z_max_m=min(H,8.2),panels=[panel(.65,min(H,8.2)),color(0,.65,(.08,.08,.08))],windows=[win(.24,z,.27,1.15,divisions=2,guard_rails=z<2) for z in (1.6,4.1,6.6)],signs=[vertical('래미안',.75,7.65,.52),sign('9',.55,1.6,.055,.22,.13,True,background_color=[.055,.04,.13])],air_conditioners=[dict(x_fraction=.08,z=z) for z in (2.8,5.3)],base_color_estimate=list(red));s['unobserved_scope']+=' Recessed door plane/direction not established; no flat front-facing entry invented.'
 # Bound the reference cladding to the visible parking frame, leaving the
 # actual body recess open. Whole-wall panels must not cover that opening.
 if s.get('ground_opening'):
  opening=s['ground_opening'];clipped=[]
  for part in s['panels']:
   if part.get('width_fraction',1)!=1 or part['z0']>=opening['height_m']:clipped.append(part);continue
   for center,width in ((opening['u0']/2,opening['u0']),((1+opening['u1'])/2,1-opening['u1'])):
    side=copy.deepcopy(part);side.update(x_fraction=center,width_fraction=width,z1=min(part['z1'],opening['height_m']));clipped.append(side)
   if part['z1']>opening['height_m']:
    upper=copy.deepcopy(part);upper['z0']=opening['height_m'];clipped.append(upper)
  s['panels']=clipped
 for part in s['panels']:
  if part['material']=='mixed_brick':part['brick_colors']=[[.34,.10,.05,1],[.21,.055,.027,1],[.40,.32,.25,1]]
  if idx==10 and part.get('color')==(.69,.69,.65):part['out']=.19
 if r.get('official_height_m') is None:
  s['dimension_basis']='Facade dimensions/placement visually estimated; existing '+b['height_basis']+' height '+str(H)+'m retained. Official A16 is missing, not a measured building height.'
 # Local display grade only; retain the original DSM and A16 as source values.
 pts=b['points'];a,c=[pts[i] for i in s['edge']];delta=[c[i]-a[i] for i in (0,1)];L=math.hypot(*delta);t=[v/L for v in delta];n=[t[1],-t[0]];mid=[(a[i]+c[i])/2 for i in (0,1)];T=world['terrain']
 def sample_z(x,y):
  xx=max(0,min(T['nx']-1.0001,(x-T['x0'])/T['step']));yy=max(0,min(T['ny']-1.0001,(T['y0']-y)/T['step']));i,j=int(xx),int(yy);fx,fy=xx-i,yy-j;g=T['values'];return g[j][i]*(1-fx)*(1-fy)+g[j][i+1]*fx*(1-fy)+g[j+1][i]*(1-fx)*fy+g[j+1][i+1]*fx*fy
 values=[sample_z(mid[0]+n[0]*d,mid[1]+n[1]*d)-b['ground_z']+.15 for d in (.25,1,2)]
 s['ground_offset_m']=round(min(1.5,max(0,max(values))),2);s['ground_offset_basis']='Provisional local DSM road clearance estimate, original center DSM/A16 retained; not surveyed ground level.'
 camera_height=b['ground_z']+s['ground_offset_m']+H*.52
 camera_distance=next((d for d in (2.5,1.5,.8,.55) if not any(Polygon(other['points']).covers(Point(mid[0]+n[0]*d,mid[1]+n[1]*d)) and other['ground_z']<camera_height<other['ground_z']+other['display_height_m'] for other in world['buildings'])),.55)
 s.update(camera_center=mid,camera_distance=camera_distance,camera_tangent_offset=0,camera_z=H*.52,camera_target_z=H*.52,camera_scale=max(H*1.85,W*1.20),camera_position_basis='Frontal review camera checked outside provisional masses at its height; not actual streetview position. Orthographic scale is horizontal extent.',integration_round='resume_20261028')
 if idx in (2,6):s['night_preview']=True
 if r['model_edge_error_m']>.1:raise ValueError('GIS edge mismatch')
 for part in s['panels']:assert part['z0']>=s.get('observed_z_min_m',0) and part['z1']<=s['observed_z_max_m']+.0001
 specs.append(s)
existing={p['official_id'] for p in profiles}
added=[s for s in specs if s['official_id'] not in existing];replacements={s['official_id']:s for s in specs};profiles=[replacements.get(p['official_id'],p) if p.get('integration_round')=='resume_20261028' else p for p in profiles];profiles.extend(added);p.write_text(json.dumps(profiles,ensure_ascii=False,indent=2)+'\n');(OUT/'new_frontage_ids.json').write_text(json.dumps([s['official_id'] for s in specs],indent=2)+'\n')
print('Added',len(added),'candidate partial wall profiles; total',len(profiles),'walls/',len({p['official_id'] for p in profiles})+3,'some-referenced buildings.')
