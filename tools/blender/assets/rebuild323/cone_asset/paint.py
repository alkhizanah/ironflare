"""Orange co-polymer, embedded glass beads, grit, binder and scuffed rubber."""
import numpy as np
from PIL import Image

R=np.random.default_rng(51027)
def sat(x):return np.clip(x,0,1)
def mix(a,b,k):return a+(np.array(b)-a)*sat(k)[...,None]
def g(a):return np.exp(-a*a)

def paint(k,w,h):
    y,x=np.mgrid[:h,:w].astype('f')
    x=(x+.5)/w
    y=(y+.5)/h
    def noise(s,t=None):
        a=R.standard_normal((max(2,round(h/(t or s))),max(2,round(w/s))),dtype='f')
        return np.asarray(Image.fromarray(a).resize((w,h),Image.Resampling.BICUBIC))
    grit=noise(1)
    chip=noise(2.7)
    local=noise(8)
    irregular=noise(29)
    broad=noise(75)
    scatter=.62*grit+.51*chip+.57*local+.24*irregular
    speck=sat((scatter-1.35)*1.6)
    orm=np.zeros((h,w,3),dtype='f')
    orm[...,0]=255
    orm[...,1]=224
    if k=="body":
        z=.743-.689*y
        # The reflective tape has a single lap behind the cone. Since the
        # circumference tapers, all rings begin directly on this mould line.
        u=x*w
        v=y*h
        lap=np.minimum(u,w-u)
        part=g((abs(x-.25)-.004)/.0019)-g((x-.25)/.0011)
        variation=2.6*broad+2.8*irregular+2*local+3.1*grit+11*part
        shell=np.array([236,71,2])+variation[...,None]
        body_dirt=sat((.183-z+.017*irregular+.019*chip+.012*grit)/.153)
        shell=mix(shell,[113,78,50],.84*body_dirt**1.43)
        shell=mix(shell,[61,42,27],sat((scatter-1.62+body_dirt*.79)*1.8)*(.22+body_dirt))
        shell=mix(shell,[184,138,94],speck*body_dirt*.86)
        shell*=1-.21*g((z-.055)/.0057)[...,None]
        # Polymer burnishes in narrow groups of directional abrasion marks.
        scratches=np.zeros_like(x)
        for i in range(87):
            x0=R.uniform(.018,.982)
            y0=R.uniform(.02,.94)
            angle=R.uniform(-1.12,1.12)
            a=(x-x0)*w
            b=(y-y0)*h
            s=a*np.cos(angle)+b*np.sin(angle)
            d=a*np.sin(angle)-b*np.cos(angle)
            line=g((d+.003*s*s+.39*chip)/R.uniform(.37,1.37))*g(s/R.uniform(4,28))
            scratches=np.maximum(line*sat(.57+chip+.65*grit),scratches)
        shell=mix(shell,[254,199,157],.73*scratches+.35*sat((scatter-2.1)*1.6))
        # Cells alternate their return angle, producing vertical glints in
        # the glass-bead sleeve without a painted cast shadow.
        bead=(1+np.cos(u*.72+np.cos(v*.662)*1.9))*.5
        micro=9*np.sin(x*18*np.pi+local*.072)+6*np.cos(x*34*np.pi)
        spark=42*bead+23*grit+12*chip+5*irregular+2*broad+micro
        tape=np.array([211,206,201])+spark[...,None]
        tape=mix(tape,[134,93,69],sat((scatter-2.17)*1.3))
        tape+=(-81*g(lap/1.8)+22*g((u-1.83)/1.1)-18*g((u-18)/1.34))[...,None]
        dist=np.minimum(z-.290,.495-z)
        tape+=(-64*g(dist/.00165)+27*g((dist-.002)/.0011))[...,None]
        sleeve=sat(.5+dist*2500)
        color=mix(shell,tape,sleeve)
        # Red holds unoccluded white. Green is roughness and blue metalness.
        orm[...,1]=(1-sleeve)*(128+9*irregular+9*chip+8*grit+36*body_dirt)+sleeve*(68+16*chip+17*grit)
        orm[...,2]=sleeve*43
    elif k=="lip":
        color=np.array([241,77,8])+(6*chip+7*grit-9*speck)[...,None]
        orm[...,1]=108+5*grit
    elif k=="lining":
        color=np.array([22,11,10])+(50*y**4+5*chip+4*grit)[...,None]
        orm[...,1]=174
    else:
        value=42+4*broad+5*irregular+6*local+8*chip+16*grit
        if k=="top":
            r=np.hypot(x-.5,y-.5)*.318
            edge=g((r-.129)/.009)
            value+=10+8*edge-23*g((r-.125)/.006)
        elif k=="toe":
            edge=g((y+.22*local)/.31)
            value+=11*edge-9*g((y-.99)/.12)
        elif k=="bevel":
            edge=g((y-.59)/.44)
            value+=6+25*edge
        else:edge=0
        color=np.array([2,0,-1])+value[...,None]
        dust=sat(1.5*(scatter-1.17+.43*edge))
        color=mix(color,[155,139,120],dust)
        color=mix(color,[17,12,10],sat((chip+.39*grit-1.49)*2))
        if k=="top":
            color=mix(color,[9,6,5],sat((.118-r)*320))
    return [np.uint8(np.clip(a,0,255)) for a in (color,orm)]

def generate(directory):
    charts={}
    slices={"body":(0,0,1024,992),"top":(0,992,420,420),"sole":(420,992,184,184),
            "lip":(604,992,420,73),"lining":(604,1065,420,111),
            "bevel":(420,1176,604,116),"toe":(420,1292,604,120)}
    maps=[Image.new("RGB",(1024,1412)) for _ in range(2)]
    for name,(x,y,w,h) in slices.items():
        charts[name]=(x+5,y+5,w-10,h-10)
        for canvas,d in zip(maps,paint(name,w-10,h-10)):
            canvas.paste(Image.fromarray(np.pad(d,((5,5),(5,5),(0,0)),mode="edge")),(x,y))
    maps[0].save(directory/"051.jpg",quality=94,subsampling=0)
    maps[1].resize((512,706),Image.Resampling.BOX).save(directory/"051-mr.png")
    return charts
