"""A single grain-aligned sRGB trim atlas for the carved chalet. All art is synthesized."""
from pathlib import Path
from random import Random
from PIL import Image
import numpy as np

rand = Random(526)
rng = np.random.default_rng(152030)


def field(w,h):
    global U,V,W,H
    W,H=w,h
    U,V=np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(1,0,h,dtype='f'))


def noise(x,y=None):
    n=rng.standard_normal((y or x,x),dtype=np.float32)
    return np.asarray(Image.fromarray(n).resize((W,H),Image.Resampling.BICUBIC))


def rgb(color,delta):
    return np.asarray(color,dtype='f')+delta[...,None]


def blend(a,b,alpha):
    t=np.clip(alpha,0,1)[...,None]
    return a*(1-t)+b*t


def paint(name,x,y,col):
    tile=np.clip(col,3,253).astype('uint8')
    charts[name]=(x+1,y+1,W-2,H-2)
    atlas.paste(Image.fromarray(np.pad(tile,((4,4),(4,4),(0,0)),'edge')),(x-4,y-4))


def oak(base,boards=0):
    """Grain flows along U. Warp latewood around small knots and resin seams."""
    v=V+noise(5,7)*.012+noise(13,18)*.003
    knots=np.zeros_like(V)
    for _ in range(10):
        x=rand.uniform(.03,.98)
        y=rand.uniform(.048,.948)
        a=(U-x)*rand.uniform(23,60)
        b=(V-y)*(20 if boards else 11)
        d=np.hypot(a,b)
        knots+=(-64+np.cos(18*d)*31)*np.exp(-d*d*2.4)
        v+=b*np.exp(-d*d*.64)*(.028 if boards else .071)
    splinters=noise(17,H)*8+noise(8,64)*9+noise(4,14)*8+noise(44,H)*7
    waves=8*np.sin(v*H*1.55+noise(5,19)*3)+4*np.sin(v*H*2+noise(3,17))
    grain=.9*splinters+waves+knots+noise(W,H)*12+noise(19,26)*6
    splits=noise(22,46)*.51+noise(65,82)*.63+noise(W,H)*.47
    grain-=np.clip(splits-1.13,0,1)*45
    grain-=np.clip(noise(10,H)-1.6,0,1)*43
    if boards:
        t=(V+noise(12,21)*.0009)*boards
        seam=np.minimum(t%1,1-t%1)
        grain+=rng.uniform(-20,20,boards)[np.floor(t).astype(int)%boards]
        grain+=-88*np.exp(-seam*21)+29*np.exp(-((t%1-.065)/.034)**2)
    return blend(rgb(base,grain),rgb((157,146,132),grain*.8),(noise(7,31)-.28)*.28)


def walls():
    field(1164,694)
    # Fit individual stones between gently wandering bed joints. A rounded distance
    # field distinguishes pointing, dressed face, chipped edges and retained frost.
    low=noise(13,7)*.010+noise(38,29)*.006
    grit=noise(135,97)*.006+noise(326,210)*.004
    row=V*10+.077*noise(9,10)+low*3+grit
    h=row%1
    idx=np.floor(row).astype(int)%10
    x=U*14.0+noise(11,2)*.20+noise(79,34)*.016+grit*1.6+rng.uniform(.05,.885,10)[idx]
    col=np.floor(x).astype(int)%14
    u=x%1
    width=rng.uniform(.795,.882,(10,14))[idx,col]
    radius=rng.uniform(.131,.317,(10,14))[idx,col]
    dx=np.abs(u-.5)*1.83-width+radius
    dy=np.abs(h-.5)-.461+radius
    field_dist=np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(np.maximum(dx,dy),0)-radius
    d=-field_dist+grit*1.7
    grain=noise(147,86)*8+noise(490,294)*8+noise(W,H)*15
    tint=rng.uniform(-17,18,(10,14))[idx,col]
    relief=grain+noise(40,21)*9+noise(12,9)*5+tint
    stone=blend(rgb((166,146,126),relief),rgb((156,152,144),relief),rng.uniform(-.25,1.2,(10,14))[idx,col])
    shade=(d-np.roll(d,4,0))*204+(d-np.roll(d,2,1))*105
    shade=np.clip(shade,-33,31)-55*np.exp(-np.abs(d)*28)
    mortar=rgb((134,122,112),grain*.91)
    rock=blend(mortar,stone,d*92+.46)+shade[...,None]
    base=np.exp(-V*12)*(.98+.2*noise(17,16))
    rock*= (1-.19*base-.18*np.exp(-(1-V)*13))[...,None]
    paint('fieldstone',6,6,rock)
    x,y,w,h=charts['fieldstone']
    charts['stack']=(x+83,y+228,247,131)
    field(844,694)
    col=oak((128,87,56),33)
    col=blend(col,rgb((122,80,49),noise(31,142)*13+noise(210,320)*9),.23)
    # Gables are vertical boarding under the verge, darker at the roof line.
    dist=1-U-1.8*np.abs(V-.5)
    paint('gable',1190,6,col*(1-.36*np.exp(-np.clip(dist,0,1)*7))[...,None])
    field(1164,569)
    base=noise(11,6)*3+noise(33,17)*4.6+noise(82,48)*3.4+noise(220,140)*3.1+noise(W,H)*5.2
    skiff=noise(17,21)+noise(54,63)*.53+noise(181,97)*.26
    bank=base*1.2+(skiff-np.roll(skiff,4,0))*10-18*np.exp(-V*29)
    draft=noise(14,17)+noise(35,43)*.81+noise(106,150)*.47
    bank+=(draft-np.roll(draft,6,0))*6+noise(25,65)*2.1
    bank-=np.clip(skiff-.6,0,2)*4+13*np.exp(-np.minimum(U,1-U)*78)
    paint('powder',6,718,rgb((214,224,239),bank))
    field(844,569)
    col=oak((139,94,59),11)
    # Darker sweep under the structural crossbeams, with bleached grain and nail heads.
    holes=0
    for u in (.045,.198,.322,.448,.546,.665,.803,.955):
        holes=holes+np.exp(-((U-u)/.0038)**2-(((V*11)%1-.72)/.067)**2)
    col-=holes[...,None]*61
    col*=(1-.27*np.exp(-np.minimum(1-V,V)*21))[...,None]
    paint('clapboard',1190,718,col)


def details():
    field(356,730)
    a=oak((120,80,49),7)
    paint('door',6,1306,a*(1-.35*np.exp(-np.minimum(U,1-U)*14))[...,None])
    field(242,488)
    # Two banks of louvres. Highlights are narrow on top and the recessed foot catches dirt.
    b=rgb((58,83,50),noise(7,37)*4+noise(25,87)*4+noise(W,H)*6)
    wear=np.maximum(0,noise(51,35)-1.6)*.46
    b=blend(b,rgb((149,124,81),noise(18,73)*7),wear)
    r=np.minimum(np.minimum(U,1-U)-.103,np.minimum(np.minimum(V,1-V)-.044,abs(V-.52)-.034)*2.58)
    f=((V-.035)*19)%1
    louver=.76+.34*(f**2)-.52*np.exp(-f*8)+.47*np.exp(-(1-f)*19)
    mask=np.where(r>0,louver,1.10)-.53*np.exp(-abs(r)*46)+.16*np.exp(-abs(r+.024)*85)
    mask-=.28*np.exp(-np.minimum(U,1-U)*45)
    shutter=b*mask[...,None]
    for k in (.119,.875):
        for u in (.059,.941):
            r=np.hypot((U-u)*.626,(V-k)*1.49)
            shutter=blend(shutter,rgb((82,74,55),8*noise(43,92)),(r<.017).astype('f'))
    paint('shutter',374,1306,shutter)
    field(394,388)
    low=noise(5,6)+noise(13,19)*.6+noise(33,21)*.23
    sky=rgb((78,89,107),low*11+V*18+noise(W,H)*3)
    forest=rgb((32,36,43),low*6+noise(71,11)*8)
    skyline=.53+.08*np.cos(U*9)+noise(39,1)*.08+noise(153,1)*.021+noise(98,75)*.023
    cold=blend(forest,sky,(V-skyline)*55)
    mist=(np.exp(-V*6)*.32+np.clip(noise(88,60)-1.41,0,1)*.35)*(.61+low*.24)
    glass=blend(cold,rgb((155,170,184),11*low),mist)
    edge=np.minimum(np.minimum(U,1-U),np.minimum(V,1-V))
    glass=glass*(1-.63*np.exp(-edge*27))[...,None]
    q=np.minimum(np.abs(U-.5),np.abs(V-.494))
    frame=rgb((149,105,66),noise(W,H)*10+noise(14,18)*7-45*np.exp(-np.abs(q-.018)*540))
    glass=blend(glass,frame,np.maximum((.018-q)*600,(.054-edge)*420))
    paint('glass',628,1306,glass)
    field(286,286)
    granite=rgb((152,141,127),noise(4)*9+noise(14)*8+noise(37)*9+noise(97)*7+noise(W,H)*16)
    edge=np.minimum(np.minimum(U,1-U),np.minimum(V,1-V))+.018*noise(12)
    granite*=(1-.30*np.exp(-abs(edge)*36))[...,None]
    paint('granite',628,1706,granite)
    field(992,128)
    for i,(name,base) in enumerate([('fir',(156,109,69)),('shade',(84,57,39)),('beam',(127,85,52))]):
        paint(name,1042,1306+i*140,oak(base))
    field(991,286)
    paint('deck',1042,1730,oak((128,84,57),12))
    field(242,214)
    lead=noise(3,25)*3+noise(12)*4+noise(W,H)*6+noise(16,54)*3+(V-.5)*13
    paint('green',374,1806,rgb((48,67,44),lead))
    field(100,278)
    paint('iron',928,1721,rgb((43,37,33),noise(24)*8+noise(W,H)*11))


def generate(tmp):
    global atlas,charts
    atlas=Image.new('RGB',(2048,2048),'#a69583')
    charts={}
    walls()
    details()
    atlas.save(tmp/'011.jpg',quality=92,subsampling=0,optimize=True)
    return charts
