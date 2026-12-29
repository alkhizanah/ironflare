"""Cocos nucifera. Paint a continuous curved bark strip and separate ranks
of wind-split pinnae. No photos or other sampled images are used here.
"""
from math import pi,tau,sin,cos,hypot
from pathlib import Path
import sys
from random import Random
import numpy as np
from PIL import Image

work=Path(sys.argv[1])
random=Random(2768)
rand=random.uniform
rng=np.random.default_rng(143)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def mix(a,b,x):return a+(b-a)*x[...,None]
def paint_trunk():
    # Distributed scars, widely spaced on older wood and compressed toward
    # the growing tip. A periodic field curls each scar around the bole.
    w,h=432,2048
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u=x/(w-1)
    v=y/(h-1)
    def noise(dx,dy=None):
        q=rng.standard_normal((round(h/(dy or dx)),round(w/dx)),dtype=np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust=noise(1)
    grain=noise(2)
    rough=noise(4)
    spots=noise(10)
    stain=noise(28)
    broad=noise(71)
    tooth=noise(1.5,19)
    dry=noise(4,41)
    growth=[-12]
    while growth[-1]<h+34:
        growth.append(growth[-1]+rand(43,63)*(1-.503*growth[-1]/h))
    s=np.interp(y,growth,np.arange(len(growth)))
    scars=s+.147*np.sin(u*tau+np.sin(s*.623))+.067*np.sin(u*2*tau+s*.36)+.021*np.sin(u*tau*6+s*.721)
    scars+=.024*spots+.008*grain+.034*stain
    q=(scars+.5)%1-.5
    j=np.round(scars).astype(int)
    thick=rng.uniform(.061,.153,len(growth)+1)[j]
    thick*=np.clip(1+.36*spots+.26*stain,.4,1.7)
    z=np.minimum(.97,sat((thick-abs(q))*22))
    color=14*grain+10*dust+10*dry+6*spots+7*rough+10*tooth+11*stain+12*broad
    color+=rng.normal(0,11,len(growth)+1)[j]
    color+=21*edge(q+.187,11)-26*edge(q-.128,12)-51*z-18*edge(q,14)
    color-=34*edge(q-.266+.026*rough,39)*sat(.68*spots+.64*stain+.4)
    color+=16*sat(-q*.5+.3*stain)
    # Vertical fiber cracks, and dark old growth at the heel.
    spike=abs(np.sin(u*201+.051*rough+.136*stain+.176*broad))
    color-=78*edge(spike,6)*sat(.9*dry+.16*tooth-.12)
    color-=59*sat(-tooth+.41*rough-1.23)
    rgb=np.array((117,104,85))+color[...,None]*[1,.93,.84]
    moss=sat((.13-v)*10+.18*stain+.093*rough-.36)
    rgb=mix(rgb,np.array((85,77,36))+color[...,None]*.8,moss)
    rgb=mix(rgb,np.array((78,48,23))+color[...,None]*.77,sat((v-.858)*8+.113*stain))
    heel=sat((.168-v)*7)
    splits=abs(np.sin(78*u+ .048*rough+.22*stain+.66*broad))
    rgb+=heel[...,None]*np.stack([20+tooth*11-72*edge(splits,7),
                                17+tooth*10-65*edge(splits,7),26+tooth*10-61*edge(splits,7)],-1)
    rgb-=35*sat((.073-v)*16)[...,None]
    rgb=np.clip(rgb,0,255).astype(np.uint8)
    Image.fromarray(rgb[::-1]).save(work/'cortex.jpg',quality=94,subsampling=1)

def pinna(pixels,a,b,radius,bend,base,tip,weather=0,twist=0):
    """A tapered lanceolate leaflet with a folded central vein, desiccated
    margin and a wandering ragged tip. Coordinates are in unfolded leaf space.
    """
    x,y=a
    dx,dy=b[0]-x,b[1]-y
    n=hypot(dx,dy)
    pad=abs(bend)+radius+5
    l=max(0,int(min(a[0],b[0])-pad))
    r=min(pixels.shape[1],int(max(a[0],b[0])+pad))
    low=max(0,int(min(a[1],b[1])-pad))
    high=min(pixels.shape[0],int(max(a[1],b[1])+pad))
    yy,xx=np.mgrid[low:high,l:r].astype(np.float32)
    xx-=x
    yy-=y
    t=(dx*xx+dy*yy)/(n*n)
    s=sat(t)
    wave=twist*np.sin(s*tau*1.29)
    v=(dx*yy-dy*xx)/n-bend*4*s*(1-s)-wave
    w=radius*((1-s**1.62)**.71)*(.617+.545*np.sin(2.65*s))
    w+=.21*np.sin(s*tau*6+twist)
    m=(abs(v)<w)&(t>=0)&(t<1)
    if not m.any():return
    f=s[m]
    g=v[m]/w[m]
    d=abs(g)
    streak=.097*np.sin(g*9.63+2*f+twist)+.07*np.cos(g*24.1-2*f)
    glint=.96+.127*np.sign(g)+.14*edge(g,13)+.26*edge(d-.914,27)+streak+.06*np.sin(10*f+twist)
    glint+=rng.normal(0,.035,len(f))
    rgb=mix(np.asarray(base),np.asarray(tip),f**1.51)*glint[:,None]
    rgb+=edge(.023-g,9)[:,None]*[38,31,3]
    rgb+=edge(.93-d,19)[:,None]*[17,11,0]
    if weather:
        sun=sat((weather+f-.992+.014*np.sin(9*g))*18)
        rgb=mix(rgb,np.array([160,113,51])*glint[:,None],sun)
    block=pixels[low:high,l:r]
    block[m,:3]=rgb.clip(1,255).astype(np.uint8)
    block[m,3]=255

def frond(idx,forest,grad,count):
    p=np.zeros((976,352,4),np.uint8)
    c=(p.shape[1]-1)/2
    for k in range(count-1,-1,-1):
        for sign in (-1,1):
            f=max(.001,(k+(.35 if sign==1 else 0)+rand(-.11,.11))/count)
            t=(.074+.781*f) if idx>=2 else (.106+.862*f)
            if k>4 and k<count-4 and random.random()<(.059 if idx==0 else .025):continue
            w=(.633+.38*sin(pi*f**.698))*(1-f**3.49)**.52
            w*=rand(.849,1.025)
            if random.random()<.053:w*=rand(.47,.76)
            y=9+945*t
            x=c+sign*161*w
            advance=((.53+.74*f+.67*f**2) if idx>=2 else (.195+.132*f+.39*f**2))*w*168
            tip=max(y+25,min(972-8*(sin(k*3.86+sign)+1),y+advance+rand(-11,15)))
            x=c+sign*max(9,abs(x-c))
            light=rand(.76,1.19)*(.83+.255*f)
            base=np.array(forest)*light+np.array([5,-4,-4])*sin(k*1.93)
            outer=np.array(grad)*light
            dry=rand(.015,.182) if idx==0 or random.random()<.046 else 0
            bend=sign*(rand(-7,20) if idx<2 else rand(-11,15))*w
            width=rand(.88,1.22)*(10.96-4.58*f**2)*(37/count)
            pinna(p,(c+sign*1.7,y),(x,tip),width,bend,base,outer,dry,rand(-1.4,1.6))
    if idx>=2:
        for i in range(7):
            point=(c+4*(i-3),959+13*cos(4*i))
            pinna(p,(c,733+i*9),point,4.1,(i-3)*3.72,
                  np.array(forest),np.array(grad),0,1.02)
    # Pale longitudinal ridge over a darker green petiole.
    for y in range(974):
        u=y/974
        radius=2.2+6.3*(1-u)**1.09+7.7*max(0,1-u/.205)
        for x in range(155,197):
            s=(x-c)/radius
            if abs(s)>1:continue
            sun=.83+.17*cos(s*3.41)+.16*sin(2*s)+rand(-.042,.042)
            old=np.array([114,75,33])*(1-u)+np.array([243,206,64])*u
            young=np.array([115,129,31])*(1-u)+np.array([198,205,59])*u
            rgb=old if idx<2 else young
            p[y,x,:3]=np.clip((rgb+np.array([26,26,7]))*sun,0,255).astype(np.uint8)
            p[y,x,3]=255
    return p

def sheath(k):
    p=np.zeros((148,208,4),np.uint8)
    for i in range(126):
        x=rand(53,152)
        y=rand(32,145) if i<60 else rand(33,100)
        j=x+rand(-.45,.45)*y
        intensity=rand(.48,1.31)
        pinna(p,(x,0),(max(4,min(205,j)),y),rand(1.1,7.5),rand(-6,10),
              np.array([77,43,18])*intensity,np.array([163,115,67])*intensity,0,rand(-1,1))
    return p

paint_trunk()
sheet=np.zeros((1152,1440,4),np.uint8)
for i,prof in enumerate([((73,69,22),(103,95,34),34),
                          ((91,92,50),(123,124,56),38),
                          ((82,91,42),(113,123,43),39),
                          ((81,103,17),(144,168,27),39)]):
    sheet[6:982,360*i+4:360*i+356]=frond(i,*prof)
for i in range(6):
    sheet[992:1140,240*i+16:240*i+224]=sheath(i)
# Preserve edge color under linear filtering and mip reduction.
seen=sheet[:,:,3]>0
for _ in range(6):
    last=seen.copy()
    for axis,d in ((1,1),(0,-1),(1,-1),(0,1)):
        flood=(~seen)&np.roll(last,d,axis)
        sheet[flood,:3]=np.roll(sheet[:,:,:3],d,axis)[flood]
        seen|=flood
sheet[~seen,:3]=(81,95,22)
Image.fromarray(sheet[::-1]).save(work/'palm.png',compress_level=6)
