"""Coconut palm bark unwrapped around the trunk and hand-shaped pinnae in eight ages."""
from PIL import Image,ImageDraw
from plan import *
from math import sin,cos,pi
import numpy as np
import random
rng=np.random.default_rng(43052)
def noise(w,h):
    a=rng.normal(size=(h,w)).astype('f')
    return np.asarray(Image.fromarray(a).resize((512,1024),Image.Resampling.BICUBIC))
def sat(a):return np.clip(a,0,1)
def tint(a,t):return np.float32(a)*t[...,None]
def blend(a,b,f):return a+(np.float32(b)-a)*sat(f)[...,None]
def bell(a):return np.exp(-a*a)
def bark():
    y,x=np.mgrid[:1024,:512].astype('f')
    y=1-(y+.5)/1024;x=(x+.5)/512
    # Nonuniform old abscission scars, warmer sun-exposed crests and
    # continuous lengthwise fibres interrupted by lichen and weather cracks.
    rough=noise(512,1024)
    mottling=noise(21,84)+.58*noise(72,280)
    vertical=noise(115,36)+.51*noise(223,41)
    field=31*y+15*y*y+.25*np.sin(2*np.pi*x+16*y)+.097*noise(3,27)+.042*noise(13,92)+.031*rough
    d=field-np.rint(field)
    shadow=bell(d/.123)
    ridge=bell((d+.175)/.091)
    color=1.03-.46*shadow+.162*ridge+.108*mottling+.082*vertical+.143*rough+.088*noise(12,183)
    color-=.3*sat(-1.31-vertical+.2*rough)
    color*=1-.51*sat((y-.771)*5)-.137*bell(y/.132)
    out=tint((106,89,70),color)
    out=blend(out,tint((55,42,27),color),sat(.33+.5*noise(32,92)+.05*rough)*shadow)
    out=blend(out,tint((144,133,113),color),sat(.2+.27*mottling+.1*rough))
    lichen=sat(.48+.32*noise(25,80)+.18*mottling+.18*rough)
    out=blend(out,tint((82,74,33),color),lichen*sat((.103-y)*14))
    for _ in range(53):
        dx=x-rng.uniform(.01,.99)
        span=rng.uniform(.003,.021)
        dy=y-rng.uniform(.04,.94)
        line=bell((dx+.004*np.sin(dy*251)+.0008*rough)/.00155)*bell(dy/span)
        out*=1-.71*line[...,None]
    return Image.fromarray(np.uint8(np.clip(out,0,255))).convert('RGBA')

def color(rgb,f=1):
    return tuple(min(255,max(0,round(a*f))) for a in rgb)+(255,)
def leaflet(i):
    rnd=random.Random(43000+i)
    # Supersample both the narrow midrib and damaged leaflet tips.
    scale=3;W,H=768*scale,256*scale
    palette=[(108,101,55),(89,89,44),(96,104,48),(101,109,50),
             (87,100,39),(89,107,29),(104,119,30),(95,69,37)]
    hue=palette[i]
    a=Image.new('RGBA',(W,H),(*hue,0))
    pen=ImageDraw.Draw(a)
    def draw(pts,col):
        pen.polygon([(u*W,v*H) for u,v in pts],fill=col)
    for k in (-1,1):
        count=[27,33,34,31,33,33,31,14][i]
        # Each leaf has two faces, a raised centre vein and a rough worn tip.
        for j in range(count-1,-1,-1):
            if (i<2 or i==7) and rnd.random()<.075:continue
            t=(j+rnd.uniform(-.19,.17))/count
            x=.118+t*.813+rnd.uniform(-.007,.007)
            amp=(.232+.755*max(0,sin(pi*(.118+.898*t)))**.65)*rnd.uniform(.75,1.04)
            if rnd.random()<.115:amp*=rnd.uniform(.48,.86)
            length=.468*amp
            reach=(.103+.074*t+.023*sin(4*pi*t)+rnd.uniform(-.037,.032))*(.57+.55*amp)
            if i in (4,5,6):reach*=1.3
            reach=min(.993-x,reach)
            bow=rnd.uniform(.011,.031)
            width=((.81 if i<=1 else .84 if i<=4 else .96)/count)*rnd.uniform(.65,1.14)*(.83+.2*amp)
            def point(s,side=0):
                u=x+s*reach+bow*sin(pi*s)
                u+=width*.5*side*(.84+sin(pi*s)*.4)*(1-s**3.15)
                return u,.5+k*length*s
            base=rnd.uniform(.8,1.24)*(.86+.17*t)
            c=hue
            if (i<=2 and rnd.random()<.105) or i==7:c=(121,96,39) if i!=7 else (71,49,29)
            if i in (5,6):base*=1.035
            sections=[0,.22,.51,.78,.95,1]
            for l,r,f in [(-1,.1,.78),(.06,1,1.12),(-.066,.082,1.41)]:
                draw([point(t,l) for t in sections]+[point(t,r) for t in sections[::-1]],color(c,base*f))
            if i<2 and rnd.random()<.46:
                s=rnd.uniform(.65,.925)
                draw([point(s,-1),point(s,1),point(1)],color((144,115,59),base))
    for low,high,col in [(-1,1,(86,66,23)),(-.83,.41,(166,131,46)),(-.52,-.06,(217,191,82))]:
        draw([(0,.5+.054*low),(.36,.5+.022*low),(.993,.5+.006*low),
              (.993,.5+.006*high),(.36,.5+.022*high),(0,.5+.054*high)],color(col,.87 if i==7 else 1))
    a=a.resize((768,256),Image.Resampling.LANCZOS)
    # Preserve the hue of narrow leaflets under bilinear texture filtering.
    b=np.array(a)
    b[b[:,:,3]<13,:3]=hue
    return Image.fromarray(b)

TMP.mkdir(exist_ok=True)
atlas=Image.new('RGBA',(2048,1024))
atlas.paste(bark(),(0,0))
for i in range(8):atlas.paste(leaflet(i),PATCH[i][:2])
atlas.save(TMP/(ID+'.png'),compress_level=5)
