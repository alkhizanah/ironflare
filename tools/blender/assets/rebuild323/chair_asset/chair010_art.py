"""Shared hand-mapped surface atlas for a weathered Alpine chairlift."""
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from math import pi, sin, cos

D=Path(os.environ['TMPDIR'])/'chair_asset323'
D.mkdir(exist_ok=True)
N=1024
RECT={
    'passenger':(0,0,736,206),'back':(0,206,736,206),
    'socket':(736,0,288,164),'hinge':(736,164,144,132),'fastener':(880,164,144,132),
    'cut':(736,296,116,116),'end':(852,296,172,116),
    'slat0':(0,412,850,69),'slat1':(0,481,850,69),
    'slat2':(0,550,850,69),'slat3':(0,619,850,69),
    'grain':(0,688,850,45),'strap':(850,412,56,321),'jaw':(906,412,118,82),'keeper':(906,494,118,54),'rail':(906,548,118,185),
    'pine':(0,733,742,130),'bright':(0,863,545,85),'black':(0,948,545,76),
    'rope':(742,733,282,130),'steel':(545,863,479,104),'snow':(545,967,479,57)
}

rng=np.random.default_rng(31)

def wash(w,h,n,m):
    pixels=rng.standard_normal((m,n)).astype('f')
    return np.asarray(Image.fromarray(pixels).resize((w,h),Image.Resampling.BICUBIC))

def fastener(draw,x,y,r):
    for q,dx,dy,color in [(1.18,1.6,1.7,'#252622'),(1,0,0,'#e2ded1'),(.9,.5,.6,'#605c57'),
                          (.74,-.1,-.15,'#2e2b27'),(.60,-.6,-.7,'#dfdfd7')]:
        draw.ellipse((x+dx-r*q,y+dy-r*q,x+dx+r*q,y+dy+r*q),color)
    draw.regular_polygon((x,y,r*.51),n_sides=6,rotation=15,fill='#817f76')
    draw.line([(x-r*.39,y-r*.19),(x+r*.33,y-r*.32)],'#f7f5ed',max(1,int(r*.12)))

def paint():
    atlas=Image.new('RGB',(N,N))
    for name,(x,y,w,h) in RECT.items():
        sy,sx=np.mgrid[0:h,0:w]
        u,v=sx/w,sy/h
        edge=np.minimum.reduce((sx,w-1-sx,sy,h-1-sy)).astype('f')
        dust=wash(w,h,18,6)
        grain=rng.standard_normal((h,w)).astype('f')
        fleck=wash(w,h,max(2,w//4),max(2,h//4))
        tiny=wash(w,h,max(2,w//2),max(2,h//2))
        streak=wash(w,h,max(2,w//3),3)
        pitted=dust*.36+fleck*.71+tiny*.49+grain*.29
        chamfer=np.exp(-abs(edge-4)/2.5)*22-np.exp(-edge/3)*36
        if name.startswith('slat') or name=='grain':
            undulate=wash(w,h,6,3)*.49
            bands=np.sin(2*pi*(v*7+undulate+.14*dust+u*2.2))
            fibers=wash(w,h,10,66)
            t=bands*13+19*fibers+10*dust+10*grain+5*fleck+10*np.sin(5*v*pi+u*4)
            t+=26*np.exp(-abs(edge-4)/1.3)-54*np.exp(-edge/3.8)
            t+=rng.uniform(-10,10)
            col=np.array([145,82,34])+t[:,:,None]*[1,.85,.47]
            col+=np.clip((pitted+1-edge/6)*.32,0,.85)[:,:,None]*[73,76,67]
        elif name=='end':
            rings=np.sin(np.hypot(u-.33,v-1.0)*63+dust*.7+grain*.12)
            col=np.array([105,62,31])+(rings*17+grain*8+chamfer)[:,:,None]
        elif name=='rope':
            a=2*pi*(v*8-u*7.5)
            lay=np.sin(a)+.38*np.sin(2*a+.9)
            strands=np.sin(6*a+.49*np.sin(u*6))
            col=np.array([117,115,109])+(lay*54+strands*16+grain*8)[:,:,None]
        elif name=='cut':
            radius=np.hypot(u-.5,v-.5)
            col=np.array([52,50,42])+(grain*8+16*np.sin(42*radius))[:,:,None]
        elif name=='snow':
            col=np.array([225,231,244])+(dust*6+grain*8+fleck*5-47*v**5)[:,:,None]
        elif name=='black':
            col=np.array([30,30,31])+(dust*2+grain*3+fleck*4+chamfer*.38)[:,:,None]
            col+=(np.sin(2*pi*u*47)*2.6+12*np.cos(2*pi*v))[:,:,None]
        elif name in ['jaw','keeper']:
            # Relief painted into the die lip and forged clamp halves. The
            # actual wire rope and split between jaws remain modelled in 3D.
            rim=np.exp(-abs(edge-7)/3)*34-19*np.exp(-abs(edge-11)/2)
            t=grain*8+fleck*10+dust*6+chamfer+rim
            t-=38*np.exp(-((u-.5)/.21)**2-((v-(1 if name=='keeper' else 0))/.38)**2)
            t-=43*np.exp(-((v-(1 if name=='keeper' else 0))/.082)**2)
            t+=np.sin(pi*3*v)*9
            col=np.array([114,112,107])+t[:,:,None]
        elif name in ['bright','steel','hinge','fastener']:
            level=149 if name in ['bright','fastener'] else 118
            if name=='hinge': level=147
            t=grain*9+fleck*7+dust*9+chamfer+wash(w,h,5,h)*4
            if name=='steel':
                t+=np.clip(pitted-1,0,1)*33-12*streak
            col=np.array([level,level+1,level+2])+t[:,:,None]
        else:
            base={'passenger':(30,50,43),'back':(29,46,41),'strap':(43,73,63),
                  'pine':(38,65,54),'socket':(39,64,53),'rail':(51,74,61)}[name]
            t=grain*3+fleck*3+dust*4+streak*3+chamfer*.72
            if name=='pine':
                t+=5*np.sin(v*2*pi)+wash(w,h,4,h)*2.1
            col=np.array(base)+t[:,:,None]*[.89,1,.91]
            # Land chipped enamel mainly near raised corners and rolled rails.
            mask=np.clip((pitted-2.0+.74*np.exp(-edge/10))*2.7,0,1)
            metal=np.array([151,111,69])+(grain*16+fleck*18)[:,:,None]
            col=col*(1-mask[:,:,None])+metal*mask[:,:,None]
        if name=='passenger':
            x0,y0,x1,y1=216,43,520,163
            mask=(sx>=x0)&(sx<=x1)&(sy>=y0)&(sy<=y1)
            panel=np.array([219,212,197])+(dust*6+grain*6+streak*3)[:,:,None]
            col[mask]=panel[mask]
        tile=Image.fromarray(np.clip(col,0,255).astype('uint8'))
        draw=ImageDraw.Draw(tile)
        if name=='passenger':
            draw.rectangle((216,43,520,163),outline='#121715',width=3)
            draw.line([(219,159),(219,46),(517,46)],fill='#fff5e0',width=2)
            for a in (231,505):
                for b in (58,148):fastener(draw,a,b,7)
        if name in ['back','passenger']:
            for a in (14,w-14):
                for b in (13,h-13):fastener(draw,a,b,3)
        if name.startswith('slat'):
            for a in [32,w-32]:fastener(draw,a,h/2,8)
        if name=='jaw':
            for x_bolt in (16,102):fastener(draw,x_bolt,27,8)
        if name=='rail':
            for colx in (21,59,97):
                draw.rectangle((colx-3,0,colx+3,h),fill='#2c3530')
                draw.rectangle((colx-2,0,colx+2,h),fill='#787973')
                draw.rectangle((colx-1,0,colx+1,h),fill='#aaaba3')
        if name=='cut':
            for r,n in [(0,1),(14,6),(28,12),(42,18)]:
                for j in range(n):
                    a=j*2*pi/n+r
                    xx=w/2+r*cos(a)
                    yy=h/2+r*sin(a)
                    draw.ellipse((xx-6,yy-6,xx+6,yy+6),'#a69e8b',outline='#48443b',width=2)
                    draw.ellipse((xx-3,yy-4,xx+3,yy+1),'#e0dbd0')
        if name=='socket':
            for a in (40,w-40):fastener(draw,a,h*.52,24)
        if name=='strap':
            for a in (49,175):fastener(draw,w/2,a,11)
        if name in ['hinge','fastener']:
            fastener(draw,w/2,h/2,39 if name=='hinge' else 58)
        atlas.paste(tile,(x,y))
    atlas.save(D/'Chair010.jpg',quality=94,subsampling=0)

if __name__=='__main__':
    paint()
