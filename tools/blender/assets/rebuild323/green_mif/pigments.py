"""Paint procedural, botanically structured cutouts for the Mif garden collection."""
import sys, os, random
from pathlib import Path
from math import sin, cos, pi, tau, sqrt
from random import uniform as U, choice, randrange
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(os.environ['TMPDIR']) / 'green_mif'
OUT.mkdir(exist_ok=True)
def color(c,f=1,add=0):
    return tuple(max(0,min(255,round(v*f+add))) for v in c[:3])

def start(w,h,seed):
    global im,draw,rng
    random.seed(seed)
    rng=np.random.default_rng(seed)
    im=Image.new('RGBA',(w,h))
    draw=ImageDraw.Draw(im)

def noise(w,h,scale):
    return np.asarray(Image.fromarray(rng.standard_normal((max(2,int(h/scale)),max(2,int(w/scale)))).astype('f')).resize((w,h),Image.Resampling.BICUBIC))

def finish(name,grain=1,scale=.5):
    w,h=im.size
    a=np.asarray(im).copy()
    mottling=(noise(w,h,18)*2.5+noise(w,h,7)*3+noise(w,h,2)*3.5)*grain
    a[:,:,:3]=np.clip(a[:,:,:3]+mottling[:,:,None],0,255)
    a[a[:,:,3]==0]=0
    Image.fromarray(a).resize((int(w*scale),int(h*scale)),Image.Resampling.LANCZOS).save(OUT/(name+'.png'))

def line(a,b,w,c):
    draw.line([a,b],fill=c,width=max(1,round(w)))

def blade(a,b,w,c,bow=0,serration=0,shape=.72,veins=5,tip=0):
    """Curved, folded blade with asymmetric edges, raised midrib, veins and glints."""
    x,y=a
    dx,dy=b[0]-x,b[1]-y
    l=max(1,(dx*dx+dy*dy)**.5)
    def xy(t,v):
        r=(max(0,sin(t*pi))**shape)*(1+tip*(2*t-1))
        u=(bow*sin(t*pi)+v*w*r*(1+serration*sin(t*pi*16)))/l
        return x+t*dx+u*dy,y+t*dy-u*dx
    n=32 if serration else 14
    bands=[(-1,.91),(-.86,1.11),(-.51,1.03),(-.16,.91),(0,.74),(.15,.84),(.61,.92),(.92,1.09),(1,1)]
    for j in range(n):
        t=j/n
        g=.77+.31*t+.10*sin(pi*t)
        for k,((v,f),(u,_)) in enumerate(zip(bands,bands[1:])):
            draw.polygon([xy(t,v),xy(t,u),xy(t+1/n,u),xy(t+1/n,v)],color(c,g*f))
    for i in range(veins):
        t=.11+.64*i/veins
        for d in [-1,1]:
            draw.line([xy(t,0),xy(t+.042,.43*d),xy(t+.162,.91*d)],color(c,1.02 if d>0 else 1.17,5),max(1,int(w*.027)))
    linecolor=color(c,1.13,22)
    draw.line([xy(i/16,0) for i in range(15)],fill=linecolor,width=max(1,round(w*.062)))
    draw.line([xy(i/16,-.94) for i in range(6,16)],fill=color(c,1.19,9),width=max(1,round(w*.035)))

def fern():
    start(2048,2048,342)
    for k,c in enumerate([(84,131,47),(104,149,48),(126,158,46),(72,121,53)]):
        x=256+512*k
        def axis(t):
            return x+sin(t*pi*2)*(-1)**k*11,2047-t*2035
        for i in range(35):
            a,b=axis(i/35),axis((i+1)/35)
            line(a,b,18-15*i/35,(88,90,36))
            line(a,b,11-9*i/35,(186,185,83))
        count=24+k
        for j in range(count):
            for side in (-1,1):
                f=(j+.24*side+U(-.12,.12))/count
                t=.132+.813*f
                a=axis(t)
                span=(.48+.58*max(0,sin((f+.07)*pi))**.52)*(1-.77*max(f,0)**2.65)*U(.93,1.04)*210
                b=(a[0]+span*side,a[1]-span*(.30+.84*f+U(-.10,.16)))
                tint=color(c,(.77+.34*t)*U(.84,1.18))
                blade(a,b,span*.105+8,tint,side*span*.069,.125,.72,8,-.22)
        blade(axis(.92),axis(1),18,color(c,1.2),-5,.12,.71,5)
    finish('Lady fern')
    
jobs={'106':fern}
if __name__=='__main__':
    for n in sys.argv[1:]:
        jobs[n]()
