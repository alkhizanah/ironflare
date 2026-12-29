"""Paint the tank in its developed cylindrical coordinates. All mattes are original."""
import numpy as np
from PIL import Image
from math import pi

N=1536
RECT={'shell':(0,0,896,1536),'head':(896,0,640,640),'beam':(896,1040,640,100),
      'nut':(896,1140,160,160),'zinc':(1056,1140,160,160),'boss':(1216,1140,160,160),
      'snow':(1376,1140,160,160),'band':(896,1300,84,236),'knurl':(980,1300,88,236),
      'hose':(1068,1300,100,236),'tray':(1168,1300,368,138),'dark':(1168,1438,368,98)}
for i in range(4):RECT['post'+str(i)]=(896+160*i,640,160,400)

def uv(role,u,v):
    x,y,w,h=RECT[role]
    return ((x+4+(w-8)*u)/N,1-(y+4+(h-8)*(1-v))/N)

def clip(x):
    return np.clip(x,0,1)

def spot(x,width):
    return np.exp(-np.square(x/width))

def blend(color,target,mask):
    return color+(np.array(target,dtype='f')-color)*clip(mask)[:,:,None]

def tint(value,rgb):
    return np.array(rgb,dtype='f')+value[:,:,None]

def fastener(pic,x,y,r=1):
    """Galvanized washer, contact recess and six flats with worn edges."""
    d=np.sqrt(x*x+y*y)/r
    hexagon=np.maximum(abs(x),abs(x)*.5+.866*abs(y))/r
    pic=blend(pic,[36,26,19],(1.3-d)*8)
    pic=blend(pic,[181,175,163],(1.09-d)*12)
    pic=blend(pic,[84,78,70],(.94-d)*10)
    pic=blend(pic,[210,199,180],(.82-hexagon)*11)
    value=114+27*(y-x)/r
    return blend(pic,tint(value,[3,3,5]),(.68-hexagon)*13)

def paint(role,w,h,seed):
    rng=np.random.default_rng(566+seed)
    y,x=np.indices((h,w),dtype='f')
    u=(x-4)/(w-8)
    v=1-(y-4)/(h-8)
    def noise(a,b=None):
        b=b or max(2,round(a*h/w))
        raw=rng.normal(size=(b,a)).astype('f')
        return np.asarray(Image.fromarray(raw).resize((w,h),Image.Resampling.BICUBIC))
    broad=noise(7)
    fleck=noise(max(8,w//6))
    grit=rng.normal(size=u.shape).astype('f')
    medium=noise(max(10,w//16))
    oxide=clip((fleck*.60+medium*.54+grit*.36+broad*.34-1.64)*3.7)
    d=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    if role=='shell':
        ax=(u-.5)*.922
        a=v*2*pi-pi/2
        z=.60+.33*np.sin(a)
        front=np.cos(a)>0
        # Enamel in shade under the shell, with elongated rain streaks and pitting.
        wet=noise(140,7)
        lines=noise(532,27)
        grain=2.1*broad+1.9*medium+2*fleck+3*grit+2.5*wet+1.2*lines
        g=tint(grain,[53,71,60])
        g*= (.55+.45*clip((z-.28)/.43))[:,:,None]
        # Softer reflected light on the rear broadside.
        g+=clip(-np.cos(a)*1.5)[:,:,None]*np.array([33,25,22],dtype='f')*(.37+.63*clip((z-.34)/.43))[:,:,None]
        g=blend(g,[106,65,30],clip((wet+lines*.44+grit*.16-2.07)*1.1)*.60)
        gap=np.minimum(abs(abs(ax)-.182)-.021,.46-abs(ax))
        g*= (1-.53*spot(gap,.010)-.20*spot(gap,.021))[:,:,None]
        g=blend(g,[112,61,29],clip(oxide+spot(gap,.006)*clip(fleck+.17))*.92)
        g=blend(g,[193,125,59],clip(oxide*1.3+grit*.22-.88)*.82)
        # Glaze, deep scratches and unpainted pinholes.
        for start,end,vc in [(.036,.29,.39),(.3,.48,.18),(.50,.82,.63),(.67,.86,.324)]:
            line=v-vc+(u-start)*.074+.0005*medium
            g=blend(g,[129,115,81],spot(line,.00070)*(u>start)*(u<end)*clip(fleck*.32+.53))
        # Front-only ruler and the bolted inspection plate.
        for i in range(12):
            z0=.804-i*.030
            length=.073 if i%4==0 else .041
            mask=(abs(z-z0)<.0039)*(ax>-.372)*(ax<-.372+length)*front
            g=blend(g,[196,187,164],mask*clip(.88+.19*grit))
        dx=(ax-.007)/.095;dy=(z-.577)/.074
        edge=np.maximum(abs(dx),abs(dy))
        g=blend(g,[17,19,15],clip((1.145-edge)*14)*front)
        g=blend(g,[92,68,45],clip((1.063-edge)*40)*front)
        plate=tint(10*medium+13*grit,[174,152,127])
        plate=blend(plate,[141,78,42],dy>.54)
        for i in range(4):
            mask=(abs(dy-(.306-i*.278))<.047)*(dx>-.77)*(dx<.67-.11*(i%3))
            plate=blend(plate,[64,52,38],mask*clip(.80+.23*grit))
        plate=blend(plate,[64,34,18],clip(oxide*1.4+clip((edge-.80)*7)*clip(grit+.35)))
        plate=blend(plate,[75,44,21],clip((medium*.6+grit*.52+fleck*.72-1.48)*2)*.74)
        plate=blend(plate,[103,76,52],clip((lines*.5+wet*.7-.77)*1.3)*.37)
        for i in [-1,1]:
            for j in [-1,1]:
                rr=(dx-i*.887)**2+(.77*(dy-j*.851))**2
                plate=blend(plate,[42,35,28],rr<.0031)
                plate=blend(plate,[179,161,128],rr<.0011)
        g=blend(g,plate,clip((.987-edge)*45)*front)
        # Frost blown into the lee of the valve foot and against the bands.
        snow=spot(ax+.06,.146)*spot(v-.515,.051)+.70*spot(gap,.021)*spot(v-.516,.035)
        g=blend(g,[219,227,235],clip((snow+.105*grit+.038*fleck-.50)*9))
        return g
    if role.startswith('post') or role=='beam':
        post=role!='beam'
        s,t=(u,v) if post else (v,u)
        n=noise(21,5) if post else noise(6,23)
        line=noise(117,7) if post else noise(13,87)
        g=s+.013*n
        for j in range(3):
            a,b=rng.uniform(.14,.86,2)
            ds,dt=s-a,(t-b)*2.3
            dist=np.hypot(ds,dt)
            g+=ds*spot(dist,.16)*1.31
            line=line+spot(dist,.13)*(np.cos(162*dist)*1.9-1.1)
        lum=7*n+8*line+5*fleck+7*grit+3.9*np.sin(g*345)-26*spot(np.sin(g*52+line*.2),.125)
        lum-=clip((abs(s-.5)-.478)*46)*22
        lum-=clip((line-1.5)*1.4)*21
        for j in range(11):
            origin=rng.uniform(.06,.94)
            a=rng.uniform(.0,.89)
            check=s-origin+.003*line+.008*np.sin(11*t+origin*12)
            lum-=60*spot(check,.0048)*spot(t-a,rng.uniform(.048,.26))
            lum+=20*spot(check-.008,.0046)*spot(t-a,.14)
        lum-=42*spot(s-.021,.006)+22*spot(s-.978,.006)
        wood=tint(lum,[92,73,55])
        wood*= (.632+.368*clip(t*2.28+fleck*.061))[:,:,None] if post else .90
        if post:
            y=(v-.495)/.066
            metal=tint(13*fleck+10*grit+22*spot(abs(y)-.91,.062),[94,89,81])
            metal=blend(metal,[86,47,24],clip(oxide+.37*spot(abs(y)-.83,.13)))
            metal=fastener(metal,(u-.50)*6.85,y*1.48)
            wood=blend(wood,[29,21,17],abs(y)<1.097)
            wood=blend(wood,metal,abs(y)<1)
        return wood
    if role=='snow':
        return tint(7*grit+6*fleck+9*broad,[235,237,250])
    if role in ('dark','hose','knurl'):
        shade=4*fleck+4*grit+4*broad
        if role=='knurl':
            shade+=16*np.sin(32*pi*u)-21*spot(np.sin(16*pi*u),.19)
            shade+=16*spot(abs(v-.5)-.39,.041)
        return tint(shade,[40,37,35] if role=='hose' else [45,43,41])
    zinc=5.8*broad+7*medium+8*fleck+9*grit
    if role=='head':
        x=u*2-1;y=v*2-1
        radius=np.hypot(x,y)
        zinc+=4*noise(149,8)+1.8*np.cos(radius*274)-25*radius**2
        zinc+=43*spot(radius-.967,.013)-40*spot(radius-.938,.013)+28*spot(radius-.992,.004)
        zinc-=12*spot(radius-.87,.085)
        rust=oxide+clip((noise(65,6)+grit*.27-2.1)*.91)+.66*spot(radius-.93,.026)*clip(.34+fleck)
        g=tint(zinc,[96,96,95])
        g=blend(g,[107,60,25],rust*.90)
        return g
    if role=='band':
        zinc+=26*spot(abs(u-.5)-.40,.037)-38*spot(abs(u-.5)-.482,.025)
        zinc+=17*grit+12*noise(44,226)+7*noise(5,102)
        oxide=clip(oxide*.52+clip((abs(u-.5)-.34)*9)*clip((grit-1.25)*2))
        oxide+=clip((.8*grit+.51*fleck+.55*medium-1.79)*3)
        zinc-=16*clip((.51-v)*3)
        g=tint(zinc,[169,169,167])
        return blend(g,[107,56,26],oxide*.86)
    x=u-.5;y=v-.5
    zinc+=31*spot(d-.044,.015)-36*spot(d,.025)
    g=tint(zinc,[112,108,102])
    g=blend(g,[104,57,26],clip(oxide+clip(.14-d)*3.6*clip(fleck+.7)))
    if role=='boss':
        g+=np.array([14,17,20],dtype='f')
        for j in range(8):
            a=pi*j/4+pi/8
            g=fastener(g,x-.412*np.cos(a),y-.412*np.sin(a),.048)
    if role=='nut':
        g=fastener(g,x,y,.273)
    if role=='tray':
        g=blend(g,[87,55,36],clip((abs(y)-.21)*2)*clip(grit+.48))
        g+=32*spot(y-.412,.024)[:,:,None]
        for s in [-1,1]:
            for t in [-1,1]:
                g=fastener(g,x-.46*s,(y-.30*t)*.21,.013)
    return g

def atlas(path):
    pic=Image.new('RGB',(N,N))
    for i,(role,(x,y,w,h)) in enumerate(RECT.items()):
        img=Image.fromarray(np.clip(paint(role,w,h,i),5,250).astype('uint8'))
        pic.paste(img,(x,y))
    pic.save(path,quality=90,subsampling=1,optimize=True)
