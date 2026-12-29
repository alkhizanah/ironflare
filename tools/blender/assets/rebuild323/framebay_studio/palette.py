"""Spatially varied rust bloom on rolled steel, scuffed cap edges, marks
around studs, coarse aggregate in the support pad and galvanized folds."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,charts
rng=np.random.default_rng(63058)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def rgb(x,c):return np.array(c)+x[...,None]*[1,.91,.86]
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
    raw=12*dust+9*grit+8*small+5*spot+4*wash+3*big
    steel=rgb(raw,(132,128,121))
    screed=rgb(1.37*raw+7*spot-21*edge(rim,54)+27*edge(rim-.028,56),(101,93,84))
    colors={'column':(79,50,40),'web':(88,62,50),'edge':(132,97,74),
            'dark':(73,62,56),'deck':(64,63,62),'rib':(76,76,74),
            'gusset':(101,65,48),'cleat':(57,54,52),'sole':(104,66,47),
            'cap':(124,81,54),'nut':(162,156,149),'stud':(101,98,95)}
    if key=='pad':return screed
    grain=.48*raw+2*noise(48,5)
    if key=='gusset':rim=np.minimum(rim,.7071*abs(v-u))
    q=grain+43*edge(rim-.033,64)-40*edge(rim,39)
    if key=='stud':q+=35*np.sin(u*69+v*3)+19*edge(margin-.05,16)
    if key in ('column','web','edge','dark'):
        q+=3*noise(30,2)+3*noise(76,5)
        q-=15*edge(np.minimum(u,1-u),38)
        if key=='column':q-=24*edge(u,28)+23*edge(u-.926,46)
        if key=='web':q-=31*edge(margin,9)
    if key in ('deck','rib'):
        q+=5*noise(125,4)+5*noise(55,1.4)
        if key=='deck':
            t=((v*2.36-.162)/.32+.5)%1
            q+=25*edge(abs(t-.5)-.231,69)-36*edge(abs(t-.5)-.2,32)
            q-=26*edge(u,48)+34*edge(1-u,41)
        if key=='rib':q+=41*edge(margin-.08,41)-23*edge(margin-.16,22)
        return rgb(q,colors[key])
    a=rgb(q,colors[key])
    if key not in ('nut','stud'):
        loss=.49*grit+.38*small+.41*spot+.42*dust+.22*wash+.86*edge(rim-.02,17)
        a=mix(a,rgb(raw,(119,73,47)),.77*sat((loss-1.36)*2.8))
        a=mix(a,steel,sat((loss-2.24)*2.4))
    if key=='column':a=mix(a,screed,sat((.032-u+.008*wash+.004*grit)*24))
    def bolt(A,x,y,sz):
        dx=(u-x)/sz;dy=(v-y)/sz*h/w
        d=np.hypot(dx,dy)
        shade=27*dy+13*dx
        A-=58*edge(d-1.02,8)[...,None]
        land=rgb(q*.54-29+shade+42*edge(d-.904,11),(99,96,92))
        A=mix(A,land,sat((1-d)*94))
        d=np.maximum(abs(dx),.5*abs(dx)+.866*abs(dy))
        return mix(A,rgb(q*.52+shade*3-58*edge(d-.437,14)+46*edge(d-.526,24),(125,119,114)),sat((.633-d)*66))
    if key=='gusset':
        for x,y in ((.198,.88),(.198,.391),(.198,.615),(.413,.87),(.655,.87)):
            a=bolt(a,x,y,.049)
    if key=='cleat':
        for y in (.23,.77):a=bolt(a,.5,y,.20)
    if key=='sole':
        for x in (.094,.906):
            for y in (.094,.906):a=bolt(a,x,y,.087)
    return a
atlas=Image.new('RGB',(W,H))
for key,(x,y,w,h) in charts.items():
    q=np.clip(paint(key,w-10,h-10)[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(q,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.resize((1024,1024),Image.Resampling.LANCZOS).save(Path(sys.argv[1])/'framebay.jpg',quality=93,subsampling=1)
