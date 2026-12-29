"""Original botanical studies. All coordinates in pen space, origin at base of shoot."""
from pathlib import Path
from math import sin, cos, pi, tau, sqrt
import random as rng
import sys
import os
import numpy as np
from PIL import Image, ImageDraw

D = Path(os.environ['TMPDIR']) / 'green_asset323'
D.mkdir(exist_ok=True)
U = rng.uniform

def pigment(color, light=1):
    return tuple(max(0, min(255, int(x * light))) for x in color[:3])

def blend(a, b, t):
    return tuple(x + (y-x)*t for x,y in zip(a,b))

class Pen:
    def __init__(self,w,h,scale=2):
        self.im = Image.new('RGBA',(w*scale,h*scale))
        self.d = ImageDraw.Draw(self.im)
        self.scale = scale
        self.size = w,h

    def xy(self,x,y):
        return round(x*self.scale),round((self.size[1]-y)*self.scale)

    def shape(self,points,c,light=1):
        self.d.polygon([self.xy(*x) for x in points],pigment(c,light))

    def stroke(self,points,c,w=1,light=1):
        self.d.line([self.xy(*x) for x in points],pigment(c,light),
                    width=max(1,round(w*self.scale)),joint='curve')

    def dot(self,x,y,w,h,c,light=1):
        self.d.ellipse([self.xy(x-w,y+h),self.xy(x+w,y-h)],pigment(c,light))

    def dry(self,name,grain=3):
        p = np.array(self.im.resize(self.size, Image.Resampling.LANCZOS))
        n = np.random.default_rng(118).normal(0,grain,p.shape[:2])
        p[:,:,:3] = np.clip(p[:,:,:3] + n[:,:,None],0,255)
        Image.fromarray(p).save(D/(name+'.png'))

def fern():
    rng.seed(106)
    p = Pen(1024,1024,3)
    for v,base in enumerate([(91,135,50),(122,161,56),(73,125,51),(133,150,60)]):
        x0 = 128+256*v
        def rachis(t):
            return x0+(8+v)*sin(6*t)*sin(pi*t),t*1024
        for j in range(50):
            t=j/50
            a,b=rachis(t),rachis(t+.023)
            p.stroke([a,b],(76,89,34),10-8*t)
            p.stroke([a,b],(186,188,83),6-5*t)
            p.stroke([(a[0]-1,a[1]),(b[0]-1,b[1])],(232,216,121),1.6-t)
        count = [23,22,25,21][v]
        for j in reversed(range(count)):
            for side in (-1,1):
                t=(j+(.28 if side>0 else 0))/count
                start=.096+.871*(1-(1-t)**1.28)
                x,y=rachis(start)
                length=(111+U(-5,3))*min(1,.68+t*1.85)*(1-t**2.7)**.88
                rise=length*(.21+.34*t+.88*t**5+U(-.045,.13))
                width=(13.7-5*t)*U(.89,1.18)*min(1,(1-t)*6)
                color=pigment(blend(base,(153,180,63),t*.44),U(.86,1.08)*(.75+.25*min(1,t*5)))
                def loc(f,k=0):
                    return x+side*(f*length-k*rise/length),y+f*rise+(.06+.11*t)*length*sin(f*pi)+k
                # Falcate pinnae. The leaflets are scalloped into pointed forward swept lobes.
                for s in (-1,1):
                    border=[loc(0)]
                    lobes=max(3,int(length/11))
                    for l in range(lobes):
                        f=(l+.64)/lobes
                        w=width*(1-f**1.65)**.78*U(.89,1.12)
                        border.extend([loc(f-.44/lobes,w*s*.57),loc(f+.32/lobes,w*s),loc(f+.26/lobes,w*s*.86)])
                    border.append(loc(1))
                    nerve=[loc(a/12) for a in range(13)]
                    p.shape(border+nerve[::-1],color,.91 if s<0 else 1.09)
                    p.stroke(border,blend(color,(191,202,90),.46),.85)
                    for l in range(lobes):
                        f=(l+.64)/lobes
                        p.stroke([loc(max(0,f-1.2/lobes)),border[3*l+2]],color,.8,1.29)
                p.stroke(nerve,color,1.65,1.43)
        x,y=rachis(.95)
        p.shape([(x-4,y),(x+4,y),(x0+5,997),(x0,1023),(x0-5,1002)],base,1.25)
    p.dry('shield_fern')

if __name__=='__main__':
    for name in sys.argv[1:]:
        globals()[name]()
