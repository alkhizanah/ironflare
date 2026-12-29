"""Paint Dryopteris pinnae from separate pinnules and tapered vascular axes.

One shared 1024² atlas. Colours and proportions are local botanical parameters.
The bottom strip holds the fibrous crown and unfolding scales.
"""
from math import cos, sin, pi
from random import uniform as R, seed
import json
import numpy as np
from PIL import Image
from paint import Art, work

seed(7106)
sheet=Image.new('RGBA',(1024,1024))
layout={}

def place(a,key,x,y):
    sheet.paste(Image.fromarray(a.a[::-1]),(x,y))
    layout[key]=[(x+.5)/1024,1-(y+a.h-.5)/1024,(a.w-1)/1024,(a.h-1)/1024]

def pinna(canvas,origin,length,angle,side,colour,spread,arc):
    # Each pinna has its own costa, a scimitar profile and unequal paired lobes.
    dx,dy=side*cos(angle),sin(angle)
    def branch(t):
        offset=4*arc*t*(1-t)-length*(.336*t**2.65-.091*t)
        return (origin[0]+length*t*dx,origin[1]+length*t*dy+offset)
    count=max(3,round(11.7*length/100))
    for i in range(count):
        for flip in (-1,1):
            t=(i+(.46 if flip>0 else .05)+R(-.034,.034))/count
            p=branch(t)
            size=spread*(1-t**2.14)**.53*R(.91,1.13)
            shift=(.23+.78*t)*size
            q=(p[0]+dx*shift-side*dy*flip*size,
               p[1]+dy*shift+abs(dx)*flip*size)
            canvas.leaf(p,q,min(.575*length/count,size*.52)*R(.91,1.22),
                        colour,side*flip*R(.3,1.9),'fern',R(.94,1.075))
    for j in range(5):
        start,end=branch(j/5),branch((j+1)/5+.02)
        canvas.leaf(start,end,max(1.35,spread*(.31-.037*j)),colour,0,'needle',1.05)
    canvas.leaf(branch(.82),branch(1.09),min(4.1,spread*.47),colour,0,'fern',1.1)

def frond(index,col,pairs,start,age):
    a=Art(248,878)
    def shaft(t):
        return 123.5+sin(t*pi)*(13*sin(4*t+index)+5*cos(8*t+index))
    for i in reversed(range(pairs)):
        for side in (-1,1):
            p=max(0,(i+(.37 if side==1 else .02)+R(-.095,.095))/pairs)
            t=start+(.971-start)*(1-(1-p)**1.17)
            origin=(shaft(t),t*872)
            profile=(.51+.456*sin(pi*p**.72))*(1-p**2.92)**.74
            length=R(95,109)*profile
            if age:
                length*=1.067 if side<0 else .84
            radians=.223+.345*p+.473*p**3+R(-.062,.057)
            # Developing blades transition from the sheltered stipe's cool green
            # to translucent chartreuse tips. Mature pinnae take on olive edges.
            amount=t*t*(3-2*t)
            if index==2:
                colour=np.array((115,145,29))*(1-amount)+amount*np.array(col)
                colour+=np.array([12,11,4])*sin(pi*t)
            else:
                colour=np.array(col)*(.82+.243*amount)
                colour[0]+=(12 if age else 6)*p**2
            colour=colour*R(.957,1.052)
            if age and p>.82:
                colour+=np.array([24,-3,-6])*((p-.82)/.18)**1.3
            pinna(a,origin,length,radians,side,colour,
                  (17.83-12.3*p**3)*R(.93,1.06),R(2.6,8.7)*profile)
    a.leaf((shaft(.954),.954*872),(123.5,873),4.1,col,.48,'fern',1.16)
    # Longitudinal highlight, umber scales at the base, pale terminal rachis.
    for y in range(873):
        t=y/872
        rad=1.78+4.13*(1-t)**1.84
        for x in range(117-18,131+18):
            u=(x-shaft(t))/rad
            if abs(u)>1:continue
            tone=.8+.22*cos(2.18*u)+.127*sin(2.9*u)+R(-.043,.043)
            rgb=np.array([105+65*t,120+64*t,47+21*t])
            w=(max(0,1-t/.114))**1.6
            a.a[y,x,:3]=np.clip(((1-w)*rgb+w*np.array([106,63,28]))*tone,0,255)
            a.a[y,x,3]=255
    for i in range(16):
        t=R(.01,.09)
        a.leaf((shaft(t),872*t),(shaft(t)+R(-8,8),t*872+R(7,21)),
               R(.7,1.9),(152,96,42),1,'needle',R(.62,1.13))
    place(a,'fern'+str(index),index*256+4,4)

def crown(index):
    a=Art(176,128)
    for i in range(110):
        angle=R(-1.33,1.33)
        length=R(39,79)*(1.38-.3*abs(angle))
        left=88+R(-21,21)
        base=(left,R(0,9))
        tip=(min(174,max(2,left+length*sin(angle))),length*cos(angle))
        a.leaf(base,tip,R(2.5,7.4),[(107,66,34),(126,80,42),(83,52,30)][i%3],
               R(-6,6),'ovate',R(.73,1.58))
    for i in range(50):
        left=R(45,131)
        a.leaf((left,0),(left+R(-35,35),R(8,48)),R(.7,2.7),
               (118,72,34),R(-4,4),'needle',R(.65,1.68))
    place(a,'crown'+str(index),index*184+4,890)

for i,parameters in enumerate([
        ((81,105,49),21,.195,True),((86,110,47),20,.208,False),
        ((197,229,43),18,.209,False),((83,108,53),21,.196,True)]):
    frond(i,*parameters)
for i in range(3):crown(i)
# Bleed nearest pigment into transparent space to avoid black fringes on mip edges.
pixels=np.array(sheet)
seen=pixels[:,:,3]>0
for _ in range(4):
    old=seen.copy()
    for axis,d in ((0,1),(1,-1),(0,-1),(1,1)):
        added=np.roll(old,d,axis=axis)&~seen
        pixels[added,:3]=np.roll(pixels[:,:,:3],d,axis=axis)[added]
        seen|=added
Image.fromarray(pixels).save(work/'106.png',compress_level=8)
(work/'106.json').write_text(json.dumps(layout))
