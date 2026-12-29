"""Per-elevation limewash, joinery and ironwork. No reference image input."""
from layout import TMP
import numpy as np
import paint as p
from paint import c, sat, rgb, blend, noise
from PIL import Image, ImageDraw

from dimensions213 import OPENINGS
def stucco(side):
    x=(p.x-.5)*4.28
    z=p.y*3.425
    edge=2.14-abs(x)
    chisel=noise(45,52)+noise(100,85)*.59+noise(350,390)*.38
    coarse=noise(12,14)
    grain=noise(p.W,p.H)
    # Overlapping passes of the plaster float leave quieter, flatter fields.
    # Use the same seeded mineral layers as the original four elevations.
    trowel=noise(22,26)
    height=.54*coarse+.74*trowel+.86*chisel+.055*grain
    height=.83*np.tanh(height*1.84)+.49*np.tanh(3.1*(chisel+.29*trowel-.22))
    v,u=np.gradient(height)
    angle=coarse*.87+.41*trowel+.59*side
    ridge=52*(v*np.cos(angle)-u*np.sin(angle))
    pits=sat((-grain-.39*chisel-2.04)*1.6)
    mineral=ridge+grain*7.4+coarse*7+chisel*7+trowel*4-26*pits
    # Apply illumination proportionally so the troughs have the same mineral
    # colour as the crests. Limit clipping of just the warm channel.
    base=(250,218,198) if side!=3 else (224,194,171)
    face=c(base)*(1+np.clip(mineral,-61,44)/218)[...,None]
    joint=sat((.017-np.abs(z-.208))*84)
    face-=(joint*19+np.exp(-np.abs(z-.217)*42)*8)[...,None]
    fade=np.exp(-z*3.1)
    face-=c((14,23,40))*fade[...,None]
    # Retain a few chipped edges on the damp corner and the foot course.
    cx=[1.78,1.64,-1.77,-1.73][side]
    d=((x-cx)/.25)**2+((z-.106-(x-cx)*.26)/.157)**2
    if side==3:
        d=np.minimum(d,((x-1.975)/.19)**2+((z-.05)/.16)**2)
    d+=.51*chisel+.3*noise(23,52)+.19*grain
    blend(face,rgb((163,136,101),grain*11+chisel*6+coarse*5),sat((1-d)*5))
    face-=sat((.26-abs(d-1.06))*4.9)[...,None]*25
    shade=1-.31*np.exp((z-3.425)*13)-.075*np.exp(-edge*18)
    if side in (0,2):
        # Small areas of shelter at the wall lantern and vent. The wall
        # remains bright elsewhere, even on the unlit side of the building.
        lamp=-.114 if side==0 else .145
        shade-=.30*np.exp(-((x-lamp)/.139)**2-((z-2.21)/.253)**2)
        shade-=.16*np.exp(-((x-lamp)/.079)**2-((z-2.29)/.148)**2)
        vent=.017 if side==0 else .079
        shade-=.17*np.exp(-np.maximum(0,np.maximum(abs(x-vent)-.098,abs(z-2.99)-.11))*34)
    runoff=noise(178,6)+chisel*.24
    if side==3:
        mask=np.exp(-abs(x-1.73+.012*chisel)*12)*np.exp(-abs(z-3.14)*2.5)
        face-=c((29,35,46))*(mask*sat(.72+runoff*.3))[...,None]
    for kind,a,v,w,b in OPENINGS[side]:
        dx=abs(x-a)-w/2
        dz=abs(z-v-b/2)-b/2
        shade-=.17*np.exp(-abs(np.maximum(dx,dz))*23)
        if kind=='window':
            sh=np.maximum(abs(dx-.25)-.198,dz)
            shade-=.29*np.exp(-np.maximum(0,sh)*12)
            streak=np.exp(-abs(dx-.04)*17)*np.exp(-abs(z-v)*2.9)*(z<v)*sat(.59+.21*runoff)
            face-=c([29,32,40])*streak[...,None]
        else:
            shade-=.22*np.exp(-abs(dx-.1)*21)*sat(-dz*15)
        shade-=.23*np.exp(-abs(z-v+.09)*16)*np.exp(-np.maximum(0,dx-.08)*19)
        shade-=.32*np.exp(-abs(z-v-b-.11)*24)*np.exp(-np.maximum(0,dx-.11)*19)
    return face*shade[...,None]

def vent():
    x,y=p.x,p.y
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    u,v=(x*5%1)-.5,(y*5%1)-.5
    d=np.sqrt(u*u+v*v)
    surface=rgb((196,177,151),p.trowel()*.82)
    blend(surface,(77,61,48),sat((.35-d)*13))
    blend(surface,(35,30,27),sat((.285-d)*18))
    surface+=((d>.32)*(d<.4)*v)[...,None]*74
    return surface*(.67+.33*sat(edge*18))[...,None]
def glass():
    # A single reflection across all four panes. Slightly bowed horizon
    # and a cloud break give depth without whitening the entire window.
    x,y=p.x,p.y
    clouds=noise(6,7)+noise(20,22)*.39+noise(63,47)*.12
    behind=noise(6,3)
    ripple=noise(28,5)*.009
    reflection=rgb((66,67,68),noise(4,7)*6+noise(48,15)*1.7)
    horizon=.38+.044*np.cos(4*x)+behind*.042+ripple
    sky=sat((y-horizon)*7)
    blend(reflection,rgb((79,81,82),clouds*5.1),sky*.92)
    edgecloud=.595+.064*np.sin(8*x+.42)+clouds*.031+.022*np.sin(31*x)
    glow=sat((y-edgecloud)*31)*sat((edgecloud+.18-y)*6)*sat((x-.12)*1.7)
    glow+=.34*sat((y-.31-.021*clouds)*37)*sat((.41+.02*clouds-y)*22)
    blend(reflection,(141,150,158),glow*.26)
    blend(reflection,(165,143,111),sat((.029-abs(x-.217))*41)*.12*sat((.73-y)*9))
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    return reflection*(.64+.36*sat((edge-.035)*10))[...,None]
def lantern_glass(tile):
    # Pale hand-blown glass with a dark reflected stile, a narrow cool
    # environmental highlight and a softer glimpse of the unlit flame cup.
    x,y=p.x,p.y
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    grad=.88+.12*np.cos(6*(x-.46))+.157*y-.29*np.exp(-edge*20)
    out=c((177,145,103))*grad[...,None]+(tile[:,:,:1]-240)*.12
    blend(out,(84,68,50),.36*sat((.127-abs(x-.54))*35)*sat((.33-y)*12))
    blend(out,(201,177,142),sat((.24-abs(x-.52))*11)*sat((y-.2)*7)*.37)
    for bar in (.25,.75):
        blend(out,(39,33,24),sat((.064-abs(x-bar))*42))
    blend(out,(244,245,235),.72*sat((.044-abs(x-.319-.032*y))*47))
    blend(out,(141,151,152),.18*sat((y-.74+.09*x)*8))
    return out

def painted(tag):
    x,y=p.x,p.y
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    grain=noise(116,4)+noise(200,13)*.75+noise(40,9)*.49
    scratch=noise(142,57)
    if tag=='slat':grain=grain.T
    shades={'panel':(67,94,118),'door':(68,95,118),'stile':(76,103,125),
            'paint':(58,78,91),'slat':(85,107,124)}
    out=rgb(shades[tag],grain*4.7+noise(12,6)*3.4+scratch*4.6)
    # Pale primer showing under rubbed-through paint.
    loss=.023-edge+.009*grain+.009*scratch
    blend(out,(184,149,107),sat(loss*38)*.64+sat(grain+scratch*.57-3.1)*.32)
    if tag=='slat':out*=(1.04+.28*np.exp(-y*12)-.50*y**2-.17*np.exp(-edge*38))[...,None]
    if tag=='door':
        # Under the lintel and against the rebated jamb, not across panels.
        out*=(1-.21*np.exp(-edge*23)-.19*np.exp((y-1)*6))[...,None]
        joinery=np.minimum(abs(x-.5),np.minimum(abs(x-.138),abs(x-.862)))
        out-=sat((.007-joinery)*170)[...,None]*23
        out*=(1-.19*np.exp(-y*8)-.29*np.exp((y-1)*12))[...,None]
        blend(out,(170,140,103),sat((.051-y+.014*grain+.022*scratch)*20)*sat(scratch-.53)*.66)
    if tag=='panel':
        out*=(.52+.48*sat(edge*15))[...,None]
        out+=((y<.5)*sat((.024-abs(edge-.079))*43))[...,None]*17
    return out

def bake():
    TMP.mkdir(parents=True,exist_ok=True)
    p.rng=np.random.default_rng(31650)
    atlas=Image.new('RGB',(2048,1024))
    def paste(a,u,v):
        atlas.paste(Image.fromarray(np.clip(a,0,255).astype('uint8')),(u,v))
    p.set_grid(512,512)
    for i in range(4):
        paste(stucco(i),512*(i%2),512*(i//2))
    # The first fourteen swatches and the plaster detail occupy a 4x4 block.
    p.set_grid(256,256)
    for i,tag in enumerate(('lime','trim','recess','sandstone','paint','stile','slat','door',
                            'iron','gold','glass','lamp','roof','hinge','panel','vent')):
        if tag=='vent':tile=vent()
        elif tag=='glass':tile=glass()
        elif tag in ('paint','stile','door','panel','slat'):tile=painted(tag)
        else:
            tile=p.surface(213,tag)
            if tag=='lamp':tile=lantern_glass(tile)
            if tag in ('sandstone','trim','lime'):
                base={'sandstone':(217,191,164),'trim':(240,211,184),'lime':(229,207,183)}[tag]
                tile=rgb(base,(tile[:,:,1]-tile[:,:,1].mean())*2.67)
                if tag=='sandstone':
                    # Exposed stone is lighter along the tool-cut edge.
                    tile+=c((6,7,6))+15*sat((.055-np.minimum(p.x,p.y))*21)[...,None]

            if tag=='recess':tile-=c((34,35,36))
            if tag=='lime':
                damage=(p.x-.94)**2/.022+(p.y-.78)**2/.037+noise(18,16)*.32+noise(90,84)*.2
                blend(tile,rgb((169,142,106),p.trowel()),sat((1-damage)*6)*.81)
        paste(tile,1024+256*(i%4),256*(i//4))
    # Hairline shrinkage cracks over the high dry areas, interrupted by old repairs.
    rng=p.rng
    draw=ImageDraw.Draw(atlas,'RGBA')
    def crack(u,v,length):
        for _ in range(length):
            x,y=u+rng.uniform(2,5),v+rng.uniform(-1.9,3)
            draw.line([(u,v),(x,y)],fill=(103,80,61,int(rng.uniform(95,187))))
            draw.line([(u,v+1),(x,y+1)],fill=(255,250,238,94))
            u,v=x,y
    for x,y,n in [(287,43,23),(318,48,8),(74,89,8),(742,58,15),(100,581,17),(607,622,11),(1027,39,15),(1048,45,8)]:
        crack(x,y,n)
    atlas.save(TMP/'whitewash213.jpg',quality=94,subsampling=0)
if __name__=='__main__':bake()
