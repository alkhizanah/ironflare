from pathlib import Path
import os
import numpy as np
from PIL import Image
rng=np.random.default_rng(202653)
def canvas(w,h=None):
    global W,H,x,y
    W,H=w,h or w
    y,x=np.mgrid[0:H,0:W].astype('f')
    x/=W;y/=H
def noise(w,h=None):
    a=rng.standard_normal((h or w,w),dtype=np.float32)
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def sat(a):return np.clip(a,0,1)
def color(rgb,f):return np.float32(rgb)*f[...,None]
def blend(a,b,f):return a+(np.float32(b)-a)*sat(f)[...,None]
def bell(a):return np.exp(-a*a)
def save(name,rgb):
    Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(D/(name+'.jpg'),quality=93,subsampling=0)

D=Path(os.environ['TMPDIR'])/'bas-065-asset'
D.mkdir(exist_ok=True)
rng=np.random.default_rng(77421)
def aging(rgb,worn):
    coarse=noise(max(3,W//6),max(3,H//6))
    fine=noise(W,H)
    c=color(rgb,1+.055*noise(22,11)+.053*fine)
    m=coarse+.75*fine
    c=blend(c,[70,60,51],(m-2.73+worn*1.9)*3)
    c=blend(c,[184,174,159],(-m-3+worn*2.25)*2.5)
    return c
def bolt(a,u,v,r):
    dx,dy=(x-u)/r,(v-y)*H/W/r
    phi=np.arctan2(dy,dx)
    l=np.hypot(dx,dy)
    a*= (1-.67*bell(np.hypot(dx+.15,dy+.24)))[...,None]
    a=blend(a,color([148,139,123],1+.37*dy-.25*bell((l-.9)/.13)),(1-l)*35)
    h=l*np.cos((phi+np.pi/6)%(np.pi/3)-np.pi/6)
    a=blend(a,color([104,95,87],1+.5*np.sin(phi)-.15*np.cos(phi)),(.71-h)*48)
    return blend(a,color([144,134,119],1+.16*dy+.07*noise(W,H)),(.52-h)*38)
sun=[251,156,0]
canvas(1536,704)
flow=sat(noise(360,10)*.75+noise(94,7)*.35)
pock=noise(W,H)
rim=bell(y/.135)*sat(.78+noise(77,20)*.24)
seam=bell((np.abs((x*10+.51)%1-.5))/(.004+.006*sat(pock)))
wear=.24+rim+seam*.73+.43*bell((y-.38)/.005)+.32*bell((y-.807)/.009)
a=aging(sun,wear)
a=blend(a,[151,136,117],rim*sat(pock+.55*noise(195,80))+.42*rim)
streak=flow*bell(y/.245)*sat(noise(260,5)+.32)
a=blend(a,[114,96,78],streak*sat(1+pock*.55)*.94)
a=blend(a,[169,158,142],seam*sat(.67+pock*.43))
a*= (1-.25*bell((y-.464)/.036)-.17*bell((y-.56)/.038)-.24*bell((y-.996)/.018))[...,None]
save('Enamel',a)
canvas(1536,46)
a=aging([109,94,83],.35)
a*= (1-.41*bell((y-.04)/.037)-.27*bell((y-.93)/.042)+.29*bell((y-.09)/.024)+.2*bell((y-.85)/.024))[...,None]
for i in range(12):a=bolt(a,(i+.5)/12,.5,.0049)
save('Race',a)
canvas(1024,96)
a=aging([197,123,24],.85)
a=blend(a,aging([116,102,88],.63),sat(noise(93,9)*.75+noise(W,H)*.25+.17))
a*= (1+.29*bell((y-.56)/.089)-.29*bell((y-.94)/.066))[...,None]
save('Roll',a)
canvas(768,416)
a=color([187,170,145],(.62+.45*bell(y/.43))*(1+.126*noise(254,123)+.137*noise(W,H)+.083*noise(28,15)))
a=blend(a,[152,141,127],sat((noise(W,H)+noise(260,149)-2.35)*2)*bell(y/.25))
save('Bowl',a)
canvas(192,512)
s=bell(np.minimum(x,1-x)/.047)
a=aging([87,82,78],.46+s*.51)
a*= (1-.27*s+.23*bell((np.minimum(x,1-x)-.06)/.022))[...,None]
save('Strut',a)
canvas(384)
r=np.hypot(x-.5,y-.5)
phi=np.arctan2(y-.5,x-.5)
a=aging([64,58,53],.23)
a*= (1+.25*(.5-y)+.16*noise(W,H)-.28*bell((r-.375)/.005)+.16*bell((r-.39)/.007))[...,None]
a=blend(a,[88,75,60],sat((r-.39)*18)*sat((np.cos(36*phi)-.64)*4))
b=aging([88,79,70],.35)
b*= (1-.7*bell((r-.261)/.012)+.45*bell((r-.248)/.009)-.48*bell((r-.225)/.025)*np.sin(phi+np.pi))[...,None]
for i in range(4):b=bolt(b,.5+.135*np.sin(i*np.pi/2),.5+.135*np.cos(i*np.pi/2),.026)
a=blend(a,b,sat((.273-r)*380))
a=bolt(a,.5,.5,.099)
save('Sidewall',a)
canvas(1024,144)
d=abs((x*32+.31*abs(2*y-1))%1-.5)
g=np.minimum.reduce([d,.97*abs(y-.31),.97*abs(y-.69)])
a=aging([64,57,51],.21)
a*= (1-.51*bell(g/.032)+.4*bell((g-.045)/.013)-.41*bell((y-.5)/.025)+.13*noise(W,H))[...,None]
save('Tread',a)
canvas(320)
for name,tint in [('Paint',sun),('Foot',[48,44,42]),('Steel',[81,75,69]),('Vane',[180,161,140])]:
    save(name,aging(tint,.37))
for name in ['Motor','Bearing','Base']:
    a=aging([255,174,1],.12)
    if name=='Motor':
        for v in np.linspace(.296,.718,5):
            dist=np.hypot(np.maximum(abs(x-.5)-.246,0),y-v)
            a=blend(a,[55,44,34],(.045-dist)*330)
            a=blend(a,[189,112,8],(.032-dist)*230)
            a=blend(a,[241,170,53],(.017-abs(dist-.021))*86*sat((v-y)*100))
        for i in [-1,1]:
            for j in [-1,1]:a=bolt(a,.5+.39*i,.5+.31*j,.045)
    if name=='Bearing':
        r=np.hypot(x-.5,y-.5)
        a*= (1-.54*bell((r-.421)/.023)+.17*bell((r-.383)/.014))[...,None]
        for i in [-1,1]:
            for j in [-1,1]:a=bolt(a,.5+.372*i,.5+.372*j,.074)
    if name=='Base':
        z=np.hypot(x-.5,y-.5)
        a*=(1-.46*bell((z-.447)/.022)+.19*bell((z-.426)/.01))[...,None]
        for j in range(8):a=bolt(a,.5+.395*np.cos(j*np.pi/4),.5+.395*np.sin(j*np.pi/4),.041)
    save(name,a)

