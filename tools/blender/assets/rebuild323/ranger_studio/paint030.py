"""Original albedo charts for slate, mountain larch and sewn canvas."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import SIZE,CHART
clip=lambda a:np.clip(a,0,1)
out=Path('/home/siduck/ssd/tmp/ranger_studio')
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
    timber={'pine':(101,77,54),'cedar':(91,61,40),'larch':(197,136,68),
            'smoke':(69,47,34),'batten':(88,55,35),'red':(182,90,69)}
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
        return lerp(fill(timber[tag],d),fill((144,118,92),d*.82),wear*(.32 if tag=='red' else .56))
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
    snow=fill((229,232,241),grain*10+cloud*6)
    if tag=='snow':return snow
    if tag=='iron':return steel-11
    if tag=='flag':
        c=fill((39,39,40),grain*3+grit*5+surface*2+cloud*3)
        c=lerp(c,fill((207,61,0),grit*9+grain*7+cloud*8),clip((.131-abs(u-.337))*416))
        hem=np.minimum.reduce([edge,abs(u-.207),abs(u-.468)])
        c+=np.exp(-abs(hem-.014)*405)[...,None]*27
        stitches=(np.cos(373*u+291*v)>.0)&(abs(hem-.024)<.0021)
        c+=stitches[...,None]*67
        for Y in (.063,.936):c=bolt(c,.024,Y,.017)
        return c
    if tag=='stone':
        y=2*v+surface*.043
        row=np.floor(y)
        x=(u+.004*surface)*9.5+row*.54+.051*np.sin(u*20)
        dx=abs(x%1-.5)-.431
        dy=abs(y%1-.5)-.413
        e=.059-np.hypot(np.maximum(dx,0),np.maximum(dy,0))
        d=15*surface+grain*16+grit*8+np.sin(np.floor(x)*4.83+row*21)*14
        c=fill((103,93,83),d+clip((.11-e)*15)*(y%1-.68)*72)
        c=lerp(c,fill((48,43,40),grain*9),clip((.008-e)*43))
        return lerp(c,snow,clip((v-.909+surface*.045+grain*.036)*22))
    if tag=='rock':return fill((93,85,76),surface*18+grit*19+grain*16+cloud*14)
    if tag=='slate':
        y=9*v+.016*surface
        row=np.floor(y)
        x=u*17+.44*row+.007*surface+.077*np.sin(row*18.2)
        t=y%1
        a=x%1
        tone=np.sin(np.floor(x)*417+row*24)*12+grain*11+surface*13+grit*9
        c=fill((99,98,101),tone-58*clip((.074-t)*18)-72*clip((.039-a)*71)+18*clip((a-.956)*26))
        powder=.072+.10*cloud+.051*surface+.067*grain+.24*clip((.21-v)*5)
        return lerp(c,snow,clip((powder-t)*22)*.86+clip((grain+cloud-1.96)*3)*.35)
    if tag in ('wall','vertical','door'):
        U,V=(u,v) if tag!='wall' else (v,u)
        board=(U*14+grain*.009)%1
        m=n(2,47) if tag!='wall' else n(54,2)
        d=grain*9+grit*8+cloud*9+m*12+np.sin(np.floor(U*14)*18.37)*14
        d-=53*clip((.073-board)*28)
        d+=21*clip((board-.931)*22)
        return fill((81,59,44) if tag=='wall' else (144,109,84) if tag=='door' else (91,64,43),d-23*clip((v-.77)*5))
    if tag=='glass':
        c=fill((27,27,29),.5*surface+cloud*3)
        for j in range(32):
            x=rng.uniform(-.035,1.035)
            hi=rng.uniform(.12,.48)
            c=lerp(c,fill((58,65,70),grain*4),clip(((hi-v)*.088-abs(u-x)+.011*n(6,2))*124)*clip((hi-v)*35)*.55)
        return c-clip((v-.68)*4)[...,None]*16
    c=fill((131,129,130),grit*7+grain*11+cloud*9+n(2,46)*7)
    if tag=='shutter':
        t=(v*5)%1
        c+=(-57*clip((.21-t)*6)+38*clip((t-.76)*5)-18*v)[...,None]
    else:
        c=lerp(c,snow,clip((.086-v+cloud*.058+grain*.031)*14)*.67)
        for x in (.039,.272,.5,.726,.969):c=bolt(c,x,.068,.008)
    return c
atlas=Image.new('RGB',(SIZE,SIZE))
for tag,(x,y,w,h) in CHART.items():
    atlas.paste(Image.fromarray(paint(tag,w,h).clip(0,255).astype('uint8')),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(out/'ranger030.jpg',quality=91,optimize=True,subsampling=0)
