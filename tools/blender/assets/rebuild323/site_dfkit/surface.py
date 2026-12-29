from pathlib import Path
import os,random
import numpy as np
from PIL import Image,ImageDraw
D=Path(os.environ['TMPDIR'])/'site_dfkit323'
def init(seed,size):
    global rng,pr,atlas
    rng=np.random.default_rng(seed)
    pr=random.Random(seed)
    atlas=Image.new('RGBA',(size,size),(0,0,0,255))
def grid(rect):
    global x,y,w,h
    _,_,w,h=rect
    y,x=np.mgrid[0:h,0:w].astype('f')
    x/=w
    y/=h
    return x,y,w,h
def noise(nx,ny=None):
    a=rng.normal(size=(ny or nx,nx)).astype('f')
    return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
def rgb(c,f):return np.float32(c)*np.asarray(f)[:,:,None]
def mix(a,b,t):return a+(np.float32(b)-a)*np.clip(t,0,1)[:,:,None]
def hill(d):return np.exp(-d*d)
def put(rect,a):
    tile=Image.fromarray(np.clip(a,0,255).astype('uint8'))
    atlas.paste(tile,rect[:2])
def save(filename):
    if filename.endswith('.jpg'):atlas.convert('RGB').save(D/filename,quality=93,subsampling=0)
    else:atlas.save(D/filename,compress_level=3)
