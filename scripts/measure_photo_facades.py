"""Conditional image-plane estimates, with explicit pixels and scale assumptions.
No field survey or hidden dimensions are inferred by this script.
"""
import json
import math
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/dimension_fit_20261028';OUT.mkdir(exist_ok=True)
RAW=ROOT/'data/raw/aside/overnight/objects'
HAND='a9623f5576ee926452666cafd115cd2bdfaa0809d0be466456546a4b813126f3.png'
UPPER='d3d8f54b4f930a05437fed054e068e14ef25797633b287d987b666838e8c2534.png'
CHAEUM='d8aee1bfcb87b5e1e0ef3f2451d8376c1ab3e196e8821ea41f94ae2508f3b320.png'
world=json.loads((ROOT/'data/processed/world_scene.json').read_text());bmap={b['official_id']:b for b in world['buildings']}
profiles=json.loads((ROOT/'data/processed/facade_overrides.json').read_text())


def homogeneous(p):return np.r_[p,1.]
def project(H,points):
    a=np.c_[np.asarray(points,float),np.ones(len(points))]@H.T
    return a[:,:2]/a[:,2:]
def line(a,b):return np.cross(homogeneous(a),homogeneous(b))
def intersection(a,b):
    q=np.cross(a,b);return q[:2]/q[2]
def wall_width(a1):
    spec=next(s for s in profiles if s['official_id']==a1)
    return math.dist(*[bmap[a1]['points'][i] for i in spec['edge']])
def image_chart(image,H,name,width,height):
    scale=100
    chart=np.array([[scale,0,0],[0,-scale,height*scale],[0,0,1.]])@H
    dst=cv2.warpPerspective(image,chart,(round(width*scale),round(height*scale)),borderValue=(40,40,40))
    for x in range(1,math.ceil(width)):
        cv2.line(dst,(x*scale,0),(x*scale,dst.shape[0]),(70,200,240),1)
        cv2.putText(dst,str(x)+'m',(x*scale+2,18),cv2.FONT_HERSHEY_SIMPLEX,.4,(0,0,0),1)
    for z in range(1,math.ceil(height)):
        y=round((height-z)*scale);cv2.line(dst,(0,y),(dst.shape[1],y),(70,200,240),1)
        cv2.putText(dst,str(z)+'m',(3,y-3),cv2.FONT_HERSHEY_SIMPLEX,.4,(0,0,0),1)
    cv2.imwrite(str(OUT/name),dst)
    return chart


# Handoryeong: a rectangular window supplies two orthogonal vanishing points.
# The facade edge and partially grass-covered wall base are manually identified.
quad=np.array([[1195,919],[2214,878],[2295,1587],[1156,1360]],float)
vh=intersection(line(quad[0],quad[1]),line(quad[3],quad[2]))
vv=intersection(line(quad[0],quad[3]),line(quad[1],quad[2]))
principal=np.array([1440.,900.]);f2=-(vh-principal)@(vv-principal)
assert f2>0
f=math.sqrt(f2);K=np.array([[f,0,principal[0]],[0,f,principal[1]],[0,0,1.]])
invK=np.linalg.inv(K);rh=invK@homogeneous(vh);rh/=np.linalg.norm(rh);rv=invK@homogeneous(vv);rv/=np.linalg.norm(rv)
normal=np.cross(rh,rv);normal/=np.linalg.norm(normal)
if normal@invK@homogeneous(principal)<0:normal=-normal
B=np.stack([rh@invK,rv@invK,normal@invK])
if project(B,[[1500,900]])[0,0]<project(B,[[1400,900]])[0,0]:B[0]*=-1
if project(B,[[1400,800]])[0,1]<project(B,[[1400,900]])[0,1]:B[1]*=-1
left=np.array([750.,936.]);right=intersection(line(vh,left),line(vv,[2425,900]))
ground=np.array([900.,1525.]);reference=project(B,[left,right,ground]);width=wall_width('2003226185913452493500000000')
scale=width/(reference[1,0]-reference[0,0]);H_hand=np.array([[scale,0,-reference[0,0]*scale],[0,scale,-reference[2,1]*scale],[0,0,1.]])@B
hand_image=cv2.imread(str(RAW/HAND));upper_image=cv2.imread(str(RAW/UPPER))
image_chart(hand_image,H_hand,'hand_rectified_source.png',width,10)

# Two screenshots from the same panorama differ by camera rotation. Feature
# correspondences transfer the upper view; they are not independent viewpoints.
def register(source,target):
    sift=cv2.SIFT_create(nfeatures=4000)
    def features(im):
        small=cv2.resize(im,None,fx=.5,fy=.5);gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
        mask=np.full(gray.shape,255,np.uint8);mask[-300:,:340]=0;mask[:,1300:]=0;mask[:90,1050:]=0
        return sift.detectAndCompute(gray,mask)
    ks,ds=features(source);kt,dt=features(target)
    matches=cv2.BFMatcher().knnMatch(ds,dt,k=2);good=[a for a,b in matches if a.distance<.70*b.distance]
    src=np.float32([ks[m.queryIdx].pt for m in good])*2;dst=np.float32([kt[m.trainIdx].pt for m in good])*2
    H,mask=cv2.findHomography(src,dst,cv2.RANSAC,4.0);inliers=mask.ravel().astype(bool)
    error=np.linalg.norm(project(H,src[inliers])-dst[inliers],axis=1)
    assert sum(inliers)>40 and float(np.median(error))<2
    return H,dict(matches=len(good),inliers=int(sum(inliers)),median_pixel_error=float(np.median(error)),same_pano_not_independent=True)
upper_to_hand,registration=register(upper_image,hand_image)
H_upper=H_hand@upper_to_hand
image_chart(upper_image,H_upper,'hand_upper_rectified_source.png',width,17.7)

hand_features={
 'sign':[[850,669],[1828,462],[1838,778],[828,861]],
 'ground_window_left':[[735,935],[1180,920],[1140,1344],[690,1256]],
 'ground_window_right':quad.tolist(),
 'lamp_mounts':[[968,646],[1090,620],[1240,580],[1425,545],[1636,497]],
 'lamp_heads':[[935,599],[1058,563],[1221,530],[1400,483],[1623,418]],
 'head_width_segments':[[[913,596],[958,602]],[[1037,558],[1080,566]],[[1195,522],[1247,531]],[[1373,478],[1428,487]],[[1592,408],[1654,423]]],
}
hand_metric={k:project(H_hand,v).tolist() for k,v in hand_features.items() if k!='head_width_segments'}
hand_metric['apparent_head_width_m']=[float(np.linalg.norm(np.diff(project(H_hand,p),axis=0))) for p in hand_features['head_width_segments']]

# Fit a common bracket depth/rise to the five heads, conditional on each arm
# extending perpendicular to the wall and the inferred camera intrinsics.
rx=B[0]@K;rz=B[1]@K
translation=scale*(rx*reference[0,0]+rz*reference[2,1]+normal)
P=K@np.column_stack((rx,rz,-normal,translation)) # coordinates: wall-x,z,out
mounts=np.asarray(hand_metric['lamp_mounts']);heads=np.asarray(hand_features['lamp_heads'])
def project3(points):
    q=np.c_[np.asarray(points),np.ones(len(points))]@P.T
    return q[:,:2]/q[:,2:]
def head_residual(params):
    depth,rise=params
    xyz=np.c_[mounts[:,0],mounts[:,1]+rise,np.full(5,depth)]
    return (project3(xyz)-heads).ravel()
fit=least_squares(head_residual,[.4,.15],bounds=([0,-.2],[1.2,.8]))
depth,rise=fit.x
head_xyz=np.c_[mounts[:,0],mounts[:,1]+rise,np.full(5,depth)]
observed_spans=np.array([np.linalg.norm(np.subtract(*segment)) for segment in hand_features['head_width_segments']])
def width_residual(params):
    a=head_xyz.copy();b=head_xyz.copy();a[:,0]-=params[0]/2;b[:,0]+=params[0]/2
    return np.linalg.norm(project3(a)-project3(b),axis=1)-observed_spans
wfit=least_squares(width_residual,[.3],bounds=([.1],[.8]))
bracket_fit=dict(depth_m=float(depth),rise_m=float(rise),head_width_m=float(wfit.x[0]),
    head_reprojection_rms_px=float(np.sqrt(np.mean(head_residual(fit.x)**2))),
    width_projection_rms_px=float(np.sqrt(np.mean(width_residual(wfit.x)**2))),
    projection_matrix_x_z_out=P.tolist(),
    assumptions='All5arms normal to same candidate wall, shared bracket rise/depth and head width; camera/window/ground assumptions above. Head thickness and tilt not recovered.',
    field_measurement=False)

# Chaeum: reference rectangle uses the GIS width and maximum A16 height.
# The lower corners and virtual top-right are extrapolated where occluded or
# lower than the maximum roof. This is explicitly conditional, not surveyed.
sx,sy=2880/1996,1800/1248
quad_ch=np.array([[824,340],[1520,348],[1665,1100],[745,1050]],float)*[sx,sy]
wc=wall_width('2014226164123452450900000000');hc=bmap['2014226164123452450900000000']['display_height_m']
H_ch=cv2.getPerspectiveTransform(quad_ch.astype(np.float32),np.array([[0,hc],[wc,hc],[wc,0],[0,0]],np.float32))
chaeum_image=cv2.imread(str(RAW/CHAEUM));image_chart(chaeum_image,H_ch,'chaeum_rectified_source.png',wc,hc)
window_boxes=[[1242,1032,156,116],[1415,1032,143,116],[1705,1032,123,116],[2069,1032,139,116],
 [1260,857,146,116],[1428,857,135,116],[1694,861,124,112],[2039,857,139,116],
 [1278,701,134,95],[1433,702,132,94],[1685,702,123,95],[2008,699,150,109],[1291,542,137,111]]
window_metrics=[]
for x,y,w,h in window_boxes:
    pts=project(H_ch,[[x,y],[x+w,y],[x+w,y+h],[x,y+h]])
    window_metrics.append(dict(center=pts.mean(axis=0).tolist(),width=float((np.linalg.norm(pts[1]-pts[0])+np.linalg.norm(pts[2]-pts[3]))/2),height=float((np.linalg.norm(pts[3]-pts[0])+np.linalg.norm(pts[2]-pts[1]))/2),source_box=[x,y,w,h]))
report=dict(method_references=['https://www.robots.ox.ac.uk/~vgg/publications/1999/Criminisi99/criminisi99.pdf','https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html'],
 hand=dict(source=str((RAW/HAND).relative_to(ROOT)),upper_source=str((RAW/UPPER).relative_to(ROOT)),known_gis_width_m=width,source_window_corners=quad.tolist(),vanishing_horizontal=vh.tolist(),vanishing_vertical=vv.tolist(),inferred_focal_px=f,principal_point_assumed=principal.tolist(),reference_left=left.tolist(),reference_right=right.tolist(),ground_reference=ground.tolist(),image_to_wall=H_hand.tolist(),upper_image_to_wall=H_upper.tolist(),rotation_registration=registration,source_pixels=hand_features,metrics=hand_metric,bracket_fit=bracket_fit,
   limits=['Candidate GIS wall correspondence is not independently confirmed.','Rectilinear projection, square pixels, centered principal point and orthogonal window edges assumed.','Grass partly obscures base; selected ground point is approximate.','Lamp heads/arms are off the wall plane: returned widths/heights are apparent plane projections, not actual3D depth or certified size.','Camera intrinsics/field measurements unavailable; do not claim centimeter accuracy.']),
 chaeum=dict(source=str((RAW/CHAEUM).relative_to(ROOT)),known_gis_width_m=wc,official_max_height_m=hc,source_reference_quad=quad_ch.tolist(),image_to_wall=H_ch.tolist(),windows=window_metrics,
   limits=['Highest visible left wall is conditionally aligned to maximum GIS15.35m, not verified eave height.','Base corners and virtual top-right require extrapolation where cars/roof steps obscure the rectangle.','Window boxes include frame/trim and are manually reviewed ROI annotations.','Rear/setback depth is unobserved; horizontal divisions and roof-front shape are source-derived only.']))
(OUT/'photo_measurements.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'hand_inferred_focal_px':f,'hand_sign_metric_corners':hand_metric['sign'],'lamp_mount_heights':[p[1] for p in hand_metric['lamp_mounts']],'bracket_fit':bracket_fit,'rotation_registration':registration,'chaeum_window_count':len(window_metrics)},ensure_ascii=False,indent=2))
