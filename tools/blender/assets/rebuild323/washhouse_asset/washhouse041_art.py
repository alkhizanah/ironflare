"""Larch clapboards, cast hinges, worn snow and overlapping boot impressions."""
import os
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
N=1024
D=Path(os.environ['TMPDIR'])/'washhouse_asset323'
RECT={**{f'w{i}':(0,49*i,800,49) for i in range(15)},'path':(0,735,1024,106),
      'snow':(0,841,512,183),'stone':(512,841,512,93),'clap':(512,934,512,90),
      'strap':(800,0,224,68),'latch':(800,68,224,71),'glass':(800,139,114,153),
      'end':(914,139,110,153),'iron':(800,292,224,88),'roof':(800,380,224,179),
      'silver':(800,559,109,89),'bolt':(909,559,115,89),'void':(800,648,224,87)}

def sat(t):return np.clip(t,0,1)
def mix(c,b,a):return c+(b-c)*sat(a)[:,:,None]
def tex(key,w,h):
    def n(a,b):
        return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
    y,x=np.mgrid[:h,:w]
    g,f,d=n(w,h),n(w//3,h//3),n(8,5)
    t=14*g+9*f+6*d
    if key[0]=='w' or key=='clap':
        q=y+.79*d+.46*f+.15*g+.78*np.sin(x*.022+d*.2)
        for _ in range(rng.integers(1,3)):
            a=rng.uniform(.07,.93)
            b=rng.uniform(.19,.79)
            dx=(x-a*w)*rng.uniform(.56,.92)
            dy=y-h*b
            r=np.hypot(dx,dy)+.28*f
            q+=dy*np.exp(-r*.1)*1.66
            t+=(54*np.sin(r*1.67)-57)*np.exp(-r*.13)-29*np.exp(-abs(r-7.5))
        t+=8*np.sin(q*1.4)+8*np.cos(q*.57)+11*n(18,h)+6*n(7,9)
        for j in range(11):
            dist=q-rng.uniform(0,h)-1.8*np.sin(x*.005+j)
            t+=sat(.67+.85*n(6,1))*(28*np.exp(-abs(dist-1.8)*1.26)-81*np.exp(-abs(dist)*1.4))
        t-=54*sat((6-np.minimum(y,h-y))*.29)
        t+=24*np.exp(-abs(y-6))
        t-=20*sat(1-np.minimum(x,w-x)/35)
        tint=rng.uniform(-19,15)
        base=[121,92,68] if key!='clap' else [85,54,33]
        c=base+(t+tint)[:,:,None]*[1,.82,.69]
        if key!='clap':
            wash=sat(.82-(x/w)*2.94+.13*d+.09*g)
            c=mix(c,np.array([87,76,68])+t[:,:,None]*.75,wash)
            c=mix(c,np.array([178,148,106]),(n(81,h)+f*.64+g*.4-2.2)*1.5)
            for u in (46,752):
                a=np.hypot(x-u,y-21)
                c=mix(c,np.array([45,37,32]),4-a)
                c=mix(c,np.array([153,140,129]),2.8-a)
        else:
            for v in (0,45,90):c-=np.exp(-abs(y-v)*.17)[:,:,None]*30
        return c
    if key=='end':
        t+=np.sin(np.hypot(x-72,y-65)*1.16+f*.4)*16
    if key in ('snow','path'):
        c=[220,225,239]+(t+9*n(32,23)+9*f)[:,:,None]
        if key=='snow':return c
        # Two door bays per strip. Interrupted tread grooves inside elliptical
        # heel and toe impressions, then a broken fringe of compacted slush.
        traffic=np.sin(x/w*2*np.pi)**4
        c=mix(c,np.array([79,65,57])+t[:,:,None],traffic*(1-y/h)*2.3+.33*d+.23*f+.10*g-.46)
        for j in range(18):
            a=(j+.52)*w/18+rng.uniform(-26,26)
            b=rng.uniform(27,h-27)
            t0=rng.uniform(-.58,.58)+(1.38 if j%3==0 else 0)
            dx=(x-a)*np.cos(t0)+(y-b)*np.sin(t0)
            dy=(y-b)*np.cos(t0)-(x-a)*np.sin(t0)
            r=np.minimum(np.hypot((dx-12)/23,dy/14),np.hypot((dx+19)/13,dy/12))+.037*g
            tread=sat(.6+np.sin((dx+abs(dy)*.5)*.77))
            c-=((66+46*tread)*sat(6*(1-r))*(.77+.18*f))[:,:,None]
            c+=(39*np.exp(-abs(r-1.07)*11))[:,:,None]
        return c
    base={'glass':[94,125,107],'iron':[54,50,49],'roof':[51,55,61],'silver':[151,147,143],
          'stone':[78,68,62],'bolt':[136,128,118],'end':[107,77,56],'void':[17,12,10],
          'latch':[142,140,136],'strap':[61,55,51]}[key]
    if key=='glass':t+=24*np.sin(x*.27)+24*d+15*f
    if key=='stone':t+=13*f+11*n(29,5)
    if key=='roof' or key=='void':t*=.48
    c=base+t[:,:,None]
    if key in ('strap','latch','bolt'):
        c=mix(c,[138,83,43],(f+g*.5-1.69)*.84)
        for a in ([78,183] if key=='strap' else [24,201] if key=='latch' else [58]):
            r=np.hypot(x-a,y-h/2)
            u=10 if key=='latch' else 13 if key=='strap' else 36
            c=mix(c,[33,24,22],u+3-r)
            c=mix(c,[113,105,94]+(t*.8-(y-h/2)*4)[:,:,None],u-r)
            c-=sat(2-abs(x-a-(y-h/2)*.48))[:,:,None]*sat(u*.68-r)[:,:,None]*83
    return c

if __name__=='__main__':
    rng=np.random.default_rng(92341)
    im=Image.new('RGB',(N,N))
    for key,(x,y,w,h) in RECT.items():
        im.paste(Image.fromarray(np.clip(tex(key,w,h),3,255).astype('uint8')),(x,y))
    im.save(D/'Washhouse041.jpg',quality=92,subsampling=0)
