"""Photo-proportional roof envelopes; dimensions are assumptions, not surveys."""
import math

def local_point(profile, point):
    dx=point[0]-profile['origin'][0];dy=point[1]-profile['origin'][1]
    return (dx*profile['across'][0]+dy*profile['across'][1],dx*profile['inward'][0]+dy*profile['inward'][1])

def top_height(profile, u, depth):
    width=profile['barrel_width_m']
    if depth<profile['entry_depth_m']-1e-7:height=profile['entry_height_m']
    elif u>width:height=profile['eave_height_m']
    else:height=profile['eave_height_m']+(profile['max_height_m']-profile['eave_height_m'])*(1-(2*max(0,min(width,u))/width-1)**2)
    sky=profile['skylight'];distance=abs(u-sky['center_u_m'])
    if sky['depth0_m']<=depth<=sky['depth1_m'] and distance<=sky['half_width_m']:
        height=max(height,sky['base_height_m']+(sky['peak_height_m']-sky['base_height_m'])*(1-distance/sky['half_width_m']))
    return height

def _clip(points, axis, bound, keep_below):
    if not points:return []
    out=[]
    def inside(p):return p[axis]<=bound+1e-8 if keep_below else p[axis]>=bound-1e-8
    for a,b in zip(points,points[1:]+points[:1]):
        ia,ib=inside(a),inside(b)
        if ia:out.append(a)
        if ia!=ib:
            fraction=(bound-a[axis])/(b[axis]-a[axis]);out.append(tuple(a[k]+fraction*(b[k]-a[k]) for k in (0,1)))
    clean=[]
    for p in out:
        if not clean or math.dist(p,clean[-1])>1e-7:clean.append(p)
    if len(clean)>1 and math.dist(clean[0],clean[-1])<1e-7:clean.pop()
    return clean

def roof_mesh(building, profile, subdivisions=24):
    """Closed triangle-prism pieces preserve the original footprint union.

    Pieces touch/overlap internally; numeric occlusion treats their union as
    opaque. Glass transmission, hidden rear construction and dimensions are
    unmeasured assumptions. Material indices: wall0, roof1, skylight2.
    """
    assert profile['max_height_m']==building['display_height_m'] and subdivisions%2==0
    local=[local_point(profile,p) for p in building['points']];vertices=[];faces=[];materials=[];parts=[];gz=building['ground_z']
    def vertex(u,d,z):
        p=profile['origin'];t=profile['across'];n=profile['inward'];vertices.append((p[0]+t[0]*u+n[0]*d,p[1]+t[1]*u+n[1]*d,gz+z));return len(vertices)-1
    def face(ids,mi):faces.append(tuple(ids));materials.append(mi)
    for tri in building['roof_triangles']:
        original=[local[i] for i in tri]
        for kind in ['entry','barrel','service']:
            poly=_clip(original,1,profile['entry_depth_m'],kind=='entry')
            if kind!='entry':poly=_clip(poly,0,profile['barrel_width_m'],kind=='barrel')
            if len(poly)<3:continue
            area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))/2
            if abs(area)<1e-7:continue
            if area<0:poly.reverse()
            if kind=='barrel':
                # Include the crown explicitly rather than depending on the
                # subdivision grid accidentally sampling the A16 maximum.
                crown=profile['barrel_width_m']/2;refined=[]
                for a,b in zip(poly,poly[1:]+poly[:1]):
                    refined.append(a)
                    if abs(a[1]-profile['entry_depth_m'])<1e-7 and abs(b[1]-profile['entry_depth_m'])<1e-7 and min(a[0],b[0])+1e-7<crown<max(a[0],b[0])-1e-7:refined.append((crown,profile['entry_depth_m']))
                poly=refined
            def height(u,d):
                if kind=='entry':return profile['entry_height_m']
                if kind=='service':return profile['eave_height_m']
                w=profile['barrel_width_m'];return profile['eave_height_m']+(profile['max_height_m']-profile['eave_height_m'])*(1-(2*max(0,min(w,u))/w-1)**2)
            parts.append({'kind':kind,'local_polygon':poly})
            bottom=[vertex(u,d,0) for u,d in poly];face(list(reversed(bottom)),0)
            for a,b in zip(poly,poly[1:]+poly[:1]):
                for k in range(subdivisions):
                    p=tuple(a[j]+(b[j]-a[j])*k/subdivisions for j in (0,1));q=tuple(a[j]+(b[j]-a[j])*(k+1)/subdivisions for j in (0,1));face([vertex(*p,0),vertex(*q,0),vertex(*q,height(*q)),vertex(*p,height(*p))],0)
            center=tuple(sum(p[k] for p in poly)/len(poly) for k in (0,1))
            for b,c in zip(poly,poly[1:]+poly[:1]):
                a=center;indices={}
                for i in range(subdivisions+1):
                    for j in range(subdivisions+1-i):
                        u,d=[a[k]*(1-(i+j)/subdivisions)+b[k]*i/subdivisions+c[k]*j/subdivisions for k in (0,1)];indices[i,j]=vertex(u,d,height(u,d))
                for i in range(subdivisions):
                    for j in range(subdivisions-i):
                        face([indices[i,j],indices[i+1,j],indices[i,j+1]],1)
                        if i+j<=subdivisions-2:face([indices[i+1,j],indices[i+1,j+1],indices[i,j+1]],1)
    sky=profile['skylight'];ends=[]
    for d in [sky['depth0_m'],sky['depth1_m']]:
        ends.append([vertex(sky['center_u_m']-sky['half_width_m'],d,sky['base_height_m']),vertex(sky['center_u_m']+sky['half_width_m'],d,sky['base_height_m']),vertex(sky['center_u_m'],d,sky['peak_height_m'])])
    a,b=ends;face(a,2);face(list(reversed(b)),2)
    for i,j in [(0,1),(1,2),(2,0)]:face([a[i],b[i],b[j],a[j]],2)
    return {'vertices':vertices,'faces':faces,'material_indices':materials,'footprint_parts':parts,'skylight_vertices':[vertices[i] for end in ends for i in end]}
