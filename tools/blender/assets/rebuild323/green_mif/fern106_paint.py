"""An original atlas of four Dryopteris fronds and a small scaly rhizome."""
import os
from pathlib import Path
from random import Random
from math import sin, cos, pi, hypot
from PIL import Image, ImageDraw
import numpy as np

out = Path(os.environ["TMPDIR"]) / "green_mif"
out.mkdir(exist_ok=True)
seed = Random(1984)
u = seed.uniform
size = 2048
canvas = Image.new("RGBA", (size, size))
brush = ImageDraw.Draw(canvas)


def tint(rgb, f=1., lift=0):
    return tuple(max(0, min(255, round(x*f + lift))) for x in rgb)


def cord(a, b, width, col):
    brush.line([a,b], col, width=max(1,round(width)))


def scale(a, b, width, base, curve, teeth=0, root=False):
    """A small pinnule, with two differently lit sides and a tapering vein."""
    x,y = a
    dx,dy = b[0]-x, b[1]-y
    length = max(1, hypot(dx,dy))
    def at(t,w):
        side = (curve*t*(1-t)*4 + width*w*(sin(t*pi)**.62) *
                (1.11-.33*t)*(1+teeth*sin(6*pi*t)))/length
        return x+t*dx+dy*side, y+t*dy-dx*side
    n = 10
    for d,amount in [(-1,.85),(1,1.1)]:
        poly = [at(i/n,d) for i in range(n+1)]
        brush.polygon(poly + [at(i/n,0) for i in range(n-1,0,-1)], tint(base,amount))
        if d>0:
            brush.line(poly[3:10], tint(base,1.32,12), width=1)
    brush.line([at(i/n,0) for i in range(9)],tint(base,1.04,18),width=2 if root else 1)
    if root:
        brush.line([at(i/n,-.42) for i in range(1,8)],tint(base,.53),width=1)


def frond(tile, palette, count, bare):
    x0 = 256+512*tile
    phase = u(0,6)
    def rachis(t):
        return x0+sin(2*pi*t)*sin(phase)*5, 2047-2037*t

    # Alternate pinnae carrying separate, tapered and incised secondary leaflets.
    for row in range(count):
        for side in [-1,1]:
            f = (row + (.39 if side==1 else 0) + u(-.16,.16))/count
            t = bare + f*(.987-bare)
            a = rachis(t)
            length = (1-.95*max(0,f)**2.4)*(.71+.29*sin(min(1,max(0,f)*2.15)*pi/2))
            length *= u(.82,1.035) if row%7 else u(.71,1.01)
            span = length*215
            rake = .28+.47*f+.15*f*f+u(-.12,.15)+.084*sin(row*2.87)
            arch = u(-.032,.113)
            def axis(q):
                return a[0]+side*span*q, a[1]-span*(rake*q+arch*4*q*(1-q))
            col = tint(palette,(.71+.40*t+.12*sin(pi*t))*u(.83,1.15))
            if tile==0 and t>.91:
                col = (144,134,65)
            number = max(3,round(span/16.0))
            for j in range(number):
                for d in (-1,1):
                    r=(j+(.31 if d>0 else .03)+u(-.13,.13))/number*.88+.032
                    p = axis(r)
                    depth = (13+21*length**.55)*(.85+.17*sin(pi*r))*(1-.57*r**2)*u(.76,1.15)
                    angle = .31+.47*r+u(-.12,.16)
                    end=(p[0]+side*depth*(angle+d*rake), p[1]+depth*(d-rake*angle))
                    width = min(span/number*.505,depth*.37)*u(.92,1.09)
                    scale(p,end,width,tint(col,u(.87,1.07)),side*d*depth*.095,.18)
            scale(axis(.76),axis(1.04),min(10,span*.075),tint(col,1.08),side*2,.09)
            for j in range(10):
                p,q=axis(j*.1),axis((j+1)*.1)
                cord(p,q,8-j*.54,tint(col,.93))
                cord(p,q,2.5-j*.17,tint(col,1.3,12))
    for j in range(180):
        f=j/180
        a,b=rachis(f),rachis((j+1)/180)
        w=5.4+24.3*(1-f)**1.04
        green = (126,143,56) if tile!=2 else (168,184,62)
        base = tint(green,.58+.52*min(1,f*5))
        if f<.06:
            base = (105+round(370*f),73+round(500*f),40)
        cord(a,b,w,tint(base,.56))
        cord(a,b,w*.72,base)
        cord((a[0]-w*.16,a[1]),(b[0]-w*.16,b[1]),w*.23,tint(base,1.22,24))
    scale(rachis(.929),rachis(1),5,tint(palette,1.2),2,.20)
    for j in range(27):
        t=u(.006,.084)
        p=rachis(t)
        side=seed.choice([-1,1])
        scale(p,(p[0]+side*u(7,15),p[1]-u(14,37)),u(2,4),
              tint((125,83,41),u(.68,1.32)),side*3,root=True)


frond(0,(82,112,48),22,.209)
frond(1,(92,131,52),20,.232)
frond(2,(149,179,54),21,.205)
frond(3,(66,104,46),21,.219)

# Fragments of old stipe bases and rusty scales occupy unused space below pinnae.
for i in range(100):
    direction = u(-1,1)
    px = 64+direction*29
    top = 2024-u(67,230)*(1-.57*abs(direction))
    a = (px,2046-u(0,12))
    b = (px+direction*u(5,21),top)
    scale(a,b,u(4,10),tint((125,77,39),u(.56,1.36)),u(-6,6),root=True)

# Multiscale pigment variation, antialiasing and four texels of edge dilation.
arr = np.asarray(canvas).copy()
rng=np.random.default_rng(308)
for scale_px, weight in [(27,3.6),(6,3.8),(2,4.3)]:
    count=size//scale_px
    noise=Image.fromarray(rng.standard_normal((count,count)).astype('f'))
    pat=np.asarray(noise.resize(canvas.size, Image.Resampling.BICUBIC))
    arr[:,:,:3]=np.clip(arr[:,:,:3]+weight*pat[:,:,None],0,255)
arr[arr[:,:,3]==0]=0
img=Image.fromarray(arr).resize((1024,1024),Image.Resampling.LANCZOS)
# Fill transparent texels with edge pigment for stable mipmap filtering.
a=np.asarray(img).copy()
valid=a[:,:,3]>48
for i in range(4):
    filled=valid.copy()
    for dx,dy in [(1,0),(0,-1),(-1,0),(0,1)]:
        edge=~filled & np.roll(valid,(dx,dy),(0,1))
        a[edge,:3]=np.roll(a[:,:,:3],(dx,dy),(0,1))[edge]
        filled|=edge
    valid=filled
a[~valid,:3]=(88,119,45)
a[a[:,:,3]<16,3]=0
Image.fromarray(a).save(out/'Wood fern.png')
