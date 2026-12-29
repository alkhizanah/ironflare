"""Original albedo charts for debarked timber, rough masonry and settled snow."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART
clip=lambda a:np.clip(a,0,1)
out=Path('/home/siduck/ssd/tmp/cabin_studio')
out.mkdir(exist_ok=True)

def paint(tag,w,h):
    rng=np.random.default_rng(8217+sum(map(ord,tag)))
    v,u=np.mgrid[0:h,0:w].astype('f')
    u,v=(u-3.5)/(w-8),(v-3.5)/(h-8)
    def n(s,t=0):
        noise=rng.standard_normal((max(2,int(h/(t or s))),max(2,int(w/s))),dtype='f')
        return np.asarray(Image.fromarray(noise).resize((w,h),Image.Resampling.BICUBIC))
    def fill(rgb,delta):
        return np.float32(rgb)+delta[...,None]
    def lerp(a,b,f):
        return a+(np.float32(b)-a)*clip(f)[...,None]
    grit=n(1)
    grain=n(2)*.6+n(5)*.58+grit*.59
    cloud=n(17)*.55+n(41)*.58+n(92)*.54
    surface=grain*.58+cloud*.62+n(9)*.51
    timber={'pine':(149,96,55),'cedar':(131,80,46),'larch':(173,121,75),
            'smoke':(95,64,47),'batten':(151,110,82),'shutter':(144,66,49)}
    if tag in timber:
        # Fibres sweep around the knots. Narrow splits start at the sawn ends.
        curve=v+n(75,9)*.009+n(149,30)*.017+grain*.0018
        scars=np.zeros_like(u)
        for j in range(6):
            x=(u-rng.uniform(.04,.96))*11
            y=v-rng.uniform(.1,.9)
            r=np.hypot(.55*x,y)
            curve+=y*np.exp(-r*r*37)*.78
            scars+=clip((.048-r)*71)*49+np.cos(r*163)*np.exp(-r*r*142)*22
        phase=curve*121+.53*n(24,5)
        heart=8*np.sin(phase)+4*np.cos(phase*2.73)+n(85,3)*8+n(22,1)*8
        d=heart+6*cloud+grit*9+grain*5-scars
        d-=clip((np.cos(phase)-.83)*8)*16
        d-=clip((n(122,1)-1.27)*2.3)*29
        d-=clip((.058-np.minimum(v,1-v))*20)*13
        wear=clip((n(41,4)+surface-1.46)*.8)
        return lerp(fill(timber[tag],d),fill((158,135,110),d*.82),wear*.72)
    if tag=='end':
        d=u-.493; e=v-.506
        r=np.hypot(d,e)+n(21)*.005+grain*.002
        rings=np.sin(r*238+np.sin(r*41)*1.32)
        color=fill((190,143,92),-np.maximum(0,rings)*25+grain*10+cloud*9-24*clip((r-.404)*13))
        for pivot in [.61,2.46,4.11,5.41]:
            a=np.arctan2(e,d)-pivot+surface*.024
            cut=clip((.006-np.abs(np.sin(a))*r)*450)*clip((np.cos(a)*r-rng.uniform(.08,.33))*63)
            color*=1-.67*cut[...,None]
        return color
    if tag=='stone':
        # Irregular split quartz coursing with uneven grout thickness and rough facets.
        U=u*6+.023*surface+.017*n(60)
        V=v*9+.036*surface+.03*n(51)
        row=np.floor(V).astype(int)
        X=U+row*.5+np.sin(row*4.79)*.136
        k=np.floor(X).astype(int)
        p=X-k; q=V-row
        salt=rng.uniform(-23,21,(13,17))[row+1,k+1]
        t=np.minimum(np.minimum(p,1-p)*1.65,np.minimum(q,1-q))
        slope=np.gradient(surface,axis=0)-np.gradient(surface,axis=1)
        col=fill((133,123,109),salt+20*surface+grain*15+slope*8)
        col-=clip((.145-t)*10)[...,None]*36
        col+=clip((.10-np.abs(.89-q))*11)[...,None]*18
        col=lerp(col,fill((77,70,64),surface*12+grain*16),clip((.048-t)*115))
        return col
    if tag=='snow':
        relief=n(2)*1.4+n(6)*4+n(12)*7+n(35)*19+n(86)*25
        ripples=np.gradient(relief,axis=0)-np.gradient(relief,axis=1)
        return fill((222,232,246),grain*5.2+cloud*6.9+np.clip(ripples*7,-41,22))
    if tag=='glass':
        sky=fill((75,99,122),v*21+cloud*9)
        for i in range(25):
            x=rng.uniform(-.08,1.08)
            treetop=rng.uniform(.1,.83)
            d=(treetop-v)*.21+.016*grain+.024*n(8,3)
            canopy=clip((d-abs(u-x))*93)*clip((treetop-v)*122)
            sky=lerp(sky,fill((28,37,39),surface*4+v*17),canopy*.82)
        return sky*(.65+.26*v-.18*clip((v-.8)*6))[...,None]
    if tag in ('boards','shingle'):
        plank=tag=='boards'
        yy=v*(1 if plank else 10)
        xx=u*(22 if plank else 13)+(0 if plank else np.floor(yy)*.5)
        step=np.floor(xx).astype(int)
        var=np.cos(step*8.21+np.floor(yy)*17)*17
        d=var+n(2,92)*10+n(1,32)*8+surface*10+grit*6
        d-=clip((.083-xx%1)*13)*50
        d+=clip((xx%1-.921)*16)*23
        if not plank:d-=clip((.21-yy%1)*6)*34
        return fill((125,84,50) if plank else (83,71,64),d)
    if tag in ('metal','latch'):
        color=fill((67,75,81) if tag=='metal' else (45,42,39),surface*7+n(4,54)*5+grit*5)
        return lerp(color,fill((115,75,51),grain*11),clip((surface-1.53)*1.64))
    return fill({'soot':(43,31,23),'shadow':(168,186,212),'ice':(192,216,234),'pale':(208,220,235)}[tag],
                surface*6+grain*5)

atlas=Image.new('RGB',(SIZE,SIZE))
for tag,(x,y,w,h) in CHART.items():
    atlas.paste(Image.fromarray(paint(tag,w,h).clip(0,255).astype('uint8')),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(out/'cabin008.jpg',quality=92,optimize=True,subsampling=0)

