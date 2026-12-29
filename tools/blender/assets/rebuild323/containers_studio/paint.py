"""Procedural enamel, oxide and galvanized iron atlas. Run python paint.py 047 048 049."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFont, ImageDraw
from charts import SIZE,CHART,UNITS

folder=Path.home()/'ssd/tmp/containers_studio'
folder.mkdir(parents=True,exist_ok=True)
# Broadside, endwall, door leaves, posts, roof, galvanized hardware.
PAINT={
'047':[(37,59,81),(41,63,87),(65,84,113),(39,57,77),(29,62,91),(192,179,161)],
'048':[(32,66,38),(33,65,40),(51,88,54),(39,69,42),(37,74,45),(181,175,162)],
'049':[(106,44,37),(100,39,34),(130,57,48),(107,47,41),(176,106,92),(186,168,155)]}
def sat(x):return np.clip(x,0,1)
def rgb(c,n):return np.float32(c)+n[...,None]
def mix(a,b,t):return a+(b-a)*sat(t)[...,None]
def paint(unit,tag,w,h):
    rng=np.random.default_rng(int(unit)*17001+sum((i+1)*ord(c) for i,c in enumerate(tag)))
    y,x=np.mgrid[:h,:w].astype('f')
    u,v=(x-3.5)/(w-8),(y-3.5)/(h-8)
    def n(a,b=None):
        g=rng.standard_normal((max(2,int(h/(b or a))),max(2,int(w/a))),dtype='f')
        return np.asarray(Image.fromarray(g).resize((w,h),Image.Resampling.BICUBIC))
    def stencil(text,x,y,height,width):
        f=ImageFont.truetype('/usr/share/fonts/noto/NotoSansMono-Bold.ttf',90)
        bx,by,bX,bY=f.getbbox(text)
        tile=Image.new('L',(bX-bx,bY-by))
        ImageDraw.Draw(tile).text((-bx,-by),text,font=f,fill=255)
        bw,bh=round(width*(w-8)),round(height*(h-8))
        img=Image.new('L',(w,h))
        img.paste(tile.resize((bw,bh),Image.Resampling.LANCZOS).transpose(Image.Transpose.FLIP_TOP_BOTTOM),(round(x*(w-8))+4,round(y*(h-8))+4))
        return np.float32(img)/255
    side,end,leaves,frame,top,metal=PAINT[unit]
    blue=unit=='047';red=unit=='049'
    grit=n(1)
    speck=n(2)*.72+grit*.56
    ice=n(4)*.8+speck*.48
    broad=n(17)*.57+n(44)*.63+n(98)*.35
    coarse=ice*.46+speck*.45+broad*.49
    streak=n(2,41)*.52+n(6,58)*.58+n(9,132)*.5
    dust=n(1,13)*.54+grit*.36+n(3,37)*.36
    edge=np.minimum.reduce([u,1-u,v,1-v])
    temper=grit*4+speck*3+coarse*3.3+streak*2.5+broad*2
    zinc=rgb(metal,grit*9+speck*8+coarse*6+broad*6)
    oxide=rgb((101,55,28),coarse*13+speck*7)
    chips=ice*.41+speck*.23+grit*.21+n(7)*.51+n(22)*.36
    def patina(c,area=0,rate=2.6):
        scars=chips+area
        c=mix(c,zinc-18,sat((scars-rate+.1)*9)*.52)
        c=mix(c,oxide,sat((scars-rate)*14))
        return mix(c,oxide-41,sat((scars-rate-.17)*8))
    def stud(c,a,b,rx,ry):
        dx=(u-a)/rx;dy=(v-b)/ry
        d=np.hypot(dx,dy); L=dy-dx
        c=mix(c,oxide-45,sat((1.32-d)*22))
        c=mix(c,zinc+(-54*L-31)[...,None],sat((1.14-d)*32))
        c=mix(c,oxide-62,sat((.93-d)*38))
        hexagon=d*np.cos((np.arctan2(dy,dx)+np.pi/6)%(np.pi/3)-np.pi/6)
        return mix(c,oxide+(43*L+24*sat((.71-hexagon)*28))[...,None],sat((.73-hexagon)*31))
    if tag in ('face','reverse','fixed','roof','doors'):
        roof=tag=='roof'
        door=tag=='doors'
        fixed=tag=='fixed'
        c0=top if roof else leaves if door else end if fixed else side
        # Unwrapped paint continues across every return. Modulate at the actual
        # welds and at local abrasions only. The folded steel provides the light.
        tone=temper*.74-32*np.exp(-edge*68)-19*np.exp(-edge*204)
        tone+=6*sat((v-.70)*3.2)-12*sat((.16-v)*6)
        if roof:tone+=n(23,104)*4+6*n(9,83)+3*streak
        c=rgb(c0,tone)
        if not roof:
            c=mix(c,rgb((81,51,28),coarse*7),sat((.133-v+coarse*.034)*4)*.46)
            c=mix(c,oxide+9,sat((streak+.54*coarse-1.46)*4)*(.035+.10*sat((.2-v)*6)))
        if not door:
            repeats=5 if fixed else (7 if roof and not red else 13)
            fold=np.abs((u*repeats)%1-.5)
            seam=np.minimum(abs(fold-.165),abs(fold-.32))
            rub=sat((.026-seam+.004*speck)*54)
            c+=((9+grit*3)*rub)[...,None]
        else:
            rub=sat((.08-abs(u-.5))*18)
            c-=sat((.058-abs(u-.5))*28)[...,None]*38
            for k in (.14,.36,.64,.86):
                c-=np.exp(-abs(u-k)*68)[...,None]*24
            for b in (.17,.696):
                c-=sat((.061-abs(v-b))*17)[...,None]*18
            c-=sat((.092-edge)*13)[...,None]*(21 if red else 12)
        if not roof:
            text=UNITS[unit][1]
            a,b,H,W=(.663,.86,.037,.299) if door else ((.535,.856,.054,.415) if fixed else (.597,.843,.072,.244))
            letter=stencil(text,a,b,H,W)+stencil('22G1',a+W*.76,b-H*1.35,H*.78,W*.25)
            if door:
                # Leave the central rod a clear bay between the owner code and serial.
                letter=stencil(text[:9],.662,b,H,.179)+stencil(text[9:],.894,b,H,.083)+stencil('22G1',.917,b-1.39*H,H*.79,.073)
            c=mix(c,rgb((213,200,167),temper),letter*sat(.946+.17*ice+.12*speck))
        wear=sat((.036-edge)*29)*.47+sat((.064-v)*20)*.45+rub*.21
        c=patina(c,wear,2.14 if blue else 2.45 if not door else 2.27)
        # Broken hairline scuffs and isolated oxide blooms with downward stains.
        for i in range(72 if w>1000 else 24):
            x0=rng.integers(2,w-2);y0=rng.integers(2,h-2)
            r=rng.uniform(6,31)
            sl=np.s_[max(y0-11,0):y0+11,max(x0-36,0):x0+36]
            d=abs(y[sl]-y0+(x[sl]-x0)*rng.uniform(-.27,.27)+speck[sl]*.27)
            s=sat((.88-d)*1.65)*sat((r-abs(x[sl]-x0))*.18)*sat(dust[sl]+.26)
            c[sl]=mix(c[sl],zinc[sl]+10,s*(.51 if blue else .25))
        for i in range((38 if blue else 11) if w>900 else 10):
            a=rng.integers(0,w);b=rng.integers(0,h)
            r=rng.uniform(1.1,6.6 if blue else 4.1)
            sl=np.s_[max(b-55,0):b+16,max(a-15,0):a+16]
            nudge=rng.uniform(-.775,.775)
            D=np.hypot(x[sl]-a+nudge*(y[sl]-b),(y[sl]-b)*rng.uniform(.40,1.31))
            t=sat((r+1.8*coarse[sl]+1.23*speck[sl]-D)*1.8)
            bleed=sat((1.9-abs(x[sl]-a+coarse[sl]))*.47)*sat((55+y[sl]-b)*.018)*(y[sl]<b)
            c[sl]=mix(c[sl],oxide[sl],bleed*.55)
            c[sl]=mix(c[sl],zinc[sl],sat(t*2)*.37)
            c[sl]=mix(c[sl],oxide[sl]-17,t)
        if door:
            # Hinge rubs and creases remain close to the working edges.
            c=patina(c,1.23*sat((.077-edge)*16)+.56*sat((.085-abs(u-.5))*12),2.21 if red else 2.70)
        return c
    if tag in ('rail','sill','post','jamb','brace','hinge','edge','plateau','casting','slot'):
        heavy=tag in ('jamb','hinge','casting','slot')
        near=sat((.123-edge)*10)
        shade=temper+7*n(40,3)-22*near+24*sat((.015-abs(edge-.043))*87)
        c=rgb(leaves if tag in ('brace','hinge') else frame,shade)
        if tag=='jamb':c+=np.float32((25,18,12) if red else (15,16,13) if blue else (13,7,5))
        if tag=='rail' and red:c+=np.float32((10,10,5))
        if tag=='brace':c+=18
        if tag=='hinge':
            a=abs(u-.30)
            c=mix(c,zinc-31+(30*np.cos(a*18))[...,None],sat((.101-a)*120))
            c=stud(c,.70,.52,.071,.094)
        if tag in ('casting','plateau'):
            # Rubbed lip around the actual cast bore.
            c+=9
            topHole=tag=='plateau'
            q=np.maximum(abs(u-.5)-(.19 if topHole else .037),0)
            d=np.hypot(q/(.14 if topHole else .20),(v-.5)/(.244 if topHole else .306))
            c=mix(c,zinc-19,sat((1.181-d+coarse*.051)*10))
            c=mix(c,oxide-8,sat((1.064-d+coarse*.031)*18))
            c=mix(c,rgb((15,15,16),speck*3),sat((.985-d)*17))
        c=patina(c,near*.69,1.62 if heavy and red else 2.02 if red else 1.97)
        if tag in ('jamb','hinge'):
            scuff=sat((.093-edge)*15)*sat((ice*.49+speck*.51-.595)*3)
            c=mix(c,zinc-28,scuff*(.91 if red else .49))
        if tag=='slot':
            d=np.hypot((u-.5)/.208,np.maximum(abs(v-.5)-.052,0)/.239)
            c=mix(c,zinc-22,sat((1.15-d)*17))
            c=mix(c,rgb((10,9,11),ice*2+np.maximum(0,.9-v)*11),sat((1-d)*28))
        return c
    if tag in ('seal','dark'):return rgb(((54,53,54) if red else (67,65,65) if blue else (62,61,60)) if tag=='seal' else (16,15,16),grit*2+ice*2+7*sat((.065-edge)*22))
    if tag=='plate':
        c=zinc-23
        c-=sat((.055-edge)*25)[...,None]*67
        grid=((x%44<3)|(y%18<3)|(y%18<9)&(grit>.52))&(edge>.11)
        c-=grid[...,None]*65
        for a in (.076,.924):
            for b in (.074,.926):c=stud(c,a,b,.045,.038)
        return patina(c,0,2.33)
    if tag in ('vent','fork'):
        c=rgb((10,13,17),speck*3+coarse*2)
        c=mix(c,rgb(frame,temper),sat((.081-edge)*85))
        c=mix(c,zinc-43,sat((.013-abs(edge-.044))*71))
        if tag=='vent':
            for b in (.198,.489,.781):
                c=mix(c,rgb(side,temper+19-abs(v-b)*264),sat((.07-abs(v-b))*68)*sat((.451-abs(u-.5))*57))
        return c
    if tag in ('rod','spine'):
        return patina(zinc+3+((n(156,3)*7-13*sat((.077-edge)*19)))[...,None],0,2.24)
    if tag in ('cam','pivot','lever','lock','zinc','clip','catch'):
        c=zinc-28+((np.exp(-abs(edge-.096)*54)*34-49*sat((.074-edge)*18)))[...,None]
        if tag in ('cam','lock'):
            c-=np.exp(-abs(abs(u-.5)-.232)*48)[...,None]*59
            c+=np.exp(-abs(u-.5)*6)[...,None]*29
            for a in (.131,.869):c=stud(c,a,.5,.084,.118)
        if tag=='pivot':c=stud(c,.44,.48,.196,.152)
        if tag=='clip':c+=((np.cos((u-.5)*6)*25-21*sat((.15-edge)*17)))[...,None]
        if tag=='catch':
            for b in (.17,.83):c=stud(c,.5,b,.18,.111)
        if tag=='lever':c-=49*sat((.227-abs(v-.5))*18)[...,None]*sat((.47-abs(u-.5))*48)[...,None]
        c-=sat((.057-edge)*24)[...,None]*35
        return patina(c,sat((.102-edge)*12)*.61,1.96 if red else 2.26)
    raise ValueError(tag)

for unit in sys.argv[1:]:
    atlas=Image.new('RGB',(SIZE,SIZE))
    for tag,(x,y,w,h) in CHART.items():
        pixels=np.clip(paint(unit,tag,w,h),0,255).astype('uint8')
        atlas.paste(Image.fromarray(pixels[::-1]),(x,SIZE-y-h))
    atlas.save(folder/f'{unit}.jpg',quality=93,subsampling=0,optimize=True)

