"""Weathered metal swatches with baked, directional edge wear, scuffs and boltholes."""
from plan import *
from PIL import Image
import numpy as np
rng=np.random.default_rng(773016)
def grid(w,h):
    global x,y,W,H,grain,edges
    W,H=w,h
    y,x=np.mgrid[:h,:w].astype('f')
    x=(x+.5)/w;y=1-(y+.5)/h
    grain=noise(w,h)
    edges=np.minimum(.5-abs(x-.5),.5-abs(y-.5))
def noise(w,h):
    src=rng.normal(size=(h,w)).astype('f')
    return np.asarray(Image.fromarray(src).resize((W,H),Image.Resampling.BICUBIC))
def sat(x):return np.clip(x,0,1)
def bell(x):return np.exp(-x*x)
def rgb(c,v):return np.float32(c)*v[...,None]
def mix(a,b,v):return a+(np.float32(b)-a)*sat(v)[...,None]
def rivet(out,u,v,r,bolt=True):
    dx,dy=x-u,y-v
    d=np.hypot(dx,dy)/r
    out=out*(1-.62*bell(d/1.25))[...,None]
    s=.97+.14*grain+.33*dy/r+.31*bell((d-.91)/.11)
    out=mix(out,rgb((112,105,97),s),sat((1.04-d)*17))
    if bolt:
        theta=np.arctan2(dy,dx)
        flat=d*np.cos(np.mod(theta,np.pi/3)-np.pi/6)
        out=mix(out,rgb((153,153,151),s+.22*np.sin(theta*5)),sat((.659-flat)*47))
        out=mix(out,rgb((76,71,62),s),sat((.442-d)*32))
        out=mix(out,rgb((173,171,155),s),sat((.319-d)*23))
    return out
def metal(c,loss=.74,under=(87,76,61),edge=True):
    cloud=noise(11,7)
    grime=noise(91,20)+.63*grain+.47*cloud
    dust=.048*cloud+.052*noise(23,9)+.045*grime+.062*grain
    ridge=.27*bell((edges-.055)/.028)-.39*bell(edges/.032)
    shade=1+dust+ridge*edge
    out=rgb(c,shade)
    chipped=sat((grime+1.07*bell(edges/.10)-2.04)*2)*loss
    out=mix(out,rgb(under,.86+.16*grain),chipped)
    out=mix(out,(182,176,160),sat(.62*noise(52,39)+.47*grain-1.28)*.91)
    return out
def bake(draw):
    TMP.mkdir(exist_ok=True)
    atlas=Image.new('RGB',(2048,1024))
    for m,(a,b,w,h) in PATCH.items():
        grid(w,h)
        atlas.paste(Image.fromarray(np.uint8(np.clip(draw(m),0,255))),(a,b))
    atlas.save(TMP/(ID+'.jpg'),quality=92,subsampling=0)
