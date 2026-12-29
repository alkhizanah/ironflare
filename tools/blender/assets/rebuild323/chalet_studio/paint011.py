"""Original albedo charts for debarked timber, rough masonry and settled snow."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART
clip=lambda a:np.clip(a,0,1)
out=Path('/home/siduck/ssd/tmp/chalet_studio')
out.mkdir(exist_ok=True)

def paint(tag,w,h):
    rng=np.random.default_rng(59280+sum(map(ord,tag)))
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
    timber={'pine':(149,103,64),'cedar':(131,80,46),'larch':(166,120,84),
            'smoke':(95,64,47),'batten':(148,107,72),'shutter':(62,84,45)}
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
        d-=clip((.058-np.minimum(v,1-v))*20)*22
        wear=clip((n(41,4)+surface-1.46)*.8)
        return lerp(fill(timber[tag],d),fill((158,135,110),d*.82),wear*.72)
    if tag=='end':
        d=u-.493; e=v-.506
        r=np.hypot(d,e)+n(21)*.005+grain*.002
        rings=np.sin(r*238+np.sin(r*41)*1.32)
        color=fill((155,108,68),-np.maximum(0,rings)*25+grain*10+cloud*9-24*clip((r-.404)*13))
        for pivot in [.61,2.46,4.11,5.41]:
            a=np.arctan2(e,d)-pivot+surface*.024
            cut=clip((.006-np.abs(np.sin(a))*r)*450)*clip((np.cos(a)*r-rng.uniform(.08,.33))*63)
            color*=1-.67*cut[...,None]
        return color
    if tag=='block':
        return fill((174,155,134),surface*16+grain*11+np.sin(18*v+cloud*2)*6)
    if tag=='stone':
        # Warped beds of rounded granitic fieldstone, with individual rake marks.
        U=u*16+.046*surface+.11*n(75)
        V=v*9+.071*surface+.12*n(53)
        row=np.floor(V).astype(int)
        X=U+row*.5+np.sin(row*4.79)*.16
        k=np.floor(X).astype(int)
        a=X-k
        b=V-row
        hue=rng.normal(0,1,(14,26))[row+1,k+1]
        rd=.17+.09*np.sin(row+X*2)
        dx=np.maximum(abs(a-.5)-.48+rd*.59,0.)/.59
        dy=np.maximum(abs(b-.5)-.47+rd,0.)
        d=rd-np.hypot(dx,dy)
        slope=np.gradient(surface,axis=0)-np.gradient(surface,axis=1)
        col=fill((166,151,132),hue*11+15*surface+grain*14+slope*8)
        col[:,:,2]-=hue*3
        col-=clip((.09-d)*9)[...,None]*50
        col+=(clip((.13-d)*9)*(b-.49)*76)[...,None]
        joint=fill((137,128,118),surface*13+grain*13)
        col=lerp(col,joint,clip((.014-d)*32))
        return col-(clip((.19-v)*6)*40+clip((v-.82)*6)*36)[...,None]
    if tag=='louver':
        board=fill((60,83,48),n(2,72)*7+n(1,30)*4+cloud*9+grain*4)
        edge=np.minimum(np.minimum(u,1-u)*.42,np.minimum(np.minimum(v,1-v),abs(v-.5)))
        pitch=(v*24)%1
        slat=fill((56,76,43),n(29,2)*5+surface*4+9-11*pitch+23*(pitch<.15)-34*(pitch>.78))
        inside=clip((edge-.053)*520)
        result=lerp(board,slat,inside)
        result-=np.exp(-abs(edge-.053)*197)[...,None]*39
        wear=clip((n(3,12)+surface-1.25)*.83)*clip((.015-edge)*69)
        return lerp(result,fill((160,131,98),grain*11),wear*.58)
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
        glass=sky*(.65+.35*v-.2*clip((v-.8)*6))[...,None]
        edge=np.minimum.reduce([u*.87,(1-u)*.87,v,1-v])
        bar=np.minimum(abs(u-.5),abs(v-.5))
        cut=np.minimum(edge-.074,bar-.021)
        sash=fill((143,94,51),grain*7+cloud*9+6*np.sin(147*u))
        glass=lerp(glass,sash,clip(-cut*460))
        return glass-(np.exp(-abs(cut)*132)*39)[...,None]
    if tag in ('boards','clapboard'):
        if tag=='boards':
            x,y=u*29,v
            streak=n(1,27)*9+n(2,73)*10
        else:
            x,y=v*11,u
            streak=n(33,1)*8+n(67,4)*11
        d=streak+cloud*8+grain*8+np.sin(np.floor(x)*21.7)*16
        d-=clip((.113-x%1)*13)*47
        d+=clip((x%1-.91)*16)*20
        d-=clip((v-.812)*6)*36
        if tag=='clapboard':
            d-=clip((.44-v)*3.9)*33
        return fill((141,94,57) if tag=='boards' else (143,98,62),d)
    if tag in ('metal','latch'):
        color=fill((67,75,81) if tag=='metal' else (45,42,39),surface*7+n(4,54)*5+grit*5)
        return lerp(color,fill((115,75,51),grain*11),clip((surface-1.53)*1.64))
    return fill({'soot':(43,31,23),'shadow':(168,186,212),'ice':(192,216,234),'pale':(208,220,235)}[tag],
                surface*6+grain*5)

atlas=Image.new('RGB',(SIZE,SIZE))
for tag,(x,y,w,h) in CHART.items():
    atlas.paste(Image.fromarray(paint(tag,w,h).clip(0,255).astype('uint8')),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(out/'chalet011.jpg',quality=92,optimize=True,subsampling=0)

