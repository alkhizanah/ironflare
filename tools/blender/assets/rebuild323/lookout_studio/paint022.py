"""Original albedo charts for chestnut trestle, ironwork and frozen roof."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART
clip=lambda a:np.clip(a,0,1)
out=Path('/home/siduck/ssd/tmp/lookout_studio')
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
    timber={'pine':(112,60,23),'cedar':(103,61,31),'larch':(147,98,67),
            'smoke':(83,54,38),'batten':(88,55,35),'shutter':(62,84,45)}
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
        d=heart+11*cloud+grit*10+grain*6-scars+8*n(73,6)-4
        d-=clip((np.cos(phase)-.83)*8)*16
        d-=clip((n(122,1)-1.27)*2.3)*29
        d-=clip((.058-np.minimum(v,1-v))*20)*22
        wear=clip((n(41,4)+surface-1.46)*.8)
        return lerp(fill(timber[tag],d),fill((144,118,92),d*.82),wear*.56)
    if tag=='end':
        d=u-.493; e=v-.506
        r=np.hypot(d,e)+n(21)*.005+grain*.002
        rings=np.sin(r*238+np.sin(r*41)*1.32)
        color=fill((115,76,54),-np.maximum(0,rings)*25+grain*10+cloud*9-24*clip((r-.404)*13))
        for pivot in [.61,2.46,4.11,5.41]:
            a=np.arctan2(e,d)-pivot+surface*.024
            cut=clip((.006-np.abs(np.sin(a))*r)*450)*clip((np.cos(a)*r-rng.uniform(.08,.33))*63)
            color*=1-.67*cut[...,None]
        return color
    steel=fill((51,48,46),surface*9+grit*8+grain*6)
    edge=np.minimum.reduce((u,v,1-u,1-v))
    rust=fill((122,72,41),grain*13+surface*5)
    fleck=clip((grain*.38+surface*.7+cloud*.37+clip((.071-edge)*17)*.99-1.47)*5)
    steel=lerp(steel,rust,fleck*.85)
    def bolt(c,x,y,r):
        U=(u-x)/r;V=(v-y)/(r*(15.5 if tag in ('girt','fascia') else w/h))
        d=np.hypot(U,V)
        shine=V-U
        c=lerp(c,steel-27,(1.47-d)*14)
        c=lerp(c,fill((109,102,95),surface*5+grit*6-shine*30),(1.18-d)*31)
        c=lerp(c,steel-17,(.927-d)*31)
        hexagon=d*np.cos((np.arctan2(U,V)+.11)%(np.pi/3)-np.pi/6)
        c=lerp(c,fill((137,132,126),surface*12+shine*52),(.822-hexagon)*21)
        return lerp(c,fill((106,100,94),surface*12+grit*7),(.583-hexagon)*31)
    if tag in ('plate','bolt','latch'):
        c=steel+(-31*clip((.042-edge)*31)+28*np.exp(-abs(edge-.033)*119))[...,None]
        if tag=='plate':
            for X in (.23,.77):
                for Y in (.21,.79):c=bolt(c,X,Y,.12)
        if tag=='bolt':c=bolt(c,.5,.5,.288)
        return c
    if tag=='stone':
        c=fill((115,96,71),surface*21+grit*18+grain*19+n(2,28)*12)
        c-=clip((.34-v)*3.14)[...,None]*34
        c+=clip((v-.82+grain*.033)*10)[...,None]*27
        return c
    if tag=='glass':
        # Shaded interior, bluish sky and sapling reflections above a frosty sill.
        c=fill((56,61,68),surface*4+cloud*5+6*v)
        for j in range(14):
            x=rng.uniform(-.12,1.1)
            height=rng.uniform(.13,.46)
            width=(height-v)*.28+.012*grain+.028*n(9,4)
            tip=clip((width-abs(x-u))*75)*clip((height-v)*44)
            c=lerp(c,fill((86,91,95),surface*5),tip*.30)
        c+=clip((.445-v)*2.3)[...,None]*3
        c-=clip((.084-edge)*15)[...,None]*28
        c+=np.exp(-abs(u-.23-v*.22)*24)[...,None]*7
        return c
    if tag in ('wall','floor','door'):
        # Sawn vertical boarding with deep joints, rusty nail heads, and scour.
        count={'wall':21,'door':6,'floor':24}[tag]
        pitch=u*count+grain*.013+n(3,66)*.024
        board=np.floor(pitch)
        T=pitch%1
        d=grain*7+grit*11+cloud*10+n(2,41)*9+n(4,123)*12
        d+=np.sin(board*63.63)*13+np.sin(board*47.13)*7
        d-=clip((.086-T)*21)*53
        d+=clip((T-.92)*24)*26
        split=clip((n(1,104)-1.67)*3)
        d-=split*53
        if tag=='wall':
            d-=clip((.23-v)*4.6)*14+clip((v-.63)*3.5)*23
        col=fill({'wall':(110,77,50),'door':(112,84,62),'floor':(100,71,50)}[tag],d)
        if tag=='wall':
            for Y in (.079,.375,.91):
                nail=np.hypot((T-.22)/count,(v-Y)*h/w)
                col=lerp(col,steel-17,clip((.0035-nail)*770))
        if tag=='floor':
            col=lerp(col,fill((212,222,235),surface*7),clip((.06-edge+cloud*.024+grain*.019)*26))
        return col
    if tag in ('iron','rail'):
        c=lerp(steel,rust,clip((surface+cloud*.6+.16)*.89))
        c+=np.exp(-abs(v-.81)*20)[...,None]*17
        if tag=='rail':c=lerp(c,fill((206,218,232),surface*7),clip((v-.76+grain*.063+cloud*.16)*12))
        return c
    if tag in ('girt','fascia'):
        c=fill((94,54,25) if tag=='girt' else (110,73,46),cloud*13+n(82,1)*14+grain*11+grit*6)
        c-=clip((.125-np.minimum(v,1-v))*11)[...,None]*23
        for x in (.059,.941):
            d=np.minimum(.029-abs(x-u),(.53-abs(v-.5))*.074)
            c=lerp(c,steel-6,clip(d*850))
            c=bolt(c,x,.5,.013)
        for x in (.264,.5,.736):c=bolt(c,x,.5,.008)
        return c
    if tag in ('roof','snow'):
        t=n(2)*1.25+n(8)*5+n(21)*9+n(69)*19
        ripples=np.gradient(t,axis=0)-np.gradient(t,axis=1)
        powder=fill((228,233,246),grain*5+cloud*7+np.clip(ripples*6,-41,20))
        if tag=='snow':return powder
        metal=lerp(steel,rust,clip(surface*.69+.45))
        pitch=v*5+.008*grain+.013*cloud
        d=abs((pitch+.5)%1-.5)
        metal+=(24*np.exp(-abs(d-.077)*84)-31*clip((.044-d)*35))[...,None]
        # Corrugated sheet edges break through the wind-drained upper surface.
        score=surface*.079+cloud*.098+grain*.046+clip((.145-v)*11)*.28
        cover=clip((d+.016-score)*19)
        c=lerp(metal,powder,cover)
        return c

atlas=Image.new('RGB',(SIZE,SIZE))
for tag,(x,y,w,h) in CHART.items():
    atlas.paste(Image.fromarray(paint(tag,w,h).clip(0,255).astype('uint8')),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(out/'lookout022.jpg',quality=91,optimize=True,subsampling=0)
