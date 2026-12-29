"""Offline needle, bark and snow painting for the high Alpine spruce.
Run via system Python before starting Blender. No source image is required.
"""
from pathlib import Path
from random import Random
from math import cos,sin,pi,hypot
from PIL import Image,ImageDraw,ImageFilter
import numpy as np

TEMP=Path.home()/'ssd/tmp/spruce_dfkit'
W,H,SS=320,512,2


def spray(key):
    # The three rows share the same fork network. A dry twig, a light dusting
    # and the matching mantle of powder occupy distinct regions of the atlas.
    typ=key%3
    rng=Random(36720+typ)
    u=rng.uniform
    r=np.random.default_rng(777+typ)
    def noise(w,h):
        return np.asarray(Image.fromarray(r.normal(0,1,(h,w)).astype('f')).resize((W,H),Image.Resampling.BICUBIC))
    ink=Image.new('RGBA',(W*SS,H*SS))
    pen=ImageDraw.Draw(ink)
    drift=Image.new('L',ink.size)
    cap=ImageDraw.Draw(drift)
    def xy(p):return (round(p[0]*SS),round((H-1-p[1])*SS))
    def tint(c,a):return tuple(max(0,min(255,round(x*a))) for x in c)
    def line(a,b,w,c):pen.line((xy(a),xy(b)),fill=c,width=max(1,round(w*SS)))
    def powder(a,b,thickness,taper):
        for j in range(21):
            mix=j/20
            x=(a[0]+(b[0]-a[0])*mix)*SS
            y=(H-1-a[1]-(b[1]-a[1])*mix)*SS
            R=thickness*SS*(1-mix*taper)*(1+.124*sin(x*.212+y*.062)+.115*cos(y*.129))
            cap.ellipse((x-R,y-R,x+R,y+R),fill=255)
    def twig(a,b,w,colour):
        L=hypot(b[0]-a[0],b[1]-a[1])
        dx,dy=(b[0]-a[0])/L,(b[1]-a[1])/L
        nx,ny=-dy,dx
        bulge=u(-2.2,3.5)
        count=max(14,int(L*.88))
        line(a,b,w*.28,(78,54,35))
        line(a,b,1.5,(133,94,54))
        for j in range(count):
            t=(j+u(.02,.8))/count
            x=a[0]+t*dx*L+nx*bulge*sin(pi*t)
            y=a[1]+t*dy*L+ny*bulge*sin(pi*t)
            q=w*(.78+.22*sin(t*3.41))*u(.83,1.18)
            for side in (-1,1):
                reach=q*side*u(.63,1.04)
                forward=q*u(.45,1.25)
                head=(x+nx*reach+dx*forward,y+ny*reach+dy*forward)
                tone=tint(colour,u(.70,1.27)*(.79+.35*t))
                line((x,y),head,u(1.6,2.55),tone)
                if j%4==0:
                    line(((x+head[0])*.5,(y+head[1])*.5),head,.64,tint(tone,1.35))
            line((x,y),(x+dx*q+nx*.21*q,y+dy*q+ny*.21*q),1.7,tint(colour,u(.72,1.27)))
        if rng.random()<.24:
            x,y=xy(b);pen.ellipse((x-3,y-4,x+3,y+4),fill=(119,87,45))
    sway=u(7,16)
    def vein(t):
        return (W*.5+sway*sin(pi*t)*sin(t*8+typ),3+t*(H-31))
    for j in range(30):
        t=j/30
        a,b=vein(t),vein(t+1/30)
        line(a,b,13-9*t,(54,37,26))
        line(a,b,7-6*t,(99,73,50))
    tone=[(70,77,47),(65,70,49),(77,79,49)][typ]
    # Alternating drooping sprays leave irregular deep slots along both sides.
    for j in range(15+typ):
        side=(-1)**j
        t=.035+.80*(j+u(-.18,.24))/(14+typ)
        a=vein(t)
        w=u(83,129)*(1-.70*t*t)
        length=min(u(107,191)*(1-.34*t),H-a[1]-30)
        def fork(q):
            return (a[0]+side*w*(q*1.35-.35*q*q),a[1]+length*(.52*q+.48*q*q))
        c=tint(tone,u(.79,1.2))
        for k in range(4):line(fork(k/4),fork((k+1)/4),6-k*.8,(79,57,38))
        for k in range(6):
            q=.15+.119*k+u(-.016,.016)
            base=fork(q)
            ex=base[0]+side*(u(14,43) if k%2 else u(-19,-3))
            ey=base[1]+u(37,73)*(1-.22*q)
            twig(base,(max(17,min(W-19,ex)),min(H-22,ey)),u(8,12),tint(c,u(.8,1.11)))
        twig(fork(.18),fork(.68),u(10,14),c)
        twig(fork(.62),fork(1),u(9,13),tint(c,1.1))
        if j%4!=typ:
            f=.303+.188*sin(j*63.35+typ)
            powder(a,fork(f),21*(1-.39*t),.68)
    twig(vein(.79),vein(1),12,tint(tone,1.12))
    for j in range(16):
        t=.079+.045*j
        if j==4+typ or j==12-typ:continue
        w=(25+11*cos(t*17+typ))*(1-.41*t)
        powder(vein(t),vein(t+.067),w,.25)
    rgb=np.asarray(ink.resize((W,H),Image.Resampling.LANCZOS)).copy()
    Y,X=np.indices((H,W))
    warps=2.6*noise(28,41)+1.21*noise(70,131)+.68*noise(W,H)
    alpha=np.asarray(drift.resize((W,H),Image.Resampling.LANCZOS))[np.clip(np.rint(Y+warps).astype('i'),0,H-1),np.clip(np.rint(X+np.roll(warps,27,0)).astype('i'),0,W-1)].copy()
    alpha[:6]=0;alpha[-5:]=0
    soft=np.asarray(Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(4.7))).astype('f')/255
    slope=np.roll(soft,-4,0)-np.roll(soft,4,0)+.66*(np.roll(soft,-3,1)-np.roll(soft,3,1))
    luma=6*noise(23,41)+8*noise(67,98)+6*noise(W,H)+44*slope-27*(1-soft)
    frost=np.clip(np.array([242,247,251])+luma[:,:,None],0,255).astype('uint8')
    if key>=6:
        rgb[:,:,:3]=frost;rgb[:,:,3]=alpha
    elif key>=3:
        rgb[:,:,:3]=np.where((alpha>102)[:,:,None],frost,rgb[:,:,:3]*(1-.38*soft[:,:,None]))
        rgb[:,:,3]=np.maximum(alpha,rgb[:,:,3])
    if key<6:rgb[rgb[:,:,3]<18,:3]=[61,69,45]
    return Image.fromarray(rgb)


def bark():
    w,h=320,1280
    rng=np.random.default_rng(36981)
    def noise(a,b):
        return np.asarray(Image.fromarray(rng.normal(0,1,(b,a)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
    Y,X=np.indices((h,w),dtype='f')
    X/=w;Y/=h
    grain=noise(w,h)
    patch=noise(95,144)
    warp=noise(13,29)*.12+noise(33,96)*.083+noise(133,511)*.052+.028*grain
    x=X*21+warp+.18*noise(7,14)
    y=Y*50+noise(42,105)*.056+.021*patch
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
    base=np.array([111,94,79])+np.array([21,-3,-13])*cinnamon[:,:,None]
    base+=(np.array([29,34,31])*flake[:,:,None])
    edge=np.roll(plate,-1,1)-np.roll(plate,1,1)
    k=24*edge+17*grain+10*noise(164,261)+12*patch+27*(code(a,b)-.5)+11*noise(311,139)
    k-=18*np.exp(-np.abs(np.sin((x*1.7+.12*noise(63,111))*pi))*9.)
    out=base*(.38+.62*plate)[:,:,None]+k[:,:,None]
    out+=(np.array([-7,4,-9])*np.exp(-Y*24)[:,:,None])
    return Image.fromarray(np.clip(out,0,255).astype('uint8')[::-1])



if __name__=='__main__':
    TEMP.mkdir(exist_ok=True,parents=True)
    atlas=Image.new('RGBA',(3*W,3*H))
    for i in range(9):
        patch=spray(i)
        print(i,round((np.asarray(patch)[:,:,3]>95).mean(),3),flush=True)
        atlas.paste(patch,(i%3*W,i//3*H))
    atlas.save(TEMP/'sprays.png')
    bark().save(TEMP/'scales.jpg',quality=93,subsampling=0)
