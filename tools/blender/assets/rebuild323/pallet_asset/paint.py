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

D=Path(os.environ['TMPDIR'])/'bas-066-asset';D.mkdir(exist_ok=True)
rng=np.random.default_rng(2066)
canvas(960,864)
# A board-wide wood chart with knots, diverted growth rings, and nail rows.
u=(x*5)%1
board=(x*5).astype(int)
warp=x+.0017*noise(16,7)+.00048*noise(79,20)
eye=0.
for i in range(22):
    dx=(x-rng.uniform(.02,.98))/rng.uniform(.004,.011)
    dy=(y-rng.uniform(.01,.99))/rng.uniform(.008,.033)
    d=dx*dx+dy*dy
    warp+=dx*.005*bell(d/8.)
    eye=eye-bell(d*.79)*(.54+.21*np.sin(8*np.sqrt(d)))
grain=1+.043*np.sin(2311*warp+noise(18,7))+.044*np.sin(5530*warp)+.067*noise(436,26)+.069*noise(824,88)+.045*noise(989,482)+.048*noise(126,18)+.057*noise(973,13)+eye
grain*=rng.uniform(.91,1.09,5)[board]
grain*=1-.27*bell(np.minimum(u,1-u)/.012)+.15*bell((np.minimum(u,1-u)-.027)/.016)
wood=blend(color((164,122,78),grain),color((144,128,108),grain),.41+.17*noise(68,16)+.14*noise(556,98))
for a in (.121,.879):
    for b in (.068,.499,.928):
        r=np.hypot((u-a)*.29,y-b)
        wood*=1-.48*bell(r/.0098)[...,None]
        wood=blend(wood,(70,65,56),sat((.0065-r)*910))
        wood=blend(wood,(147,142,127),sat((.0046-r)*870))
save('Deck',wood)
canvas(768,384)
u=x+.0051*noise(15,5)
fib=1+.09*noise(191,14)+.073*noise(326,61)+.069*noise(744,315)+.054*np.cos(u*964)+.12*noise(29,8)
save('Rough',color((140,102,65),fib))
r=np.sqrt(((x-.376)*.88)**2+((y-.682)*.635)**2)
rings=1+.14*np.sin(r*476+noise(34)*2)+.13*noise(263,242)+.08*noise(749,286)+.163*noise(22)
save('End',color((166,122,80),rings))


def paper(kind,w,h,count):
    rows=[]
    for i in range(count):
        canvas(w,h)
        end=kind=='Folds'
        crown=kind=='Crown'
        long=kind=='Kraft'
        u=np.minimum(x,1-x)*w/h
        v=np.minimum(y,1-y)
        d=np.minimum(u,v)
        fibres=noise(w,h)
        broad=noise(7,7)+.68*noise(21,15)
        c=1+.037*broad+.045*noise(w//3,h//3)+.048*fibres
        c+=.10*bell((y-.066)/.06)-.285*bell(d/.034)-.102*bell((y-1)/.13)
        c+=.055*bell((u-.073)/.045)+.041*bell((v-.11)/.082)
        if end and i in (1,5,7,10):
            if i!=10:
                line=y+x*.83-.91+.003*broad
                c-=.218*bell(line/.005)
                c+=.115*bell((line+.012)/.009)
        elif end:
            # Two folded diamond flaps, pressed center tuck and occasional crumple.
            for side in (-1,1):
                edge=(x if side<0 else 1-x)*w/h
                g=edge*.98-v*.85-.018+.004*noise(14,12)
                fold=bell(g/.0065)*sat((.49-v)*28)
                c-=.245*fold+.065*bell(g/.024)
                c+=.138*bell((g-.011)/.007)
                c-=.045*sat(-g*31)
                c+=.025*noise(4,9)*bell(edge/.23)
            c-=.064*bell((y-.51+.018*broad)/.023)*sat((.42-u)*21)
            c-=.18*bell((u-.047+.003*noise(5,19))/.01)
        if long:c+=.063*noise(6,11)*bell((y-.68)/.26)+.042*noise(3,27)*bell(v/.14)
        # Fine diagonal paper wrinkles turn into little pleats near the bands.
        for j in range(15):
            uu=rng.uniform(0,1)
            vv=rng.uniform(.03,.98)
            q=(x-uu)*w/h
            t=y-vv
            angle=rng.uniform(-1.3,1.3)
            line=np.cos(angle)*q-np.sin(angle)*t+.0012*broad
            length=bell((np.sin(angle)*q+np.cos(angle)*t)/rng.uniform(.085,.32))
            c+=rng.uniform(.056,.148)*length*(bell((line+.008)/.006)-bell(line/.005))
        straps=[]
        if end and i//3 in (1,3) or crown:
            if i%3!=1:straps=[.695 if i%3==0 else .305]
        elif long and i%2==0:straps=[.231,.769]
        for p in straps:
            wide=.078 if end or crown else .026
            f=abs(x-p)-wide
            c-=.26*bell(f*w/h/.024)
            crimp=np.hypot((x-p)*w/h,v)
            c+=.125*np.sin(crimp*146+noise(9,14)*.66)*bell(crimp/.21)
        base=np.float32([154,91,47] if not (long and i%2) else [188,116,65])*rng.uniform(.949,1.06)
        a=color(base,c)
        a=blend(a,[210,166,119],sat((fibres+noise(w//2,h//2)*.82-2.07)*2)*.31)
        rows.append(a)
    save(kind,np.vstack(rows[::-1]))
paper('Folds',408,256,12)
paper('Kraft',896,208,4)
paper('Crown',384,838,3)
canvas(96,768)
c=1+.16*noise(82,321)+.131*noise(90,686)+.11*np.cos(x*111)*np.sign(np.sin(y*522))
c+=.148*np.cos((x+8*y)*53)+.162*np.sin((x-8*y)*54)-.22*bell(np.minimum(x,1-x)/.035)
save('Webbing',color([46,46,45],c))
canvas(176,156)
edge=np.minimum(x,1-x)
m=.96+.047*noise(167,51)+.085*noise(22,7)+.31*bell((y-.16)/.054)-.4*bell((y-.23)/.04)+.35*bell((y-.75)/.045)-.37*bell((y-.82)/.05)
m*=1-.51*bell(edge/.059)
save('Crimp',color([134,129,122],m))

canvas(138,384)
e=(x*2)%1
r=1+.052*noise(53,87)+.062*noise(W,H)-.15*bell(np.minimum(y,1-y)/.092)
r*=1-sat((x-.5)*52)*(.084+.34*bell((e-.5)/.27))
save('Return',color([151,89,48],r))

