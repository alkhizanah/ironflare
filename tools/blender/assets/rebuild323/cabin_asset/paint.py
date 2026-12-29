"""A single grain-aligned sRGB trim atlas for the larch cabin. All art is synthesized."""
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
    field(1164,166)
    for j,c in enumerate([(126,84,53),(141,100,65),(111,75,52),(134,91,59)]):
        col=oak(c)
        # UV profile maps the outside half of a round log between v=0 and v=1.
        shadow=.98-.46*abs(V*2-1)**3-.18*V**6+.08*np.sin(V*4)
        checks=noise(22,32)*.49+noise(16,73)*.54+noise(11,14)*.38+noise(480,82)*.39
        col=blend(col,rgb((78,66,57),checks*9),np.clip(checks-.41,0,1)*.61)
        col=blend(col,rgb((176,154,128),checks*6),np.clip(-checks-.6,0,1)*.45)
        paint('log'+str(j),6,6+j*176,col*shadow[...,None])
    field(844,694)
    col=oak((126,85,55),21)
    # Gables are vertical boarding under the verge, darker at the roof line.
    dist=1-U-2*np.abs(V-.5)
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
    sand=noise(28,19)+.69*noise(60,48)+.61*noise(240,130)
    rough=noise(8,7)*.84+sand*.46
    row=V*6+.029*rough
    h=row%1
    x=U*5+np.floor(row)*.471+sand*.021
    ix=np.floor(x).astype(int)%5
    iz=np.floor(row).astype(int)%6
    hue=rng.uniform(-19,20,(6,5))[iz,ix]
    d=np.minimum(np.minimum(x%1,1-x%1)*1.85,np.minimum(h,1-h))
    rel=9*sand+6*rough+noise(W,H)*14+hue+noise(165,135)*9
    rel-=np.exp(-d*21)*90
    rel+=np.exp(-((h-.895)/.058)**2)*25
    col=rgb((109,99,89),rel)
    paint('masonry',1190,718,blend(col,rgb((130,132,135),rel*.86),noise(5,4)*.24+.27))


def details():
    field(356,730)
    a=oak((120,80,49),7)
    paint('door',6,1306,a*(1-.35*np.exp(-np.minimum(U,1-U)*14))[...,None])
    field(242,488)
    shutter=oak((132,65,48),3)
    paint('shutter',374,1306,shutter)
    field(394,388)
    low=noise(5,6)+noise(13,19)*.6+noise(33,21)*.23
    sky=rgb((54,72,91),low*8+V*12+noise(W,H)*3)
    forest=rgb((24,30,38),low*5+noise(71,11)*6)
    skyline=.37+.08*np.cos(U*9)+noise(39,1)*.08+noise(153,1)*.021+noise(98,75)*.023
    cold=blend(forest,sky,(V-skyline)*55)
    mist=(np.exp(-V*6)*.32+np.clip(noise(88,60)-1.41,0,1)*.35)*(.61+low*.24)
    glass=blend(cold,rgb((155,170,184),11*low),mist)
    edge=np.minimum(np.minimum(U,1-U),np.minimum(V,1-V))
    paint('glass',628,1306,glass*(1-.51*np.exp(-edge*16))[...,None])
    field(286,286)
    theta=np.arctan2(V-.462,U-.535)
    r=np.hypot(V-.462,U-.535)+.009*np.sin(5*theta)+.004*noise(17,13)
    relief=noise(W,H)*12+noise(33,34)*7+noise(11,8)*6+np.sin(r*182+np.sin(r*67)*2)*10
    for t in (2.41,-1.41,.14,-2.79):
        crack=np.abs(theta-t+noise(28,28)*.023)*r
        relief-=np.exp(-crack*215)*np.clip((r-rand.uniform(.1,.39))*27,0,1)*154
    relief-=89*np.exp(-np.abs(r-.486)*47)
    paint('rings',628,1706,rgb((173,127,81),relief))
    field(992,128)
    for i,(name,base) in enumerate([('fir',(144,101,69)),('shade',(84,57,39)),('beam',(119,80,51))]):
        paint(name,1042,1306+i*140,oak(base))
    field(991,286)
    paint('deck',1042,1730,oak((128,84,57),12))
    field(242,214)
    lead=noise(3,25)*3+noise(12)*4+noise(W,H)*6+noise(16,54)*3+(V-.5)*13
    paint('lead',374,1806,rgb((75,83,91),lead))
    field(100,278)
    paint('iron',928,1721,rgb((43,37,33),noise(24)*8+noise(W,H)*11))


def generate(tmp):
    global atlas,charts
    atlas=Image.new('RGB',(2048,2048),'#a69583')
    charts={}
    walls()
    details()
    atlas.save(tmp/'008.jpg',quality=92,subsampling=0,optimize=True)
    return charts
