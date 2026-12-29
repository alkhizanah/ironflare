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

D=Path(os.environ['TMPDIR'])/'bas-053-asset';D.mkdir(exist_ok=True)
canvas(384,512)
def fastener(rgb,a,b,size):
    u,v=(x-a)/size,(y-b)*H/W/size
    angle=np.arctan2(v,u)
    r=np.hypot(u,v)
    rgb*=1-.75*bell((r-1)/.27)[...,None]
    hexagon=r*np.cos((angle+np.pi/6)%(np.pi/3)-np.pi/6)
    rgb=blend(rgb,color((144,141,132),1+.3*np.cos(angle+1.83)),r<1)
    rgb=blend(rgb,color((119,117,112),1-.33*np.sin(angle)+.21*bell((hexagon-.639)/.083)),hexagon<.714)
    return blend(rgb,color((84,84,80),1+.33*bell((r-.421)/.068)+.12*noise(342)),r<.46)
d=np.minimum(x,1-x)
s=np.minimum(d,np.minimum(y,1-y))
n=noise(7,6)*.032+noise(80,173)*.049+noise(350,485)*.071
chips=noise(55,91)+.73*noise(267,352)+.34*noise(132,95)
def coat(rgb,edge):
    worn=bell(edge/.048)
    pits=sat((chips+1.9*worn-2.4)*1.65)
    under=1+n+.126*bell((edge-.022)/.016)-.256*bell(edge/.036)
    paint=blend(color(rgb,under),color((124,82,39),under),sat((chips+2.15*worn-1.64)*.48))
    return blend(paint,color((81,70,58),1+n*2.25),pits)
for name,rgb in [('Signal',(211,143,1)),('Tube',(191,125,1)),('Pin',(68,65,62)),('Zinc',(110,106,98)),('Enamel',(190,184,165))]:
    save(name,coat(rgb,d if name=='Signal' else 1+d))
plate=coat((172,104,4),s)*(1-.35*bell(s/.041))[...,None]
for px in [.234,.766]:
    for py in [.211,.789]:plate=fastener(plate,px,py,.116)
save('Bolts',plate)
guard=coat((181,111,2),s)
save('Pinplate',fastener(guard,.5,.5,.29))
save('Strand',color((52,50,50),1+n+.22*np.sin((x*7+y*11)*2*np.pi)))
pane=color((33,45,54),1+n*.36+.34*bell((x-.68-y*.35)/.29)+.19*np.sin(y*5))
save('Glass',blend(pane,(29,26,21),sat((.047-s)*165)))
slots=(y*14)%1
save('Vents',blend(coat((185,179,159),s),color((60,62,60),1+2.2*slots**3+n),sat((s-.062)*114)*sat((slots-.21)*128)))
canvas(512)
pore=sat((noise(221)+.38*noise(512)-1.6)*1.31)
streak=noise(5)*.052+noise(21)*.06+noise(82)*.075+.071*noise(144,13)+noise(490)*.111
save('Aggregate',color((121,113,101),1+streak-.45*pore))
save('Weight',color((141,134,121),1+streak-.33*pore))

canvas(480)
s=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
hatch=color((155,152,143),1+noise(335)*.046+noise(15,6)*.048+.097*bell((s-.064)/.015)-.82*bell((s-.039)/.011))
hatch=blend(hatch,(52,54,55),((abs(y-.469)<.089)&(abs(x-.834)<.034)))
for yy in (.209,.791):hatch=blend(hatch,(75,75,74),((abs(y-yy)<.067)&(abs(x-.064)<.025)))
save('Hatch',hatch)
