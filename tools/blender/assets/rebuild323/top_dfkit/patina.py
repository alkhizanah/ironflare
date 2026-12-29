"""Material charts for 039. All colours are authored in sRGB."""
import numpy as np
from PIL import Image

N=2048
TILES={i:(0,72*i,1536,72) for i in range(12)}
TILES.update({'glass':(1536,0,512,512),'snow':(1536,512,512,512)})
for j,m in enumerate(['steel','dark','cut','ice','silver','shadow','brown','hinge']):
    TILES[m]=(1536+(j%4)*128,1024+j//4*136,128,136)
PAINT={'post':(137,106,79),'bay0':(103,114,103),'frame':(145,104,70),
       'fascia':(79,62,55),'pan0':(114,95,80),'pan1':(108,98,82),'pan2':(129,112,99),
       'pan3':(112,95,79),'pan4':(99,88,77),'bay1':(99,108,102),'roof':(61,45,39),
       'truss':(57,40,32),'beam':(79,57,40),'bay2':(98,115,109),'cleat':(114,75,42),
       'sill':(163,118,71),'frost':(200,206,220),'bay3':(93,106,100)}
HARDWARE={'blue':(98,173,218),'rim':(82,102,110),'rimpaint':(80,92,77),
          'axle':(92,94,98),'ochre':(255,187,24),'braid':(97,98,101)}
for j,name in enumerate(HARDWARE): TILES[name]=(0,864+72*j,1040,72)
for j,name in enumerate(['ramp','cabinet','cement','plate']):TILES[name]=(1040+j%2*248,864+216*(j//2),248,216)
for i,m in enumerate(PAINT):TILES[m]=(i%2*1024,1296+i//2*83,1024,83)

def uv(k,u,v):
    x,y,w,h=TILES[k]
    return ((x+4+u*(w-8))/N,1-(y+4+(1-v)*(h-8))/N)

def clip(x):return np.clip(x,0,1)
def bump(x,w):return np.exp(-(x/w)**2)
def tint(c,v):return np.asarray(c,dtype='f')+v[:,:,None]
def mix(a,b,s):return a+(np.asarray(b,dtype='f')-a)*clip(s)[:,:,None]

def bake(k,i,w,h):
    rng=np.random.default_rng(39377+i*237)
    rnd=rng.uniform
    y,x=np.indices((h,w),dtype='f')
    u=(x-4)/(w-8);v=1-(y-4)/(h-8)
    def noise(nx,ny=None):
        src=rng.standard_normal((ny or nx,nx),dtype='f')
        return np.asarray(Image.fromarray(src).resize((w,h),Image.Resampling.BICUBIC))
    dust=rng.standard_normal((h,w),dtype='f')
    p=noise(8,4);m=noise(25,11);f=noise(75,37)
    if k in HARDWARE or k in ('ramp','cabinet','cement','plate'):
        # Sprayed enamel, oxide breakthrough, drip stains and galvanizing.
        edge=np.minimum(np.minimum(u,1-u)*w/h,np.minimum(v,1-v))
        patch=p*.44+m*.56+f*.60+dust*.33+noise(w//4,h//4)*.42
        grain=4*p+4*m+6*f+8*dust
        if k=='cement':
            stone=grain+10*patch+6*noise(116,91)
            stone+=18*bump(edge,.055)-26*bump(v,.26)
            return tint([147,132,116],stone-32*clip((-patch-1.1)*2))
        if k=='ramp':
            tread=np.sin((u+v*.45)*104)*np.sin((u-v*.45)*104)
            burnish=clip(.54+noise(10,2)*.55)
            wear=23*burnish+9*noise(121,5)+np.sign(tread)*bump(abs(tread)-.82,.11)*21
            return tint([129,128,133],wear+grain+6*patch-31*bump(edge,.045))
        if k=='braid':
            twist=np.sin(u*410-9*v+m*.36)
            return tint([118,119,121],16*twist-25*bump(twist+.72,.16)+.56*grain)
        if k=='cabinet':
            body=tint([99,113,110],grain*.74+14*bump(edge-.06,.012)-25*bump(edge-.044,.009))
            vent=clip(103*np.minimum(np.minimum(u-.27,.74-u),np.minimum(v-.60,.85-v)))
            return body+((18*np.cos(v*169)-22)*vent)[:,:,None]
        if k=='plate':
            grain+=-17*bump(edge,.08)+29*bump(edge-.035,.016)
            for X in (.206,.794):
                for Y in (.19,.81):
                    r=np.hypot((u-X)*1.14,v-Y)
                    grain+=-62*bump(r-.093,.021)+76*clip((.084-r)*103)+24*bump(v-Y-.05,.036)*bump(r,.09)
            return tint([89,93,98],grain)
        c=HARDWARE[k]
        grain+=29*bump(edge-.039,.02)-19*bump(edge,.017)
        g=tint(c,grain)
        drip=np.minimum(v,1-v)+.03*noise(102,4)+patch*.017
        wear=clip((patch-1.7+.82*bump(drip,.125))*4)
        g=mix(g,tint([126,83,55],5*patch+10*dust),wear*(.28 if k=="axle" else 1))
        chips=clip((patch-2+.9*bump(drip,.064))*5)
        g=mix(g,tint([182,178,163],11*dust),chips*(.23 if k=="axle" else 1))
        if k=='blue':
            g+=(-36*bump(edge-.076,.022)+20*bump(edge-.095,.02))[:,:,None]
            # The rim gets isolated oxide spots below chipped blue enamel.
            rust=clip((m*.6+p*.41+patch*.37+drip*(-.78)-.92)*4.2)
            g=mix(g,tint([111,76,56],grain*.48),rust)
        if k=='ochre':
            scuffs=clip((noise(54,6)+.41*patch+1.8*bump(drip,.11)-1.56)*3)
            g=mix(g,tint([84,78,72],grain*.68),scuffs)
        if k=='rimpaint':
            for j in range(7):
                r=np.hypot((u-(.035+j*.155))*w/h,v-.45)
                g+=(-48*bump(r-.108,.042)+87*clip((.102-r)*53))[:,:,None]
        return g
    if k=='glass':
        # Reflected snow line with overlapping north faces and a lower wooded ridge.
        sky=clip(.12+.91*v)
        clouds=clip(.36+.58*p+.39*m+.21*f)
        g=tint([23,36,53],8*clouds+3*noise(90)+4*dust)
        g+=sky[:,:,None]*[15,18,20]
        for j in range(3):
            profile=[(.1,.56,.41,.63,.42,.49,.5,.43,.38,.47,.5),
                     (.38,.36,.31,.43,.35,.32,.29,.24,.30,.39,.50),
                     (.27,.29,.28,.23,.14,.20,.15,.23,.29,.34,.32)][j]
            edge=np.interp(u,np.linspace(0,1,len(profile)),profile)+.011*noise(102,1)+.006*noise(252,1)
            rock=tint([(41,57,76),(29,42,66),(21,29,44)][j],3*dust+4*m+4*f)
            snow=clip((.033+.034*noise(10,18)+.013*f+v-edge)*22)
            if j==0:rock+=snow[:,:,None]*16
            g=mix(g,rock,(edge-v)*350)
        for j in range(80):
            cx=rnd(-.1,1.1);base=.06+.14*abs(2*cx-1)
            ht=rnd(.024,.14)
            branch=(v-base)/ht
            tree=clip((1-branch-abs(u-cx)/(.124*ht)+.18*np.sin(branch*31)+.075*dust)*6)*clip(branch*6)
            g=mix(g,[23,31,44],tree*.72)
        rim=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
        g*= (.73+.27*clip(rim*15))[:,:,None]
        return mix(g,[162,173,182],clip((.024-rim+.016*f+.019*dust)*28)*.56)
    if k in ('snow','frost'):
        grain=7*p+8*m+10*f+11*noise(w//2,h//2)+13*dust
        g=tint([239,243,250] if k=='snow' else [235,240,247],grain)
        if k=='frost':
            edge=clip((.23-v+.15*m+.15*f+.18*dust)*3)
            g=mix(g,tint([134,144,160],grain*.84),edge)
            g-=((1-v)*16)[:,:,None]
        return g
    if k in ('steel','dark','silver','hinge','ice','cut','brown','shadow'):
        c={'steel':[79,84,90],'dark':[64,64,65],'silver':[134,136,140],
           'hinge':[124,128,131],'ice':[164,187,209],'cut':[153,107,63],
           'brown':[42,34,29],'shadow':[34,22,17]}[k]
        grain=5*p+6*m+5*f+10*dust
        if k=='cut':
            r=np.hypot(u-.38,v-.45)+.016*p+.013*m
            grain+=10*np.sin(129*r)-25*bump(np.sin(84*r),.28)-53*bump(u-.45-v*.31,.018)
        if k=='ice':
            grain+=56*bump(u-.22,.12)-32*bump(u-.61,.20)+18*noise(33,3)
        return tint(c,grain)
    wall=isinstance(k,int)
    if wall:
        c=np.array([54,70,63])+rnd(-4,5)
        if k%5==1:c+=np.array([4,1,-1])
    else:c=PAINT[k]
    # Curving longitudinal summer growth, paint worn through over a few knots.
    grain=v+.072*noise(4,2)+.024*noise(12,4)+.006*f
    knots=[]
    for j in range(3 if wall else 2):
        cx=rnd(.045,.95);cy=rnd(.14,.89)
        dx=(u-cx)*w/h;dy=v-cy
        knot=np.hypot(dx*.58,dy)
        grain+=.86*dy*bump(knot,.34)
        knots.append(knot)
    streak=noise(24,53);fiber=noise(93,74)
    lum=8*p+6*m+6*f+10*streak+8*fiber+9*dust
    ring=np.sin(grain*89+.83*noise(12,6))
    lum+=7*ring-17*bump(ring,.18)+4*noise(9,38)
    # Fibre splits run along the direction of the saw.
    for j in range(3):
        line=v-rnd(.08,.92)+grain*.068+.003*f
        strength=clip(.61*noise(12,3)+.12)
        lum+=strength*(19*bump(line-.013,.012)-31*bump(line,.012))
    d=np.minimum(v,1-v)
    lum-=61*bump(d,.040)+11*bump(d,.13)
    lum+=19*bump(d-.076,.020)-16*bump(d-.109,.018)
    lum+=17*bump(v-.050,.020)-19*bump(v,.034)-19*bump(1-v,.079)
    if wall:lum=lum*.76-4*clip((v-.58)*3)
    g=tint(c,lum)
    for j,r in enumerate(knots):
        extent=(.047,.096,.14)[j]
        if wall or k in ('step','post','beam','upright','cleat'):
            g+=(-26*bump(r-extent,.031)+18*bump(r-extent-.028,.023)-18*bump(r,.04))[:,:,None]
            g=mix(g,[121,85,59],bump(r,.05)*.74)
    flake=.32*p+.28*m+.31*streak+.26*fiber+.19*dust+.41*noise(35,19)
    weight=.62 if wall else .63
    worn=clip(1.04*flake+.57*bump(d,.114)-(1.17 if wall else .94))*weight
    g=mix(g,tint([154,131,104],7*streak+10*dust),worn)
    for j in range(24 if wall else 6):
        cx=rnd(.02,.98);cy=rnd(.02,.97)
        if j%3==0:cy=rnd(.015,.13)
        section=bump((u-cx)/rnd(.007,.083),.66)
        line=bump(v-cy+.027*m+.009*f,rnd(.009,.044))
        chips=clip((section*line+.24*streak+.20*fiber+.12*dust-.55)*3.9)*clip(section*4)*clip(line*5)
        g=mix(g,tint([197,169,132] if j%3 else [142,113,86],7*streak+11*dust),chips*weight)
    if not wall:
        for s in [.07,.89]:
            r=np.hypot((u-s)*w/h,v-.54)
            g+=(-58*bump(r,.086)+34*bump(r-.096,.036))[:,:,None]
    if wall:
        for j in range(3):
            dx=(u-(.064,.54,.95)[j]+rnd(-.004,.004))*w/h;dy=v-rnd(.20,.32)
            r=np.hypot(dx,dy)
            g+=(-40*bump(r,.053)+42*bump(r-.063,.023)-11*bump(r,.13))[:,:,None]
        g*= (.81+.19*clip(np.minimum(u,1-u)*17))[:,:,None]
    return g

def write(path):
    sheet=Image.new('RGB',(N,N))
    for i,(name,(x,y,w,h)) in enumerate(TILES.items()):
        col=bake(name,i,w,h)
        sheet.paste(Image.fromarray(np.clip(col,4,251).astype('uint8')),(x,y))
    sheet.save(path,quality=91,subsampling=1,optimize=True)
