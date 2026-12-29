"""Paint individual rounds, torn pine bark, compression scars and drift grain."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from layout import rect, STEMS, CENTERS, POCKETS, DRIFTS

rng=np.random.default_rng(210913)
def sat(x): return np.clip(x,0,1)
def rgb(*args): return np.stack(args,axis=-1)
def fall(d,k): return np.exp(-abs(d)*k)
def mix(a,b,t): return a+(b-a)*t[...,None]
tau=np.pi*2

def plates(x,y):
    # Return distance to the nearest edge of a distorted field of bark plates.
    # Each seed also carries its own local flake brightness.
    gx=np.floor(x).astype(int)
    gy=np.floor(y).astype(int)
    field=rng.random((79,91,3),dtype=np.float32)
    best=np.full_like(x,1e5)
    second=best.copy()
    color=np.zeros_like(x)
    for i in (-1,0,1):
        for j in (-1,0,1):
            p=field[(gy+j)%79,(gx+i)%91]
            a=gx+i+.12+.76*p[...,0]-x
            b=gy+j+.12+.76*p[...,1]-y
            d=(a*a+b*b).astype(np.float32)
            color=np.where(d<best,p[...,2]-.5,color)
            second=np.minimum(second,np.maximum(best,d))
            best=np.minimum(best,d)
    return np.sqrt(second)-np.sqrt(best),color

def paint(tile,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    x=(x+.5)/w
    y=(y+.5)/h
    def noise(s,t=None):
        nx=max(2,round(w/s))
        ny=max(2,round(h/(t or s)))
        a=rng.standard_normal((ny,nx),dtype=np.float32)
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    grain=noise(1)
    grit=noise(2.4)
    chips=noise(4.5)
    cast=noise(11)
    patch=noise(26)
    wash=noise(65)
    n=.56*patch+.24*cast+.14*chips+.09*grit+.037*grain
    if tile<7:
        # Long, dark primary fissures separate scaly plates of lighter cork.
        fiber=noise(27,4)
        u=x*w/65+.26*n+.21*wash
        v=y*h/20+.24*n+.38*noise(62,22)+.094*fiber+.035*grit
        d,lift=plates(u,v)
        e,hue=plates(1.55*u+.14*n,1.91*v+.11*grit)
        fissure=fall(d,15)
        cleft=fall(e,22)*sat(.72+.51*fiber+.31*cast)
        crinkle=fall(d-.12,19)*sat(.56-.52*cast)
        density=1-fissure*.87-cleft*.38+crinkle*.31+.13*cast+.24*lift+.15*hue+.09*grit
        a,b=np.gradient(density)
        brightness=96+5*wash+6*patch+7*chips+10*grit+16*grain+8*fiber
        brightness+=lift*34+hue*13+np.clip((a+.22*b)*65,-34,34)
        brightness+=19*crinkle-79*fissure-52*cleft
        rust=sat((noise(21,8)+.46*cast+.44*grit+.14*grain-.74)*1.12)*sat(.93-fissure)
        silver=sat((.74*wash+.59*patch+.42*cast+.22*grain+.65)*.82)
        value=brightness+6*silver+4*rust+2*np.cos(tile*3.55)+(-6,0,10,2,2,7,0)[tile]
        # Vary the warm, sheltered bark against the more bleached
        # flank. Vary exposure by stem and retain the cool cork flakes.
        bleached=sat(.49+.62*np.sin(tau*y+.17*wash+.11*cast))
        value+=(-17,-18,-24,-11,-9,-13,-16)[tile]+bleached*(26,21,17,11,9,3,19)[tile]
        wood=rgb(value+13+30*rust-5*silver,value-1+1*rust,value-12-14*rust+8*silver)
        # Old branch collars interrupt the ridges. Each exposed flank has a
        # separate arrangement of knot eyes and projecting dry lips.
        for j in range(6 if tile<6 else 3):
            a=rng.uniform(.067,.933)
            b=(.25 if j%2 else .75)+rng.uniform(-.117,.117)
            rad=rng.uniform(10,21)
            f=(x-a)*w/rad
            g=(y-b)*h/rad
            radius=np.hypot(f*.87,g)+n*.108+.06*grit
            rim=fall(radius-.92,7)
            knot=60+14*chips+17*grain-27*np.cos(18*radius)+42*sat(1-radius*1.9)
            knot=rgb(knot+20,knot-5,knot-24)
            wood*=1+(.46*fall(radius-1.11,9)-.61*rim)[...,None]
            wood=mix(wood,knot,sat((.84-radius)*7))
        # Sun-bleached knife edge of the cut. The rest of the rim stays dark.
        edge=np.minimum(x,1-x)*w
        wood=mix(wood,rgb(157+15*grain,94+14*grain,52+9*grain),sat(2.6-edge+.84*chips+.51*grain))
        wood*=(1-.22*sat((.21-np.minimum(y,1-y))*6))[...,None]
        if tile==6:
            return wood+8
        # Residual frost around the packed ridge follows the shoulder of the trunk
        # and disintegrates into individual crystals on raised cork scales.
        cold=np.full_like(x,-10)
        if tile in (0,1):
            for j,(stem,side,lo,hi) in enumerate(POCKETS):
                _,near,far,swatch,_=STEMS[stem]
                if swatch!=tile:
                    continue
                t=(near+x*(far-near)-lo)/(hi-lo)
                phase=.14*np.sin(stem*57.)
                center=.5-phase/tau-side*.034+.012*np.cos(t*9+j)
                pocket=np.hypot((t-.5)*1.94,(y-center)/(.052+.009*side))
                cold=np.maximum(cold,.87-pocket+.343*np.sin(23*t+j)+.36*n+.143*grain)
        else:
            # Project the same crests onto adjacent bark. Taper on
            # a noisy, grain-broken margin, with a little windblown rime.
            stem=tile+9
            phase=.14*np.sin(stem*57.)
            cx,cz,r=CENTERS[stem]
            _,near,far,_,_=STEMS[stem]
            station=near+(far-near)*(1-x if stem==12 else x)
            azimuth=tau*y+phase-.5*np.pi
            across=cx+r*np.cos(azimuth)
            for i in (stem-12,stem-11):
                if not 0<=i<=2:
                    continue
                x1,_,r1=CENTERS[11+i]
                x2,_,r2=CENTERS[12+i]
                center=(x1+x2+r1-r2)/2
                ys,offsets,widths,depths=zip(*DRIFTS[i])
                shift=np.interp(station,ys,offsets)
                width=np.interp(station,ys,widths)
                d=np.abs(across-center-shift)
                end=np.minimum(station-ys[0],ys[-1]-station)
                edge=np.minimum(width-d,end)
                reach=(edge-.011)/.041+.59*n+.23*grain+.12*grit
                cold=np.maximum(cold,np.minimum(reach,(np.sin(azimuth)-.16)*3))
        white=220+7*wash+8*chips+14*grain+6*grit
        wood*=1-.22*fall(cold+.1,3)[...,None]
        return mix(wood,rgb(white-7,white-3,white+6),sat((cold+.4)*1.45))
    if tile==7:
        edge=sat((abs(y-.5)-.3)*5)
        value=224+7*wash+5*patch+5*chips+9*grit+10*grain-21*edge
        return rgb(value-7,value-2,value+10)
    # Distinct endgrain. A slight pith offset and asymmetric growth front
    # keep the annuli from becoming regular concentric bullseyes.
    index=tile-8
    if index>=17:
        index=(0,5,6,10,11,12,13,14,15,16)[index-17]
    tone=STEMS[index][4]+(11 if index>14 else 0)
    a=(x-.5)*2
    b=(y-.5)*2
    band=np.hypot(a,b)+.013*cast+.012*grit+.007*grain
    a-=rng.uniform(-.096,.097)
    b-=rng.uniform(-.075,.075)
    r=np.hypot(a,b)
    t=np.arctan2(b,a)
    q=r*(1+.022*np.cos(2*t+tile)+.013*np.sin(5*t+.23*tile)+.007*np.sin(9*t-2*r))
    q+=.0022*chips+.0045*cast+.006*patch
    rings=q*rng.uniform(14,21)+.39*np.sin(q*8.5+index)+.14*np.sin(28*q)
    latewood=fall((rings+.5)%1-.5,10)
    earlywood=fall((rings+.26)%1-.5,9)
    pith=fall(r,60)
    # Fine radial rays through a crosscut with slight vertical saw chatter.
    rays=4*np.sin(t*103+.8*n)+3*np.sin(t*61+.63*patch)
    saw=noise(2,38)*6+3*np.sin(318*a+b*15+3*n)
    value=113+tone+7*wash+6*patch+6*chips+8*grit+12*grain+saw+rays
    value+=16*earlywood-38*latewood-81*pith+11*sat((band-.64)*4)
    # Radial checks, some starting at the perimeter, others at the heart.
    count=int(rng.integers(5,10))
    offset=rng.uniform(0,tau)
    for j in range(count):
        theta=offset+(j+rng.uniform(-.29,.29))*tau/count
        dist=a*np.sin(theta)-b*np.cos(theta)+.0027*chips+.0033*cast+.0014*grain
        dist+=.006*np.sin(r*15+j)*r
        extent=a*np.cos(theta)+b*np.sin(theta)
        start=0 if j%3 else rng.uniform(.42,.84)
        finish=rng.uniform(.36,1.24) if not start else 1.05
        ramp=sat((extent-start)*18)*sat((finish-extent)*25)
        width=rng.uniform(.0024,.0068)
        value+=ramp*(-139*fall(dist,1/width)+17*fall(dist-.014,90))
    value-=18*sat((band-.801)*13)
    face=rgb(value+58,value+3,value-43)
    edge=70+14*wash+12*chips+21*grain+12*grit+11*np.sin(38*t)
    rind=rgb(edge+21,edge-6,edge-21)
    face=mix(face,rind,sat((band-.864)*49))
    face*=1-.28*fall(band-.847,123)[...,None]
    # Darken bark recesses intermittently where the crosscut chips away.
    spall=sat((band-.764+.023*grit+.031*cast)*11)*sat((cast+.34*grit+.3*wash-.51)*1.5)
    face*=1-.28*spall[...,None]
    return face

out=Path(sys.argv[1])/'pine.jpg'
atlas=Image.new('RGB',(2048,1536),(65,52,43))
for tile in range(35):
    x,y,w,h=rect(tile)
    tile_data=np.clip(paint(tile,w-10,h-10)[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(tile_data,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.save(out,quality=93,subsampling=1)
