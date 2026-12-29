from pathlib import Path
import os,random
import numpy as np
from PIL import Image,ImageDraw
D=Path(os.environ['TMPDIR'])/'scaffolding323'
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

def timber(key,rect,color,edge=False,end=False):
    x,y,w,h=grid(rect)
    salt=noise(w,h)
    u=y+.025*noise(12,4)+.009*noise(29,7)+.002*salt
    dark=np.zeros_like(x)
    for i in range(5):
        dx=(x-pr.uniform(.03,.97))*w/pr.uniform(6,17)
        dy=(y-pr.uniform(.1,.9))*h/pr.uniform(4,10)
        r=np.hypot(dx,dy)
        u+=.094*dy*hill(r/1.75)
        dark+=.41*hill(r/.59)+.23*hill((r-.88)/.13)+.16*hill((r-1.2)/.09)
    if end:
        u=np.hypot((x-.57)*1.7,(y-1.2)*.75)+.01*noise(6,8)
        dark*=.13
        for i in range(3):
            split=x-pr.uniform(.12,.85)+.02*y+.006*noise(4,11)
            dark+=.37*hill(split/.003)*hill((y-i%2)/pr.uniform(.19,.57))
    grain=(.5+.5*np.sin(98*u+1.2*noise(5,16)))**5
    d=np.minimum(w*np.minimum(x,1-x),h*np.minimum(y,1-y))
    f=(1+.093*noise(14,h//2)+.067*noise(37,12)+.055*noise(153,32)+.088*salt-.17*grain-dark)
    f*=1-.34*hill(d/3.2)+.18*hill((d-4)/1.4)
    a=rgb(color,f)
    if edge:
        a*= (1-.61*hill((y-.94)/.023)+.25*hill((y-.905)/.013)-.38*hill((y-.65)/.015)+.13*hill((y-.59)/.019))[:,:,None]
    for u in [.038,.962]:
        for v in [.21,.77]:
            r=np.hypot((x-u)*w,(y-v)*h)
            a*=1-.55*hill(r/4)[:,:,None]
            a=mix(a,rgb((99,90,79),1+.27*hill(((y-v)*h+1)/.6)+.16*salt),r<2.3)
    put(rect,a)

def alloy(key,rect,color,damage=0.0):
    x,y,w,h=grid(rect)
    salt=noise(w,h)
    f=1+.066*noise(17,6)+.068*noise(w//7,h//4)+.095*salt+.041*noise(160,23)
    a=rgb(color,f)
    pits=.82*noise(w//5,h//5)+.28*noise(w//15,h//12)+.32*salt
    a=mix(a,(65,43,26),np.clip((pits-(1.93-damage))*3.9,0,1))
    a=mix(a,rgb((119,112,102),1+.2*salt),np.clip((pits-(2.19-damage))*4.3,0,1))
    a=mix(a,(193,182,158),np.clip(-pits-1.48,0,1))
    return a
