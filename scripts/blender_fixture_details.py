"""Small source-observed utility-pole motifs; all dimensions remain conditional."""
import math


def add_observed_utility_details(cylinder,face,fixture,details,black,yellow):
 x,y=fixture['xy'];gz=fixture['ground_z'];top=fixture['height_m'];style=fixture['photo_geometry_fit']['pole_style'];radius0=style['base_diameter_m']/2;radius1=style['top_diameter_m']/2
 dx,dy=details['arm_direction_xy'];reach=details['crossarm_reach_m'];levels=details['insulator_level_heights_m']
 end=(x+dx*reach,y+dy*reach)
 cylinder((*end,gz+min(levels)-.16),(*end,gz+max(levels)+.16),.028,.028,black,10)
 for h in levels:
  cylinder((x,y,gz+h),(end[0],end[1],gz+h),.025,.025,black,10)
  cylinder((end[0]+dx*.03,end[1]+dy*.03,gz+h),(end[0]+dx*.21,end[1]+dy*.21,gz+h),.065,.055,black,12)
  r=radius0+(radius1-radius0)*h/top+.008
  cylinder((x,y,gz+h-.035),(x,y,gz+h+.035),r,r,black,16)
 # The visible warning wrap is a motif, not a measured stripe layout.
 low,high=details.get('hazard_wrap_height_m',[.12,1.4])
 rlo=radius0+(radius1-radius0)*low/top+.004;rhi=radius0+(radius1-radius0)*high/top+.004
 cylinder((x,y,gz+low),(x,y,gz+high),rlo,rhi,black,32)
 for stripe in range(-3,5):
  for i in range(32):
   angles=[i*math.tau/32,(i+1)*math.tau/32];ends=[]
   for theta in angles:
    lo=max(low,stripe*.42+theta/math.tau*.8);hi=min(high,stripe*.42+theta/math.tau*.8+.21)
    if hi<=lo:break
    points=[]
    for h in (lo,hi):
     r=radius0+(radius1-radius0)*h/top+.006;points.append((x+r*math.cos(theta),y+r*math.sin(theta),gz+h))
    ends.append(points)
   if len(ends)==2:face([ends[0][0],ends[1][0],ends[1][1],ends[0][1]],yellow)
