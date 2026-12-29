"""Offline colour and weathering bake. No input photography or rendered geometry."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from plan import WORK,SCHEDULE,elevation,openings,CHART

def field(w,h):
    global X,Y,W,H
    W,H=w,h
    Y,X=np.mgrid[0:h,0:w].astype('f')
    X/=w-1
    Y/=h-1

def noise(f,g=None):
    a=rng.standard_normal((int(g or f),int(f)),dtype='f')
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))

def texture(rgb,q):
    return np.array(rgb,dtype='f')+np.broadcast_to(q,X.shape)[:,:,None]

def blend(a,b,t):
    return a+(b-a)*np.clip(t,0,1)[:,:,None]

def wall(i,side):
    w,h=elevation(i,side)
    x=(X-.5)*w
    z=Y*h
    mineral=noise(9)*3+noise(27)*2+noise(63)*2.8+noise(171)*3.8+noise(W)*5
    pits=noise(236)+noise(W)*.72
    dust=noise(13)*.58+noise(38)*.34+noise(103)*.2+noise(275)*.2+noise(W)*.14
    p=texture((231,224,209) if i in (215,219) else (234,229,220),mineral-11*(pits<-1.65)-25*(pits<-2.5))
    # Whitewash eroded at grade and where rain runs down from sill ends and scuppers.
    shade=np.zeros_like(z)
    moisture=np.zeros_like(z)
    for kind,c,b,l,t in openings(i,side):
        d=abs(x-c)-l*.5
        if kind=='win': d-=.47
        dz=abs(z-(b+t*.5-.036))-t*.5
        shade+=32*np.exp(-16*np.hypot(np.maximum(0,d),np.maximum(0,dz)))
        if b>.4:
            for s in [-1,1]:
                run=x-c-s*(l*.5+.064)+dust*.014
                moisture+=np.exp(-abs(run)/.05)*np.exp(-abs(z-b)/.405)*(z<b)
            shade+=38*np.exp(-16*abs(z-b+.063))*np.clip(5*(l*.5+.25-abs(x-c)),0,1)
    if i not in (206,210):
        shade+=24*np.exp(-(h-z)*11)
        if side in (1,3):
            moisture+=np.exp(-abs(x-1.67+dust*.04)/.09)*np.exp(-(h-z)*1.38)
    shade+=np.exp(-z*3.5)*(24+9*dust)
    p-=(shade[:,:,None]+moisture[:,:,None]*np.array([36,39,38],dtype='f'))
    if i in (213,216,218,210,206):
        line={206:.67,210:.24}.get(i,.31)
        water=z-line-.014*dust
        if i==206:
            water-=.08*noise(8,2)+.052*dust+.14*np.exp(-5*(w*.5-abs(x)))
        blue=texture((80,127,147) if i!=206 else (63,101,110),mineral+9*dust-21*np.exp(-z*5))
        p=blend(p,blue,water<0)
        p=blend(p,texture((181,178,159),mineral*2), (abs(water)<.05)*(dust>.32))
    # Irregular pockets of exposed fieldstone. Restrict them to localized damp areas.
    decay=dust*.092-z
    for cx in [-w*.5+.19, w*.5-.3, (side-1.8)*.61]:
        decay+=rng.uniform(.13,.47)*np.exp(-((x-cx)/rng.uniform(.16,.51))**2)
    rows=(z+.012*dust)/.169
    cols=(x+.015*dust)/.37+np.floor(rows)*.438
    bed=np.minimum((rows%1)*.169,(cols%1)*.37)
    stone=texture((161,142,115), mineral*1.95+noise(17,14)*10+np.where(bed<.012,-44,0)+np.where((bed>=.012)&(bed<.021),24,0))
    p=blend(p,texture((199,182,157),2*mineral),np.clip((decay-.018)*32,0,.85))
    return blend(p,stone,(decay>.105))
    
def trim(i,role):
    accent=np.array(SCHEDULE[i][2],dtype='f')
    if role in ('rail','leaf','panel'):
        x,y=X,Y
        end=np.minimum(x,1-x)
        edge=np.minimum(end,y)
        timber=noise(W,11)*5+noise(W//4,4)*5+noise(W,H)*6+noise(7)*4
        rub=noise(63,84)+noise(W,H)*.42+noise(25,14)*.43
        tone=np.ones_like(X)
        if role=='leaf':
            # Sunlit leading edges and occlusion below applied slats.
            center=abs(y-.5)
            rim=np.minimum(end*.37-.051,np.minimum(y-.072, .928-y))
            inside=(rim>0)&(center>.042)
            frac=((center-.042)/.386*7)%1
            frac=np.where(y>.5,frac,1-frac)
            if i==215:
                frac=((x-.124)*5.3)%1
                inside=rim>0
                tone=np.where(inside,.94-.53*(frac<.065)+.24*((frac>=.065)&(frac<.10)),1.)
            else:
                tone=np.where(inside,.73+.34*(1-frac)-.29*(frac>.87)+.31*(frac<.095),1.)
            tone-=.36*np.exp(-abs(rim)*155)
            tone+=.19*np.exp(-abs(rim+.007)*360)
            timber=np.where(inside & (i!=215), noise(8,H)*5+noise(W,H)*4,timber)
            edge=np.minimum(edge,abs(rim))
        elif role=='panel':
            tone*=.88
            for a,b in [(.085,.30),(.37,.575),(.645,.927)]:
                d=np.minimum(np.minimum(y-a,b-y)*2.1,np.minimum(end-.095,.453-end))
                tone+=-.42*np.exp(-abs(d)*119)+.24*np.exp(-abs(d-.016)*150)-.19*(d>.029)+.15*(d>.061)-.25*np.exp(-abs(d-.055)*220)
                edge=np.minimum(edge,abs(d))
        elif role=='rail':
            tone=1-.43*np.exp(-end*43)+.24*np.exp(-abs(end-.07)*103)
        wood=texture(accent,timber)*tone[:,:,None]
        return blend(wood,texture((184,155,112),timber),rub+.87*np.exp(-abs(edge)*75)>2.58)
    if role=='pane':
        # Reflected whitewashed terraces under sky and the darker interior.
        v=texture((21,35,44),noise(W)*2.8+noise(4,5)*4)
        v+=np.array((29,62,83))*np.clip(Y[:,:,None]**2,0,1)
        for n in range(12):
            u=rng.random();width=rng.uniform(.06,.29);base=rng.uniform(.22,.54)
            zone=(X>u)&(X<u+width)&(Y<base)&(Y>base-.14)
            v=blend(v,texture((123,143,149),noise(13,17)*4),zone*.27)
            v=blend(v,texture((27,36,47),0),zone*(X>u+.04)*(X<u+.067)*(Y<base-.023))
        v+=np.array((46,33,17))*np.exp(-(np.minimum(X,1-X)[:,:,None]/.175)**2)
        return v*(.58+.42*np.clip(np.minimum(np.minimum(X,1-X),1-Y)*17,0,1))[:,:,None]
    if role in ('iron','brass'):
        t=noise(W)*9+noise(9)*5+noise(26)*7
        return texture((55,49,43) if role=='iron' else (188,129,59), t)
    sand=noise(5)*4+noise(33)*4+noise(141)*4.5+noise(W)*8
    if role=='tiles':
        v=texture((198,183,161),sand)
        y=Y*7+noise(11)*.005
        x=X*6+np.floor(y)*.448+noise(13)*.006
        mortar=np.minimum(y%1,x%1)
        return v+(-53*(mortar<.025)+17*((mortar>=.025)&(mortar<.044))+np.cos(np.floor(y)*8+np.floor(x)*3)*7)[:,:,None]
    return texture((228,222,211),sand-15*(sand<-17))

def save(a,name):
    Image.fromarray(np.clip(a[::-1],0,255).astype('uint8')).save(WORK/(name+'.jpg'),quality=94,subsampling=0)

def paint(i):
    global rng
    rng=np.random.default_rng(i*19)
    field(768,768)
    walls=np.empty((1536,1536,3),dtype='f')
    for s in range(4):
        x=(s%2)*768;y=(s//2)*768
        walls[y:y+768,x:x+768]=wall(i,s)
    save(walls,'wall'+str(i))
    atlas=np.full((1024,1024,3),137,dtype='f')
    for role,(a,b,w,h) in CHART.items():
        field(w,h)
        atlas[b:b+h,a:a+w]=trim(i,role)
    save(atlas,'trim'+str(i))

if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    for arg in sys.argv[1:]:
        paint(int(arg))
