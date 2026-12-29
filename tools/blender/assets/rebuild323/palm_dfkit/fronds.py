"""Paint tapered coconut leaflets, rachises, old sheaths and scarred bark.
All surfaces are generated offline and shared by the three mesh tiers."""
from pathlib import Path
from random import Random
from math import sin,cos,pi
from PIL import Image,ImageDraw
import numpy as np

TEMP=Path.home()/'ssd/tmp/palm_dfkit'
W,H,S=320,704,3


def tile(key):
    rng=Random(76817+key)
    u=rng.uniform
    paper=Image.new('RGBA',(W*S,H*S))
    brush=ImageDraw.Draw(paper)
    def color(c,k):
        return tuple(max(1,min(255,round(v*k))) for v in c)
    def polygon(pts,c):
        brush.polygon([(round(x*S),round((H-1-y)*S)) for x,y in pts],fill=c)
    def stroke(a,b,w,c):
        brush.line([(round(x*S),round((H-1-y)*S)) for x,y in (a,b)],fill=c,width=max(1,round(w*S)))
    def spine(t):
        return W/2+3*sin(pi*t)*sin(8*t+key),3+t*(H-9)
    palette=[(89,86,39),(84,88,42),(104,89,46),(79,90,44),(91,98,44),
             (86,106,42),(90,109,32),(116,136,29),(90,61,33)]
    base=palette[key]
    old=key<=2
    # Each of the separated pinnae has a shaded half, lit ridge and long
    # ragged point. Their span and forward rake vary along each midrib.
    if key<8:
        count=(49,51,43,52,49,54,48,46)[key]
        start=.104 if old else .072
        for side in (-1,1):
            for j in reversed(range(count)):
                t=start+(.962-start)*(j+u(.04,.74))/count
                if rng.random()<(.063 if old else .022):continue
                x,y=spine(t)
                length=(.21+.79*sin(pi*(t-.03))**.68)*u(124,151)
                if key>=6:length*=1.-.52*t**3
                if rng.random()<(.10 if old else .03):length*=u(.41,.81)
                rake=(.135+.44*t*t+(.97 if key>=6 else .17 if key>=3 else 0))*u(.77,1.22)
                forward=min((H-8-y)*u(.56,.99),length*rake)
                bend=u(-13,8)
                crimp=u(-3,3)
                broken=rng.random()<(.17 if old else .032)
                breadth=u(5.65,8.7) if old else u(6.0,9.5)
                c=color(base,u(.65,1.29)*(.80+.27*t))
                if old and rng.random()<.079:c=(157,123,55)
                def vertex(a,s):
                    width=breadth*(.81+.27*sin(a*pi))*(1-a**(5 if broken else 2.45))
                    return (x+side*length*(a+.094*sin(pi*a)),
                            y+forward*(a+.13*sin(pi*a))+bend*sin(pi*a)+crimp*sin(2*pi*a)+s*width)
                for k in range(9):
                    a=k/9;b=(k+1)/9
                    tint=(.74+.25*sin(pi*a)+.29*a)*u(.92,1.06)
                    c1=c if not (broken and k>=7) else (158,116,48)
                    for s in (-1,1):
                        polygon([vertex(a,0),vertex(b,0),vertex(b,s),vertex(a,s)],
                                color(c1,tint*(1.12 if s>0 else .88)))
                    stroke(vertex(a,0),vertex(b,0),.92,color(c1,tint*1.6))
                    if k<7:stroke(vertex(a,-1),vertex(b,-1),.76,color(c1,tint*.54))
    else:
        # Frayed remains of a previous petiole clasping the crown.
        for j in range(13):
            x=u(-102,102)
            w=u(26,62)
            reach=u(208,521)
            polygon([(W*.5+x*.64,2),(W*.5+x-w*.54,reach*.47),(W*.5+x*1.35,reach),
                     (W*.5+x+w*.54,reach*.47),(W*.5+x*.64+w,2)],color(base,u(.74,1.61)))
        for j in range(83):
            x=u(-68,68)
            L=u(.43,.96)
            reach=u(-42,42)
            width=u(4.2,20)
            c=color(base,u(.48,1.49))
            def strand(t):
                return W*.5+x*(1+.67*t)+reach*sin(2*t),H*(.008+L*t)
            for i in range(12):
                a=i/12
                stroke(strand(a),strand(a+1/12),width*(1-a),color(c,u(.78,1.17)))
    for j in range(80):
        t=j/80
        a,b=spine(t),spine(t+1/80)
        w=2.12+14*(1-t)**1.23+16*(1-t)**10
        gold=(205,169,57) if old else (182,164,41)
        if key==8:gold=(108,77,39)
        if t<.16:gold=color(gold,.61+2.43*t)
        stroke(a,b,w+1.4,color(gold,.47))
        stroke(a,b,w,color(gold,.86))
        stroke((a[0]-.2*w,a[1]),(b[0]-.2*w,b[1]),.36*w,color(gold,1.29))
    out=np.asarray(paper.resize((W,H),Image.Resampling.LANCZOS)).copy()
    out[out[:,:,3]<16,:3]=base
    return Image.fromarray(out)


def bark():
    w,h=384,1792
    rng=np.random.default_rng(89862)
    def noise(a,b):
        return np.asarray(Image.fromarray(rng.normal(0,1,(b,a)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
    v,u=np.indices((h,w),dtype='f')
    v/=h;u/=w
    grit=noise(w,h)
    fibre=noise(97,42)
    # The lateral sinusoid keeps the scars continuous around the UV seam.
    phase=(26*v+14*v*v+.21*np.sin(55*v)+.113*np.sin(2*pi*u+21*v)
           +.077*np.sin(4*pi*u-8*v)+.029*noise(16,127)+.017*noise(104,330)+.011*grit)
    d=phase-np.floor(phase)
    def bell(x):
        return np.exp(-x*x)
    cut=bell((d-.4)/.092)
    lip=bell((d-.548)/.087)
    cracks=np.maximum(0,noise(128,42)-1.)*49
    freckle=noise(43,128)
    grey=18*noise(12,65)+15*noise(26,104)+16*freckle+28*grit+17*fibre
    grey+=31*lip-(64+20*fibre)*cut-29*bell((d-.27)/.19)-cracks
    grey-=19*bell(v/.072)+53*bell((1-v)/.118)+12*v
    grey-=48*np.exp(-np.abs(np.sin(2*pi*(u*35+.024*noise(14,37))))*6)*bell(v/.113)
    tint=np.array([119,107,90])+grey[:,:,None]
    tint+=np.array([9,9,-6])*np.clip(1-v*11+fibre*.21,0,1)[:,:,None]
    return Image.fromarray(np.clip(tint,6,255).astype('uint8')[::-1])


if __name__=='__main__':
    TEMP.mkdir(exist_ok=True,parents=True)
    atlas=Image.new('RGBA',(3*W,3*H))
    for k in range(9):atlas.paste(tile(k),(k%3*W,k//3*H))
    atlas.save(TEMP/'fronds.png',compress_level=7)
    bark().save(TEMP/'scars.jpg',quality=92)
