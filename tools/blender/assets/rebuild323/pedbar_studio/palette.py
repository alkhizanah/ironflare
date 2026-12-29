"""Paint and reflectors for the portable barrier. Distinct erosion and splash
patterns for the left and right supports, and a reversed rear stripe field."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,charts
rng=np.random.default_rng(71067)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def rgb(x,c):return np.array(c)+x[...,None]*[1,.93,.84]
def mix(a,b,q):return a+(b-a)*q[...,None]
def paint(key,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u,v=(x+.5)/w,(y+.5)/h
    def noise(dx,dy=None):
        q=rng.standard_normal((max(2,round(h/(dy or dx))),max(2,round(w/dx))),dtype=np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust,grit,small,spot,wash,big=[noise(k) for k in (1,2,4,10,29,74)]
    raw=11*dust+7*grit+5*small+4*spot+3*wash
    margin=np.minimum(v,1-v)
    ends=np.minimum(u,1-u)
    rim=np.minimum(margin,ends)
    r=np.hypot(2*u-1,2*v-1)
    steel=rgb(raw+4*grit+5*spot+8*noise(24,1.7),(135,129,122))
    soil=rgb(raw+7*spot+15*big,(116,86,59))
    ash=rgb(.89*raw+6*spot+4*wash,(167,144,116))
    fleck=.67*dust+.44*grit+.39*small+.25*spot+.19*wash
    if key in ('front','rear'):
        # Five bands on retroreflective laminate, in line across both faces.
        shift=u if key=='front' else 1-u
        s=(shift*1.88-.024-v*.14)/.376
        mask=sat(np.minimum(s%1,.187/.376-s%1)*230)*((s>=0)&(s<5))
        lip=np.minimum(ends*5.22,margin)
        field=(.28*raw+2.5*np.cos(x*1.26)*np.cos(y*1.26)
               -15*edge(ends,70)-10*edge(v,9)+3*noise(177,2))
        a=mix(rgb(field,(222,211,195)),rgb(field,(251,54,0)),mask)
        # Break the pristine sheeting with dry scrapes, mostly above the sill.
        streak=.5*noise(13,1)+.45*grit+.3*dust
        stain=.55*spot+.31*small+.68*wash+.25*big+.37*grit
        stain+=.46*edge(ends,6)+1.08*edge(v-.18,5)
        a=mix(a,ash,.57*sat((stain-1.93)*2.4))
        a=mix(a,soil,.63*sat((fleck+.46*edge(v,6)-1.98)*3))
        a=mix(a,rgb(raw,(231,215,193)),.55*sat((streak-1.77)*3))
        trim=rgb(.57*raw+55*edge(lip-.013,210)-64*edge(lip,168),(210,196,175))
        a=mix(a,trim,sat((.018-lip)*340))
        # Contact at the four bracket shoulders.
        dist=np.maximum(ends*1.88-.058,np.abs(margin*.36-.055)-.032)
        return a*(1-.38*np.exp(-np.maximum(0,dist)*115))[...,None]
    if key in ('clamp','nut','bolt','cap','steel','end','ferrule'):
        a=steel.copy()
        if key=='clamp':
            dx=(u-.5)*.078/.024;dy=(v-.5)*.062/.024
            d=np.hypot(dx,dy)
            a+=(-56*edge(rim,26)+53*edge(rim-.048,51)+31*(v-.5)-97*edge(d-1,10))[...,None]
            a=mix(a,rgb(.64*raw+30*dy-53*edge(d-.815,24)+66*edge(d-.929,24),(147,143,140)),sat((1-d)*59))
            hexagon=np.maximum(abs(dy),.5*abs(dy)+.866*abs(dx))
            lip=65*edge(hexagon-.586,34)-88*edge(hexagon-.687,28)
            a=mix(a,rgb(.43*raw+lip+78*dy+20*dx,(166,163,160)),sat((.742-hexagon)*55))
        elif key=='bolt':
            a=rgb(.56*raw+28*edge(r-.733,29)+45*v-15*edge(r-1,12),(151,149,145))
        elif key=='nut':
            a=rgb(.81*raw+32*np.cos(v*6.28)-20*edge(ends,14),(107,102,93))
        elif key=='ferrule':a=rgb(raw+14*edge(margin-.12,55)-46*edge(margin,34),(95,78,61))
        elif key=='end':a=rgb(raw-54*edge(rim,12),(120,100,78))
        elif key=='cap':a=rgb(.86*raw+54*edge(r-.84,36)-69*edge(r-.67,39),(122,116,110))
        return a
    if key in ('pad0','pad1','rubber','bevel'):
        q=.65*raw+8*spot+4*noise(15,2)
        if key=='bevel':q+=12+16*edge(v-.72,16)
        if key=='rubber':
            d=np.maximum(abs(u-.5)*.156,abs(v-.5)*.236)-.03
            q-=18*np.exp(-np.maximum(d,0)*120)
        a=rgb(q,(47,43,42))
        level=(1-v)**3 if key.startswith('pad') else .08
        return mix(a,ash,sat((fleck+level*(1.95+.44*wash)-2.03)*2.5)*.92)
    if key.startswith('socket'):
        q=raw+15*grit-38*edge(u,9)-36*edge(1-u,19)+17*edge(margin-.08,39)
        a=rgb(q,(145,132,114))
        return mix(a,soil,sat((fleck+1.49*edge(u,2)+.21*big-.89)*2.5))
    # White powder coat. First axis along each tube, so low u is groundward
    # on the uprights, whilst low v is groundward on the horizontal rails.
    roll=23*edge(margin-.062,31)-46*edge(margin,24)
    q=.3*raw+roll-19*edge(ends,65)
    dirt=.31*edge(margin,15)
    if key.startswith('post'):
        dirt+=2.63*edge(u,10)+.46*edge(u,2)*noise(18,3.5)
        q-=14*edge(u,4)
    if key.startswith('rod'):
        dirt+=.19*edge(u,7)
        q-=70*edge(1-u,25)+30*edge(u,29)
    if key=='lower':
        dirt+=.31+.81*edge(ends,6)+.34*wash
        q-=13*edge(v,4)
    if key=='rim':q-=25
    a=rgb(q,(245,232,214))
    a=mix(a,ash,.47*sat((fleck+dirt-1.47)*3))
    a=mix(a,soil,sat((fleck+dirt-2.07)*2.5))
    a=mix(a,steel,.77*sat((fleck+.56*edge(margin,20)-2.11)*3))
    if key.startswith('post'):
        band=steel+(-61*edge(u-.942,460)+40*edge(u-.948,460)-44*edge(margin,30))[...,None]
        a=mix(a,band,sat((u-.94)*850))
    return a
atlas=Image.new('RGB',(W,H))
for key,(x,y,w,h) in charts.items():
    q=np.clip(paint(key,w-10,h-10)[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(q,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.save(Path(sys.argv[1])/'pedbar.jpg',quality=92,subsampling=1)
