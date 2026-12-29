"""Procedural steel finishes with local contact shading, rolled edge
highlights, oxidation, stamped grip and fixing details."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,charts
rng=np.random.default_rng(63057)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def rgb(x,c):return np.array(c)+x[...,None]*[1,.96,.91]
def mix(a,b,q):return a+(b-a)*q[...,None]

def paint(key,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u,v=(x+.5)/w,(y+.5)/h
    def noise(dx,dy=None):
        q=rng.standard_normal((max(2,round(h/(dy or dx))),max(2,round(w/dx))),dtype=np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust,grit,small,spot,wash,big=[noise(k) for k in (1,2,4,10,29,74)]
    rim=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    margin=np.minimum(v,1-v)
    raw=12*dust+9*grit+6*small+5*spot+5*wash+4*big
    steel=rgb(raw,(144,139,133))
    screed=rgb(1.28*raw+6*spot-31*edge(rim,54)+26*edge(rim-.028,56),(161,151,140))
    colors={'upright':(126,72,56),'oxide':(137,75,55),'web':(118,72,56),'edge':(160,89,66),
            'paint':(253,180,0),'under':(122,126,132),'pan':(141,145,150),
            'fold':(131,136,138),'dark':(83,73,71),'head':(140,129,120),
            'tread':(134,137,138),'washer':(138,73,57),'noser':(171,171,168)}
    loss=.58*grit+.4*small+.41*spot+.39*dust+.26*wash+.97*edge(rim-.03,15)
    if key=='sill':return screed
    q=.79*raw+4*noise(55,4)
    q+=41*edge(rim-.033,41)-46*edge(rim,42)
    if key in ('oxide','upright','web','edge','paint'):
        q+=5*noise(28,1.7)+5*noise(91,6)
        q-=21*edge(np.minimum(u,1-u),41)
        if key=='upright':q-=15*sat((.5-u)*16)+19*edge(u,20)+24*edge(u-.464,41)+13*edge(u-.511,35)
        if key=='web':q-=43*edge(margin,8)
        a=rgb(q,colors[key])
        a=mix(a,rgb(raw,(81,63,53)),sat((loss-1.55)*2.5))
        a=mix(a,steel,sat((loss-1.95)*3))
        if key=='upright':a=mix(a,screed,sat((.039-u+.012*wash+.005*grit)*19))
        return a
    if key in ('pan','fold','under'):
        q+=8*noise(132,5.4)+4*noise(65,1.2)
        if key=='pan':q+=5*np.sin(9*v)+16*edge(margin-.14,52)-19*edge(margin-.115,36)
        if key=='fold':q-=22*edge(v,3)
        if key=='under':
            wave=(v*9)%1
            q-=40*sat(9*(abs(wave-.5)-.26))
            q+=29*edge(abs(wave-.5)-.263,39)
            q-=47*edge(u,21)+47*edge(1-u,21)
    if key=='tread':
        f,g=(u*18+v*4)%1,(u*18-v*4)%1
        q+=34*edge(f-.47,14)+34*edge(g-.47,14)-47*edge(f-.6,17)-47*edge(g-.6,17)
    if key=='noser':q+=15*np.sin(v*31)+13*edge(margin-.1,16)
    a=rgb(q,colors.get(key,(116,75,61)))
    def bolt(A,x,y,sz):
        dx=(u-x)/sz
        dy=(v-y)/sz
        d=np.hypot(dx,dy)
        shade=23*dy+11*dx
        A-=59*edge(d-1.02,8)[...,None]
        land=rgb(q*.54-18+shade+42*edge(d-.904,11),(104,100,99))
        A=mix(A,land,sat((1-d)*94))
        d=np.maximum(abs(dx),.5*abs(dx)+.866*abs(dy))
        return mix(A,rgb(q*.52+shade*3-58*edge(d-.437,14)+46*edge(d-.526,24),(152,147,141)),sat((.633-d)*66))
    if key in ('foot','head','washer'):
        if key=='foot':
            a=screed
            a=mix(a,rgb(raw-62*edge(rim-.082,41)+42*edge(rim-.095,33),(118,72,51)),sat((rim-.075)*170))
        q=.52*raw
        f=.15 if key=='foot' else .23
        for x in (f,1-f):
            for y in (f,1-f):a=bolt(a,x,y,.065 if key=='foot' else .127)
    return a
atlas=Image.new('RGB',(W,H))
for key,(x,y,w,h) in charts.items():
    q=np.clip((paint({"shaded":"pan","lowfold":"fold"}.get(key,key),w-10,h-10)*(.8 if key in ("shaded","lowfold") else 1))[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(q,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.resize((1280,1280),Image.Resampling.LANCZOS).save(Path(sys.argv[1])/'frame.jpg',quality=90,subsampling=1)
