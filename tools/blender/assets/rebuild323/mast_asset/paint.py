"""Weathered enamel, dark hot-dipped steel and warm porcelain on one atlas."""
from plan import TMP,PATCH
from PIL import Image
import numpy as np
TMP.mkdir(exist_ok=True)
rng=np.random.default_rng(23192)
atlas=Image.new('RGB',(1024,1024))
def sat(t):return np.clip(t,0,1)
def n(w,h=None):
    a=rng.normal(size=(h or w,w)).astype('f')
    return np.array(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))
def mix(a,b,t):return a+(np.float32(b)-a)*sat(t)[...,None]
def g(t):return np.exp(-t*t)
def tone(c,t):return np.float32(c)*t[...,None]
def nut(out,x0,y0,r):
    a=(x-x0)*W/r;b=(y-y0)*H/r
    d=np.hypot(a,b)
    out=mix(out,(55,42,38),sat(1.4-d)*.89+.45*g((d-.87)/.67))
    out=mix(out,tone((154,150,134),1+.27*b-.19*a+.12*grit),sat(12*(.82-d)))
    return mix(out,tone((62,60,54),1+.25*b+.17*grit),sat(9*(.49-d)))
def draw(m):
    edge=np.minimum(np.minimum(x,1-x)*W,np.minimum(y,1-y)*H)
    oxide=sat(n(20,22)*.36+.19*grit+.28*n(69,71)-.52)
    wear=n(8,12)*.28+n(33,48)*.34+grit*.43
    e=sat(1-edge/11+wear*.87)
    if m=='sole':
        # Frost recedes around the contact washer under the forged eye.
        d=np.hypot(x-.5,(y-.5)*1.41)+.008*grit
        snow=tone((231,236,242),1+.055*grit+.067*n(37,37))
        return mix(snow,tone((76,76,71),1+.19*grit+.41*g((d-.344)/.022)),sat((.38-d)*42))
    if m=='snow':
        return tone((241,246,255),1+.041*grit+.052*n(95,90)+.035*n(21,23)-.075*g(y/.11))
    if m=='wood':
        flow=y+.036*n(10,3)+.009*n(46,13)+.006*grit
        lum=.94+.122*n(21,75)+.093*n(66,132)+.128*grit+.085*np.sin(169*flow)
        lum+=.081*n(9,6)-.39*g((flow-.56)/.023)-.31*g(edge/6.8)
        out=mix(tone((72,64,58),lum),tone((119,117,114),lum),.21*n(8,13)+.21)
        for a in (.197,.811):out=nut(out,a,.555,11)
        return mix(out,(230,237,247),sat(31*(y-.918+.019*n(17,4)+.017*grit)))
    if m=='wire':
        twist=.5+.5*np.cos(278*y+6.28*x)
        return tone((53,52,49),.75+.49*twist+.151*grit+.17*np.sin(12*x))
    if m=='ceramic':
        out=tone((240,228,211),1.04+.049*grit+.062*n(18,4)+.067*n(132,44))
        out=mix(out,(114,94,68),oxide*1.32)
        return out*(1-.56*g((y-.056)/.147)+.105*g((y-.30)/.108)-.19*g((y-.963)/.085))[...,None]
    if m=='stake':
        return mix(tone((73,93,72),1+.075*grit+.088*n(13,41)+.09*n(4,17)),(26,27,29),((abs(y-.453)<.069)|(abs(y-.762)<.069)).astype('f'))
    if m=='sleeve':
        # White sheath, zinc swages, black thread and slotted turnbuckle.
        col=tone((139,140,137),1+.051*grit+.082*n(17,27))
        col=mix(col,(30,32,30),.98*(abs((x*4)%1-.5)<.157)*(y>.47)*(y<.844))
        col=mix(col,(72,69,65),((y<.497)&(y>.331))*.82)
        sheath=tone((177,173,162),1+.225*np.cos(18.85*x)+.027*grit)
        sheath=mix(sheath,(68,66,61),sat((.044-np.minimum(y,.337-y))*58))
        col=mix(col,sheath,1.-sat((y-.337)*95))
        return col*(1-.31*g(((y*18)%1-.5)/.113)*(y>.33)-.38*g((y-.931)/.027))[...,None]
    c={'leg':(89,91,89),'brace':(62,73,63),'iron':(65,64,61),'clamp':(94,93,88),
       'alloy':(125,125,122),'cup':(65,67,68),'dark':(30,31,31),'panel':(87,147,188),
       'back':(84,123,149),'anchor':(67,68,66),'box':(129,133,134),'vane':(188,79,2)}[m]
    gran=.097*grit+.087*n(91,51)+.073*n(34,32)+.053*n(7,15)
    if m=='leg':
        gran+=.071*n(29,198)+.05*n(21,491)+.055*np.cos(25*x)
    out=tone(c,1+gran*(.48 if m in ('panel','vane','back') else 1.0))
    out=mix(out,(184,179,165),.59*sat(oxide*1.7-.37))
    out=mix(out,(114,69,38),.89*sat(e+.74*oxide-.97))
    if m in ('panel','back','box','vane','anchor'):
        out*=(1-.32*g((edge-4)/3.5)+.16*g((edge-9)/2.6))[...,None]
        for a in (.07,.93):
            for b in (.049,.951):out=nut(out,a,b,9 if m!='vane' else 4)
    if m=='leg':
        # Hoop positions follow the actual tie elevations.
        for j in range(6):
            z=(.4+j*.62-.182)/(4.201-.182)
            d=abs(y-z)*H
            band=tone((118,119,116),1+.14*grit-.42*g((d-6)/1.25))
            out=mix(out,band,sat(7.6-d))
            for a in (.058,.28,.508,.741,.942):out=nut(out,a,z,4.6)
    if m in ('panel','back'):
        out=mix(out,(112,71,46),sat(.67*wear+.56*oxide+.57*e-.953))
        out*=(1-.39*g((edge-5)/4.2))[...,None]
    if m=='clamp':
        for a in (.085,.915):out=nut(out,a,.5,19)
    if m=='box':
        for a in (.62,.748,.876):
            out=mix(out,(14,16,17),sat((.394-abs(x-.5))*92)*sat((.056-abs(y-a))*128))
        out*=(1-.39*g((edge-15)/2.7))[...,None]
    if m=='cup':out*=(1-.23*g(y/.24)+.2*g((y-.91)/.059))[...,None]
    if m=='anchor':
        out=mix(out,(238,242,250),sat(61*(y-.887+.017*n(12,5)+grit*.011)))
    return out
for m,(l,t,W,H) in PATCH.items():
    y,x=np.mgrid[:H,:W].astype('f');x=(x+.5)/W;y=1-(y+.5)/H
    grit=n(W,H)
    atlas.paste(Image.fromarray(np.uint8(np.clip(draw(m),0,255))),(l,t))
atlas.save(TMP/'weather.jpg',quality=95,subsampling=0)
