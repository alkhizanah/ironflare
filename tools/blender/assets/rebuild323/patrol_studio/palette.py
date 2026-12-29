"""Hand-authored daylight textures for the timber hut. One shared atlas per stack."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from swatches import PAL,W,H

rng=np.random.default_rng(320025)
def sat(x): return np.clip(x,0,1)
def cut(x,k): return np.exp(-abs(x)*k)
def mix(a,b,w): return a+(b-a)*w[...,None]
def rgb(v,tint): return v[...,None]+np.array(tint,dtype=np.float32)

def paint(name,w,h):
    y,x=np.mgrid[:h,:w].astype(np.float32)
    u=(x+.5)/w
    v=(y+.5)/h
    def noise(s,t=None):
        a=rng.standard_normal((max(2,round(h/(t or s))),max(2,round(w/s))),dtype=np.float32)
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    dust=noise(1)
    small=noise(2.2)
    grit=noise(4.8)
    spot=noise(11)
    blot=noise(32)
    wash=noise(99)
    if name=='glass':
        # The skyline cuts through the reflected sky. Several shadowed layers
        # give the muntins a sense of depth even when reduced to a few pixels.
        sky=rgb(68+v*20+6*wash+2*blot+1.9*dust,(-11,-1,13))
        sky+=sat(.7*wash+.31*blot-.62)[...,None]*[14,13,12]
        for layer,top in enumerate(((.516,.53,.469,.488,.423,.478,.612,.525,.498,.419,.481,.53,.517),
                                    (.431,.39,.352,.29,.237,.31,.242,.28,.336,.29,.348,.436,.504))):
            ridge=np.interp(u,np.linspace(0,1,len(top)),top)+.004*spot+.003*grit+.002*dust
            depth=ridge-v
            rock=rgb(79-14*layer+4*blot+4*grit+3*small,(-6,0,7))
            exposed=sat(.96+blot*.19+spot*.2+.05*small-depth*13+.43*np.sin(u*112+47*v))
            rock+=exposed[...,None]*(48-34*layer)
            sky=mix(sky,rock,sat(depth*390))
        # Irregular spruce silhouettes beneath the snow line.
        thicket=Image.new('L',(w,h))
        draw=ImageDraw.Draw(thicket)
        for _ in range(98):
            root=rng.integers(w)
            height=rng.uniform(.081,.239)+.047*np.sin(9*root/w)
            z=int(h*height)
            draw.line((root,z,root,0),fill=172,width=2)
            for j in range(22):
                t=(j+1)/23
                r=t*height*w*.18*rng.uniform(.66,1.33)
                side=1 if j%2 else -1
                b=z-int(t*h*height)
                draw.polygon(((root,b+7),(root+side*r,b-2-r*.4),(root,b-5)),fill=171)
        sky=mix(sky,rgb(49+4*small+3*blot,(-4,1,6)),np.array(thicket.filter(ImageFilter.GaussianBlur(.68)))/255.)
        fog=sat((.057-np.minimum(np.minimum(u,v),np.minimum(1-u,1-v))+.006*grit)*19)
        return sky*(1-.48*fog[...,None])+sat(dust-1.80)[...,None]*26
    if name in ('snow','ice'):
        v0=237+7*wash+10*blot+10*spot+16*small+13*dust
        if name=='ice':
            v0=155+18*noise(8,132)+.19*v0
        return rgb(v0,(-4,-1,12))
    if name=='end':
        r=np.hypot(u-.41,v-.53)+.007*spot+.003*small
        d=((r*13.25+.167*blot+.5)%1)-.5
        return rgb(156+10*small+14*dust+9*spot-51*cut(d,11)-34*sat((r-.41)*6),(40,-5,-60))
    if name in ('shutter','metal'):
        metal=name=='metal'
        value=(71 if metal else 121)+8*noise(127,5)+7*small+5*dust+8*wash
        value+=33*cut(v-.09,25)-43*cut(v-.93,15)
        rust=sat(.49*spot+.23*grit+.16*dust-.86)
        return rgb(value,(3,4,8))+rust[...,None]*[30,-20,-54]
    # Courses have worn bottom lips, pressure marks around cut nails and
    # interrupted vertical staining. The streaks follow the actual wood grain.
    colors={'wall':(60,72,63),'green':(52,62,54),'door':(51,62,56),
            'trim':(57,66,54),'red':(196,85,75),'brown':(68,56,46),
            'dark':(28,22,17),'frame':(77,65,51),'step':(92,69,50)}
    board_count={'wall':17,'door':3,'green':3,'brown':3,'step':3}.get(name,1)
    row=np.minimum(board_count-1,(v*board_count).astype(int))
    f=v*board_count-row
    t=h/board_count
    plank=rng.uniform(-6,6,(board_count,1)).astype(np.float32)[row,0]
    run=noise(73,5)
    fiber=noise(45,1.55)
    old=noise(41,8)
    offset=f+.026*noise(147,22)+.011*run+.007*small
    knots=np.zeros_like(x)
    for r in range(board_count):
        for j in range(2 if w>600 else 1):
            cx=rng.uniform(.03,.965)
            cy=rng.uniform(.17,.83)
            rad=rng.uniform(.039,.136)
            x0,x1=max(0,int(w*cx-9*t*rad)),min(w,int(w*cx+9*t*rad))
            y0,y1=round(r*t),round((r+1)*t)
            box=np.s_[y0:y1,x0:x1]
            dx=(x[box]-w*cx)/(t*rad*1.61)
            dy=(f[box]-cy)/rad
            rr=np.hypot(dx,dy)+.106*grit[box]
            knots[box]+=14*cut(rr-1.42,5)-34*cut(rr-.96,6)-26*cut(rr,2)
            offset[box]-=.71*dy*rad*np.exp(-rr*.87)
    veins=np.sin(offset*63+1.4*old+1.6*wash)
    scratch=11*fiber+6*dust+5*run+4*veins+4*old
    if name=='red':
        scratch*=.88
        knots*=.63
    val=plank+scratch+3*blot+3*wash+knots
    # Dry edge wear along exposed ridges. Broad intact fields keep the deep green.
    wear=(.58*noise(55,2.31)+.38*fiber+.23*grit+.19*small+.38*wash+.32*old)
    edge=np.minimum(f,1-f)
    wear+=.57*cut(edge-.096,11)
    intensity=sat((wear-(1.17 if name=='wall' else 1.48))*1.81)
    if name=='red':
        intensity*=.53
    paint=rgb(val,colors[name])
    paint=mix(paint,rgb(129+21*dust+21*small+16*wash,(15,2,-13)),intensity)
    paint+=((23*cut(f-.09,30)-26*cut(1-f,8)-24*cut(f,35)))[...,None]
    if name=='wall':
        # Preserve a narrow shadow just under each raised, frost-whitened lip.
        paint-=(20*cut(1-f,24)+8*cut(.98-f,19))[...,None]
        # Small faded pinheads, in staggered columns at the framing centers.
        for r in range(board_count):
            for column in range(7):
                cx=int((.064+column*.145+rng.uniform(-.005,.005))*w)
                cy=int((r+rng.uniform(.19,.32))*t)
                paint[cy-2:cy+3,cx-2:cx+3]*=.62
                paint[cy-1:cy+2,cx-1:cx+2]=[115,88,64]
                paint[cy+1,cx]=[170,159,120]
    if name=='step':
        # Sparse packed granules survive on both ends of the swept tread.
        snow=sat((.058-np.minimum(u,1-u)+.025*spot+.017*dust+.026*blot)*62)
        paint-=(36*cut(f-.02,21)+21*cut(f-.98,17))[...,None]
        paint=mix(paint,rgb(207+11*dust+12*grit,(-5,1,12)),snow)
    return paint

canvas=Image.new('RGB',(W,H))
for name,(x,y,w,h) in PAL.items():
    px=np.clip(paint(name,w-12,h-12)[::-1],0,255).astype(np.uint8)
    canvas.paste(Image.fromarray(np.pad(px,((6,6),(6,6),(0,0)),mode='edge')),(x,y))
canvas.save(Path(sys.argv[1])/'patrol.jpg',quality=94,subsampling=1)
