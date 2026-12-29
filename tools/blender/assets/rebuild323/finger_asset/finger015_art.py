"""Procedural larch, distressed enamel, ironwork and granular snow for fingerpost 015."""
from pathlib import Path
import os
import numpy as np
from PIL import Image,ImageDraw
D=Path(os.environ['TMPDIR'])/'finger_asset323'
D.mkdir(exist_ok=True)
N=1024
# Atlas pixel-space rectangles. Fibre direction follows U.
RECT={**{f'face{i}':((i%2)*512,(i//2)*152,512,152) for i in range(4)},
      **{f'shaft{i}':(0,304+i*70,1024,70) for i in range(4)},
      'snow':(0,584,448,440),'blue':(448,584,240,140),'cap':(688,584,336,78),
      'edge':(448,724,576,50),'end':(960,774,64,250),'iron':(448,774,248,84),
      'plate':(696,774,264,84),'bolt':(448,858,160,166),'timber':(608,858,352,83),
      'bend':(608,941,352,83),'top':(688,662,336,62)}

def noise(rng,w,h,a,b):
    return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize(
        (w,h),Image.Resampling.BICUBIC))

def sat(t):
    return np.clip(t,0.,1.)

def spots(draw,x,y,r,bright):
    for ratio,dx,dy,fill in [(1.39,1,3,'#201b19'),(1.21,0,0,'#6d6258'),(1.12,0,0,'#382d27'),(1,0,0,'#898886')]:
        z=r*ratio
        draw.ellipse((x-z+dx,y-z+dy,x+z+dx,y+z+dy),fill)
    for ratio,dy,fill in [(.97,.8,'#7a7470'),(.93,-1,'#ede9e4' if bright else '#978775'),(.78,.1,'#acb1b4' if bright else '#5a4e46')]:
        draw.regular_polygon((x,y+dy,r*ratio),6,rotation=12,fill=fill)
    draw.line((x-r*.3,y-r*.3,x+r*.33,y+r*.39),'#777673' if bright else '#292222',max(1,round(r*.09)))

def timber(rng,key,w,h,x,y,grit,fine,broad):
    # Latewood and checks track displaced fibre coordinates around individual knots.
    face=key.startswith('face')
    post=key.startswith('shaft')
    grain=noise(rng,w,h,9,h)
    flow=noise(rng,w,h,10,5)
    q=y+1.4*flow+.3*fine+.24*grit
    kx=rng.uniform(.20,.74)*w
    ky=rng.uniform(.28,.74)*h
    dx=(x-kx)*(.47 if post else .76)
    dy=y-ky
    knot=np.hypot(dx,dy)
    q+=dy*np.exp(-knot/15)*1.8
    edge=np.minimum.reduce((x,y,w-x,h-y))
    t=9*grit+9*fine+10*broad+10*grain+8*np.sin(q*.72)+7*np.sin(q*1.94)
    t+=(22*np.sin(knot*2)-35)*np.exp(-knot/12)
    for i in range(13):
        z=rng.uniform(0,h)
        path=q-z-1.1*np.sin(x*.014+z)
        stretch=sat(.53+.7*noise(rng,w,h,7,3)+.17*grain)
        t+=stretch*(34*np.exp(-abs(path+1.55)*1.2)-83*np.exp(-abs(path)*1.26))
    t+=11*np.exp(-abs(edge-5)*.58)-38*np.exp(-edge/3)
    if post:
        # Dark on the lee side of grain checks. Broken latewood along a
        # healed branch makes the bare lower shaft legible at game scale.
        xk=([.331,.315,.384,.28][int(key[-1])])*w
        yk=([.34,.65,.46,.27][int(key[-1])])*h
        distance=np.hypot((x-xk)*.57,(y-yk)*1.3)+.39*flow+fine*.46
        t+=np.exp(-distance/10)*(-73+49*np.sin(distance*1.17))
        t+=22*np.exp(-abs(distance-11)*.5)
        seam=abs(y-yk-11+.8*flow+.8*fine+2.5*np.sin(x*.025))
        t-=88*sat(1-abs(x-xk)/222)*np.exp(-seam*.57)
        t-=35*sat((.16-x/w)*12)+27*sat((x/w-.972)*45)
    base=[113,83,53] if post else [76,59,44] if key=='cap' else [113,78,50]
    wood=np.array(base)+t[:,:,None]*[1,.82,.63]
    if face or key=='end':
        # Flaking finish clusters where water gathers, around checks, along
        # the sawn chamfer, and at high-contact corners. Keep the field blank.
        if face:
            # 45-degree tip cut, expressed in ruler space rather than atlas pixels.
            dist=np.minimum(edge,(w-x+y-63)*.707)
            coverage=10+sat(y/h-.50)*16+sat(x/w-.79)*37
        else:
            dist=edge
            coverage=15
            wood+=np.sin(.61*np.hypot(x+88,(y-50)*.79))[:,:,None]*15
        wear=.5+(coverage-dist+6*flow+3.5*fine+3.4*grit+4.8*grain)*.72
        wear=sat(wear)+sat((fine+.87*broad+.67*grit+.36*grain-3.74)*1.7)
        wear=sat(wear+sat((-t-61)/24)*.86)
        # Water creeps beneath the paint where the wood has split. Flakes
        # peel back from these local patches in the direction of the grain.
        if face:
            tilt=noise(rng,w,h,31,23)
            for j in range(28):
                cx=rng.uniform(.12,.98)*w
                cy=rng.uniform(.87,.992)*h if j%3 else rng.uniform(.07,.93)*h
                size=rng.uniform(4,25) if j%3 else rng.uniform(3,10)
                dist2=np.hypot((x-cx)/size,(y-cy)/(size*.32+1.5))
                wear+=sat((1-dist2+tilt*.32+.24*grit+.22*grain)*2.5)
            wear=sat(wear)
            wear=sat(wear+sat((8-y+fine*2.4+2*flow)*1.1))
            wood=wood*(1-.4*sat((10-y)*.23))[:,:,None]
        cold=np.array([237,222,208])+(.32*t+3*grain+2*grit+3*flow-13*np.exp(-dist.clip(0)/12))[:,:,None]
        return cold*(1-wear[:,:,None])+wood*wear[:,:,None]
    return wood

def make():
    rng=np.random.default_rng(158042)
    atlas=Image.new('RGB',(N,N))
    for key,(x0,y0,w,h) in RECT.items():
        y,x=np.mgrid[0:h,0:w].astype('f')
        broad=noise(rng,w,h,8,6)
        fine=noise(rng,w,h,w//4,h//4)
        grit=rng.standard_normal(x.shape,dtype='f')
        edge=np.minimum.reduce((x,y,w-x,h-y))
        if key=='snow':
            cloud=noise(rng,w,h,22,26)
            cover=10*broad+12*cloud+12*fine+14*grit
            cover-=sat(-1.21-.85*cloud-.97*fine-.65*grit)*33
            shadow=sat((.10+fine*.008-np.hypot(x/w-.5,y/h-.5))/.045)
            col=np.array([251,255,268])+cover[:,:,None]-shadow[:,:,None]*[85,81,77]
        elif key in ('plate','iron','bend','bolt','blue'):
            base=[70,126,154] if key=='blue' else [152,154,157] if key=='bolt' else [48,43,42]
            pitting=.68*grit+.75*fine+.67*broad+.92*noise(rng,w,h,21,11)
            if key=='blue':
                pitting+=1.14*noise(rng,w,h,13,7)+.95*noise(rng,w,h,28,19)
            rust=sat(2*(pitting+2*np.exp(-edge/8)-(1.88 if key=='blue' else 3.07)))
            t=6*grit+6*fine+3*broad+38*np.exp(-abs(edge-5)*.6)-26*np.exp(-edge*.31)
            col=np.array(base)+t[:,:,None]
            col=col*(1-rust[:,:,None])+rust[:,:,None]*(np.array([96,62,37])+(.8*t+grit*12)[:,:,None])
            col+=18*np.exp(-abs(pitting-2.4)*4)[:,:,None]
        else:
            col=timber(rng,key,w,h,x,y,grit,fine,broad)
        tile=Image.fromarray(np.clip(col,0,255).astype('uint8'))
        pen=ImageDraw.Draw(tile)
        if key=='plate':
            # Draw on a physically square grid before fitting the UV island.
            decal=Image.new('RGBA',(116,84))
            spots(ImageDraw.Draw(decal),82,42,20,True)
            decal=decal.resize((w,h),Image.Resampling.BICUBIC)
            tile.paste(decal,(0,0),decal)
        if key=='iron':
            decal=Image.new('RGBA',(111,84))
            spots(ImageDraw.Draw(decal),27,42,9,False)
            decal=decal.resize((w,h),Image.Resampling.BICUBIC)
            tile.paste(decal,(0,0),decal)
        if key=='bolt':
            spots(pen,80,83,78,True)
        atlas.paste(tile,(x0,y0))
    atlas.save(D/'Larch015.jpg',quality=94,subsampling=1)

if __name__=='__main__':
    make()
