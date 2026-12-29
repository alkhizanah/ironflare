"""Small made-to-measure illustrated botanical atlases. All dimensions in design pixels."""
import math, random
from math import sin, cos, pi, hypot, atan2
from PIL import Image, ImageDraw
import numpy as np

r = random.Random()
U = r.uniform

def tone(rgb, amount):
    return tuple(max(0,min(255,round(c*amount))) for c in rgb[:3])

def mix(a,b,t):
    return tuple(round(c*(1-t)+d*t) for c,d in zip(a,b))

class Paint:
    def __init__(self, w=512,h=512):
        self.im=Image.new("RGBA",(w,h))
        self.pen=ImageDraw.Draw(self.im)

    def line(self,pts,c,w=1):
        self.pen.line(pts,fill=c,width=max(1,round(w)),joint='curve')

    def leaf(self, a,b, width, col, bend=0, style='oval'):
        """Lay in a curved blade in transverse bands with forked lateral veins."""
        x,y=a
        dx,dy=b[0]-x,b[1]-y
        size=hypot(dx,dy)
        nx,ny=-dy/size,dx/size
        fork=U(-.15,.15)
        def p(t,u):
            w=width*sin(t*pi)**(.53 if style=='oval' else .78)
            if style=='fern': w*=1.22-.67*t
            if style=='oval': w*=.80+.37*t
            if style=='basil': w*=1.20-.52*t
            if style in ('fern','basil','birch'):
                w*=1+.095*sin((16 if style=='fern' else 24)*t*pi)
            d=bend*sin(t*pi)+u*w
            return (x+dx*t+nx*d,y+dy*t+ny*d)
        intervals=max(9,min(50,round(size*.45)))
        for s in (-1,1):
            value=1+fork*s
            for j in range(intervals):
                t=j/intervals; q=(j+1)/intervals
                g=(.68+.25*t+.17*sin(pi*t))*value
                poly=self.pen.polygon
                poly([p(t,0),p(t,s),p(q,s),p(q,0)],tone(col,g))
                poly([p(t,s*.10),p(t,s*.64),p(q,s*.64),p(q,s*.10)],tone(col,g*(1.105+.045*sin(t*24))))
            if width>=5:
                for j in range(1,7):
                    t=(j-.3)/8
                    self.line([p(t,0),p(t+.055,.48*s),p(t+.139,.92*s)],tone(col,value*(.93+.22*t)),width*.026)
                self.line([p(j/intervals,s) for j in range(intervals+1)],tone(col,1.20 if s==1 else .88),.026*width)
        self.line([p(j/12,0) for j in range(12)],mix(col,(239,227,122),.44),width*.055)

    def finish(self,seed=1):
        w,h=self.im.size
        rng=np.random.default_rng(seed)
        a=np.array(self.im)
        rgb=a[:,:,:3].astype(np.float32)
        noise=rng.normal(0,.029,(h,w))
        for size,contrast in [(6,.037),(22,.043),(64,.032)]:
            v=rng.normal(0,contrast,(h//size+1,w//size+1)).astype('f')
            noise+=np.asarray(Image.fromarray(v).resize((w,h),Image.Resampling.BICUBIC))
        a[:,:,:3]=np.clip(rgb*(1+noise[:,:,None]),0,255).astype('uint8')
        return Image.fromarray(a)

def frond(k):
    r.seed(321+k)
    pic=Paint(320,1024)
    def stem(t):return (160+sin(t*pi*2)*[5,-10,9][k],1022-990*t)
    for i in range(34):
        t=i/34
        a,b=stem(t),stem(t+1/34)
        pic.line([a,b],(104,94,38),14-12*t)
        pic.line([a,b],(165,164,67),10-9*t)
        pic.line([(x-2,y) for x,y in [a,b]],(203,193,93),3-2*t)
    count=[23,26,21][k]
    for j in range(count):
        for s in (-1,1):
            t=.124+.843*(j+.2*s+U(-.1,.1))/count
            f=(t-.10)/.90
            length=137*(sin(pi*f**.69)**.69)*U(.84,1.025)
            a=stem(t)
            b=(a[0]+s*length,a[1]-length*(.17+.40*f+U(-.12,.14))-11)
            base=[(104,145,58),(88,133,56),(129,158,53)][k]
            col=tone(mix(base,(164,189,74),f**3*.6),U(.85,1.12)*(.77+.43*f))
            pic.leaf(a,b,(21-10*f)*U(.82,1.12),col,s*U(-4,10),'fern')
    pic.leaf(stem(.928),(159,6),10,(159,183,67),3,'fern')
    return pic.finish(k)

def grain(w,h,seed,wood=True):
    r.seed(seed)
    pic=Paint(w,h)
    pic.pen.rectangle((0,0,w,h),fill=(122,88,58) if wood else (98,123,50))
    for i in range(w*3):
        x,y=U(-10,w+10),U(-80,h)
        k=U(1,5)
        c=mix((58,40,27),(201,174,136),U(.05,.88)) if wood else mix((50,70,32),(187,192,82),U(.05,.88))
        pic.line([(x+sin(j*.4+i)*k*.5+U(-.8,.8),y+j*k*2) for j in range(r.randint(3,21))],c,k)
    return pic.finish(seed)

def twig(kind,k):
    """Terminal rosettes on coastal Pittosporum, or the narrower sprays of woodland brush."""
    r.seed(452+k+int(kind))
    pic=Paint(384,448)
    shore=kind in ('209','242','246')
    col={'209':(94,129,49),'242':(97,128,54),'246':(119,141,61),'098':(88,137,62),'139':(94,143,58),'208':(82,121,59)}[kind]
    side=U(-38,38)
    def spine(t):return (192+side*sin(t*pi)+t*(k-1.6)*9,446-358*t)
    for j in range(14):
        a,b=spine(j/14),spine((j+1)/14)
        pic.line([a,b],(78,66,31),10-8*j/14)
        pic.line([(x-1.4,y) for x,y in [a,b]],(145,136,63),5-4*j/14)
    shots=[]
    for j in range(4 if k!=3 else 3):
        s=(-1)**(j+k)
        t=.06+j*.163
        a=spine(t)
        b=(192+s*U(78,112),a[1]-U(89,133))
        mid=mix(a,b,.53)
        mid=(mid[0]+s*9,mid[1]+6)
        pic.line([a,mid,b],(106,92,45),6-j)
        pic.line([a,(mid[0]-1,mid[1]),b],(146,139,55),2)
        shots.append((mid,.67,-pi/2+s*.68,.90))
        shots.append((b,1,-pi/2+s*.87,1.0))
    shots.extend([(spine(.64),.86,-pi/2+U(-.82,.82),1.04),(spine(.86),.8,-pi/2+U(-.45,.45),1.08),(spine(1),1,-pi/2,1.21)])
    for a,sc,orient,exposure in shots:
        count=5 if sc==1 and shore else 3
        for j in range(count):
            angle=orient+(j-(count-1)/2)*U(.74,.94)+U(-.21,.21)
            l=U(51,81)*sc
            b=(a[0]+l*cos(angle),a[1]+l*sin(angle))
            c=tone(mix(col,(172,184,65),U(0,.3)*exposure),U(.73,1.23)*exposure)
            width=l*U(.156,.28) if kind!='242' else l*U(.12,.19)
            pic.leaf(a,b,width,c,U(-.15,.15)*l,'oval' if shore else 'birch')
    return pic.finish(k)
