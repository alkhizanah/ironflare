"""Seeded pigment fields and packing for the common tier atlas."""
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
def bake(draw):
    TMP.mkdir(exist_ok=True)
    atlas=Image.new('RGB',(2048,1024))
    for m,(a,b,w,h) in PATCH.items():
        grid(w,h)
        atlas.paste(Image.fromarray(np.uint8(np.clip(draw(m),0,255))),(a,b))
    atlas.save(TMP/(ID+'.jpg'),quality=92,subsampling=0)
