"""Fabrication charts. Spun enamel with welded seams, chipped sections
and concrete run-off near the lip. Worn rubber moulding and engine vents."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np
from swatches import W,H,charts
rng=np.random.default_rng(51065)
def sat(x):return np.clip(x,0,1)
def edge(x,k):return np.exp(-k*abs(x))
def rgb(x,c):return np.array(c)+x[...,None]*[1,.93,.84]
def mix(a,b,q):return a+(b-a)*q[...,None]
def paint(key,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u,v=(x+.5)/w,(y+.5)/h
    def noise(dx,dy=None):
        q=rng.standard_normal((max(2,round(h/(dy or dx))),max(2,round(w/dx))),dtype=np.float32)
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    dust,grit,small,spot,wash,big=[noise(k) for k in (1,2,4,10,29,74)]
    raw=11*dust+7*grit+5*small+4*spot+3*wash
    margin=np.minimum(v,1-v)
    rim=np.minimum(margin,np.minimum(u,1-u))
    r=np.hypot(2*u-1,2*v-1)
    ang=np.arctan2(v-.5,u-.5)
    steel=rgb(raw+9*grit+7*spot,(103,91,79))
    concrete=rgb(1.28*raw+7*spot-6*big,(165,157,147))
    yellow=(242,157,0)
    q=raw+30*edge(rim-.033,44)-42*edge(rim,56)
    colors={'cone':yellow,'bowl':(254,175,8),'band':(83,75,68),'lip':(148,114,71),
        'back':(188,111,0),'brace':(66,62,59),'ring':(62,57,53),'yellow':yellow,'motor':yellow,
        'pivot':(198,125,0),'bearing':(224,144,4),'cover':yellow,'nut':(118,110,100),'pin':(82,75,71),
        'zinc':(131,119,109),'rubber':(48,43,42),'stud':(62,58,53)}
    def bolt(a,X,Y,radius):
        dx=(u-X)/radius;dy=(v-Y)/radius
        d=np.hypot(dx,dy)
        relief=18*dx+32*dy
        a-=62*edge(d-1,7)[...,None]
        b=rgb(raw*.5+relief-31*edge(d-.7,16)+38*edge(d-.88,23),(93,84,74))
        a=mix(a,b,sat((1-d)*66))
        d=np.maximum(abs(dx),.5*abs(dx)+.866*abs(dy))
        return mix(a,rgb(raw+2*relief+51*edge(d-.49,20),(109,103,96)),sat((.64-d)*66))
    if key in ('inner','grime'):
        light=1-v if key=='inner' else 0*v
        q=(1.1*raw+10*noise(23,3)+8*wash)*(.14+.83*light)
        q+=60*light+10*light**5
        return rgb(q,(95,85,73))
    if key=='wheel':
        shoulder=24*edge(r-.886,35)-24*edge(r-.954,61)
        blocks=abs(((ang*32/np.pi)%2)-1)+.6*(r-.81)
        shoulder+=(16*edge(blocks-.76,13)-26*sat((blocks-.8)*28))*sat((r-.819)*120)
        a=rgb(.79*raw+shoulder+10*edge(r-.718,108)+19*edge(r-.594,65),(47,43,39))
        metal=rgb(raw+48*edge(r-.545,126)-49*edge(r-.493,33)+30*edge(r-.418,44)+19*np.sin(ang),(74,66,58))
        a=mix(a,metal,sat((.564-r)*140))
        for x,y in ((.5,.36),(.5,.64),(.36,.5),(.64,.5)):a=bolt(a,x,y,.033)
        return bolt(a,.5,.5,.103)
    if key=='tread':
        X,Y=(u*26+.3*abs(v-.5))%1,(v*3)%1
        land=np.minimum(np.minimum(X,1-X),np.minimum(Y,1-Y))
        return rgb(raw+15*edge(land-.116,19)-32*sat((.094-land)*26)-12*edge(v-.5,28),(47,43,39))
    if key in ('cone','bowl','band','lip','ring'):
        q=raw-38*edge(margin,24)+23*edge(margin-.054,64)
    if key in ('cone','bowl'):
        # Six welded gores interrupted by spots of wear and exposed metal.
        seam=np.sin(6*np.pi*(u+.00039*small+.00026*grit))
        q+=39*edge(seam,58)-37*edge(seam-.045,49)
        if key=='cone':q-=35*edge(1-v,9)+15*edge(v-.08,65)
        if key=='bowl':q-=19*edge(v-.48,61)+34*edge(v,6)
    if key=='band':q+=17*noise(50,1.4)+30*edge(margin-.08,85)
    if key=='brace':q+=28*edge(margin-.06,66)+7*noise(42,2)
    if key=='lip':q+=19*noise(16,1.3)+37*edge(v-.57,9)
    if key in ('bearing','pin','back'):q+=33*edge(r-.88,35)-29*edge(r-.82,26)
    a=rgb(q,colors.get(key,(66,62,59)))
    loss=.47*grit+.42*small+.36*spot+.52*dust+.17*wash+.95*edge(rim,13)
    a=mix(a,steel,sat((loss-1.52)*2.8))
    wet=.2*wash+.46*spot+.42*small+.51*grit+.41*dust
    if key=='cone':
        rain=noise(2,64)+.3*noise(5,71)
        wet+=1.45*edge(1-v,5)+.55*rain*edge(1-v,2)
        a=mix(a,steel,sat((wet-1.15)*1.75)*edge(1-v,4))
    elif key=='lip':wet+=1.14
    elif key in ('brace','band','ring'):wet+=.26
    a=mix(a,concrete,sat((wet-1.81)*2.5)*.88)
    if key in ('motor','pivot'):
        for X in (.095,.905):
            for Y in (.118,.882):a=bolt(a,X,Y,.04 if key=='motor' else .065)
        if key=='motor':
            for i in range(5):
                d=v-(.236+i*.129)
                X=sat((.287-abs(u-.5)+.012*small)*105)
                a=mix(a,rgb(raw*.4,(34,28,21)),X*sat((.046-abs(d))*118))
                a=mix(a,rgb(raw+46*edge(d-.037,103)-68*edge(d+.009,67),(224,149,13)),X*sat((.042-abs(d-.022))*93))
    if key=='pin' or key=='nut':return bolt(a,.5,.5,.442)
    if key=='back':
        for i in range(10):
            phi=i*np.pi/5
            a=bolt(a,.5+.4*np.sin(phi),.5+.4*np.cos(phi),.036)
    return a
atlas=Image.new('RGB',(W,H))
for key,(x,y,w,h) in charts.items():
    q=np.clip(paint(key,w-10,h-10)[::-1],0,255).astype(np.uint8)
    atlas.paste(Image.fromarray(np.pad(q,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
atlas.resize((1280,1280),Image.Resampling.LANCZOS).save(Path(sys.argv[1])/'mixer.jpg',quality=94,subsampling=1)
