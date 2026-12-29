"""Hand-authored daylight textures for the larch refuge. One shared atlas per stack."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from swatches import PAL,W,H,ROWS

rng=np.random.default_rng(320031)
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
        sky=rgb(80+v*24+6*wash+2*blot+1.9*dust,(-22,-1,28))
        sky+=sat(.7*wash+.31*blot-.62)[...,None]*[14,13,12]
        for layer,top in enumerate(((.516,.53,.469,.488,.423,.478,.612,.525,.498,.419,.481,.53,.517),
                                    (.431,.39,.352,.29,.237,.31,.242,.28,.336,.29,.348,.436,.504))):
            ridge=np.interp(u,np.linspace(0,1,len(top)),top)+.004*spot+.003*grit+.002*dust
            depth=ridge-v
            rock=rgb(88-14*layer+4*blot+4*grit+3*small,(-18,0,26))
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
        sky=mix(sky,rgb(62+4*small+3*blot,(-14,1,23)),np.array(thicket.filter(ImageFilter.GaussianBlur(.68)))/255.)
        fog=sat((.057-np.minimum(np.minimum(u,v),np.minimum(1-u,1-v))+.006*grit)*19)
        return sky*(1-.48*fog[...,None])+sat(dust-1.80)[...,None]*26
    if name=='snow':
        powder=244+9*wash+11*blot+12*spot+12*small+11*dust
        return rgb(powder,(-6,-1,13))
    if name=='rock':
        # Individual chips and fissures cut across streaks of quartz and feldspar.
        r=10*wash+16*blot+11*spot+13*grit+21*small+25*dust
        stripe=np.sin(49*v+29*u+2*blot+.57*spot+.06*dust)
        r+=22*sat((stripe-.65)*4)
        relief=(.61*grit+.44*small+.28*spot+.12*blot)
        r+=27*(relief-np.roll(relief,(2,2),axis=(0,1)))
        for k in range(11):
            sign=rng.choice((-1.,1.))
            path=(u-rng.random()+sign*v*rng.uniform(.12,.47)+.009*spot+.024*blot)
            r-=57*cut(path,320)*sat(.67+wash)
            r+=26*cut(path-.004,210)*sat(.67+wash)
        # Four by four dressed blocks. Ragged tooling raises a frost-white edge around each face.
        a=np.abs((u*4)%1-.5)
        b=np.abs((v*4)%1-.5)
        edge=np.minimum((.5-a)*1.7,.5-b)+.017*spot+.009*grit
        r+=22*cut(edge-.085,32)-77*sat((.076-edge)*12)-19*cut(edge,9)
        return rgb(104+r*.87,(13,1,-6))+wash[...,None]*[5,1,-3]
    if name=='end':
        r=np.hypot(u-.47,v-.53)+.006*spot+.003*small
        d=((r*18.25+.167*blot+.5)%1)-.5
        angle=np.arctan2(v-.53,u-.47)
        cracks=cut(np.sin(3*angle+grit*.04+blot*.07),28)*sat(r*4-spot*.35)
        return rgb(154+10*small+14*dust+9*spot-46*cut(d,11)-95*cracks-38*sat((r-.42)*8),(49,-3,-46))
    if name in ('iron','zinc'):
        value=(60 if name=='iron' else 101)+8*noise(81,6)+9*small+8*dust+11*wash
        value+=11*cut(v-.09,56)-24*cut(v-.93,15)
        rust=sat(.52*spot+.23*grit+.16*dust-.77)
        return rgb(value,(4,-4,-7))+rust[...,None]*[25,-7,-19]
    colors={'pine':(137,102,82),'board':(100,80,70),'beam':(73,58,51),'light':(146,112,84)}
    board_count=ROWS[name]
    row=np.minimum(board_count-1,(v*board_count).astype(int))
    f=v*board_count-row
    t=h/board_count
    plank=rng.uniform(-12,12,(board_count,1)).astype(np.float32)[row,0]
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
    scratch=13*fiber+11*dust+7*run+6*veins+6*old
    val=plank+scratch+5*blot+6*wash+knots
    # Dry edge wear along exposed ridges. Broad intact fields keep the deep green.
    wear=(.58*noise(55,2.31)+.38*fiber+.23*grit+.19*small+.38*wash+.32*old)
    edge=np.minimum(f,1-f)
    wear+=.57*cut(edge-.096,11)
    intensity=sat((wear-(1.54 if name=='board' else 1.41))*1.7)
    paint=rgb(val,colors[name])
    paint=mix(paint,rgb(149+21*dust+21*small+16*wash,(24,3,-20)),intensity)
    paint+=((23*cut(f-.09,30)-26*cut(1-f,8)-24*cut(f,35)))[...,None]
    if name=='board':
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
    # Drying checks follow the grain, interrupted by knots and bleached edges.
    checks=np.abs(np.sin(14*offset+.39*wash+.06*spot))
    paint-=(69*cut(checks,9)*sat(noise(131,13)+.36))[...,None]
    paint-=(65*cut(edge,30))[...,None]
    return paint

canvas=Image.new('RGB',(W,H))
for name,(x,y,w,h) in PAL.items():
    px=np.clip(paint(name,w-10,h-10)[::-1],0,255).astype(np.uint8)
    canvas.paste(Image.fromarray(np.pad(px,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
canvas.save(Path(sys.argv[1])/'refuge.jpg',quality=94,subsampling=1)
