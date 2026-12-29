"""Procedural chestnut, forged fasteners, snow and glazing for the lookout."""
from pathlib import Path
import numpy as np
from PIL import Image

D=Path('/home/siduck/ssd/tmp/lookout_mif')
D.mkdir(exist_ok=True)
R=np.random.default_rng(7233)
u=R.uniform

def paper(w,h=None):
    global x,y,W,H
    W,H=w,h or w
    y,x=np.mgrid[0:H,0:W].astype('f')
    x/=W
    y/=H

def n(w,h=None):
    a=R.normal(size=(h or w,w)).astype('f')
    return np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC))

def exp(a):
    return np.exp(-a*a)

def shade(c,f):
    return np.float32(c)*f[:,:,None]

def mix(a,b,f):
    return a+(np.float32(b)-a)*np.clip(f,0,1)[:,:,None]

def write(k,a):
    Image.fromarray(np.uint8(np.clip(a,0,255))).save(D/(k+'.jpg'),quality=94,subsampling=0)

def timber(w,h):
    paper(w,h)
    t=x+.004*n(9,4)+.0018*n(38,9)+.0006*n(71,32)
    spots=0
    for i in range(24):
        a=(x-u(.035,.965))/u(.005,.021)
        b=(y-u(.045,.955))/u(.003,.012)
        r=np.hypot(a,b)
        t+=.012*a*exp(r/2.8)
        spots+=exp(r/1.6)*(.32+.24*np.sin(15*r))+.45*exp(r/.6)
    f=1+.082*np.cos(t*904+1.84*n(13,8))+.158*n(144,7)+.099*n(39,6)+.082*n(272,42)+.063*n(W,H)
    f-=spots
    f-=.4*np.clip(n(316,16)+.46*n(127,7)+.3*n(188,81)-1.53,0,1)
    f+=.11*np.clip(n(132,27)+n(W,H)-.95,0,1)
    base=mix(shade((123,80,52),f),shade((156,139,122),f),.27+.31*n(25,7)+.18*n(158,13)+.071*n(W,H))
    # Soft repeat across the ends of the lengthwise fibre map.
    l=H//17
    base[:l]=mix(base[:l],base[-l:],(1-y[:l]*H/l)**2)
    return base

def wood():
    base=timber(512,1024)
    write('Post',base*np.float32([.962,.951,.941]))
    write('Fascia',base*np.float32([.85,.914,1.008]))
    write('Braces',base*np.float32([.797,.785,.807]))
    write('Trim',base*np.float32([.919,.994,.978]))
    write('Beam',base*np.float32([.77,.77,.79]))
    base=timber(768,768)
    t=x*16+.016*n(36,11)+.008*n(138,91)
    r=t%1
    board=u(.75,1.19,16)[(x*16).astype(int)]
    board*=1-.78*exp(r/.045)-.40*exp((1-r)/.054)+.32*exp((r-.085)/.046)
    for a in [.045,.55,.93]:
        s=np.hypot((np.minimum(r,1-r)-.204)/.069,(y-a+.002*n(8,12))/.0047)
        board*=1-.68*exp(s/.89)+.24*exp((s-1.2)/.34)
    board*=1-.43*exp(y/.104)-.22*exp((y-.996)/.075)-.17*exp((y-.62)/.035)
    grey=base.mean(2,keepdims=True)
    boards=(base*.61+grey*.39)*board[:,:,None]
    write('Boards',boards*np.float32([.747,.849,.903]))
    write('Door',boards*np.float32([.952,.975,.949]))
    write('Walkway',base*(board*.874)[:,:,None])
    # Through-bolts on each long horizontal girt sit outside the post straps.
    paper(768,120)
    band=np.transpose(base[:,:120,:],(1,0,2))*np.float32([.697,.671,.706])
    band=band[:,::-1]
    band*=(1-.4*exp(y/.061)-.31*exp((1-y)/.055)+.25*exp((y-.121)/.032))[:,:,None]
    for q in [.086,.257,.501,.739,.914]:
        bolt(band,q,.5,.0117 if abs(q-.5)>.033 else .016)
    write('Girt',band)
    paper(256)
    d=np.hypot(x-.4,y-.68)+.009*n(9)
    f=1+.084*n(76)+.105*n(W)+.141*np.cos(d*142)
    f*=1-.76*exp((x-.39-.31*y+n(12)*.007)/.011)*exp(y/.51)
    write('End',shade((112,79,55),f))

def pane():
    paper(384,512)
    # Four panes share a horizon. The lower lights pick up the low
    # snowbanks and a reflected line of evergreens beyond the valley.
    vx=(x*2)%1
    vy=(y*2)%1
    d=np.minimum(np.minimum(vx,1-vx),np.minimum(vy,1-vy))
    haze=.36+.22*n(6,11)+.14*n(17,26)+.056*n(55,75)
    a=mix(shade((51,58,63),1+.076*n(15,13)),(105,107,114),haze)
    horizon=.736+.037*np.sin(10*x)+.029*n(14,2)+.008*n(43,6)
    slopes=shade((108,116,126),1+.08*n(27,16)+.056*n(68))
    a=mix(a,slopes,np.clip((y-horizon)*51,0,1)*(.45+.13*n(8)))
    trees=.824+.095*n(25,2)+.044*n(87,4)+.025*n(195,15)
    a=mix(a,(49,54,59),(y-trees)*80)
    f=1-.39*exp(d/.06)-.23*exp(y/.117)+.17*exp((vx-.22)/.15)*exp((vy-.49)/.44)
    f+=.046*n(89,7)+.044*n(W,H)
    write('Pane',a*f[:,:,None])

def bolt(a,u,v,r):
    i,j=(x-u)/r,(y-v)*H/(r*W)
    d=np.hypot(i,j)
    t=np.arctan2(j,i)
    f=1+.132*n(168)+.11*n(W,H)-.76*exp((d-.78)/.12)+.47*exp((d-.93)/.041)+.23*np.sin(t+.7)
    a*=1-.72*exp((d-1.04)/.29)[:,:,None]
    b=shade((155,139,115),f)
    h=d*np.cos((t+.52)%(np.pi/3)-.52)
    b=mix(b,shade((157,145,127),1+.24*np.sin(6*t)+.09*n(W,H)-.48*exp((h-.562)/.08)),h<.645)
    a[:]=mix(a,b,(1-d)*56)

def hardware():
    paper(384)
    f=1+.13*n(66)+.084*n(29)+.109*n(W,H)
    rust=np.clip(n(25)*.52+n(84)*.44+n(W)*.42-.86,0,1)
    a=mix(shade((61,62,63),f),shade((145,88,44),f),rust)
    write('Iron',a)
    write('Rail',mix(shade((66,49,38),f),shade((127,82,54),f),.21+rust))
    d=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    a*=(1-.51*exp(d/.084)+.67*exp((d-.048)/.018))[:,:,None]
    b=a.copy()
    bolt(b,.5,.5,.302)
    write('Stud',b)
    for i in (.236,.764):
        for j in (.214,.802):bolt(a,i,j,.096)
    write('Plate',a)
    paper(384)
    f=1+.12*n(8)+.139*n(31)+.13*n(122)+.13*n(W)
    f-=.43*np.clip(n(79)+.78*n(223)-1.66,0,1)
    f*=1-.22*exp((y-.997)/.181)+.16*exp(y/.068)
    write('Pier',shade((145,132,114),f))
    write('Ice',shade((226,232,245),1+.033*n(14)+.036*n(65)+.046*n(W)))

def roof():
    paper(1024,512)
    t=(y*6)%1
    seam=exp((t-.97)/.071)+exp(t/.048)
    joint=(x*17)%1
    f=1+.132*n(54,35)+.119*n(405,71)+.097*n(W,H)
    f*=1-.5*seam+.32*exp((t-.066)/.036)-.37*exp(joint/.041)
    mixrust=.20+.32*n(44,23)+.23*n(67,16)+.16*n(W,H)
    base=mix(shade((64,60,60),f),shade((143,85,47),f),mixrust)
    drift=1.06-.56*y+.31*n(23,10)+.18*n(71,39)+.18*n(235,145)+.18*n(W,H)
    drift-=.63*seam+.77*exp((y-.991)/.064)+.18*exp((np.minimum(x,1-x)-.5*(1-y))/.024)
    snow=shade((238,241,250),1+.036*n(37,15)+.03*n(196,133)+.041*n(W,H)-.09*seam)
    write('Hip',mix(base,snow,drift*5))

if __name__=='__main__':
    wood()
    pane()
    hardware()
    roof()
