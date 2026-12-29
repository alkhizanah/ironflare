"""Sawn conifer ends, weathered beams, deeply fissured bark and a bolted tie."""
from pathlib import Path
import os
from math import pi, tau, cos, sin
import numpy as np
from PIL import Image,ImageDraw

D=Path(os.environ['TMPDIR'])/'cordwood_asset323'
D.mkdir(exist_ok=True)
N=1024
# UV patches are authored with the first coordinate following the wood fibres.
RECT={'post0':(0,0,768,104),'post1':(0,104,768,104),'post2':(0,208,768,104),
      'post3':(0,312,768,104),'brace':(0,416,768,88),'runner':(0,504,768,64),
      'plate':(0,568,512,92),'rim':(512,568,256,92),'steel':(768,568,128,92),
      'nut':(896,568,128,92),'bark0':(0,660,512,364),'bark1':(512,660,512,364),
      'snow':(768,0,256,568)}

def noise(rng,w,h,a,b):
    return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize(
        (w,h),Image.Resampling.BICUBIC))

def sat(t):
    return np.clip(t,0,1)

def clips(t):
    return np.clip(t,0,255).astype('uint8')

def endgrain():
    rng=np.random.default_rng(3381)
    U=rng.uniform
    atlas=Image.new('RGBA',(N,N),(55,37,29,0))
    rsize=170
    for i in range(36):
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
        bark_limit=boundary+U(.091,.151)+.011*d+.009*speck
        cx,cy=U(-.20,.20),U(-.12,.12)
        t=np.arctan2(y-cy,x-cx)
        offset=U(0,tau)
        age=np.hypot(x-cx,y-cy)
        age*=1+.034*np.sin(2*t+offset)+.025*np.cos(3*t+offset)+.014*np.cos(5*t-offset)
        age+=.009*d+.002*speck
        phase=age*U(14,23)+.35*np.sin(age*13+offset)+.1*np.sin(age*34)+.025*freckles
        rings=17*np.sin(tau*phase)-15*np.exp(-abs(phase%1-.72)*18)
        fibres=np.sin((x*cos(offset)+y*sin(offset))*U(128,183)+d*.55)
        m=rng.uniform(-20,20)
        tone=m+7*d+rings+7*fibres+15*speck+20*freckles
        tone+=8*np.sin(23*t+offset)*r-23*sat((age-.72)*4)-17*np.exp(-age*13)
        face=np.array([135,96,64])+tone[:,:,None]*[1,.83,.69]
        # Several irregular drying splits. Some stop before reaching the pith.
        for j in range(rng.integers(4,10)):
            phi=U(-pi,pi)
            bend=U(-.075,.075)
            reach=U(.49,1.02)
            start=U(.47,.78) if j>=3 else U(0,.054)
            axis=(x-cx)*cos(phi)+(y-cy)*sin(phi)
            dist=(x-cx)*sin(phi)-(y-cy)*cos(phi)+.005*d+.003*speck+bend*age**2
            width=U(.008,.015)*(.61+.55*age)
            strength=sat((axis-start)*30)*sat((reach-axis)*20)
            near=np.exp(-np.abs(dist)/width)
            face*=1-(strength*near*.83)[:,:,None]
            face+=(strength*21*np.exp(-np.abs(dist-.016)/.007))[:,:,None]
        # Scuffed sapwood lip, torn cambium and shadowed, flecked bark.
        face+=(24*np.exp(-abs(bark_limit+.018)/.016))[:,:,None]
        ring=np.array([55,36,25])+(14*d+16*speck+18*freckles+11*np.cos(a*46+d))[:,:,None]
        ring*=1-.44*sat((boundary+.05)*21)[:,:,None]
        ring+=sat((speck+freckles*.7-1.84)*1.3)[:,:,None]*np.array([80,75,69])
        k=sat(bark_limit*145+.55)[:,:,None]
        paint=clips(face*(1-k)+ring*k)
        alpha=clips((boundary<0)*255)
        paint[alpha==0]=[53,37,26]
        atlas.paste(Image.fromarray(np.dstack([paint,alpha])),((i%6)*n,(i//6)*n))
    atlas.quantize(256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).save(D/'Cuts012.png',optimize=True)

def bolt(draw,x,y,r,light=False):
    for size,dx,dy,fill in [(1.24,2,3,'#241d18'),(1.09,0,0,'#9d8d7e'),(1,0,0,'#423a34'),(.83,-.5,0,'#211e1a')]:
        m=r*size
        draw.ellipse([x-m+dx,y-m+dy,x+m+dx,y+m+dy],fill)
    for s,dy,c in [(.91,0,'#b6b5b0' if light else '#966946'),(.72,.3,'#797b7e' if light else '#513e31')]:
        draw.regular_polygon((x,y+dy,r*s),6,rotation=13,fill=c)

def boards():
    rng=np.random.default_rng(923)
    atlas=Image.new('RGB',(N,N))
    for key,(x0,y0,w,h) in RECT.items():
        y,x=np.mgrid[0:h,0:w].astype('f')
        u,v=x/w,y/h
        broad=noise(rng,w,h,11,6)
        fine=noise(rng,w,h,w//4,h//4)
        streak=noise(rng,w,h,25,h)
        grit=rng.standard_normal(x.shape,dtype='f')
        edge=np.minimum.reduce((x,w-x,y,h-y))
        if key=='snow':
            t=13*grit+9*fine+6*broad+8*noise(rng,w,h,19,46)
            col=np.array([249,255,270])+t[:,:,None]
        elif key in ['plate','steel','nut']:
            t=9*grit+7*fine+3*broad+30*np.exp(-abs(edge-5)*.6)-14*np.exp(-edge*.2)
            col=np.array([60,57,56])+t[:,:,None]
            rust=sat((grit+fine*.7+broad*.4+np.exp(-edge*.08)-1.4)*1.2)
            col+=rust[:,:,None]*[66,34,11]
        else:
            bark=key.startswith('bark')
            base=[129,108,89] if bark else [144,109,80] if key=='brace' else [76,56,41]
            f=noise(rng,w,h,9,16)
            q=v*h+.8*f+.45*fine+.24*grit+(2.1 if bark else .65)*broad
            if not bark:
                dx=(u-rng.uniform(.24,.73))*w*.37
                dy=y-rng.uniform(.21,.78)*h
                knot=np.hypot(dx,dy)
                q+=dy*np.exp(-knot/13)*1.7
            else:
                knot=np.full_like(q,100)
            ridges=7*np.sin(q*2.4)+9*np.sin(q*.76)+11*streak
            scale=(1.25 if bark else 1)
            t=10*broad+17*grit+15*fine+ridges
            t+=14*np.sin(knot*2)*np.exp(-knot/13)-58*np.exp(-knot/5)
            for j in range(h//(13 if bark else 12)):
                z=rng.uniform(0,h)
                path=q-z-(3 if bark else 1)*np.sin(u*11+z)
                band=sat(noise(rng,w,h,8,3)+.38*streak+.44)
                t+=band*(24*np.exp(-abs(path+2.5)*.59)-70*np.exp(-abs(path)*.73/scale))
            t+=15*np.exp(-abs(edge-6)/3)-41*np.exp(-edge/4)
            if key.startswith('post'):
                t-=29*sat((.19-u)*6)
            if bark:
                t*=1.75
            col=np.array(base)+t[:,:,None]*[1,.86,.72]
            # Frost survives in protected grooves. More accumulates on the lower sill.
            patch=sat(1.4*fine+.6*streak+.72*grit+.45*broad-(2.25 if bark else 3.05))
            if key=='runner':
                patch+=sat((.085-v)*20+grit*.6+.2*fine)
            col+=sat(patch)[:,:,None]*[89,92,105]
        tile=Image.fromarray(clips(col))
        draw=ImageDraw.Draw(tile)
        if key=='plate':
            bolt(draw,43,46,21,True)
            bolt(draw,w-42,46,14)
        if key=='nut':
            bolt(draw,w//2,h//2,39,True)
        atlas.paste(tile,(x0,y0))
    atlas.save(D/'Timber012.jpg',quality=93,subsampling=1)

if __name__=='__main__':
    endgrain()
    boards()
