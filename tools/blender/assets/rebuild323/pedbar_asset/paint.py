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

D=Path(os.environ['TMPDIR'])/'bas-067-asset'
D.mkdir(exist_ok=True)
rng=np.random.default_rng(5067)

def powder(c,wear,dist):
    base=color(c,1+.021*noise(9,13)+.019*noise(W,H))
    speck=noise(W,H)
    stone=noise(max(4,W//3),max(4,H//3))
    edge=np.minimum(x,1-x)
    patches=noise(max(3,W//17),max(3,H//17))
    dust=wear*(.64+.24*patches+.09*stone)
    chips=(2.0*sat(wear)-2.99+1.1*stone+.52*speck+.23*patches)
    grime=sat(wear*.36+sat(chips*2.55))
    a=blend(base,color([111,75,45],1+speck*.186),grime)
    a=blend(a,[85,69,58],sat((chips-.21)*1.9))
    a=blend(a,[192,164,133],sat((-1.48+stone+speck)*3)*sat(dist*1.82))
    lumps=noise(max(3,W//8),max(3,H//8))
    marks=sat((1.65*wear+lumps*.83+stone*.74+.48*speck-2.25)*3)
    a=blend(a,color([97,68,48],1+speck*.087),marks*sat((wear-.14)*1.33))
    return a

# Identical stripe phase on the same physical X coordinate on the reverse.
canvas(1568,304)
t=x*5-(1-y)*.39
stripe=(t>.047)&(t<4.565)&((t%1)<.54)&((t%1)>.036)
dust=(sat(noise(38,9)*.78-.09)+.39)*bell((y-.837)/.171)
edge=np.minimum(x,1-x)
dist=bell(edge/.024)
grain=1+.022*noise(W,H)+.019*noise(122,38)+.023*np.cos(x*1900)*np.cos(y*383)
a=color([214,196,179],grain)
a=blend(a,color([202,52,0],grain),stripe)
a=blend(a,[85,68,55],sat(dust*.14+sat(noise(238,52)*.93+.47*noise(W,H)-1.15)*dust*.91))
for u in [.017,.983]:
    for v in [.162,.838]:
        a*= (1-.46*bell((x-u)/.029)*bell((y-v)/.118))[...,None]
a*= (1-.35*bell(edge/.007)-.28*bell((y-.997)/.012)+.193*bell((y-.015)/.006))[...,None]
a=blend(a,[224,213,194],sat((.005-np.minimum(y,1-y))*590))
save('Film',a)

for mat in ('Upper','Lower'):
    canvas(1456,80)
    smudge=bell((x-.09)/.069)+bell((x-.792)/.094)+.24*bell((x-.44)/.15)
    wear=.119+.14*noise(21,4)
    if mat=='Lower':wear+= .12+.55*smudge+.15*y
    a=powder([248,235,217],wear,sat(wear-.43))
    a*= (1-.31*bell((y-.984)/.038)-.25*bell((y-.003)/.038)+.14*bell((y-.061)/.035)-.31*bell(np.minimum(x,1-x)/.009))[...,None]
    if mat=='Lower':
        for p in [.8,-.8]:
            a*= (1-.31*bell((x-.5-p/1.88)/.023)*bell((y-1)/.57))[...,None]
    save(mat,a)
for k in range(2):
    canvas(128,832)
    wear=.145+.086*noise(6,25)+sat((y-.61-.05*noise(5,8))*2.59)**2*1.15
    wear+=.27*bell((y-.975)/.046)
    a=powder([249,233,215],wear,sat(wear-.34))
    d=np.minimum(x,1-x)
    a*= (1-.49*bell(d/.059)+.125*bell((d-.081)/.038)-.24*bell((1-y)/.013))[...,None]
    a*= (1-.68*bell((y-.055)/.005))[...,None]
    a=blend(a,color([126,113,101],1+.16*noise(81,537)),sat((.053-y)*355))
    save('End'+str(k),a)

canvas(84,368)
wear=.105+.054*noise(8,9)+.24*bell((y-.93)/.04)
a=powder([245,234,213],wear,wear)
a*= (1-.46*bell(np.minimum(x,1-x)/.09)-.43*bell(y/.04)-.28*bell((1-y)/.039))[...,None]
save('Spindle',a)
canvas(192,336)
wear=.4+.24*noise(5,11)+.51*bell((y-.89)/.18)
a=powder([144,126,109],wear,wear)
a*= (1-.42*bell(y/.118)-.44*bell((y-.976)/.064)+.1*bell(np.minimum(x,1-x)/.088))[...,None]
save('Socket',a)
canvas(416,128)
grit=noise(347,104)+noise(97,42)*.56
a=color([62,57,53],1+.116*grit+.096*noise(15,6))
a=blend(a,[158,117,75],sat((grit+1.95*bell((y-.908)/.185)-2.04)*2))
a*= (1+.34*bell((y-.094)/.05)-.36*bell(np.minimum(x,1-x)/.038)-.32*bell((y-.998)/.04))[...,None]
a=blend(a,[148,107,67],sat(noise(101,38)*.91+noise(370,121)*.68-1.06)*bell((y-.88)/.127))
save('Rubber',a)
canvas(192)
zinc=color([126,122,116],1+.14*noise(W,H)+.071*noise(32,61)+.087*noise(6,15))
save('Fold',zinc)
u=(x-.423)/.304
v=(y-.5)/.373
p=np.arctan2(v,u)
d=np.hypot(u,v)
edge=np.minimum.reduce([x,1-x,y,1-y])
a=zinc*(1-.43*bell(edge/.039)+.24*bell((edge-.064)/.022)-.56*bell(np.hypot(u-.062,v-.207)))[...,None]
a=blend(a,color([139,134,127],1-.34*np.sin(p)+.058*noise(W,H)-.39*bell((d-.965)/.052)),(1-d)*56)
hex=d*np.cos((p+np.pi/6)%(np.pi/3)-np.pi/6)
a=blend(a,color([119,118,113],1-.52*np.sin(p)+.09*noise(W,H)),(.73-hex)*62)
a=blend(a,color([170,167,159],1-.25*np.sin(p)+.09*noise(W,H)),(.583-hex)*72)
a=blend(a,color([107,103,98],1+.19*noise(W,H)),(.316-d)*71)
a=blend(a,[169,166,157],(.249-d)*64)
save('Keeper',a)

