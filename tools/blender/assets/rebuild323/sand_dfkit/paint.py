"""Nonrepeating granular surface. Multiple grades of angular rock chips with contact shadows."""
from pigment import noise,sat,rgb,mix,bell
import pigment as p
import numpy as np

def draw(k):
    if k=='pebble':
        return rgb((135,115,95),.86+.15*p.grain+.088*noise(13,16)+.24*p.y)
    x=p.x*3.46-1.73
    y=p.y*3.34-1.675
    grain=p.grain
    fill=.157*noise(98,99)+.093*noise(32,35)+.051*noise(7,8)+.13*noise(265,270)
    s=.92+fill+.274*grain+.205*noise(521,515)
    out=rgb((109,84,64),s)
    grit=noise(423,409)+.57*grain
    out=mix(out,(218,188,150),.78*sat((grit-1.17)*2))
    out=mix(out,(42,31,23),.76*sat((-grit-1.01)*1.7))
    # A mixture of chip sizes, seeded on offset jitter grids. Include a shadow
    # on the lower edge of each chip and an occluded collar in the fill.
    for n,density in ((162,.61),(86,.48),(51,.21),(36,.073)):
        a=p.x*n;b=p.y*n
        i=np.minimum(a.astype(int),n-1);j=np.minimum(b.astype(int),n-1)
        def rnd():return p.rng.random((n,n),dtype='f')[j,i]
        dx=a-i-.30-.4*rnd();dy=b-j-.30-.40*rnd()
        w=.092+.19*rnd();h=w*(.57+.46*rnd())
        dx+=dy*(rnd()-.5)*.75
        X=dx/w;Y=dy/h
        q=np.hypot(X,Y)+.079*grain
        sel=(rnd()<density)
        out*=1-(sel*(.58*bell(np.hypot(X-.26,Y+.53)/1.18)+.21*bell((q-1.0)/.25)))[...,None]
        v=.64+.59*rnd()-.43*X+.32*Y+.084*grain
        stone=mix(rgb((148,119,92),v),rgb((136,129,119),v),rnd()*.79)
        out=mix(out,stone,sel*sat((1.05-q)*5))
    # Damp exposed sand inside the shovel scoop has smaller grains and fewer inclusions.
    a=(x-.623+.107*(y+.59))/.269
    b=(y+.54)/.287
    d=np.hypot(a,b)+.031*noise(115,102)
    cut=sat((1.07-d)*6)
    s=.992+fill*.63+grain*.214+.117*grit-.19*sat((b+.2)*1.7)
    out=mix(out,rgb((118,86,61),s),cut*.74)
    return out*(1+.158*sat((x-.55)*2)+.079*sat((y-.32)*1.65))[...,None]
p.bake(draw)
