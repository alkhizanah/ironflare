"""Baked paint and weathering for the saddle tank. No source images are used."""
from pathlib import Path
import numpy as np
from PIL import Image
from charts import W,H,CHART
folder=Path('/home/siduck/ssd/tmp/drum_studio')
folder.mkdir(parents=True,exist_ok=True)
clip=lambda a:np.clip(a,0,1)
def lerp(a,b,t):return a+(np.float32(b)-a)*clip(t)[...,None]
def fill(rgb,d):return np.float32(rgb)+d[...,None]

def paint(tag,w,h):
    rng=np.random.default_rng(sum(map(ord,tag))+38904)
    Y,X=np.mgrid[:h,:w].astype('f')
    u,v=(X-3.5)/(w-8),(Y-3.5)/(h-8)
    def n(a,b=None):
        grid=rng.standard_normal((max(2,int(h/(b or a))),max(2,int(w/a))),dtype='f')
        return np.asarray(Image.fromarray(grid).resize((w,h),Image.Resampling.BICUBIC))
    grain=n(1); fleck=n(2)*.74+grain*.52
    pits=n(4)*.83+fleck*.66
    cloud=n(19)*.58+n(49)*.68+n(91)*.38
    pore=pits*.43+n(8)*.52+cloud*.52
    run=n(2,34)*.66+n(5,64)*.41+n(15,99)*.44
    oxide=fill((149,85,47),pits*17+grain*15+cloud*8)
    zinc=fill((133,129,124),grain*10+fleck*10+pits*7+pore*12+cloud*8)
    edge=np.minimum.reduce([u,v,1-u,1-v])
    def bolt(a,x,y,r):
        dx=(u-x)/r
        dy=(v-y)/(r*(.333 if tag=='post' else 5.8 if tag=='pan' else w/h))
        d=np.hypot(dx,dy)
        light=dy-dx
        a=lerp(a,fill((44,34,28),pits*7),clip((1.25-d)*11))
        a=lerp(a,fill((135,132,125),grain*11-light*30),clip((1.057-d)*21))
        a=lerp(a,fill((66,54,43),grain*9),clip((.843-d)*33))
        d6=d*np.cos((np.arctan2(dy,dx)+.15)%(np.pi/3)-np.pi/6)
        a=lerp(a,fill((150,141,131),grain*13+light*59),clip((.763-d6)*31))
        return lerp(a,fill((145,136,127),pits*9+grain*9),clip((.567-d6)*32))
    if tag=='skin':
        # Planar distances along the unwound shell. The seam is at the underside.
        x=(u-.5)*.904
        a=(v-.25)*np.pi*2
        z=.6+.33*np.sin(a)
        front=np.cos(a)>0
        weld=np.minimum(abs(abs(x)-.452),abs(abs(x)-.183)-.023)
        tone=cloud*3.45+grain*4.8+fleck*2.6+pore*4+run*3.1
        tone-=clip((.627-z)*3)*9
        tone-=np.exp(-np.maximum(weld,0)*114)*29
        score=n(2,7)*.69+pits*.61+cloud*.34+.54*clip((.044-weld)*32)
        rust=clip((score-2.045)*4.8)
        col=fill((45,66,53),tone)
        col=lerp(col,fill((23,26,22),pore*6),clip((score-1.724)*7))
        stain=clip((n(2,51)+n(4,138)*.71+cloud*.44-1.45)*2.6)*clip((.72-z)*2.75)
        col=lerp(col,fill((98,63,32),pore*4),stain*.30)
        col=lerp(col,oxide,rust*.90)
        col=lerp(col,fill((153,146,124),pits*12),clip((score-2.6)*9)*.77)
        for i in range(12):
            zz=.482+i*.0298
            tick=(abs(z-zz)<.0033)&(x>-.366)&(x<(-.291 if i%4==3 else -.321))&front
            col=lerp(col,fill((222,214,193),pore*9),tick*clip(1-.17*run-.22*cloud-.11*grain))
        # Worn orange inspection plate, deliberately without words.
        dx=x-.026; dy=z-.568
        d=np.minimum(.099-abs(dx),.075-abs(dy))
        label=fill((191,174,148),grain*9+pore*10)
        label=lerp(label,fill((187,92,32),grain*7+cloud*9),dy>.036)
        for j,length in enumerate([.139,.118,.126,.073]):
            rule=(abs(dy-.019+j*.022)<.0037)&(dx>-.072)&(dx<length-.072)
            label=lerp(label,fill((69,59,47),grain*11),rule*clip(1-.26*pits))
        label=lerp(label,oxide,clip((score+1.06*clip((.026-d)*46)-1.48)*6))
        col=lerp(col,fill((27,20,15),grain*7),front*clip((d+.008)*830))
        col=lerp(col,label,front*clip((d-.001)*950))
        for sx in (-1,1):
            for sy in (-1,1):
                rivet=np.hypot(dx-.087*sx,dy-.063*sy)
                col=lerp(col,zinc,front*clip((.005-rivet)*1440))
        # Clumps and separate grains follow the arc around the filler, leaving
        # the exposed crown on the right bare.
        arc=.330*(a-np.pi/2)
        drift=np.hypot((x+.032)/.143,(arc-.017+.009*np.sin(68*x))/.084)
        frost=clip((.976-drift+cloud*.092+pits*.103+grain*.058)*7)
        frost+=clip((1.39-drift)*4)*clip((pits+.3*grain-1.24)*4)
        return lerp(col,fill((226,233,244),grain*7+fleck*7+pore*10),frost)
    if tag=='head':
        x=u-.5;y=v-.5
        d=np.hypot(x,y)
        seam=np.exp(-abs(d-.428)*225)
        wear=clip((d-.39)*13)
        streak=run*5+3.7*n(3,57)+clip((n(6,37)+pore-1.66)*3)*-20
        base=zinc*.66+np.array([-3,-1,-.5])
        base+=(-streak*.85-18*wear-53*seam+37*np.exp(-abs(d-.442)*250))[...,None]
        return lerp(base,oxide,clip((pits*.67+pore*.48+.88*wear-2.14)*4))
    if tag=='boss':
        d=np.maximum.reduce([abs(u-.5),abs(v-.5),(abs(u-.5)+abs(v-.5))*.707])
        plate=zinc*.65+np.array([27,27,27])
        plate+=(-67*clip((d-.403)*18)+65*np.exp(-abs(d-.409)*188))[...,None]
        for j in range(8):
            a=(j+.5)*np.pi/4
            plate=bolt(plate,.5+.365*np.cos(a),.5+.365*np.sin(a),.056)
        return plate
    if tag in ('hoop','pan','zinc','rim','pin','belt'):
        wet=clip((.118-edge)*9)
        col=zinc+(14*wet-27*clip((.038-edge)*36)+run*4)[...,None]
        score=pore*.42+fleck*.74+pits*.45+wet*.55
        col=lerp(col,oxide,clip((score-1.86)*5)*.93)
        if tag=='hoop':col+=(15-clip((.31-v)*5)*14)[...,None]
        if tag=='pan':
            col-=np.float32([16,19,22])
            col+=(-35*clip((.27-v)*5)+28*clip((v-.88)*14))[...,None]
            col=lerp(col,oxide*.73,clip((score+wet*.57-1.57)*3)*.76)
            for a in (.035,.965):
                for b in (.22,.83):col=bolt(col,a,b,.011)
        if tag=='belt':
            col=bolt(col-29,.5,.5,.107)
            col+=(-29*clip((.13-v)*12)+23*clip((v-.9)*12))[...,None]
        if tag in ('zinc','rim'):col-=27
        if tag=='pin':col=bolt(col-29,.5,.5,.315)
        return col
    if tag in ('post','wood'):
        X0=u-.395; Y0=(v-.736)*2.55
        r=np.hypot(X0,Y0)
        curve=u+n(9,87)*.012+n(22,91)*.013+X0*np.exp(-26*r*r)*.89
        phase=curve*112+pore*.365
        grainlog=n(2,82)*9+n(1,29)*9+grain*11+np.sin(phase)*9+np.sin(phase*2.8)*4
        knot=np.exp(-r*r*39)*np.cos(r*171)*22+clip((.078-r)*37)*46
        checks=clip((n(1,115)-1.37)*3.7)*41+clip((n(3,205)-1.26)*4)*38
        grainlog+=n(4,25)*8+n(15,88)*5
        damp=clip((.283-v)*3.65) if tag=='post' else .22
        c=fill((86,64,42),grainlog+cloud*8-knot-checks-36*damp-11*clip((.072-edge)*19))
        if tag=='post':
            c=lerp(c,fill((181,188,201),grain*13),clip((v-.982+cloud*.006+run*.007)*150))
            band=bolt(zinc-29,.5,.514,.11)
            band+=(28*clip((v-.558)*96))[...,None]
            c=lerp(c,fill((39,31,26),pits*5),clip((.078-abs(v-.514))*281))
            c=lerp(c,band,clip((.064-abs(v-.514))*290))
        return c
    if tag=='cap':
        return fill((44,43,41),grain*5+pore*6-14*clip((u*26%1-.77)*12)+22*clip((.165-u*26%1)*9))
    if tag=='snow':
        t=n(4)*4+n(11)*9+n(26)*13
        return fill((239,241,255),grain*7+pore*10+(np.gradient(t,axis=0)-np.gradient(t,axis=1))*5)
    if tag=='rubber':
        # Single retaining collar on the descending delivery line.
        a=fill((47,42,37),pore*7+grain*7)
        d=abs(u-.354)
        a=lerp(a,fill((17,13,11),grain*5),clip((.028-d)*350))
        return lerp(a,zinc-23,clip((.02-d)*360))
    return fill((59,55,50),pore*8+grain*6)
atlas=Image.new('RGB',(W,H))
for tag,(x,y,w,h) in CHART.items():
    atlas.paste(Image.fromarray(paint(tag,w,h).clip(0,255).astype('uint8')),(x,y))
atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(folder/'drum013.jpg',quality=94,subsampling=0,optimize=True)

