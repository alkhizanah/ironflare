"""Material charts for 025. All colours are authored in sRGB."""
import numpy as np
from PIL import Image

N=2048
TILES={i:(0,72*i,1536,72) for i in range(18)}
TILES.update({'glass':(1536,0,512,512),'snow':(1536,512,512,512)})
for j,m in enumerate(['steel','dark','cut','ice','silver','shadow','brown','hinge']):
    TILES[m]=(1536+(j%4)*128,1024+j//4*136,128,136)
PAINT={
    'post':(54,64,58),'upright':(54,64,58),'frame':(71,85,71),'fascia':(66,77,65),
    'louver':(106,106,108),'verm':(181,74,69),'red':(161,68,62),'leaf0':(47,55,50),
    'leaf1':(50,59,54),'leaf2':(44,54,49),'step':(75,57,43),'base':(63,54,50),
    'beam':(56,45,32),'strip':(63,58,46),'cleat':(52,63,56),'sill':(65,78,65),
    'lice':(155,154,148),'frost':(199,206,218)}
for i,m in enumerate(PAINT):TILES[m]=(i%2*1024,1296+i//2*83,1024,83)

def uv(k,u,v):
    x,y,w,h=TILES[k]
    return ((x+4+u*(w-8))/N,1-(y+4+(1-v)*(h-8))/N)

def clip(x):return np.clip(x,0,1)
def bump(x,w):return np.exp(-(x/w)**2)
def tint(c,v):return np.asarray(c,dtype='f')+v[:,:,None]
def mix(a,b,s):return a+(np.asarray(b,dtype='f')-a)*clip(s)[:,:,None]

def bake(k,i,w,h):
    rng=np.random.default_rng(21311+i*237)
    rnd=rng.uniform
    y,x=np.indices((h,w),dtype='f')
    u=(x-4)/(w-8);v=1-(y-4)/(h-8)
    def noise(nx,ny=None):
        src=rng.standard_normal((ny or nx,nx),dtype='f')
        return np.asarray(Image.fromarray(src).resize((w,h),Image.Resampling.BICUBIC))
    dust=rng.standard_normal((h,w),dtype='f')
    p=noise(8,4);m=noise(25,11);f=noise(75,37)
    if k=='glass':
        # Reflected snow line with overlapping north faces and a lower wooded ridge.
        sky=clip(.12+.91*v)
        clouds=clip(.36+.58*p+.39*m+.21*f)
        g=tint([48,53,61],8*clouds+3*noise(90)+4*dust)
        g+=sky[:,:,None]*[18,23,26]
        for j in range(3):
            profile=[(.1,.56,.41,.63,.42,.49,.5,.43,.38,.47,.5),
                     (.38,.36,.31,.43,.35,.32,.29,.24,.30,.39,.50),
                     (.27,.29,.28,.23,.14,.20,.15,.23,.29,.34,.32)][j]
            edge=np.interp(u,np.linspace(0,1,len(profile)),profile)+.011*noise(102,1)+.006*noise(252,1)
            rock=tint([(82,87,94),(52,56,65),(42,45,50)][j],3*dust+4*m+4*f)
            snow=clip((.033+.034*noise(10,18)+.013*f+v-edge)*22)
            if j==0:rock+=snow[:,:,None]*24
            g=mix(g,rock,(edge-v)*350)
        for j in range(80):
            cx=rnd(-.1,1.1);base=.06+.14*abs(2*cx-1)
            ht=rnd(.024,.14)
            branch=(v-base)/ht
            tree=clip((1-branch-abs(u-cx)/(.124*ht)+.18*np.sin(branch*31)+.075*dust)*6)*clip(branch*6)
            g=mix(g,[37,41,47],tree*.72)
        rim=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
        g*= (.73+.27*clip(rim*15))[:,:,None]
        return mix(g,[162,173,182],clip((.024-rim+.016*f+.019*dust)*28)*.56)
    if k in ('snow','frost'):
        grain=6*p+5*m+7*f+8*noise(w//2,h//2)+10*dust
        g=tint([234,238,247] if k=='snow' else [235,240,247],grain)
        if k=='frost':
            edge=clip((.23-v+.15*m+.15*f+.18*dust)*3)
            g=mix(g,tint([134,144,160],grain*.84),edge)
            g-=((1-v)*16)[:,:,None]
        return g
    if k in ('steel','dark','silver','hinge','ice','cut','brown','shadow'):
        c={'steel':[74,78,84],'dark':[36,40,45],'silver':[134,136,140],
           'hinge':[77,70,60],'ice':[164,187,209],'cut':[178,132,77],
           'brown':[42,34,29],'shadow':[18,24,22]}[k]
        grain=5*p+6*m+5*f+10*dust
        if k=='cut':
            r=np.hypot(u-.38,v-.45)+.016*p+.013*m
            grain+=10*np.sin(129*r)-25*bump(np.sin(84*r),.28)-53*bump(u-.45-v*.31,.018)
        if k=='ice':
            grain+=56*bump(u-.22,.12)-32*bump(u-.61,.20)+18*noise(33,3)
        return tint(c,grain)
    wall=isinstance(k,int)
    if wall:
        c=np.array([57,72,62])+rnd(-5,5)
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
    lum=4*p+5*m+5*f+6*streak+5*fiber+6*dust
    ring=np.sin(grain*89+.83*noise(12,6))
    lum+=3*ring-9*bump(ring,.17)+4*noise(9,38)
    # Cyan-green pigments muted by soft grey splits in the weathered paint.
    for j in range(3):
        line=v-rnd(.08,.92)+grain*.068+.003*f
        strength=clip(.61*noise(12,3)+.12)
        lum+=strength*(19*bump(line-.013,.012)-31*bump(line,.012))
    d=np.minimum(v,1-v)
    lum+=17*bump(v-.050,.020)-19*bump(v,.034)-19*bump(1-v,.079)
    if wall:lum-=10*clip((v-.58)*3)
    if k=='louver':
        lum=6*noise(46,26)+5*dust+7*p+34*bump(v-.15,.084)-34*bump(1-v,.18)+13*bump(v-.77,.16)
    g=tint(c,lum)
    for j,r in enumerate(knots):
        if k=='louver':break
        extent=(.047,.096,.14)[j]
        if wall or k in ('step','post','beam','upright','cleat'):
            g+=(-26*bump(r-extent,.025)+18*bump(r-extent-.028,.023)-18*bump(r,.04))[:,:,None]
            g=mix(g,[121,85,59],bump(r,.05)*.74)
    flake=.32*p+.28*m+.31*streak+.26*fiber+.19*dust+.41*noise(35,19)
    weight=.94 if wall else .71
    if k in ('verm','red','louver'):weight=.48
    worn=clip(1.04*flake+.57*bump(d,.114)-.94)*weight
    g=mix(g,tint([155,147,134],7*streak+10*dust),worn)
    for j in range(21 if wall else 6):
        cx=rnd(.02,.98);cy=rnd(.02,.97)
        if j%3==0:cy=rnd(.015,.13)
        section=bump((u-cx)/rnd(.007,.083),.66)
        line=bump(v-cy+.027*m+.009*f,rnd(.009,.044))
        chips=clip((section*line+.24*streak+.20*fiber+.12*dust-.55)*3.9)*clip(section*4)*clip(line*5)
        g=mix(g,tint([171,171,166] if j%3 else [142,113,86],7*streak+11*dust),chips*weight)
    if k=='louver':
        for j in range(6):
            x=(u-.034-j*.177)*w/h
            d=np.hypot(x,v-.36)
            g=mix(g,[106,64,41],bump(d,.103)*clip(.53+.61*m+.42*dust))
            g+=(-64*bump(d,.061)+62*bump(d-.075,.017))[:,:,None]
    if wall:
        for j in range(7):
            dx=(u-.043-j*.152-rnd(-.004,.004))*w/h;dy=v-rnd(.20,.32)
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
