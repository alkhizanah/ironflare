"""Alpine halogen fittings. Generate one shared baked atlas using analytic shapes and noise."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import W,H,CHART

out=Path.home()/'ssd/tmp/flood_studio'
out.mkdir(exist_ok=True,parents=True)
def sat(q):return np.clip(q,0,1)
def tone(rgb,value):return np.float32(rgb)+value[...,None]
def mix(a,b,t):return a+(b-a)*sat(t)[...,None]
def paint(tag,w,h):
    rng=np.random.default_rng(sum((i+11)*ord(c) for i,c in enumerate(tag))+4713)
    y,x=np.mgrid[:h,:w].astype('f')
    u,v=(x-3.5)/(w-8),(y-3.5)/(h-8)
    edge=np.minimum.reduce([u,v,1-u,1-v])
    def grain(a,b=None):
        q=rng.standard_normal((max(2,int(h/(b or a))),max(2,int(w/a))),dtype='f')
        return np.asarray(Image.fromarray(q).resize((w,h),Image.Resampling.BICUBIC))
    sand=grain(1)
    grain2=grain(2)
    pits=sand*.42+grain2*.81+grain(4)*.64
    drift=grain(3,29)*.49+grain(7,82)*.71
    cloud=grain(11)*.51+grain(28)*.63+grain(61)*.47
    zinc=tone((118,118,119),sand*12+pits*12+cloud*8+drift*4)
    dark=tone((43,44,47),sand*6+pits*6+cloud*4+drift*4)
    rust=tone((114,70,37),pits*14)
    snow=tone((237,242,255),pits*4+sand*7+cloud*4)
    def fastener(c,x,y,r):
        dx=(u-x)/r;dy=(v-y)*h/(w*r)
        d=np.hypot(dx,dy)
        light=dy-dx
        c=mix(c,rust,sat((1.7-d)*3)*.68)
        c=mix(c,dark-25,(1.32-d)*12)
        c=mix(c,zinc+(light*43)[...,None],(1.13-d)*15)
        c=mix(c,dark-10,(.87-d)*19)
        hexagon=d*np.cos((np.arctan2(dy,dx)+.16)%(np.pi/3)-np.pi/6)
        c=mix(c,zinc-(light*45)[...,None],(.736-hexagon)*15)
        return mix(c,zinc+np.float32([24,21,13]),(.53-hexagon)*19)
    if tag=='glass':
        # Pressed flutes in a glass cover over a multifaceted reflector.
        X,Y=(u-.5)*2,(v-.5)*2
        a=np.arctan2(Y,X)
        r=np.hypot(X,Y)
        def arc(d,t):return np.exp(-np.square(d/t))
        def lobe(x,y,dx,dy):return arc(X-x,dx)*arc(Y-y,dy)
        az=np.floor(a*12/np.pi+.5)*np.pi/12
        ann=np.floor(r*11)/11
        gleam=np.cos(az*3+ann*2.7)*19+np.sin(az*5-ann*1.7)*9
        radial=7*np.sin(r*31)+5*np.cos(a*28)+np.sin(r*163)*5
        shine=83*arc(r-.37,.25)*sat(-Y*4)+54*arc(r-.88,.060)
        value=gleam+radial+shine+cloud*3+pits*2-48*arc(r,.18)-39*sat((Y-.22)*2)
        c=tone((115,118,125),value)
        c=mix(c,tone((229,227,205),sand*4),sat((.095-abs(Y))*48)*sat((.32-abs(X))*34))
        c=mix(c,tone((109,112,118),sand*4),sat((.052-abs(Y))*64)*sat((.23-abs(X))*54))
        c=mix(c,tone((224,225,224),pits*7),sat((.116-r)*61))
        c+=((19+14*arc(Y,.6))*np.sin(98*X+1.5*np.sin(Y*4))+6*np.sin(198*X))[...,None]
        c+=((89*lobe(-.37,.28,.25,.115)+60*lobe(.39,-.07,.115,.32)+126*lobe(-.17,-.14,.065,.082)))[...,None]
        return mix(c,dark-18,(r-.957)*40)
    if tag=='socket':
        X=(u-.5)*.692
        Y=(v-.5)*.569
        r=np.hypot(X,Y)
        a=np.arctan2(Y,X)
        c=dark-7+(9*sat((.047-edge)*32))[...,None]
        c=mix(c,dark-29,sat((.274-r)*283))
        c=mix(c,zinc+np.float32([11,7,0])+(36*np.cos(a*2.0)+18*np.sin(6*a))[...,None],sat((.262-r)*680))
        c=mix(c,dark-29,sat((.229-r)*604))
        for X in (.095,.905):
            for Y in (.104,.896):c=fastener(c,X,Y,.029)
        return c
    if tag=='ribbed':
        d=np.minimum.reduce([u,1-u,v*.79,(1-v)*.79])
        c=dark+np.float32([22,19,15])+(31*np.exp(-abs(d-.046)*195)-22*sat((.034-d)*147))[...,None]
        wave=((u-.106)*11.4)%1
        ribs=64*sat((wave-.38)*23)*sat((.51-wave)*32)-31*sat((wave-.53)*13)*sat((.82-wave)*12)
        c+=(ribs*sat((.413-abs(u-.5))*98)*sat((.38-abs(v-.51))*40))[...,None]
        for X in (.096,.904):
            for Y in (.105,.895):c=fastener(c,X,Y,.03)
        c=mix(c,dark-13,sat((.096-abs(u-.5))*75)*sat((.18-abs(v-.14))*25))
        return fastener(c,.5,.147,.062)
    if tag in ('door','panel'):
        c=zinc-7+(-32*sat((.048-edge)*120)+20*np.exp(-abs(edge-.056)*210))[...,None]
        for X in (.08,.92):
            for Y in (.082,.918):c=fastener(c,X,Y,.032)
        if tag=='panel':return c-31
        f=np.minimum(.04-abs(u-.847),.109-abs(v-.54))
        c=mix(c,dark-18,sat((f+.015)*160))
        c=mix(c,zinc+22,sat(f*130))
        c=mix(c,dark-20,sat((.015-abs(v-.54))*240)*sat((.089-abs(u-.847))*200))
        return c
    if tag=='mast':
        c=tone((62,62,63),sand*7+pits*8+drift*4+cloud*5)
        scale=sat((grain(6)+pits*.58+cloud*.56-1.79)*3.4)
        c=mix(c,zinc,scale*.50)
        c-=sat((.18-v)*5)[...,None]*20
        return c
    if tag=='aluminium':
        c=zinc+23+(-40*sat((.1-edge)*16)+39*np.exp(-abs(edge-.067)*65))[...,None]
        for X in (.14,.86): c=fastener(c,X,.5,.058)
        return c
    if tag=='bezel':
        return zinc+np.float32([-7,-9,-11])+(11*np.sin(u*36)+19*np.exp(-abs(v-.75)*10))[...,None]
    if tag=='deck':
        c=tone((72,64,52),sand*12+cloud*11+pits*14+grain(6)*9)
        d=np.hypot((u-.28)*.88,v-.28)
        exposed=sat((.36-d+.038*cloud+.026*pits)*25)
        return mix(c,snow,exposed*.93+sat((pits+cloud-2.25)*3)*.46)
    if tag=='pad':
        c=tone((68,62,50),sand*12+cloud*12+pits*15+grain(6)*9)
        c+=(-28*sat((.128-v)*7)+17*sat((v-.88)*8))[...,None]
        return mix(c,snow,sat((v-.945+cloud*.029+pits*.021)*18)*.81)
    if tag=='snow':return snow
    if tag=='lead':return tone((23,23,25),pits*2.8)
    if tag=='zinc':return fastener(zinc-24,.5,.5,.41)
    if tag=='trim':return tone((18,18,20),sand*3+pits*3)
    c=(dark if tag=='casting' else dark+8)+(27*np.exp(-abs(edge-.018)*130)-21*sat((.01-edge)*165))[...,None]
    return mix(c,rust,sat((pits*.55+cloud*.35+sat((.064-edge)*13)-2.07)*4))

atlas=Image.new('RGB',(W,H))
for tag,(x,y,w,h) in CHART.items():
    chart=paint(tag,w,h).clip(0,255).astype('uint8')
    atlas.paste(Image.fromarray(chart),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(out/'flood017.jpg',quality=93,optimize=True,subsampling=0)
