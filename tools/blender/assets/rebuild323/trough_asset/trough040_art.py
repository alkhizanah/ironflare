"""Procedural wet log, raised grain, adzed walls and fasteners."""
from pathlib import Path
import os
from math import tau
import numpy as np
from PIL import Image
D=Path(os.environ['TMPDIR'])/'trough_asset323'
N=1024
RECT=dict(shell=(0,0,N,376),end=(0,376,520,320),inner=(520,376,504,190),
          lip=(520,566,504,58),water=(520,624,504,72),sleeper=(0,696,536,146),
          core=(536,696,308,146),post=(0,842,560,110),snow=(560,842,284,182),
          band=(0,952,560,72),steel=(844,696,180,136),black=(844,832,180,120),rivet=(844,952,180,72))

def sat(t):return np.clip(t,0,1)
def create(key,w,h):
    def n(a,b):
        return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
    y,x=np.mgrid[:h,:w]
    f,g,d=n(w//3,h//3),n(w,h),n(11,6)
    if key in ('end','core'):
        a=x-w*.51
        b=y-h*(.23 if key=='end' else .61)
        t=np.arctan2(b,a)
        r=np.hypot(a,b)
        q=r*(1+.019*np.sin(5*t)+.012*np.cos(2*t))+.72*d+.37*f+.83*np.sin(r*.15)
        age=26*np.sin(q*1.15)+11*np.cos(q*1.96)+6*np.sin(t*162)+9*np.sin(x*.64+y*.4)
        v=age+12*f+17*g+7*d-26*np.exp(-r*.031)
        for i in range(15 if key=='end' else 9):
            k=(i+rng.uniform(-.33,.33))*tau/(15 if key=="end" else 9)
            dist=a*np.sin(k)-b*np.cos(k)+.015*r*np.sin(r*.035+k)+.37*f+.56*d
            start=rng.choice([0,0,22,61,125]) if key=="end" else rng.choice([0,10,39,49])
            v+=sat((a*np.cos(k)+b*np.sin(k)-start)*.1)*(-158*np.exp(-abs(dist)*.7)+35*np.exp(-abs(dist-2.4)))
        base=[68,42,25] if key=='end' else [86,65,48]
        if key=='end':v-=30*sat((r-205)/64)+24*sat((38-y)/27)
    elif key=='snow':
        base=[221,228,243]
        v=10*g+14*f+7*d+8*n(54,23)
    elif key=='water':
        base=[30,34,35]
        r=np.hypot(x-38,(y-h/2)*1.82)
        v=3*d+n(29,4)*8+4*g+np.exp(-r*.026)*(21*np.sin(r*.73)+7*f)
    elif key in ('band','steel','black','rivet'):
        base={'band':[145,148,152],'steel':[78,82,85],'black':[22,20,18],'rivet':[154,157,159]}[key]
        v=11*d+14*g+16*f+9*n(w//9,h//8)
        v-=31*sat((5-np.minimum(y,h-1-y))/4)
        if key=='band':
            for cx in (57,106,156,404,454,503):
                rad=np.hypot((x-cx)*1.78,y-36)
                v-=np.exp(-abs(rad-10)*.51)*91
                v+=sat(9-rad)*(31-(y-36)*7)
        v-=sat((n(w//9,h//6)+f*.6-1.42)*1.6)*49
    else:
        base={'shell':[157,112,75],'post':[121,85,57],'inner':[76,46,27],'sleeper':[83,63,48],'lip':[172,113,68]}[key]
        q=y+n(9,6)*2.1+.61*f+.27*g
        v=8*d+13*f+14*g+12*n(19,h)
        knots=[(.32,.19),(.63,.82)] if key=='shell' else [(.65,.38)]
        for cx,cy in knots:
            dx=x-cx*w
            dy=y-cy*h
            r=np.hypot(dx*.84,dy)+f*.81
            q+=dy*np.exp(-r*.043)*1.9
            v+=np.exp(-r*.047)*(46*np.sin(r*1.31)-102*np.exp(-r*.11))
            v-=56*np.exp(-abs(r-18)*.4)
        v+=8*np.sin(q*1.54)+12*np.sin(q*.48)+5*np.sin(q*.109)
        for i in range(max(8,h//7)):
            c=rng.uniform(0,h)
            path=q-c-2*np.sin(x*.014+c)
            v+=sat(.6+n(7,1)*.68)*(28*np.exp(-abs(path+1.6))-114*np.exp(-abs(path)*.94))
        if key=='shell':
            v+=n(9,14)*9+6*n(103,29)
            v-=sat((np.minimum(y,h-y)/h-.09)*4.8)*59+28*sat((24-np.minimum(x,w-x))/24)
        if key=='inner':v-=26*np.sin(y/h*3.14)
        if key=='post':v-=32*sat((.15-x/w)*7)
    return np.clip(base+v[:,:,None]*[1,.89,.78],3,255).astype('uint8')

if __name__=='__main__':
    rng=np.random.default_rng(310040)
    im=Image.new('RGB',(N,N))
    for key,(x,y,w,h) in RECT.items():im.paste(Image.fromarray(create(key,w,h)),(x,y))
    im.save(D/'Trough040.jpg',quality=92,subsampling=0)
