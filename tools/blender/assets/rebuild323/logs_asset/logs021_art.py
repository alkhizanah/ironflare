"""Saw-cut end atlas, scale bark, frost and pine knot relief for fifteen winter logs."""
from pathlib import Path
import os
from math import pi, tau, cos, sin
import numpy as np
from PIL import Image

D=Path(os.environ['TMPDIR'])/'logs_asset323'
D.mkdir(exist_ok=True)
N=1024
RECT={'pine0':(0,0,N,288),'pine1':(0,288,N,288),'pine2':(0,576,N,288),'skid':(0,864,N,160)}

def noise(rng,w,h,a,b):
    return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize(
        (w,h),Image.Resampling.BICUBIC))

def sat(t):
    return np.clip(t,0,1)

def clips(t):
    return np.clip(t,0,255).astype('uint8')

def endgrain():
    rng=np.random.default_rng(21094)
    U=rng.uniform
    atlas=Image.new('RGBA',(N,N),(55,37,29,0))
    rsize=256
    for i in range(16):
        n=rsize
        y,x=np.mgrid[:n,:n].astype('f')/(n-1)*2-1
        r=np.hypot(x,y)
        a=np.arctan2(y,x)
        d=noise(rng,n,n,7,6)
        speck=noise(rng,n,n,61,56)
        freckles=rng.standard_normal(r.shape,dtype='f')
        # Ragged cut-to-bark boundary, individual for each trunk.
        contour=.946+.017*np.sin(3*a+i)+.011*np.sin(5*a-i*2)+.012*np.cos(2*a+i)
        contour+=.0035*speck+.003*freckles+.006*d
        boundary=r-contour
        bark_limit=boundary+U(.057,.104)+.011*d+.009*speck
        cx,cy=U(-.20,.20),U(-.12,.12)
        t=np.arctan2(y-cy,x-cx)
        offset=U(0,tau)
        age=np.hypot(x-cx,y-cy)
        age*=1+.034*np.sin(2*t+offset)+.025*np.cos(3*t+offset)+.014*np.cos(5*t-offset)
        age+=.009*d+.002*speck
        phase=age*U(19,30)+.35*np.sin(age*13+offset)+.1*np.sin(age*34)+.025*freckles
        rings=20*np.sin(tau*phase)-20*np.exp(-abs(phase%1-.72)*18)
        fibres=np.sin((x*cos(offset)+y*sin(offset))*U(128,183)+d*.55)
        m=[-12,1,5,-6,-1,4,-7,14,3,9,5,-8,2,8,11,-21][i]
        tone=m+7*d+rings+7*fibres+10*speck+14*freckles
        tone+=8*np.sin(23*t+offset)*r-23*sat((age-.72)*4)-25*np.exp(-age*13)
        tone+=6*np.sin(91*t+offset)*age+4*np.sin(511*y+.5*speck)
        face=np.array([179,121,64])+tone[:,:,None]*[1,.83,.69]
        if i==15:face+=np.array([1,10,26])
        # Several irregular drying splits. Some stop before reaching the pith.
        splits=5+(i%4)
        for j in range(splits):
            phi=offset+(j+U(-.27,.27))*tau/splits
            bend=U(-.075,.075)
            reach=U(.73,1.07)
            start=U(.43,.79) if (i*13+j*9)%7<2 else U(0,.118)
            axis=(x-cx)*cos(phi)+(y-cy)*sin(phi)
            dist=(x-cx)*sin(phi)-(y-cy)*cos(phi)+.005*d+.003*speck+bend*age**2
            width=U(.006,.0115)*(.61+.55*age)
            strength=sat((axis-start)*30)*sat((reach-axis)*20)
            near=np.exp(-np.abs(dist)/width)
            face*=1-(strength*near*.83)[:,:,None]
            face+=(strength*21*np.exp(-np.abs(dist-.016)/.007))[:,:,None]
        # Scuffed sapwood lip, torn cambium and shadowed, flecked bark.
        face+=(24*np.exp(-abs(bark_limit+.018)/.016))[:,:,None]
        ring=np.array([71,46,31])+(12*d+13*speck+15*freckles+11*np.cos(a*46+d))[:,:,None]
        ring*=1-.44*sat((boundary+.05)*21)[:,:,None]
        ring+=sat((speck+freckles*.7-1.84)*1.3)[:,:,None]*np.array([80,75,69])
        k=sat(bark_limit*145+.55)[:,:,None]
        paint=clips(face*(1-k)+ring*k)
        alpha=clips((boundary<0)*255)
        if i==15:alpha[:]=255
        paint[alpha==0]=[53,37,26]
        atlas.paste(Image.fromarray(np.dstack([paint,alpha])),((i%4)*n,(i//4)*n))
    atlas.quantize(256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).save(D/'Saw021.png',optimize=True)


def scales(rng,x,y,gx,gy):
    # Distort a cellular field to form broken overlapping plates of older
    # bark. Horizontal and vertical spacings give different flake proportions.
    m=4
    cx=np.floor(x/gx).astype('i')+m
    cy=np.floor(y/gy).astype('i')+m
    size=(int(cy.max())+m,int(cx.max())+m)
    dx,dy,tint,age=rng.uniform(.05,.95,(4,*size)).astype('f')
    near=np.full(x.shape,2000,dtype='f')
    second=near.copy()
    value,peel,drift=[np.zeros_like(near) for _ in range(3)]
    for i in range(-1,2):
        for j in range(-1,2):
            ids=(cy+i,cx+j)
            a=x/gx-(cx+j-m+dx[ids])
            b=y/gy-(cy+i-m+dy[ids])
            d=(a*a+b*b)**.5
            closer=d<near
            second=np.where(closer,near,np.minimum(d,second))
            near=np.minimum(near,d)
            value=np.where(closer,tint[ids],value)
            peel=np.where(closer,age[ids],peel)
            drift=np.where(closer,b,drift)
    return second-near,value,peel,drift

def bark(rng,w,h,skid):
    x,y=np.meshgrid(np.arange(w,dtype='f'),np.arange(h,dtype='f'))
    def n(a,b):
        return noise(rng,w,h,a,b)
    broad=n(13,8)
    rough=n(w//5,h//4)
    dust=rng.standard_normal(x.shape,dtype='f')
    med=n(w//24,h//13)
    # Ragged edges follow smaller fissures and cut across the larger scales.
    p=x+8*n(25,19)+3*med+1.2*rough+.39*dust
    q=y+2.8*n(28,8)+1.35*n(w//16,h//16)+rough*.5+.27*dust
    u,t,peel,b=scales(rng,p,q,81 if not skid else 54,11 if not skid else 12)
    v,f,_,a=scales(rng,p+3*rough,q,35,7)
    valley=np.exp(-u*19)
    crease=np.exp(-v*23)
    ridge=np.exp(-abs(u-.116)*24)
    field=48*(t-.5)+29*(f-.5)+10*med+7*broad+9*rough+17*dust
    field+=-98*valley+37*ridge-33*crease+11*np.exp(-abs(v-.157)*18)
    field-=29*b+10*a
    gray=np.array([111,95,81] if not skid else [87,72,58])+field[:,:,None]*[1,.92,.84]
    orange=sat((peel-.62)*2.8+.16*rough+.18*med+.08*dust-.25)*sat(.25+u*1.45)
    gray+=orange[:,:,None]*np.array([45,8,-12])
    gray+=sat((rough+.88*dust+.52*broad-1.44)*2)[:,:,None]*[25,28,34]
    # Pruned branches disappear into bark lips, with a pale raised collar and
    # the dark compression ring around each cinnamon-coloured severed nub.
    for i in range(10 if not skid else 4):
        xc=rng.uniform(.05,.95)*w
        yc=rng.uniform(.10,.90)*h
        size=rng.uniform(7,14)
        dx=(x-xc)*.59
        dy=y-yc
        r=(np.hypot(dx,dy)+1.6*rough+.92*med)/size
        dark=1-.59*np.exp(-abs(r-.75)*14)-.19*np.exp(-abs(r-1.05)*11)
        gray*=dark[:,:,None]
        gray+=(28*np.exp(-abs(r-.87)*14)+10*np.exp(-abs(r-1.18)*11))[:,:,None]
        value=18*np.sin(32*r)+11*rough+17*dust-34*np.exp(-r*6)
        knot=np.array([143,89,50])+value[:,:,None]
        alpha=sat((.65-r)*15)[:,:,None]
        gray=gray*(1-alpha)+knot*alpha
    # Scattered crust in fissures, especially where two plates meet.
    frost=sat(.88*rough+.73*dust+.66*broad+.16*med+valley-2.42)
    gray+=frost[:,:,None]*np.array([71,80,88])
    return clips(gray)

def skin():
    rng=np.random.default_rng(6823)
    atlas=Image.new('RGB',(N,N))
    for key,(x,y,w,h) in RECT.items():
        tile=bark(rng,w,h,key=='skid')
        atlas.paste(Image.fromarray(tile),(x,y))
    atlas.save(D/'Pine021.jpg',quality=93,subsampling=1)

def powder():
    rng=np.random.default_rng(201203)
    w,h=256,512
    image=Image.new('RGBA',(512,512))
    for i in range(2):
        y,x=np.mgrid[:h,:w].astype('f')
        s=x/w*2-1
        t=y/h
        d=noise(rng,w,h,6,16)
        fine=noise(rng,w,h,48,131)
        points=rng.standard_normal(x.shape,dtype='f')
        walk=noise(rng,w,h,4,30)*.033+d*.079+fine*.052+points*.031
        if not i:
            # Soft interruptions in the side fringe, with an unbroken core.
            field=.986-abs(s)+walk*.31+.021*np.sin(28*t+5*s)
            field=np.minimum(field,.5-abs(t-.5)+.049+walk*.047)
        else:
            centre=.095*np.sin(16*t)+.074*np.cos(7*t+12*s)
            shape=.591+.28*np.sin(14.65*t)-.154*np.cos(33*t)+.08*np.sin(55*t)
            field=shape-abs(s-centre)+walk*1.46
            field=np.minimum(field,.435-abs(t-.5)+walk*.48)
        a=clips(255*sat(field*19+.5))
        col=clips(np.array([253,258,271])+(10*d+13*fine+14*points-34*sat(.13-field))[:,:,None])
        image.paste(Image.fromarray(np.dstack([col,a])),(i*w,0))
    image.quantize(256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).save(D/'Flurries021.png')

if __name__=='__main__':
    endgrain()
    skin()
    powder()
