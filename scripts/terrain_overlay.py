"""Clip an XY polygon to the existing fixed-diagonal terrain mesh.

This improves surface contact only. It adds no spatial or survey accuracy.
"""
import math
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon


def polygons(g):
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for part in g.geoms:yield from polygons(part)


def terrain_mesh(g,T,offset_m):
    verts,faces,lookup=[],[],{}
    bx0,by0,bx1,by1=g.bounds;step=T['step']
    i0=max(0,math.floor((bx0-T['x0'])/step));i1=min(T['nx']-2,math.floor((bx1-T['x0'])/step))
    j0=max(0,math.floor((T['y0']-by1)/step));j1=min(T['ny']-2,math.floor((T['y0']-by0)/step))
    for j in range(j0,j1+1):
        for i in range(i0,i1+1):
            x,y=T['x0']+i*step,T['y0']-j*step
            p=[(x,y),(x,y-step),(x+step,y-step),(x+step,y)]
            zz=[T['values'][j][i],T['values'][j+1][i],T['values'][j+1][i+1],T['values'][j][i+1]]
            for ids in [(0,1,2),(0,2,3)]:
                clipped=g.intersection(Polygon([p[k] for k in ids]))
                if clipped.area<1e-8:continue
                for poly in polygons(clipped):
                    for tri in constrained_delaunay_triangles(poly).geoms:
                        face=[]
                        for xx,yy in list(tri.exterior.coords)[:3]:
                            x1,y1=p[ids[0]];x2,y2=p[ids[1]];x3,y3=p[ids[2]]
                            den=(y2-y3)*(x1-x3)+(x3-x2)*(y1-y3)
                            a=((y2-y3)*(xx-x3)+(x3-x2)*(yy-y3))/den
                            b=((y3-y1)*(xx-x3)+(x1-x3)*(yy-y3))/den
                            z=a*zz[ids[0]]+b*zz[ids[1]]+(1-a-b)*zz[ids[2]]+offset_m
                            key=(round(xx,6),round(yy,6),round(z,6))
                            if key not in lookup:lookup[key]=len(verts);verts.append(key)
                            face.append(lookup[key])
                        a,b,c=[verts[k] for k in face]
                        if (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])<0:face.reverse()
                        faces.append(face)
    return verts,faces
