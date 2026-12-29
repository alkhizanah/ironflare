"""Original site materials painted at fabrication scale. Each shutter panel
has its own veneer, mottled release oil, tie shadows and cement splatter.
"""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,charts
rng=np.random.default_rng(61056)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def rgb(x,c):return np.array(c)+x[...,None]*[1,.94,.89]
def mix(a,b,q):return a+(b-a)*q[...,None]

def paint(key,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u,v=(x+.5)/w,(y+.5)/h
    def noise(dx,dy=None):
        q=rng.standard_normal((max(2,round(h/(dy or dx))),max(2,round(w/dx))),dtype=np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust,grit,small,spot,wash,big=[noise(k) for k in (1,2,4,10,29,74)]
    rim=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    concrete=rgb(19*dust+12*grit+11*spot,(170,161,150))
    if key.startswith(('panel','back')):
        front=key.startswith('panel')
        i=int(key[-1])
        fiber=noise(1.54,36)
        line=u+.005*small+.078*big+.019*wash+.021*noise(19,58)
        for k in range(5):
            X,Y=rng.uniform(.08,.91,2)
            dx,dy=u-X,(v-Y)*2.2
            line-=dx*np.exp(-12*np.hypot(dx,dy))
        val=11*dust+6*grit+8*fiber+4*spot+7*wash+7*big+4*noise(5,81)
        val+=6*np.sin(line*52)+11*edge(np.sin(31*line),5)
        val-=39*edge(np.minimum(u,1-u),19)+27*edge(np.minimum(v,1-v),41)
        val-=36*edge(v-.497,51)+19*sat((.14-v)*9)
        if front:
            for a in (.25,.75):
                for b in (.298,.805):
                    d=np.hypot(u-a,(v-b)*3.3)
                    val-=47*edge(d-.064,24)+19*edge(u-a,91)*sat((b-v)*23)*sat(1-(b-v)*17)
        else:
            for b in (.09,.211,.35,.624,.794):val-=36*edge(v-b,69)
            val-=23*edge(u-.5,36)
        base=([(87,59,44),(91,61,46),(84,56,45),(86,56,43)] if front else [(70,54,44),(73,56,46)])[i]
        board=rgb(val,base)
        if front: board+=(1-v)[...,None]**2*[29,31,29]
        wet=.4*spot+.5*small+.54*grit+.36*fiber+.44*dust+.21*wash
        wet+=.79*edge(rim,13)+1.07*edge(v,9)
        splatter=sat((wet-1.98)*1.93)
        return mix(board,concrete,splatter*.81)
    if key=='timber':
        lines=v+.05*big+.02*spot
        q=8*spot+10*dust+8*grit+10*noise(39,1.68)+11*np.sin(lines*47)+7*wash
        q-=47*edge(rim,26)+36*edge(np.sin(lines*29),5)*sat(noise(44,11))
        return mix(rgb(q,(209,176,137)),concrete,.48*sat(.42*spot+.47*wash+.26*grit))
    colors={'safety':(230,165,0),'ochre':(208,150,39),'rail':(232,165,22),
        'zinc':(178,173,168),'iron':(85,78,76),'nut':(131,128,124),
        'tie':(58,53,50),'pivot':(92,87,84),'pad':(111,103,99),'pair':(97,93,91),'thread':(113,104,97)}
    q=8*dust+7*grit+6*small+6*spot+4*wash+4*big
    q+=34*edge(rim-.045,54)-50*edge(rim,54)
    if key=='thread':q+=29*np.sin(143*u+4*v)+19*np.sin(286*u+8*v)
    if key=='zinc':q+=16*noise(50,3)+4*np.sin(146*v)
    loss=.58*grit+.4*small+.41*spot+.49*dust+.18*wash+.94*edge(rim-.03,11)
    a=rgb(q,colors[key])
    chipped=sat((loss-(1.51 if key in ("safety","rail") else 1.77))*2.6)
    a=mix(a,rgb(19*dust+16*grit,(76,66,59)),chipped)
    a=mix(a,concrete,sat((.64*dust+.31*spot+.62*grit+.48*wash-1.74)*1.87)*.87)
    def bolt(A,x,y,sz):
        dx=(u-x)/sz
        dy=(v-y)/sz
        d=np.hypot(dx,dy)
        shade=23*dy+11*dx
        A-=54*edge(d-1.02,8)[...,None]
        land=rgb(q*.54-18+shade+42*edge(d-.904,11),(104,100,99))
        A=mix(A,land,sat((1-d)*94))
        d=np.maximum(abs(dx),.5*abs(dx)+.866*abs(dy))
        return mix(A,rgb(q*.52+shade*3-58*edge(d-.437,14)+46*edge(d-.526,24),(142,137,131)),sat((.633-d)*66))
    if key in ('pivot','tie','nut'):a=bolt(a,.5,.5,.443 if key!='nut' else .676)
    if key=='pair':
        for x in (.269,.731):a=bolt(a,x,.5,.227)
    if key=='pad':
        for x in (.143,.857):
            for y in (.143,.857):a=bolt(a,x,y,.077)
    return a

atlas=Image.new('RGB',(W,H))
for key,(x,y,w,h) in charts.items():
    q=np.clip(paint(key,w-10,h-10)[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(q,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.resize((1280,1280),Image.Resampling.LANCZOS).save(Path(sys.argv[1])/'formwork.jpg',quality=94,subsampling=1)
