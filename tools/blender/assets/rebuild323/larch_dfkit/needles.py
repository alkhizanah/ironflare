"""Prepare the 019 larch atlases with system Python before running larch.py.
Every needle cluster grows from one of the branchlet strokes. Paint is procedural.
"""
from pathlib import Path
from random import Random
from math import sin,cos,pi,hypot
import numpy as np
from PIL import Image,ImageDraw
TEMP=Path.home()/'ssd/tmp/larch_dfkit'
W,H,SS=448,768,2


def needle_tile(idx):
    rng=Random(19011+idx)
    u=rng.uniform
    im=Image.new('RGBA',(W*SS,H*SS),(78,94,49,0));draw=ImageDraw.Draw(im)
    def scale(col,k):
        return tuple(min(255,max(0,int(x*k))) for x in col)
    def color(a,b,k):
        return tuple((x+(y-x)*k) for x,y in zip(a,b))
    def pt(p):
        return (round(p[0]*SS),round((H-1-p[1])*SS))
    def line(a,b,c,width):
        draw.line([pt(a),pt(b)],fill=c,width=max(1,round(width*SS)))
    def stem(a,b,w0,w1):
        dx,dy=b[0]-a[0],b[1]-a[1]
        n=hypot(dx,dy)
        def side(p,s):
            return pt((p[0]-s*dy/n,p[1]+s*dx/n))
        def strip(c,s,t):
            draw.polygon([side(a,w0*s),side(b,w1*s),side(b,w1*t),side(a,w0*t)],fill=c)
        strip((72,49,29),-.5,.5)
        strip((134,85,44),-.35,.4)
        strip((169,123,71),.19,.36)
    leaves=[]
    deep=[(54,69,31),(57,73,35),(58,73,39),(65,76,37),(70,80,37),(67,83,40)][idx]
    light=[(113,128,49),(122,137,61),(111,131,55),(134,147,62),(142,151,67),(138,152,62)][idx]
    def rosette(p,d,diam,tone,lush):
        col=color(deep,light,tone)
        x,y=p
        # A soft fan of fine tapered needles rises from a single short shoot.
        for i in range(lush):
            a=d+u(-1.62,1.62)
            if i%6==0:a+=u(-.98,.98)
            length=diam*u(.46,1.21)
            tip=(x+cos(a)*length,y+sin(a)*length)
            skew=u(-2,2)
            ax=x+cos(a)*length*.47+skew
            ay=y+sin(a)*length*.47
            k=u(.64,1.21)
            width=u(1.33,2.92)
            nx=-sin(a)*width*.54;ny=cos(a)*width*.54
            draw.polygon([pt((x,y)),pt((ax+nx,ay+ny)),pt(tip),pt((ax-nx,ay-ny))],
                         fill=scale(col,k))
            if i%3==0:line((ax,ay),tip,scale(col,k*1.23),1.)
        if u(0,1)<.65:
            line(p,(x+cos(d)*3,y+sin(d)*3),scale((112,79,36),u(.68,1)),2.5)
    def shoot(path,width,tone,lush):
        for j,(a,b) in enumerate(zip(path,path[1:])):
            dx,dy=b[0]-a[0],b[1]-a[1]
            d=np.arctan2(dy,dx)
            n=max(1,int(hypot(dx,dy)/(10.1 if idx%3==0 else 8.)))
            z=j/(len(path)-1)
            stem(a,b,width*(1-z)+1.6,width*(1-z-1/(len(path)-1))+1.6)
            for i in range(n):
                t=(i+u(.03,.89))/n
                along=(j+t)/(len(path)-1)
                if along<.15 and rng.random()<.68:continue
                offset=u(-3.,3.)
                p=(a[0]+dx*t+offset,a[1]+dy*t+u(-2,2))
                key=tone+along*.34+u(-.12,.13)
                leaves.append((p,d+u(-.62,.62),u(19,35)*(.8+.2*along),min(1,max(key,0)),lush))
        leaves.append((path[-1],d,25.,min(1,tone+.52),lush+5))
    phase=u(-3,3)
    def central(t):
        return (W*.5+(9*sin(t*12+phase)+6*sin(t*26))*sin(t*pi),5+t*(H-46))
    trunk=[central(i/18) for i in range(19)]
    for j,(a,b) in enumerate(zip(trunk,trunk[1:])):stem(a,b,12-j*.46,11.54-j*.46)
    for j in range(13+idx%3):
        root=u(.01,.033)+j/(13+idx%3)*.862
        x,y=central(root)
        side=1 if j%2==0 else -1
        reach=(1-.77*root**1.9)*u(134,183)
        length=min((H-47-y)*.94,u(107,219))
        shade=u(.02,.24)+.32*root
        def branch(t):
            return (x+side*reach*(t+.086*sin(t*pi)),y+length*(.67*t+.33*t*t)+sin(t*14)*2)
        for k in range(3+idx%2):
            t0=u(.097,.19)+k*.173
            a=branch(t0)
            sign=(-1)**k
            dx=side*min(194-abs(a[0]-W/2),u(43,101)*(1-root*.56)) if sign>0 else side*u(-11,29)
            dy=min(H-45-a[1],u(51,116)) if sign<0 else u(4,54)
            shoot([a,(a[0]+dx*.61+u(-7,7),a[1]+dy*.58+u(-5,5)),(a[0]+dx,a[1]+dy)],2.8,shade,13)
        shoot([branch(k/6) for k in range(7)],4.3,shade+.03,15)
    shoot(trunk[3:],6.,.17,15)
    for args in leaves:rosette(*args)
    im=im.resize((W,H),Image.Resampling.LANCZOS)
    pixels=np.asarray(im).copy()
    pixels[pixels[:,:,3]<20,:3]=[84,99,44]
    pixels[:,:,:3]=np.minimum(pixels[:,:,:3]*[1.,1.015,1.139],255)
    return Image.fromarray(pixels)


def bark():
    w,h=448,2048
    rng=np.random.default_rng(78361)
    def noise(a,b):
        return np.asarray(Image.fromarray(rng.normal(0,1,(b,a)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
    Y,X=np.indices((h,w),dtype='f')
    X/=w;Y/=h
    grain=noise(w,h)
    patch=noise(95,144)
    warp=noise(13,29)*.12+noise(33,96)*.083+noise(133,511)*.052+.028*grain
    x=X*16+warp+.18*noise(7,14)
    y=Y*36+noise(42,105)*.056+.021*patch
    def code(i,j):return np.sin(i*378.47+j*752.13+84.)*3514.8%1.
    a=np.zeros_like(x);b=a.copy()
    f0=np.full_like(x,8.);f1=f0.copy()
    for i in [-1,0,1]:
        for j in [-1,0,1]:
            p=np.floor(x)+i;q=np.floor(y)+j
            d=(x-p-.5-.74*(code(p,q)-.5))**2+(y-q-.5-.91*(code(p+77,q)-.5))**2
            a=np.where(d<f0,p,a);b=np.where(d<f0,q,b)
            f1=np.where(d<f0,f0,np.minimum(d,f1));f0=np.minimum(d,f0)
    margin=np.sqrt(f1)-np.sqrt(f0)
    plate=np.clip((margin-.027)*9,0,1)
    cinnamon=code(a,b+5)*.47+.29*patch+.22*noise(78,122)
    dry=noise(32,68)*.44+.55*patch+.3*noise(144,346)
    flake=np.clip((dry-.51)*2,0,1)
    base=np.array([115,98,86])+np.array([22,-3,-19])*cinnamon[:,:,None]
    base+=(np.array([45,53,52])*flake[:,:,None])
    edge=np.roll(plate,-1,1)-np.roll(plate,1,1)
    k=24*edge+17*grain+10*noise(164,261)+12*patch+27*(code(a,b)-.5)+11*noise(311,139)
    k-=18*np.exp(-np.abs(np.sin((x*1.7+.12*noise(63,111))*pi))*9.)
    out=base*(.45+.55*plate)[:,:,None]+k[:,:,None]
    out+=(np.array([-7,4,-9])*np.exp(-Y*24)[:,:,None])
    return Image.fromarray(np.clip(out,0,255).astype('uint8')[::-1])


if __name__=='__main__':
    TEMP.mkdir(exist_ok=True,parents=True)
    atlas=Image.new('RGBA',(3*W,2*H))
    for idx in range(6):
        patch=needle_tile(idx)
        print(idx,round((np.asarray(patch)[:,:,3]>95).mean(),3),flush=True)
        atlas.paste(patch,(idx%3*W,idx//3*H))
    atlas.save(TEMP/'rosettes.png')
    bark().save(TEMP/'scales.jpg',quality=94,subsampling=0)
