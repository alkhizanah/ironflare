"""Draw a divided wood fern and its curled basal scales. No photographic inputs."""
import math
import random
from pathlib import Path
import os

import numpy as np
from PIL import Image

from paint import Pen, blend, pigment

CACHE = Path(os.environ['TMPDIR'])/'green_asset323'
rng = random.Random(69831)
U = rng.uniform

def atlas():
    pen = Pen(1024,1024,3)
    # Three pinna patterns, medium olive, fresh growth and blue-green mature foliage.
    for slot,green in enumerate(((79,111,40),(143,177,46),(58,95,41))):
        ox = 160+slot*320
        def stem(f):
            return ox + (slot-1.3)*math.sin(f*6)*4, 1020*f+2

        # Tapered grooved stipe, green above a brown scaly foot.
        for i in range(180):
            t=i/180
            a,b=stem(t),stem(t+.0068)
            w=14*(1-t)**.81+1.4
            c=blend((75,41,17),(129,149,53),min(1,t*4))
            c=blend(c,(197,196,86),t)
            for offset,scale,brightness in [(0,1,.5),(0,.74,.86),(-.08,.49,1.18),(-.24,.115,1.45)]:
                pen.stroke([(x+offset*w,y) for x,y in (a,b)],c,w*scale,brightness)

        count=[19,18,21][slot]
        for j in reversed(range(count)):
            for side in [-1,1]:
                t=(j+.17*(side+1))/count
                f=.18+.798*(1-(1-t)**1.27)
                x,y=stem(f)
                length=U(132,145)*min(.58+2.15*t,1)*(1-t**2.4)**.88
                dy=length*U(.12,.29)+length*t**2*.75
                if t>.86:
                    dy=min(dy,(1021-y)*.86)
                bowed=length*U(.05,.144)
                thickness=U(17,20)*(1-.45*t)*min(1,(1-t)*6.2)
                c=blend(green,(167,185,74),t*.29)
                c=pigment(c,U(.86,1.12)*(.81+min(.19,t*.77)))

                def blade(q,k=0):
                    return (x+side*(length*q-k*dy/length),
                            y+q*dy+bowed*math.sin(math.pi*q)+k)

                pairs=max(3,round(length/9.7))
                # A narrow blade remains between the incisions. Each pinnule has
                # a forward-swept tooth and a pale branched vein, never a sawtooth fill.
                for h in [1,-1]:
                    rim=[blade(0)]
                    tip=[]
                    for k in range(pairs):
                        q=(k+.58)/pairs
                        w=h*thickness*math.sqrt(max(0,1-q**1.6))*U(.82,1.11)
                        d=1/pairs
                        rim.extend([blade(q-.53*d,w*.08),blade(q-.27*d,w*.82),
                                    blade(q+.12*d,w),blade(q+.34*d,w*.86),blade(q+.45*d,w*.13)])
                        tip.append((q,w))
                    rim.append(blade(1))
                    mid=[blade(i/25) for i in range(26)]
                    pen.shape(rim+mid[::-1],c,1.075 if h>0 else .84)
                    pen.stroke(rim,blend(c,(197,193,95),.48),.76)
                    for q,w in tip:
                        start=blade(max(0,q-.95/pairs))
                        outer=blade(q+.13/pairs,w*.88)
                        pen.stroke([start,outer],c,1.1,1.34 if h>0 else 1.07)
                        if slot!=1 and rng.random()<.57:
                            for s in (.39,.63):
                                pen.dot(*blade(q+.14/pairs,w*s),1,.76,(116,78,28),U(.67,1.02))
                pen.stroke(mid,c,2.45,.72)
                pen.stroke(mid,blend(c,(235,226,132),.5),1.25)
        for j in range(4):
            x,y=stem(.968+.006*j)
            pen.shape([(x-2,y),(x-6+j,y+6),(ox,1022),(x+6-j,y+6),(x+2,y)],green,1.12)

    # Five distinct pieces of dry crown tissue in the side margin.
    for i in range(5):
        x=992
        y=4+i*204
        for j in range(23):
            spread=U(-30,30)
            bend=U(-8,8)
            width=U(4,13)
            length=U(45,190)*(1-.38*abs(spread)/30)
            color=rng.choice(((130,74,37),(84,41,15),(108,56,23),(156,95,50)))
            def fibre(t,s=0):
                return x+.32*spread+.51*spread*t+bend*math.sin(t*math.pi)*.5+width*s*(1-t), y+length*t
            for side in [-1,1]:
                edge=[fibre(k/12,side*U(.64,.99)) for k in range(13)]
                pen.shape(edge+[fibre(k/12) for k in reversed(range(13))],color,1 if side>0 else .62)
                pen.stroke(edge,color,.94,1.28)
            pen.stroke([fibre(k/12) for k in range(13)],color,1.5,1.25)
    # Premultiplied area filtering followed by edge dilation for straight-alpha
    # bilinear samples. Remove the faint isolated fringes of a sinc filter.
    im=np.array(pen.im.resize((1024,1024),Image.Resampling.BOX))
    alpha=im[:,:,3]
    alpha[alpha<27]=0
    mask=alpha>0
    for repeat in range(4):
        new=mask.copy()
        for axis,step in ((0,1),(0,-1),(1,-1),(1,1)):
            fill=~new & np.roll(mask,step,axis)
            im[fill,:3]=np.roll(im[:,:,:3],step,axis)[fill]
            new|=fill
        mask=new
    Image.fromarray(im).save(CACHE/'Dryopteris_106.png',compress_level=8)

if __name__=='__main__':
    atlas()
