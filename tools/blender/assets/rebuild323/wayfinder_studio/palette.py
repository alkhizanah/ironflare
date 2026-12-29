"""Weathered larch, graphite steel, and granular alpine snow."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,boards,charts
rng=np.random.default_rng(9142)
def sat(x):return np.clip(x,0,1)
def cut(x,k):return np.exp(-k*abs(x))
def color(x,c):return x[...,None]*[1.,.87,.705]+np.array(c)
def blend(a,b,x):return a+(b-a)*x[...,None]
def paint(kind,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u,v=(x+.5)/w,(y+.5)/h
    def grain(dx,dy=None):
        q=rng.normal(size=(max(2,round(h/(dy or dx))),max(2,round(w/dx)))).astype(np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust=grain(1)
    fine=grain(2.1)
    rough=grain(4.4)
    fleck=grain(9)
    wash=grain(23)
    large=grain(72)
    edge=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    if kind=='snow':
        q=257+15*fine+17*dust+11*rough+11*fleck+12*wash+12*large
        q-=36*sat(-.75*rough-.51*fleck-.48*fine-1.23)
        return np.stack([q-12,q-4,q+18],-1)
    if kind in ('shoe','iron','plate','washer','bolt','rear'):
        q=6*large+6*wash+7*rough+11*fine+16*dust
        r=np.hypot(u-.5,v-.5)
        if kind=='bolt':
            return color(q*.73+19*v+51*cut(r-.395,34),(108,110,115))
        if kind=='iron':
            return color(q*.61,(63,65,69))
        if kind=='plate':
            return color(q*.77+14*v,(87,91,96))
        if kind=='shoe':
            a=color(q-39*sat((.53-v)*6)+18*v,(65,68,70))
            r=np.hypot(u-.5,v-.593)
            # Bent-over lip and square corner folds.
            a+=((35*cut(v-.963,92)+36*cut(edge-.035,77)-28*cut(edge,44)))[...,None]
            a-=cut(r-.111,14)[...,None]*31
            r=r*2.8
        else:
            a=color(q*.78+21*v,(68,71,74) if kind=='rear' else (47,49,51))
            a+=((29*cut(edge-.065,29)-45*cut(edge,39)))[...,None]
        b=color(q*.63+32*v-31*cut(r-.32,21)+47*cut(r-.275,51),(86,90,96))
        b+=((55*cut(r-.18,29)*(v>.48)-35*cut(r-.226,49)))[...,None]
        if kind=='rear':
            b+=((41*cut(r-.21,18)+24*sat(.54+1.22*(v-.5))))[...,None]
        if kind=='shoe':
            b-=29*cut(r-.292,24)[...,None]
        return blend(a,b,sat((.343-r)*92))
    if kind=='end':
        d=np.hypot((u+.63)*.259,(v-.17))+.006*rough+.004*fine+.016*wash
        value=14*dust+10*fine+7*wash+8*np.cos(d*203)-39*cut(np.sin(d*99),6)
        value-=61*cut(v-.195-.086*u-.004*rough,220)
        return color(value-47*cut(edge,24),(111,77,43))
    back=kind.startswith('back')
    post=kind.startswith('shaft')
    fillet=kind=='edge'
    if post:
        tint=(77,55,38)
        knots=[(.276,.34,.155),(.729,.79,.098),(.848,.44,.139)]
    elif fillet:
        tint=(123,85,50)
        knots=[]
    else:
        row=int(kind[-1])
        tint=([(116,90,67),(102,78,59),(108,84,65)] if back else
              [(115,81,50),(114,86,58),(109,79,52)])[row]
        knots=[[(.69,.54,.156),(.23,.245,.055)],[(.202,.516,.143),(.734,.699,.068)],
               [(.132,.42,.085),(.72,.818,.091)]][row]
    # Bend the earlywood and dark latewood lines around each knot.
    lane=v+.018*large+.006*wash+.004*rough+.005*grain(41,12)
    blemish=np.zeros_like(lane)
    for cx,cy,scale in knots:
        dx=(u-cx)*w/h
        dy=v-cy+.043*dx
        rr=np.hypot(dx*.93,dy)/scale+.052*rough+.016*fine
        lane-=dy*.94*np.exp(-.56*np.hypot(dx*.47,dy)/scale)
        blemish+=26*cut(rr-1.263,10)-48*cut(rr-.98,7)-39*cut(rr-.64,8)-54*cut(rr,.96)
        blemish-=45*cut(dy+.005*rough,213)*cut(dx,4)
    ring=lane*(44 if post else 58)+.71*grain(61,14)+.32*wash
    bands=11*np.cos(ring)+9*np.sin(1.647*ring)+5*np.sin(3.12*ring)
    run=grain(94,4)
    hair=grain(40,1.46)
    value=bands+10*run+11*hair+10*dust+9*fine+5*fleck+6*large+blemish
    split=abs(np.sin(1.29*ring+.09*fine))
    value-=59*cut(split,5)*sat(grain(121,7)+.11)
    value+=25*cut(split-.42,5)*sat(grain(27,6)+.03)
    value-=27*cut(v,21)+19*cut(1-v,26)+19*cut(np.minimum(u,1-u),71)
    if not (post or fillet):
        l,r,z=boards[row]
        a=(u*(r-l)+l)/.22
        for k in (-1,1):
            dx=abs(a-k*.112/.22)
            dy=abs(v-.485)
            value-=74*cut(np.maximum(0,np.maximum(dx,dy)-.167),17)
            value-=37*cut(dx+.009*rough,19)*sat((.47-v)*10)
        value-=27*cut(1-v,12)
        for i in range(8):
            cx=rng.choice((0,1))
            line=rng.uniform(.08,.91)
            length=rng.uniform(.034,.274)
            d=v-line+.007*fleck+.008*large+.004*rough
            value-=62*cut(d,104)*sat((length-abs(u-cx))*24)
        if back:value-=42*cut(a,2)
    if post:
        value+=11*grain(92,6)
        for _,_,z in boards:
            value-=34*cut(.412+u*2.153-z,17)
    timber=color(value*(.813 if back else 1),tint)
    frost=sat((.61*rough+.47*fine+.6*dust+.44*hair-1.98)*1.81)
    return blend(timber,color(13*dust+11*wash,(177,151,118)),frost)
canvas=Image.new('RGB',(W,H))
for name,(x,y,w,h) in charts.items():
    pixels=np.clip(paint(name,w-10,h-10)[::-1],0,255).astype(np.uint8)
    canvas.paste(Image.fromarray(np.pad(pixels,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
canvas.resize((1152,960),Image.Resampling.LANCZOS).save(Path(sys.argv[1])/'wayfinder.jpg',quality=94,subsampling=1)
