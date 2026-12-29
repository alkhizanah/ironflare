"""Bake four individual plywood sheets with exposed grain, site paint and dust."""
from pathlib import Path
import os

import numpy as np
from PIL import Image, ImageDraw

out=Path(os.environ["TMPDIR"])/'mif-site061'
out.mkdir(exist_ok=True)
rng=np.random.default_rng(3228)
def noise(n,m=None):
    base=Image.fromarray(rng.standard_normal((m or n,n)).astype("f"))
    return np.asarray(base.resize((w,h),Image.Resampling.BICUBIC))


def domain(width,height):
    global w,h,x,y
    w,h=width,height
    y,x=np.indices((h,w),dtype='f')
    y=(y+.5)/h
    x=(x+.5)/w


def save(key,pic):
    Image.fromarray(np.clip(pic,3,251).astype('uint8')).save(out/(key+'.jpg'),quality=91,subsampling=1,optimize=True)


def veneer(seed,rear=False):
    # Deflect latewood grain around the knots before sampling the veneer.
    a=noise(5,4); b=noise(16,9)
    u=x+.019*a+.006*b+.0015*noise(37,21)
    scars=0
    for _ in range(7):
        dx=x-rng.uniform(.04,.96)
        dy=(y-rng.random())*1.85
        r=np.hypot(dx,dy*.83)
        scale=rng.uniform(.011,.034)
        u+=dx*2.1*np.exp(-r/(scale*1.85))
        scars+=np.exp(-r*r/(scale*scale*4.2))*(17*np.sin(7*r/scale+2*b+1.02*a)-41*(r<scale*(.6+.08*b))-14)
    growth=29*u+noise(9,6)*.72+noise(135,46)*.102
    grain=5*np.sin(6.28*growth)-8*(np.sin(6.28*growth)<-.71)+6*np.sin(27*growth)
    grain+=9*noise(150,16)+6*noise(375,25)+12*noise(w,h)+6*noise(32,10)+6*a
    grain+=scars
    # One brush pass per sheet. Slight changes in height interrupt the pale rule.
    edge=(.588,.593,.583,.587)[seed]+.0011*noise(11,2)+.0008*noise(108,28)
    bit=noise(200,187)
    trim=edge-.04+.0015*b
    bare=[145,105,72]+(.87*grain)[:,:,None]+(6 if rear else 0)+(-4,3,0,2)[seed]
    blue=[28,50,83]+(.45*grain-22*y**8+3*b)[:,:,None]
    silver=[146,134,118]+(.67*grain)[:,:,None]
    pic=np.where((y>edge)[:,:,None],blue,np.where((y>trim)[:,:,None],silver,bare))
    side=np.minimum(x,1-x)
    lost=(bit+.43*b+1.4*np.exp(-side/.014)>2.41)&(y>trim)
    pic[lost]=bare[lost]
    # Worn, dusty feet. Most dried mud sits lightly on top of the paint,
    # with dense localized impacts and much smaller satellite droplets.
    mud=Image.new('L',(w,h))
    brush=ImageDraw.Draw(mud)
    for j in range(3 if rear else 9):
        px=rng.uniform(0,w);py=h*rng.uniform(.8,1.078)
        spread=rng.uniform(.04,.18)*w
        for k in range(rng.integers(55,241)):
            xx,yy=px+rng.normal()*spread,py+rng.normal()*spread*1.18
            rad=.31+rng.exponential(1.17)
            brush.ellipse((xx-rad,yy-rad,xx+rad,yy+rad*1.21),fill=rng.integers(94,250).item())
    mask=np.asarray(mud)/255*(.36 if rear else 1)
    splash=(.11*y**6+mask*np.clip(.92+bit*.14,0,1)).clip(0,1)
    pic+=splash[:,:,None]*([172,134,97]+(14*bit+.54*grain)[:,:,None]-pic)
    pic*=(1-.40*np.exp(-y*40)-.31*np.exp(-(1-y)*43)-.29*np.exp(-side*122))[:,:,None]
    # Countersunk screw holes, several with old oxidized head stains.
    for j in range(18):
        cx=rng.random();cy=rng.random()
        r=np.hypot((x-cx)*w,(y-cy)*h)
        pic-=np.exp(-r**2/21)[:,:,None]*48
        pic[r<1.8]*=.35
    return pic


domain(448,896)
save('Ply',np.vstack([np.hstack([veneer(i,rev) for i in range(4)]) for rev in (False,True)]))
domain(896,144)
pieces=[]
for i,base in enumerate([[159,125,92],[215,164,113],[125,97,72],[240,194,145]]):
    v=y+.085*noise(6,2)+.02*noise(26,3)
    grain=10*noise(22,51)+6*noise(63,8)+8*noise(7,83)+15*noise(w,h)+7*np.sin(174*v)
    grain+=10*noise(9,4)
    for j in range(6):
        r=np.hypot((x-rng.random())*5,(y-rng.random())*.65)
        grain+=(np.sin(r*150)*25-28)*np.exp(-r*12)
    grain-=22*np.exp(-np.minimum(y,1-y)*19)
    if i==2:
        grain-=47*np.exp(-(1-y)*13)
    if i in (0,2):
        for _ in range(44):
            r=np.hypot((x-rng.uniform(.01,.99))*w,(y-rng.uniform(.1,.9))*h)
            grain-=(r<rng.uniform(.92,3.2))*80+18*np.exp(-r*r/52)
    pic=base+grain[:,:,None]
    pieces.append(pic)
save('Timber',np.vstack(pieces))
domain(192,192)
r=np.hypot(x-.39,y-.06)+noise(12)*.012
save('Cut',[155,114,75]+(33*np.sin(86*r)+18*np.sin(165*r)+noise(w)*12+noise(7)*7-50*(np.abs(x-.48-y*.14)<.005)*(y>.6))[:,:,None])
domain(512,512)
fine=noise(w)
coarse=noise(149)
mix=13*noise(14)+9*noise(57)+22*fine+12*coarse+18*(fine>.94)-48*(coarse>1.45)-28*(fine< -1.3)
save('Cast',[142,122,104]+mix[:,:,None])
domain(64,64)
save('Steel',[83,71,60]+(10*noise(34)+7*noise(w)+36*np.sin(x*3.142))[:,:,None])
domain(288,176)
a=np.minimum.reduce([x,1-x,y,1-y])
q=noise(w,h)
grit=noise(157,119)
mask=(.93*q+.7*grit+noise(9,7)*.39+np.minimum(1,a*6)*3>3.54)&(a>.012)
colors=np.clip(np.array([127,100,75])+(15*grit+11*noise(125,72))[:,:,None],10,190)
Image.fromarray(np.dstack([colors,mask*255]).astype('uint8')).save(out/'Dust.png')
