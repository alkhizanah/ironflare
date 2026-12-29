"""Procedural softwood veneered ply and worn, paint-spattered construction timber."""
from pathlib import Path
from PIL import Image, ImageDraw
import os
import numpy as np

out = Path(os.environ["TMPDIR"]) / "hoarding_studio"
out.mkdir(exist_ok=True)
r = np.random.default_rng(26261)

def field(w,h):
    global x,y,W,H,grit
    W,H = w,h
    y,x = np.mgrid[0:h,0:w].astype("f")
    y /= h
    x /= w
    grit=r.standard_normal((h,w)).astype('f')

def noise(w,h=None):
    a = r.standard_normal((h or w,w)).astype('f')
    return np.array(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))

def tint(col,lum):
    return np.float32(col)*lum[:,:,None]

def mix(rgb,col,amount):
    return rgb+(np.float32(col)-rgb)*np.clip(amount,0,1)[:,:,None]

def image(rgb):
    return Image.fromarray(np.clip(rgb,0,255).astype('uint8'))

def write(name,rgb):
    image(rgb).save(out/(name+'.png'))

def grain(n=8):
    # Cathedrals from the sliced annual rings, pulled aside around eyes in the grain.
    u=x+.014*noise(6,3)+.005*noise(19,6)+.0016*noise(54,14)
    shade=1+.085*noise(15,3)+.048*noise(37,6)+.04*noise(102,7)+.053*grit
    for _ in range(n):
        a,b=r.uniform(.07,.94),r.uniform(.018,.99)
        d=x-a
        q=(y-b)*r.uniform(1.05,2.23)
        radius=r.uniform(.009,.032)
        f=np.hypot(d+.009*noise(11,5),q)/radius
        u+=d*np.exp(-f*f*.115)
        shade-=.38*np.exp(-f**2*1.52)+(.13*np.cos(18*f)+.09*np.cos(f*9))*np.exp(-f*f*.23)
        shade-=.31*np.exp(-abs(f-.79)*11)
    saw=121*u+1.18*noise(13,5)
    shade+=.077*np.sin(saw)+.068*np.sin(saw*3.5)+.042*np.sin(saw*7.12)+.042*noise(195,53)
    shade-=.131*(np.cos(saw*2.23)>.925)
    split=abs(noise(128,9))+.012*noise(113,71)
    shade-=.22*((split<.106)&(noise(20,10)>1.21))
    return shade

def splashes(im,idx):
    # Dirty water dries in uneven constellations rather than a gradient.
    d=ImageDraw.Draw(im)
    for j in range((58,33,78,27)[idx]):
        x0=r.uniform(.0,1.)
        y0=.992-r.exponential(.104)
        for _ in range(r.integers(5,23)):
            a,b=r.normal(x0,.048)*W,r.normal(y0,.024)*H
            if b<.57*H or b>H:continue
            sz=r.exponential(1.26)+.59
            if r.random()<.05:sz*=2.12
            c=r.integers(92,196)
            xy=[(a+sz*np.cos(t)*r.uniform(.63,1.45),b+sz*np.sin(t)*r.uniform(.6,1.48)) for t in np.arange(8)*np.pi/4]
            d.polygon(xy,(c+18,c-4,c-31))
            if sz>2.7:d.line(xy[:3],fill=(c-23,c-40,c-60),width=1)

field(512,1024)
rear=Image.new("RGB",(1024,512))
for i,bias in enumerate([.96,1.02,.917,.99]):
    edge=np.minimum(x,1-x)
    patina=(grain(8)*.84+.16)*bias
    vignette=(1-.29*np.exp(-edge*100)-.22*np.exp(-y*65)-.21*np.exp(-(1-y)*33))
    wood=tint((146,109,79),patina*vignette)
    scuff=noise(112,181)+.55*noise(210,334)+.37*grit
    strip=(1.161+(.002,-.004,.006,-.002)[i]-.24)/2.05
    brush=.00065*noise(62,3)+.00088*grit+.00095*noise(11,3)
    band=y+brush>1-strip
    navy=y+brush>1-strip+.039
    paint=tint((27,53,83),(.58+.42*patina+.057*noise(66,8)+.041*noise(10,12))*vignette)
    paint+=np.float32([4,3,1])*grit[:,:,None]
    paint=mix(paint,tint((148,137,126),(.59+.41*patina+.075*noise(47,4))*vignette),~navy)
    loss=(scuff+1.82*np.exp(-edge*68)+.75*np.exp(-(1-y)*8))
    coverage=band*np.clip((3.75-loss)*3.25,0,1)
    c=mix(wood,paint,coverage)
    c=mix(c,(69,48,34),np.clip((noise(150,194)+.54*grit-2.3)*1.1,0,1)*(~band))
    c=mix(c,tint((104,84,65),1+.135*grit),np.maximum(.0,(y-.75)*1.02+noise(11,32)*.05))
    # The sheltered inside has the same sheet edges but much less splashback.
    rear.paste(image(c[:,::-1,:]).resize((256,512),Image.Resampling.LANCZOS),(256*i,0))
    im=image(c)
    splashes(im,i)
    im.save(out/('Ply'+str(i)+'.png'))

rear.save(out/"Rear.png")
field(192,1024)
wood=grain(9)
write('Timber',tint((176,135,100),wood).transpose(1,0,2))
write('FaceGrain',tint((202,164,129),wood).transpose(1,0,2))
s=1-.33*np.exp(-x*5.4)+.055*noise(12,33)
write('Toe',tint((147,112,80),(.71*grain(7)+.29)*s).transpose(1,0,2))
write('Seam',tint((28,17,11),1+.15*noise(5,58)+.18*grit))
field(192,192)
p=np.hypot(x-.54,y*.82-.31)+.017*noise(9)+.004*grit
rings=1+.26*np.sin(p*77)-.34*(np.cos(p*81)>.901)+.08*grit-.08*noise(18)
rings-=.36*(abs(x-.48+.033*noise(7,4))<.009)*(y>.58)
write('Cut',tint((177,132,99),rings))
d=np.hypot(x-.45,y-.36)
write('Pin',tint((105,98,88),1+.06*grit+.56*np.exp(-d*6)-.4*(d>.47)-.56*(np.abs(.4-y+.26*x)<.059)))

field(448,448)
stone=1+.063*noise(6)+.062*noise(22)+.081*noise(46)+.086*noise(134)+.103*grit
pits=noise(76)+.41*noise(38)+.24*grit
stone-=.39*np.clip(3*(pits-1.69),0,1)
stone+=.32*np.clip(3*(np.roll(pits,1,0)-1.81),0,1)
stone+=.19*(noise(126)>1.089)
write('Cast',tint((133,118,104),stone))
z=.62+.38*np.clip((1-y)*3.3+.11*noise(18,4),0,1)
write('Nose',tint((103,87,72),stone*z))
field(448,256)
radius=np.hypot((x-.5)*2.21,(y-.5)*2.33)
cover=.783-radius+.109*noise(38,21)+.091*noise(14,5)+.185*grit
rgb=tint((120,93,65),1+.16*grit+.157*noise(98,46))
film=image(np.dstack([rgb,(cover>0)*255]))
d=ImageDraw.Draw(film)
for j in range(660):
    p,q=r.normal(.5,.216,2)
    if not (.03<p<.97 and .04<q<.96):continue
    a,b=p*W,q*H
    c=r.integers(62,174)
    sz=.6+r.exponential(1.18)
    d.ellipse((a-sz,b-sz*.72,a+sz,b+sz*.72),fill=(c+21,c,c-18,255))
film.save(out/'Dust.png')
