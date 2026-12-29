"""Original procedural paintings in a single atlas. All textures are local brush, grain and shape synthesis."""
from plan import *
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
import random
rng=np.random.default_rng(37103)
r=random.Random(37165)
u=r.uniform
def noise(a,b=None):
    vals=rng.normal(size=(int(b or a),int(a))).astype('f')
    return np.asarray(Image.fromarray(vals).resize((W,H),Image.Resampling.BICUBIC))
def sat(a):return np.clip(a,0,1)
def fall(a):return np.exp(-a*a)
def tone(c,f):return np.float32(c)*f[...,None]
def mix(a,b,f):return a+(np.float32(b)-a)*sat(f)[...,None]
def pixels(a):return Image.fromarray(np.clip(a,0,255).astype('uint8'))
def grid(w,h):
    global W,H,x,y,grit
    W,H=w,h
    y,x=np.mgrid[:h,:w].astype('f')
    x=(x+.5)/w;y=1-(y+.5)/h
    grit=noise(W,H)

def wood(col,vertical=False,k=5,boards=1):
    a,b=(y,x) if vertical else (x,y)
    L,T=(H,W) if vertical else (W,H)
    def n(i,j):return noise(j,i) if vertical else noise(i,j)
    wav=(.019*n(10,3)+.005*n(57,8)) / boards**.65+.0016*grit
    t=b+wav;knots=0
    for j in range(k):
        dx=(a-u(.04,.96))/u(.008,.028)
        dy=(b-u(.06,.94)+wav*.42)/(u(.043,.121)/boards**.735)
        rad=np.hypot(dx,dy)
        t+=.074*dy*fall(rad/2.4)/boards**.71
        knots+=(-.56+.19*np.sin(12*rad))*fall(rad/1.22)-.34*fall(dy/.19)*fall(dx/3.1)
    t*=boards**.758
    checks=n(18,83)+.55*n(68,127)+grit*.25
    lum=.99+.064*np.sin(t*89+n(13,3))+.058*np.sin(t*212)+.073*n(17,29)+.058*n(119,104)+grit*.067+knots
    lum+=.065*n(7,6)-.29*sat(checks-1.42)
    for j in range(7):
        d=(b+wav*.27-u(.02,.98))*boards**.725
        cut=fall((a-u(.04,.96))/u(.062,.22))
        lum-=(.55*fall(d/.011)-.19*fall((d+.017)/.013))*cut
    silver=.155+.151*n(8,10)+.115*n(83,41)+.37*fall((abs(b-.5)-.492)/.05)
    out=mix(tone(col,lum),tone((166,145,120),lum),silver)
    out=mix(out,(207,172,123),sat(n(57,47)*.51+.32*grit-1.06)*.69)
    return out
def planks(color,count,vert):
    # Lay individual boards into one contiguous wall, each at its own lengthwise phase.
    a,b=(y,x) if vert else (x,y)
    t=(b*count+grit*.011+noise(22,17)*.012)
    cell=np.clip(t.astype(int),0,count-1)
    local=t%1
    shades=rng.uniform(.875,1.098,count).astype('f')
    base=wood(color,vert,32,count)
    alt=wood(color,vert,25,count)
    start=rng.uniform(0,.19,count)[cell]
    v=((1-a*.805-start if vert else a*.805+start)*(H if vert else W)).astype(int)
    rows=np.arange(H)[:,None];cols=np.arange(W)[None,:]
    out=mix(base,alt,.5+.53*np.cos(cell*2))
    out=out[v,cols] if vert else out[rows,v]
    gap=1-.58*fall((local-.024)/.043)-.31*fall((local-.995)/.044)+.23*fall((local-.09)/.038)
    nails=np.minimum((a*5+.055)%1,1-(a*5+.055)%1)
    gap-=.63*fall(nails/.012)*fall((local-.27)/.051)
    return out*(shades[cell]*gap*(1-.34*fall((y-.998)/.108)-.12*fall(y/.058)))[...,None]

def glass(variant):
    # Each pane group sees a different part of the treeline. The silhouettes
    # break up at branch scale, and patches of sky show through the canopy.
    profiles=[((.17,.15),(.40,.32),(.97,.27)),((-.04,.32),(.24,.27),(.88,.406)),
              ((.08,.39),(.50,.32),(.89,.20)),((.15,.24),(.40,.34),(.74,.19)),
              ((.06,.38),(.34,.24),(.78,.297)),((.13,.35),(.57,.25),(.83,.43))]
    sky=tone((137,144,162),.952+.041*noise(9,11)+.027*grit+.148*fall((y-.61)/.208))
    img=pixels(sky)
    draw=ImageDraw.Draw(img)
    def fir(px,py,width,col,detail):
        lean=u(-.042,.042)
        draw.line([(px*W,py*H),((px+lean)*W,H)],col,width=2)
        for j in range(detail):
            t=(j+1)/detail
            x0=(px+lean*t)*W
            y0=H*(py+t*(1-py))
            for side in (-1,1):
                extent=side*(.008+width*t**.78)*u(.37,1.18)*W
                level=H*u(.003,.044)
                ink=tuple(int(a*u(.88,1.11)) for a in col)
                draw.polygon([(x0,y0-H*.018),(x0+extent*.9,y0+level),(x0,y0+H*.04)],ink)
                for _ in range(8):
                    v=u(.2,1)
                    tx=x0+extent*v
                    ty=y0+level*v
                    draw.line([(tx,ty+1),(tx+side*u(.3,5),ty-u(1,6))],ink,width=1)
    for i in range(8):
        fir(u(-.17,1.14),u(.236,.56),u(.19,.34),(84,90,100),23)
    for i,(px,py) in enumerate(profiles[variant]):
        fir(px,py,u(.29,.47),[(43,46,54),(55,58,65),(47,51,56)][i],33)
    for i in range(3):
        fir(u(-.12,1.14),u(.54,.76),u(.21,.34),(38,40,46),24)
    out=np.array(img.filter(ImageFilter.GaussianBlur(.36))).astype('f')
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    d=np.minimum(abs(x-.5),abs(y-.5))
    out*= (1.01+.058*grit+.10*noise(32,36)+.073*((x>.5)^(y>.5)))[...,None]
    # A thin veil of haze over lower panes and frost along the putty.
    mist=sat(.062+.038*noise(13,10)+.22*fall((edge-.064)/.053)+.095*fall(y/.16))
    mist+=.115*sat((.57-y)*8)+.031*fall((y-.23)/.21)
    out=mix(out,(151,156,163),mist)
    out=mix(out,(205,208,211),.79*sat(.54*noise(64,83)+.41*grit-1.025))
    # Shaded sky under deep eaves. Golden ground bounce on lower glass.
    out-=tone((8,9,10),sat((y-.47)*18))
    bounce=sat((.52-y)*26)
    out+=tone((.5,-3,-6),bounce)
    out+=tone((1.,.98,.94),bounce*(out.mean(axis=2)-64)*.24)
    out*= (1-.32*fall(edge/.11)-.20*fall(d/.056))[...,None]
    trim=wood((151,108,74),True,3)
    line=np.minimum(edge-.061,d-.019)
    trim*= (1-.31*fall((line+.003)/.009)+.24*fall((line+.012)/.007))[...,None]
    return out*.506

def nut(out,u,v,r):
    a=(x-u)*W/r;b=(y-v)*H/r
    d=np.hypot(a,b)
    out=mix(out,(34,32,33),sat((1.48-d)*4))
    out=mix(out,tone((173,168,162),1+.25*b-.23*a+.08*grit),sat((1-d)*10))
    return mix(out,(64,62,66),sat((.39-d)*8))
def make(m):
    e=np.minimum(np.minimum(x,1-x)*W,np.minimum(y,1-y)*H)
    if m.startswith('lap') or m in ['post','trim','red','gate']:
        # Worn, splintering oil finish, exposed warmer resin at flakes.
        a=wood((76,53,42),k=7)
        t=.49*noise(24,12)+.29*noise(96,48)+.35*grit+.47*noise(36,51)
        scar=sat(1.25*t-.59)*sat(.81+.36*noise(10,4))*.78
        out=mix(a*.933,tone((150,91,44),1+.15*grit+.101*noise(25,17)),scar)
        if m.startswith('lap'):
            k=int(m[3:])
            out*=([.8,.91,1.103,.866,1.01,1.134,.924,.985][k])
            out+=tone((12,12,12),1+grit*.14)
            out*=(1.0-.53*fall((1-y)/.134)-.61*fall(y/.066)+.12*fall((y-.087)/.032))[...,None]
        if m in ('trim','post'):
            out=out*(1.047 if m=='trim' else .808)
        if m in ('red','gate'):
            pigment=tone((169,59,57),1+.109*noise(28,16)+.076*grit+.094*noise(39,64))
            out=mix(pigment,a,sat(.58*t-.23+.52*fall(e/7)))
            if m=='gate':
                out=mix(out,tone((211,207,197),1+.068*grit+.041*noise(42,9)),((x>.268)&(x<.5)).astype('f'))
                out=mix(out,(78,49,35),sat(.66*t-.89))
        out*= (1-.234*fall(e/3)+.18*fall((e-6)/4))[...,None]
        return out
    if m=='glass':return glass(2)
    if m=='run':
        # Pack snow only into incisions and the grooves of the launch rails.
        out=planks((141,100,69),9,False)*.88
        phase=(y*9)%1
        scores=noise(480,8)*.45+noise(273,16)*.46+grit*.18
        ice=sat(.89+.134*noise(17,32)+.112*noise(9,8)+.153*grit+.146*scores-.61*fall(phase/.047)-.59*fall((phase-.992)/.054))
        out=mix(out,tone((234,232,231),1+.057*grit+.047*noise(119,93)),ice)
        for j in range(37):
            c=r.choice([.283,.719]) + u(-.138,.127)
            slope=u(-.027,.027)
            a=(x-c+slope*y+.00081*noise(2,27))
            out*=(1-.242*fall(a/.0016)+.17*fall((a-.002)/.002))[...,None]
        return out
    if m=='clock':
        a=np.arctan2(x-.5,y-.5);d=2*np.hypot(x-.5,y-.5)
        out=tone((192,189,186),1+.031*grit+.034*noise(44,37)-.265*fall((d-.96)/.125))
        ink=sat(15*(d-.711))*sat(25*(.917-d))*sat((.132-np.abs(np.sin(a*6)))*19)
        out=mix(out,(30,26,28),ink)
        return mix(out,(45,39,32),sat((d-.93)*87))
    if m=='liner':
        return planks((35,69,77),11,True)*.91
    if m=='snow':
        s=1.059+.041*grit+.055*noise(131,93)+.054*noise(27,19)-.056*fall(y/.108)
        return tone((251,252,255),s)
    if m=='linen':return tone((105,88,60),1+.095*grit+.148*np.sin(118*x)*np.sin(147*y))
    c={'grout':(40,36,30),'amber':(253,173,82),'case':(144,147,151),'zinc':(145,143,140),'iron':(46,42,41),'lip':(122,115,111)}[m]
    a=1+.093*grit+.084*noise(38,15)+.061*noise(9,8)-.27*fall(e/3.7)+.18*fall((e-6)/2)
    out=tone(c,a)
    out=mix(out,(88,51,32),sat(noise(15,22)*.32+grit*.26-.73))
    if m=='case':
        out*=(1-.45*fall((e-9)/2.8))[...,None]
        for u0 in (.133,.867):
            for v0 in (.13,.87):out=nut(out,u0,v0,10)
    if m=='lip':
        out*=(1-.261*fall((y-.13)/.05)+.27*fall((y-.93)/.044))[...,None]
        for t in (.025,.178,.33,.50,.67,.822,.975):out=nut(out,t,.52,13)
    return out
TMP.mkdir(exist_ok=True)
atlas=Image.new('RGB',(2048,1024))
for m,(l,t,w,h) in PATCH.items():
    grid(w,h)
    atlas.paste(pixels(make(m)),(l,t))
atlas.save(TMP/(ID+'.jpg'),quality=95,subsampling=0)
