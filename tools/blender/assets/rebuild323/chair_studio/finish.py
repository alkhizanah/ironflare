"""Small original surface atlas for the 010 fixed-grip carrier."""
from pathlib import Path
import sys
import json
from math import pi
from PIL import Image
import numpy as np

out=Path(sys.argv[1])
rng=np.random.default_rng(427)
sheet=Image.new('RGB',(1024,1024))
layout={}

def sat(x):
    return np.clip(x,0,1)

def paint(key,x,y,width,height,base):
    w,h=width-6,height-6
    Y,X=np.mgrid[0:h,0:w].astype(np.float32)
    u,v=(X+.5)/w,(Y+.5)/h
    def noise(a,b=None):
        arr=rng.standard_normal((max(2,int(b or a*h/w)),max(2,int(a))),dtype=np.float32)
        return np.asarray(Image.fromarray(arr).resize((w,h),Image.Resampling.BICUBIC))
    grit=rng.standard_normal((h,w),dtype=np.float32)
    fog=noise(w/31)
    dis=noise(w/6)
    edge=np.minimum.reduce((X,w-X-1,Y,h-Y-1))
    rim=1-.44*np.exp(-edge*.81)+.18*np.exp(-abs(edge-2.6)*.71)
    a=np.empty((h,w,3),np.float32)
    a[:]=base
    def tint(c,weight):
        f=sat(weight)[:,:,None]
        a[:]=a*(1-f)+np.array(c)*f
    def rivet(s,t,r):
        dx,dy=(u-s)*w/r,(v-t)*h/r
        d=np.hypot(dx,dy)
        tint([18,20,19],sat((1.7-d)*2)*.85)
        tint([156,155,148],(d<=1.16))
        tint([64,62,61],(d<=.94))
        value=167+dy*63+dx*33
        tint(np.stack([value+9,value+6,value],axis=-1),(d<.81))
        tint([251,241,229],(d<.65)&(dy>.38))
    if key.startswith('larch'):
        wave=u*8+.31*np.sin(13*u+7*v)
        rings=v*25+.72*np.sin(wave+7*v)+.52*noise(5,7)+.23*noise(17,23)
        dx,dy=(u-rng.uniform(.2,.83))*w,(v-rng.uniform(.3,.73))*h
        knot=np.hypot(dx*.29,dy)
        rings+=np.exp(-knot/19)*4
        latewood=sat((np.sin(rings*5.5)+.33*noise(4,64)-.15)*1.5)
        value=11*noise(8,19)+8*noise(38,49)-21*latewood+12*noise(2,61)+6*grit
        value+=(-58+23*np.cos(knot*1.38))*np.exp(-knot/8)
        a+=value[:,:,None]*[1.07,.91,.65]
        a*=rim[:,:,None]
        a*=(1-.48*np.exp(-np.minimum(v,1-v)*8))[:,:,None]
        tint([58,34,19],np.minimum(u,1-u)<.009)
        rivet(.033,.51,6.45)
        rivet(.967,.51,6.45)
    elif key=='wire':
        # Stranded galvanized cable, the first coordinate runs down the haul line.
        phi=(u*3.45-v*7)*2*pi
        f=np.cos(phi)
        a+=(39*f-48*(f<-.81)+9*np.sin(8*phi)+6*grit)[:,:,None]
    elif key=='end':
        x1,y1=(u-.5)*2,(v-.5)*2
        a*=.64
        for i in range(7):
            radius=.57 if i else 0
            dx=x1-radius*np.cos(i*pi/3)
            dy=y1-radius*np.sin(i*pi/3)
            r=np.hypot(dx,dy)
            lum=160+57*(dx+dy)+14*grit
            tint(np.stack([lum+3,lum+1,lum],axis=-1),r<.255)
    elif key=='snow':
        a+=(fog*6+dis*4+grit*6)[:,:,None]
        a*=1-.24*np.exp(-v*5)[:,:,None]
    elif key=='rubber':
        a+=(4*grit+3*dis+2*fog)[:,:,None]
        a+=((np.cos(u*212)>.57)*7)[:,:,None]
        a*=rim[:,:,None]
    else:
        amount=5.1 if key.startswith('fir') or 'back' in key else 10.
        a+=(amount*(.72*fog+.47*dis+.54*grit+.4*noise(w/4,4)))[:,:,None]
        boundary=np.exp(-edge*.15)
        pits=noise(w/3)*.56+dis*.58+grit*.49+.53*fog+boundary*.74
        # Worn enamel, red oxide undercoat and bright steel broken through on the rim.
        tint([94,57,30],(pits-2.10)*4)
        tint([177,142,91],(pits-2.46)*4)
        tint([210,206,192],(pits-2.91)*5)
        if key not in ('fir','zinc','iron'):
            a*=rim[:,:,None]
        if key=='back':
            # A small enamel sign only on the passenger side of the backrest.
            frame=np.maximum(np.abs(u-.5)*w-.211*w,np.abs(v-.504)*h-.292*h)
            tint([13,20,19],sat((7-frame)/5)*.93)
            tint([226,218,201],sat(1-frame))
            tint([175,159,130],sat(1-frame)*sat(.13*grit+.21*dis+.10*fog-.12))
            tint([108,91,77],(frame<0)&(frame>-2))
            for q in (.305,.695):
                for t in (.25,.76):rivet(q,t,4.8)
        if key in ('back','rear'):
            crust=(v-.973)*h+fog*1.7+grit*1.4
            tint([222,228,238],sat(crust))
            for q in (.036,.964):
                for t in (.12,.88):rivet(q,t,3.4)
        if key=='strap':
            for t in (.19,.79):rivet(.50,t,11)
        if key=='joint':
            for s in (.155,.845):rivet(s,.50,14)
        if key=='hinge':
            X*=1.47
            u=(X+.5)/w-.235
            rivet(.50,.5,25)
        if key in ('zinc','iron'):
            a*=np.clip(.95+.21*np.exp(-abs(v-.72)*11)-.17*(v<.085)+.05*np.sin(12.56*v),.68,1.28)[:,:,None]
        if key=='jaw':
            for s in (.153,.847):rivet(s,.50,12)
    im=np.pad(a[::-1].clip(0,255).astype(np.uint8),((3,3),(3,3),(0,0)),mode='edge')
    sheet.paste(Image.fromarray(im),(x,y))
    layout[key]=[(x+3.5)/1024,1-(y+height-3.5)/1024,(w-1)/1024,(h-1)/1024]

for i,c in enumerate(((154,90,40),(170,104,52),(142,86,40),(174,107,51))):
    paint('larch'+str(i),0,i*78,848,78,c)
paint('back',0,312,848,230,(37,55,49))
paint('rear',0,542,848,230,(34,52,46))
paint('fir',0,772,586,116,(51,77,65))
paint('zinc',0,888,403,136,(171,175,177))
paint('iron',403,888,329,136,(102,103,101))
paint('rubber',732,888,292,136,(28,31,34))
paint('wire',586,772,276,116,(125,124,115))
paint('end',862,772,162,116,(95,87,79))
paint('joint',848,0,176,108,(58,82,69))
paint('strap',848,108,58,327,(56,83,69))
paint('hinge',906,108,118,118,(166,169,171))
paint('snow',906,226,118,209,(219,229,245))
paint('jaw',848,435,176,85,(128,128,124))
paint('firplate',848,520,176,252,(50,72,61))
sheet.save(out/'carrier.jpg',quality=95,subsampling=0)
(out/'regions.json').write_text(json.dumps(layout))
