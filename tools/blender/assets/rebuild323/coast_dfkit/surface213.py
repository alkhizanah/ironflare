"""Lime, joinery and hardware for the 213 turnaround, authored at local metres.
Run with python3 before Blender. All image inputs are synthesized below.
"""
import numpy as np
from PIL import Image, ImageDraw
import paint as P
from plan import CHART, WORK
from layout213 import bays


def skin(side):
    x=(P.X-.5)*4.32
    z=P.Y*3.5
    n=P.noise
    # Hand-trowelled skim coat. Indirect light catches broken ridges in the lime.
    fleck=n(P.W)*.66+n(330)*.59
    coarse=n(7)*.8+n(19)*.68+n(44)*.6+n(123)*.39
    grit=n(285)*.45+n(125)*.4+n(54)*.28+fleck*.42
    ridges=np.abs(n(46)*.58+n(108)*.33+n(285)*.21+fleck*.17)
    trowel=np.clip((ridges-.47)*1.8,0,1)+coarse*.3
    emboss=11*(np.roll(trowel,1,0)-np.roll(trowel,-1,0)) + 5*(np.roll(trowel,1,1)-np.roll(trowel,-1,1))
    mineral=4*coarse+4*grit+3*fleck+emboss-14*(grit>1.45)-27*(grit>2.)
    shadow=20*np.exp(-z*5)+32*np.exp((z-3.5)*16)
    for k,c,b,w,h in bays(side):
        dx=abs(x-c)-w*.5-(.433 if k=='win' else .086)
        dz=abs(z-(b+h*.5-.022))-h*.5
        shadow+=38*np.exp(-21*np.hypot(np.maximum(dx,0),np.maximum(dz,0)))
        if k=='win':
            shadow+=28*np.exp(-18*abs(z-b+.085))*(abs(x-c)<.55)
            dx=abs(abs(x-c)-.46+grit*.013)
            shadow+=19*np.exp(-dx*23)*np.exp(-abs(z-b)*3.8)*(z<b)
    if side==3:
        shadow+=np.exp(-abs(x-1.68+grit*.01)*23)*np.exp(-abs(z-3.23)*2.7)*(z<3.25)*25
    p=P.texture((229,220,207),mineral-shadow)
    # A couple of localized repairs, continuing across the proud plinth.
    damage=np.full_like(x,-1)
    for cx,cz,r in [[(1.72,.115,.22)],[(-1.71,.063,.21)],[(-1.8,.164,.201)],
                     [(-1.68,.18,.221),(1.82,.085,.158)]][side]:
        u=x-cx;v=z-cz
        shape=np.hypot(u,v*1.54)
        damage=np.maximum(damage,r-shape+.02*coarse+.038*grit+.017*fleck)
    p=P.blend(p,P.texture((148,126,97),mineral*1.76),damage>.001)
    p=P.blend(p,P.texture((111,98,85),mineral),((damage>-.013)&(damage<.008))*.6)
    p=P.blend(p,P.texture((249,236,212),mineral),((damage>-.027)&(damage<-.013))*.72)
    # Short, forked hairline cracks die into the render around corner stress points.
    crack=Image.new('L',(P.W,P.H),0)
    ink=ImageDraw.Draw(crack)
    def fissure(x,y,a,m,w):
        path=[(x,y)]
        for j in range(m):
            a+=P.rng.uniform(-.61,.61)
            x+=3*np.cos(a);y+=3*np.sin(a)
            path.append((x,y))
            if m>18 and j==m//2:
                fissure(x,y,a+.85,11,1)
        ink.line(path,fill=int(P.rng.integers(49,109)),width=w)
    for a,b in [[(.56,.912),(.88,.19)],[(.72,.31)],[(.08,.77)],[(.23,.18),(.65,.766)]][side]:
        fissure(P.W*a,P.H*b,-.34,31,1)
    return P.blend(p,P.texture((111,89,70),mineral),np.asarray(crack)/255)


def joinery(role):
    x,y=P.X,P.Y
    n=P.noise
    if role=='vent':
        u=x*5;v=y*5
        d=np.hypot(u%1-.5,v%1-.5)
        return P.texture((197,179,149),n(P.W)*7-97*(d<.355)-54*(d<.275)+32*(d>.432))
    if role=='lamp':
        return P.texture((240,204,143),n(8)*4+n(P.W)*2-32*(abs(x-.5)>.41)-15*(y<.21))
    if role=='pane':
        # Inky interior with a blurred band of cloud, light linen to either side.
        v=P.texture((29,39,47),n(7,11)*4+n(21,29)*2+n(P.W)*2+9*y)
        band=np.exp(-((y-.652-.048*n(7,2))/.15)**2)
        return v+(band*(11+n(11,5)*5)+np.exp(-np.minimum(x,1-x)*20)*17)[:,:,None]
    if role=='panel':
        # Three inset panels on each leaf. Keep UV extents in sync with panel mouldings.
        edge=np.minimum(x,1-x)
        grain=n(P.W,13)*6+n(57,4)*5+n(P.W)*4+n(13,19)*3
        frame=1.-.48*np.exp(-abs(x-.5)*240)-.27*np.exp(-edge*67)
        wear=.22*np.exp(-y*5.)
        for low,high in [(.087,.279),(.336,.505),(.586,.944)]:
            d=np.minimum(np.minimum(y-low,high-y)*2.51,np.minimum(edge-.13,.439-edge))
            frame+=-.46*np.exp(-abs(d)*116)+.29*np.exp(-abs(d-.019)*150)-.17*(d>.025)+.14*(d>.059)-.21*np.exp(-abs(d-.05)*176)
            wear+=.32*np.exp(-abs(d)*63)
        grain+=6*np.exp(-y*5.)*n(42,22)
        blue=P.texture((47,88,123),grain)*frame[:,:,None]
        return P.blend(blue,P.texture((165,134,96),grain),
                       n(53,90)*.88+n(P.W)*.48+wear*2.1+.51*np.exp(-y*10)>2.4)
    data=P.trim(213,role)
    if role=='rail' or role=='leaf':
        data*=np.array((1.16,1.014,.945))
    return data


def bake():
    WORK.mkdir(exist_ok=True,parents=True)
    P.rng=np.random.default_rng(3789)
    P.field(768,768)
    a=np.empty((1536,1536,3),dtype='f')
    for side in range(4):
        x=(side%2)*768;y=(side//2)*768
        a[y:y+768,x:x+768]=skin(side)
    P.save(a,'wall213')
    albedo=np.full((1024,1024,3),185,dtype='f')
    for role,(a,b,w,h) in CHART.items():
        P.field(w,h)
        albedo[b:b+h,a:a+w]=joinery(role)
    P.save(albedo,'trim213')


if __name__=='__main__':
    bake()
