"""Small shared hand-directed procedural atlas for the mountain patrol hut."""
import os
from pathlib import Path
D=Path(os.environ['TMPDIR'])/'patrol_asset323'
D.mkdir(exist_ok=True)
N=1024
RECT={**{f'clad{i}':(0,i*44,N,44) for i in range(12)},
      **{f'board{i}':(0,528+i*52,N,52) for i in range(3)},
      **{k:(0,684+i*42,N,42) for i,k in enumerate(['red','oak','trim','blind'])},
      **{f'glass{i}':(i*172,852,172,172) for i in range(3)},
      'snow':(516,852,260,172),'end':(776,852,124,124),
      'iron':(776,976,248,48),'tin':(900,852,124,64),'ice':(900,916,124,60)}
# Narrow base beam carries weather-darkened heartwood.
RECT['oak']=(0,726,N,24)
RECT['sleeper']=(0,750,N,18)
if __name__=='__main__':
    import numpy as np
    from PIL import Image, ImageDraw
    atlas=Image.new('RGB',(N,N))
    rng=np.random.default_rng(903)
    def sat(x):return np.clip(x,0,1)
    def noise(a,b):
        return np.asarray(Image.fromarray(rng.standard_normal((b,a),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
    def vary(c,t):return np.array(c)+t[:,:,None]
    def mix(a,b,q):return a+(b-a)*sat(q)[:,:,None]
    for key,(u,v,w,h) in RECT.items():
        y,x=np.mgrid[:h,:w]
        grit=noise(w,h)
        fine=noise(w//2,h//2)
        broad=noise(max(3,w//31),4)
        if key.startswith('glass'):
            # A low contrast alpine horizon. Veil, frost and runoff laid over
            # two distinct slopes and a foreground of firs reflected in the pane.
            cloud=noise(7,10)*.8+noise(22,24)*.31+fine*.07
            c=mix(vary([36,50,65],.15*y),np.array([113,121,133]),(cloud-.28)*.36)
            offset=[-19,10,19][int(key[-1])]
            top=np.abs(x-(w*.43+offset))*.51+55+noise(26,1)*2+noise(103,1)*1.25
            if key=="glass0":top=top*.69+66
            rocky=noise(25,12)+.6*noise(51,32)+.44*fine
            snow=sat((top+26-y)/20+.32*rocky+.2*np.sin((x+y*.7)*.35))
            c=mix(c,vary([48,55,65],snow*62+rocky*6),y-top)
            ridge=114-abs(x-w*.55)*.47+noise(10,1)*3
            if key=="glass0":ridge=ridge*.72+73
            fir=np.full(w,h*2.)
            for i in range(96):
                a=rng.integers(w)
                b=ridge[0,a]-rng.uniform(0,16)-abs(a-w*.5)**2*.003
                fir=np.minimum(fir,b+np.abs(x[0]-a)*rng.uniform(3,8))
            c=mix(c,vary([24,28,33],4*rocky+4*fine+6*broad),y-fir+fine*2)
            c+=((grit+fine)*4+noise(w,3)*2)[:,:,None]
            c+=np.array([14.,12.,9.]) if key=="glass0" else np.array([1.,2.,3.])
            edge=np.minimum.reduce([x,y,w-x,h-y])
            c=mix(c,[148,158,166],sat(.9-edge*.066)*sat((grit+fine*.7-.65)*.76))
        elif key=='snow':
            t=6*broad+noise(13,11)*6+noise(38,29)*7+fine*9+grit*10
            t+=21*np.tanh(noise(54,32)+fine*.9)
            c=vary([222,227,239],t)
        elif key=='end':
            dist=np.hypot(x-66,y-79)+broad*1.5
            angle=np.arctan2(y-79,x-66)
            t=13*grit+8*fine+17*np.sin(dist*.91+3*np.sin(angle*2))+5*broad
            t-=91*sat((dist-8)/20)*np.exp(-abs((angle+.35+.017*fine)%1.7-.8)*22)
            t-=55*sat(1-np.minimum.reduce((x,w-x,y,h-y))/16)
            c=vary([169,120,71],t)
        elif key in ('blind','iron','tin','ice'):
            t=8*grit+5*fine+8*broad+noise(10,h)*5
            if key=='ice':
                t+=38*np.sin(y*.5)+16*noise(3,h)
            if key=='blind':
                t+=23*np.exp(-abs(y-32)*.8)-33*np.exp(-y*.14)-39*sat((y-34)*.3)
                c=vary([169,170,170],t)
                c=mix(c,[99,62,41],(noise(87,16)+.55*fine-1.99)*1.5)
            else:
                c=vary({'iron':[43,45,45],'tin':[127,130,131],'ice':[162,187,203]}[key],t)
        else:
            clad=key.startswith('clad')
            board=key.startswith('board')
            base=[51,67,57] if clad else [31,45,39] if board else {'oak':[76,61,51],'sleeper':[48,40,35],'trim':[56,69,54],'red':[174,63,57]}[key]
            if key=="board2":base=[43,52,43]
            fibre=noise(19,h)
            flow=noise(7,4)
            q=y+.77*flow+.14*fine
            knots=0.
            for _ in range(2):
                dx=(x-rng.uniform(.10,.91)*w)*.58
                dy=y-rng.uniform(.24,.82)*h
                r=np.hypot(dx,dy)
                q+=dy*np.exp(-r*.105)*1.7
                knots+=np.exp(-r*.15)*(46*np.sin(r*1.55)-37)
            t=6*grit+6*fine+6*fibre+4*flow+3*broad+knots+4*np.sin(q*1.9)+4*np.sin(q*.81)
            t+=rng.uniform(-3.2,3.9)
            end=np.minimum(y,h-y)
            t+=10*np.exp(-abs(y-(h-5))*.9)-24*np.exp(-y*.17)-19*sat((y-h+5)*.75)
            if not clad:t-=20*np.exp(-end*.3)
            for i in range(7):
                r=q-rng.uniform(1,h)+.5*np.sin(x*.021)
                mask=sat(.65+.7*noise(7,1)+.2*fibre)
                t+=mask*(13*np.exp(-abs(r-1.4)*1.3)-43*np.exp(-abs(r)*1.7))
            if board:t-=41*sat((6-end)*.33)
            c=vary(base,t)
            # Paint splits along the raised latewood, exposing silvered areas
            # in ragged streaks and scattered warmer chips on the lower lips.
            split=noise(17,h)*.66+noise(41,h//2)*.46+.26*grit+.28*fine+.32*broad
            flakes=sat((split-(1.32 if clad else 1.74)) *2.45)
            c=mix(c,vary([175,164,144] if key!='red' else [211,139,96],t*.55),flakes)
            c=mix(c,[151,108,72],(noise(166,12)+grit*.7-2.86)*1.9)
            if clad or board:
                c-=sat(1-np.minimum(x,w-x)/34)[:,:,None]*15
        tile=Image.fromarray(np.clip(c,4,255).astype('uint8'))
        if key.startswith('clad') or key=='blind':
            draw=ImageDraw.Draw(tile)
            for a in range(22,1024,196 if key!='blind' else 318):
                a+=int(rng.integers(-2,3))
                b=int(rng.integers(18,27))
                draw.ellipse((a-2,b-2,a+2,b+2),(27,24,20))
                draw.ellipse((a-1,b-1,a+1,b+1),(131,97,68))
                draw.point((a,b-1),(213,190,133))
        atlas.paste(tile,(u,v))
    atlas.save(D/'Patrol025.jpg',quality=94,subsampling=0)
