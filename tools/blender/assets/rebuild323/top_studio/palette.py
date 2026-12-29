"""Hand-authored daylight textures for the return terminal. One shared atlas per stack."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from swatches import PAL,W,H,ROWS

rng=np.random.default_rng(320039)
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
        return sky*[.58,.655,.65]*(1-.48*fog[...,None])+sat(dust-1.80)[...,None]*26
    if name=='snow':
        powder=246+7*wash+9*blot+9*spot+10*small+9*dust
        return rgb(powder,(2,4,17))
    if name=='concrete':
        a=126+14*wash+12*blot+10*spot+10*grit+19*small+27*dust
        a-=42*sat((.26-v)*5)+24*sat(grit-1.1)
        return rgb(a,(13,2,-6))
    if name=='rope':
        strand=(u*93+v*6)%1
        value=87+50*np.sin(strand*np.pi)+8*dust+6*grit-31*cut(strand-.025,18)
        return rgb(value,(-5,0,6))
    paint={'iron':(91,93,100),'zinc':(145,149,156),'blue':(108,212,252),
           'green':(70,91,78),'yellow':(255,194,17),'ramp':(120,120,126),'case':(93,102,105)}
    if name in paint:
        f=np.minimum(v,1-v)
        value=7*wash+6*blot+5*spot+8*grit+10*small+10*dust+4*noise(85,3)
        if name in ('iron','zinc','case','ramp','green'):
            value*=.43
            value+=3*noise(32,2)+2*noise(2)
        value+=21*cut(f-.056,38)-25*cut(f,32)
        salt=.38*spot+.29*grit+.31*small+.36*blot+.23*dust+.59*cut(f-.092,11)
        rust=sat((salt-1.13)*2.18)
        iron=rgb(value,paint[name])
        if name=='ramp':
            # Compressed ridges in a dull galvanized nonslip bed.
            lines=(np.sin(u*257+v*84)*np.sin(u*257-v*84))
            iron+=((11*lines+9*noise(3,24)+4*noise(16,2)))[...,None]
        if name in ('iron','zinc','case'): rust*=.19
        if name in ('green','ramp'): rust*=.59
        if name=='blue':
            iron-=cut(f-.037,32)[...,None]*23
        oxide=rgb(84+18*small+13*dust,(35,-5,-23))
        return mix(iron,oxide,rust)
    colors={'panel':(69,79,75),'light':(129,96,67),'beam':(85,64,51),'floor':(113,84,61)}
    board_count=ROWS[name]
    row=np.minimum(board_count-1,(v*board_count).astype(int))
    f=v*board_count-row
    t=h/board_count
    plank=rng.uniform(-8,8,(board_count,1)).astype(np.float32)[row,0]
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
    if name=='panel':wear=.52*wear+.48*(.78*noise(10,2)+.75*small+.5*spot+.31*wash+.28*old)+.23*cut(edge-.10,8)
    intensity=sat((wear-(1.37 if name=='panel' else 1.41))*1.7)
    val*=.60 if name=='panel' else .77
    paint=rgb(val,colors[name])
    paint=mix(paint,rgb(142+21*dust+21*small+16*wash,(26,2,-21)),intensity)
    paint+=((23*cut(f-.09,30)-26*cut(1-f,8)-24*cut(f,35)))[...,None]
    if name=='panel':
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
    paint-=(39*cut(edge,30))[...,None]
    return paint

canvas=Image.new('RGB',(W,H))
for name,(x,y,w,h) in PAL.items():
    px=np.clip(paint(name,w-10,h-10)[::-1],0,255).astype(np.uint8)
    canvas.paste(Image.fromarray(np.pad(px,((5,5),(5,5),(0,0)),mode='edge')),(x,y))
canvas.save(Path(sys.argv[1])/'top.jpg',quality=94,subsampling=1)
