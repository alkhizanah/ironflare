"""Hand-directed kraft folds in twelve mapped packages. Fibres, soft
crease shadows, strap contact, woven webbing, endgrain and embedded dust."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,charts
rng=np.random.default_rng(9566)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def rgb(x,c):return np.array(c)+x[...,None]*[1,.82,.65]
def mix(a,b,q):return a+(b-a)*q[...,None]
def paint(key,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u,v=(x+.5)/w,(y+.5)/h
    def noise(dx,dy=None):
        q=rng.standard_normal((max(2,round(h/(dy or dx))),max(2,round(w/dx))),dtype=np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust,grit,small,spot,wash,big=[noise(k) for k in (1,2,4,10,29,74)]
    raw=10*dust+6*grit+4*small+4*spot+4*wash+4*big
    side=np.minimum(u,1-u);margin=np.minimum(v,1-v)
    rim=np.minimum(margin,side)
    if key.startswith(('long','end','top')):
        n=int(key[-1])
        long=key.startswith('long')
        top=key.startswith('top')
        paper=[(177,99,50),(183,103,53),(178,102,51),(187,107,54)][n]
        q=.72*raw-45*edge(margin,17)-23*edge(side,34 if long or top else 13)
        q+=23*edge(v-.917,22)-19*edge(v,11)
        q+=4*noise(56,3)+5*noise(29,7)
        # Soft broad ridges under tension, broken into hairline wrinkles.
        for _ in range(65 if long or top else 36):
            a,b=rng.uniform(0,1,2)
            k=rng.uniform(-1.6,1.6)
            dx=(u-a)*w/h
            dy=v-b
            d=dx+k*dy+.003*spot+.015*wash
            hold=edge(dy,rng.uniform(9,25))
            q+=rng.uniform(10,34)*(edge(d-.012,75)-edge(d,77))*hold
        if not top:
            for a in (0,1):
                for b in (0,1):
                    X=abs(u-a)*w/h
                    Y=abs(v-b)
                    leg=rng.uniform(.63,.96)
                    d=X-leg*Y+.002*spot+.012*wash
                    q+=(41*edge(d-.012,67)-58*edge(d,87))*sat((.50-Y)*7)
                    if not long:q-=(4 if n%2==0 else 9)*sat((Y*leg-X)*38)*sat((.52-Y)*27)
            if not long:
                line=(.038 if n%2 else .962)+.009*np.sin(4*v)+.002*spot
                q+=25*edge(u-line+.01,108)-42*edge(u-line,132)
                if n==2:q+=15*edge(u-v-.016,41)-28*edge(u-v,65)
        if long and n<2:
            for x in (.23,.77):q-=25*edge(abs(u-x)-.029,101)
        if top:
            for x in (0,1):
                for t in (.17,.32,.58,.89):
                    q+=27*edge(abs(u-x)-.3*abs(v-t)+.03*wash,79)*edge(u-x,15)
        if top:paper=(201,126,70)
        elif long:paper=[(163,91,42),(166,93,43),(166,92,42),(183,107,58)][n]
        return rgb(q,paper)
    if key in ('band','shade'):
        weave=np.sin(x*.79+np.sin(y*.73))*np.cos(y*.73)
        q=6*dust+4*grit+3*small+19*weave+21*edge(margin-.077,55)-23*edge(margin,38)
        return rgb(q,(45,44,44) if key=='band' else (25,23,24))
    if key=='crimp':
        q=raw+24*noise(13,1.2)-22*edge(rim,21)+55*edge(rim-.079,80)
        for t in (.19,.81):q+=26*edge(v-t+.028,25)-49*edge(v-t,46)
        return rgb(q,(132,128,123))
    line=v+.034*spot+.047*wash+.033*big
    if key in ('edge','block'):
        line=.9*np.hypot((u-1.125)*w/h,v-.15)+.014*spot+.028*wash
    q=raw+8*grit+6*small+4*spot+9*noise(53,1.3)
    q+=11*np.sin(52*line)-38*edge(np.sin(58*line),6)
    q-=51*edge(rim,21)+39*edge(v,7)
    if key in ('wood','runner','edge'):
        for x in (.105,.891):
            r=np.hypot((u-x)*w/h,v-.52)
            q+=41*edge(r-.145,37)-68*edge(r-.11,25)-82*sat((.105-r)*47)
    return rgb(q,(151,112,76) if key=='block' else (183,145,103))
atlas=Image.new('RGB',(W,H))
for key,(x,y,w,h) in charts.items():
    a=paint(key,w-10,h-10)[::-1]
    q=np.clip(a,0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(q,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.resize((1280,1280),Image.Resampling.LANCZOS).save(Path(sys.argv[1])/'pallet.jpg',quality=93,subsampling=1)
