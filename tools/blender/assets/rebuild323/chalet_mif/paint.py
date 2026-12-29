"""Original procedural paintings in a single atlas. All textures are local brush, grain and shape synthesis."""
from plan import *
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
import random
rng=np.random.default_rng(11385)
r=random.Random(28437)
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

def masonry():
    # Successive courses of oblong gneiss and warmer fieldstone. A noisy bevel
    # on every stone, shadow below the edge and fine chalk flecks in the grout.
    a=x+.00245*noise(73,39)+.0014*noise(165,114)+.0006*grit+.004*noise(17,12)
    b=y+.0031*noise(73,68)+.00125*noise(200,154)+.0009*grit+.005*noise(23,21)
    inset=np.full_like(x,-.9)
    base=np.zeros((H,W,3),dtype='f')
    z=-.042
    while z<1:
        height=u(.034,.058)
        left=u(-.079,-.012)
        while left<1:
            width=u(.038,.087)
            xs=slice(max(0,int((left-.04)*W)),min(W,int((left+width+.04)*W)))
            ys=slice(max(0,int((1-z-height-.04)*H)),min(H,int((1-z+.04)*H)))
            s=ys,xs
            h=height*.504;w=width*.501
            dx=(a[s]-left-.50*width)/w
            dy=(b[s]-z-.50*height)/h+dx*u(-.147,.147)
            p=u(2.2,5.2)
            val=(1-(abs(dx)**p+abs(dy)**p)**(1/p))*min(w,h)
            better=val>inset[s]
            inset[s][better]=val[better]
            col=r.choice([(171,153,134),(161,147,129),(155,148,135),(167,143,116),(176,163,148),(158,145,123),(150,141,135)])
            base[s][better]=np.float32(col)*u(.958,1.13)
            left+=width
        z+=height
    dy,dx=np.gradient(np.minimum(.006,np.maximum(0,inset)))
    relief=1+np.clip((dy-dx)*289,-.47,.47)-.21*fall((inset-.001)/.002)
    gritstone=grit*.087+noise(350,260)*.087+.072*noise(100,88)+.057*noise(39,32)
    shade=relief+gritstone-.125*fall((inset-.0015)/.0014)
    lime=tone((140,126,109),1+grit*.122+noise(83,63)*.074)
    stone=mix(lime,base*shade[...,None],sat((inset-.0006)*795))
    stone=mix(stone,(226,212,184),sat(.52*grit+.43*noise(216,198)-1.28)*.67)
    # Recessed lime joints, chipped shadow on one lip and a lighter arris.
    grout=.29*fall((inset-.0001)/.00186)-.09*fall((inset-.0034)/.0017)
    stone*=1-grout[...,None]
    return stone*(1-.22*fall((y-.12)/.14)-.26*fall((1-y)/.061))[...,None]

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
    profiles=[((.14,.141),(.33,.26),(1.04,.42)),((.02,.46),(.19,.299),(.59,.465)),
              ((-.07,.18),(.41,.293),(.76,.125)),((.12,.31),(.49,.19),(.95,.245)),
              ((.35,.44),(.78,.24),(1.01,.17)),((-.09,.19),(.39,.44),(.78,.426))]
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
        fir(px,py,u(.29,.47)*[1.19,1.21,.85,1.43,1.09,1.02][variant],[(43,46,54),(55,58,65),(47,51,56)][i],33)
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
    out*= (1+.043*np.sin(variant*2.1+x*5)+.044*np.cos(variant+x*2.1))[...,None]
    out*= (1-.32*fall(edge/.11)-.20*fall(d/.056))[...,None]
    trim=wood((151,108,74),True,3)
    line=np.minimum(edge-.061,d-.019)
    trim*= (1-.31*fall((line+.003)/.009)+.24*fall((line+.012)/.007))[...,None]
    return mix(out,trim,sat(-line*550))

def shutter():
    t=np.minimum(x,1-x)
    b=np.minimum(np.minimum(y,1-y),abs(y-.502))
    f=(y*21.0)%1
    green=wood((53,78,42),False,3)*.45+np.array([47.,56.,42.],dtype='f')
    slats=green*(.84+.49*fall((f-.18)/.12)-.44*fall((f-.912)/.2)-.28*fall((t-.14)/.057))[...,None]
    trim=wood((86,107,69),True,1)*.70+np.array([32.,38.,29.],dtype='f')
    border=np.minimum(t-.132,b-.046)
    trim*= (1-.41*fall((border+.002)/.013)+.28*fall((border+.018)/.008))[...,None]
    out=mix(slats,trim,sat(-border*500))
    for a in (.09,.91):
        for v in (.038,.963):
            d=np.hypot(x-a,(y-v)*2.4)
            out=mix(out,(40,35,30),sat((.022-d)*330))
    return out
def make(m):
    if m=='masonry':return masonry()
    if m=='shutter':return shutter()
    if m.startswith('glass'):return glass(int(m[-1]))
    if m=='siding':return planks((148,102,67),12,False)
    if m=='gable':return planks((128,88,57),31,True)
    if m=='door':return planks((147,99,60),8,True)
    if m=='end':
        a=np.hypot(x-.43,y-.38)+.013*noise(15,16)+grit*.004
        d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
        return tone((125,82,52),.91+.14*np.sin(a*52)+grit*.13-.62*fall((x-.42+.021*noise(4,9))/.021)*sat((.54-y)*10)-.43*fall(d/.092)-.27*fall((1-y)/.25)+.136*fall((d-.105)/.045))
    if m=='quoin':return tone((172,156,138),1.+grit*.12+noise(129,97)*.095+noise(22,16)*.099-.54*fall((y+.003)/.051)-.23*fall((1-y)/.046)-.18*fall((abs(x-.5)-.5)/.053)+.14*fall((y-.051)/.031))
    if m=='iron':return tone((63,60,57),.89+grit*.153+noise(28,42)*.11+.36*sat(noise(83,73)-1.3))
    if m=='reveal':return tone((87,61,42),(.7+.24*x+grit*.095+noise(44,55)*.093))
    if m=='green':return wood((82,103,71),True,1)
    if m in ('snow','cornice'):
        rgb=1+.027*grit+noise(55,39)*.029+noise(135,94)*.043+noise(13,17)*.026
        # A high-key sun-facing crust broken by shallow, blue ice pockets.
        ice=sat(1.18*(1-rgb)*16-.86)
        crust=mix(tone((256,259,269),1+.20*(rgb-1)),(209,219,239),ice)
        return mix(crust,tone((118,134,168),rgb),sat(1.06-y*4.87) if m=='cornice' else fall(np.minimum(y,1-y)/.015)*.108)
    if m.startswith('carve'):
        out=wood((165,115,73),True,2)
        # Rails and the deeper scallops cast a warm umber along the grain.
        return out*(1-.31*fall(y/.13)-.36*fall((1-y)/.156)-.13*fall((abs(x-.5)-.42)/.045))[...,None]
    if m=='post':
        out=wood((150,98,55),True,3)
        d=np.minimum(x,1-x)
        out*= (1-.29*fall((d-.011)/.065)+.18*fall((d-.082)/.023))[...,None]
        for v in (.068,.93):
            r=np.hypot(x-.5,(y-v)*5.5)
            out=mix(out,tone((87,74,64),1+grit*.2),sat((.15-r)*27))
        return out
    return wood({'oak':(129,85,49),'dark':(85,55,36),'larch':(155,107,66),'fascia':(144,96,55)}[m])
def finish(m,out):
    # Age is painted at the size of real boards. Wide timbers carry a broken
    # ridge of silver grain, small fasteners retain a darker, damp halo.
    if m in ('masonry','quoin'):
        n=430 if m=='masonry' else 36
        wash=noise(n,n*3//4)
        quartz=sat(wash*1.18+grit*.48-1.01)
        oxide=sat(-wash*.96+grit*.28-.96)
        out+=np.float32((30,21,14) if m=='masonry' else (6,2,2))
        out=mix(out,(254,247,230),.71*quartz)
        out=mix(out,(81,67,59),.60*oxide)
        return out
    # Per-material weathering scales are in atlas texels across the grain
    # and along the grain, followed by the dry timber color shift.
    groups={
        'door':(103,31,(-4,7,18)), 'gable':(394,25,(-20,-7,4)),
        'siding':(170,67,(-8,1,8)), 'post':(13,17,(8,13,17)),
        'carve':(24,18,(-9,-2,5)), 'oak':(29,87,(-8,0,7)),
        'dark':(31,98,(-4,0,5)), 'fascia':(25,78,(-7,0,7)),
        'larch':(28,83,(-10,-3,5)), 'end':(12,12,(-7,1,7))}
    group='carve' if m.startswith('carve') else m
    if group not in groups:return out
    cross,length,delta=groups[group]
    vertical=group in ('gable','door','post','carve')
    def grain(a,b):
        return noise(a,b) if vertical else noise(b,a)
    f=grain(cross,length)+.61*grain(cross//2,5)
    scratches=sat((grain(cross,7)+grit*.19-1.12)*1.32)
    sun=sat((grain(cross,length*2)+.38*grit-.97)*.79)
    out+=np.float32(delta)
    if group=='siding':
        out*=(1-.094*fall((abs(x-.5)-.47)/.092))[...,None]
    if group in ('gable','door'):
        out=(out-94)*1.085+94
        # Tiny radial checks and splits remain legible at the edge of a board.
        seam=(x*(31 if group=='gable' else 8)+.009*grit)%1
        out*=(1-.29*fall((seam-.029)/.052)+.19*fall((seam-.113)/.033))[...,None]
    out+=tone((1,.92,.85),f*14+grit*6)
    out=mix(out,(60,42,29),.56*scratches)
    out=mix(out,(222,191,152),.49*sun)
    return out

TEMP.mkdir(exist_ok=True)
atlas=Image.new('RGB',(2048,2048))
for m,(a,b,w,h) in ATLAS.items():
    grid(w,h)
    if m=='shade':
        ox,oy,ow,oh=ATLAS['siding']
        src=atlas.crop((ox,oy+oh-h,ox+ow,oy+oh))
        paint=np.asarray(src,dtype='f')*(.425+.29*y**3)[...,None]
    else:paint=finish(m,make(m))
    atlas.paste(pixels(paint),(a,b))
atlas.save(TEMP/'alpine011.jpg',quality=93,subsampling=0)
