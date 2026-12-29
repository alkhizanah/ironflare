"""Enamel, cast iron, braided wire, woven grips and varnished larch UV panels."""
from pathlib import Path
import numpy as np
from PIL import Image
from math import pi
D=Path('/home/siduck/ssd/tmp/chair_mif')
D.mkdir(exist_ok=True)
R=np.random.default_rng(80289)
def canvas(w,h):
    global W,H,x,y
    W,H=w,h
    y,x=np.mgrid[0:h,0:w].astype('f')
    x/=W
    y/=H
def noise(w,h):
    v=R.normal(size=(h,w)).astype('f')
    return np.asarray(Image.fromarray(v).resize((W,H),Image.Resampling.BICUBIC))
def exp(t):
    return np.exp(-t*t)
def tone(c,f):
    return np.float32(c)*f[:,:,None]
def mix(a,b,f):
    return a+(np.float32(b)-a)*np.clip(f,0,1)[:,:,None]
def save(m,c):
    Image.fromarray(np.uint8(np.clip(c,0,255))).save(D/(m+'.jpg'),quality=95,subsampling=0)
def bolt(a,u,v,r,asp=1):
    dx,dy=(x-u)*W/r,(y-v)*H/(r*asp)
    d=np.hypot(dx,dy)
    t=np.arctan2(dy,dx)
    a*=1-.61*exp((d-1)/.29)[:,:,None]
    a=mix(a,tone((114,106,95),1-.33*np.sin(t)+.12*noise(W,H)),(1-d)*7+.3)
    h=d*np.cos((t+pi/6)%(pi/3)-pi/6)
    return mix(a,tone((188,183,174),.94+.14*noise(W,H)-.25*np.sin(t)*exp((h-.65)/.19)),(.7-h)*10)
def enamel():
    canvas(512,512)
    f=noise(9,16)*.061+noise(141,91)*.056+noise(W,H)*.046+noise(124,28)*.04
    chip=noise(57,58)+noise(178,145)*.68+noise(W,H)*.34
    flake=chip-2.33+.42*noise(7,7)+.18*noise(22,11)
    c=tone((36,49,40),1+f)
    c=mix(c,tone((163,105,56),1+f),flake*1.89)
    c=mix(c,tone((157,152,139),1+f),(flake-.57)*2)
    save('Pine',c)
    c=tone((107,104,99),.94+f+.094*noise(W,H))
    c=mix(c,tone((114,76,45),1+f),flake+.31)
    save('Iron',c)
    c=tone((146,147,150),1+f*.65+.049*noise(82,6))
    save('Nickel',mix(c,(103,92,84),flake*.51))
    save('Tread',tone((42,42,45),1+f+.09*np.cos(y*393)+.11*np.cos(x*370)))
    save('Snow',tone((219,231,246),1+f*.48))
def panels():
    # Captured enamel plate and weathered screws.
    canvas(448,176)
    f=1+.035*noise(16,7)+.04*noise(212,38)+.038*noise(W,H)
    d=np.minimum(np.minimum(x,1-x)*2.5,np.minimum(y,1-y))
    plate=tone((251,243,232),f-.27*exp(d/.017))
    plate=mix(plate,(102,85,69),noise(104,41)*.22+noise(W,H)*.37-.94)
    for u in [.047,.953]:
        for v in [.103,.897]:plate=bolt(plate,u,v,12)
    save('Badge',plate)
    canvas(768,224)
    d=np.minimum(np.minimum(x,1-x)*3.55,np.minimum(y,1-y))
    f=1+.035*noise(19,7)+.052*noise(87,15)+.047*noise(W,H)+.069*noise(350,9)
    g=tone((38,52,45),f-.29*exp(d/.018)+.24*exp((d-.025)/.013))
    chip=noise(144,39)+.81*noise(378,123)+.53*noise(W,H)+1.45*exp(d/.039)
    g=mix(g,tone((161,108,69),f),chip-2.85)
    g=mix(g,tone((199,211,223),f),(.033-y+.011*noise(241,46)+.011*noise(15,4))*133)
    save('Squab',g)
    canvas(224,136)
    f=1+.077*noise(18,8)+.059*noise(W,H)
    a=tone((54,72,60),f-.31*exp((y-.94)/.093))
    for u in [.165,.835]:a=bolt(a,u,.49,23)
    save('Socket',a)
    # Side cheek. Put two studs on the broad lower casting, with a wear
    # line across each machined edge of the joint. Coordinates are metres.
    # Advance the original sequence past the retired narrow keeper panel.
    canvas(136,224)
    noise(12,15)
    noise(W,H)
    for _ in range(4):noise(W,H)
    restore=R.bit_generator.state
    canvas(248,302)
    f=1+.057*noise(13,17)+.076*noise(W,H)
    depth=(x-.5)*.292
    z=3.944-y*.354
    flank=np.abs(depth)
    bevel=np.abs(z-3.84)
    f+=.31*exp((bevel-.051)/.009)-.52*exp((bevel-.022)/.013)
    f-=.42*exp((flank-.034)/.014)+.27*exp((z-3.669)/.013)
    f+=.18*exp((z-3.686)/.011)+.13*exp((flank-.124)/.009)
    cheek=tone((96,93,88),f)
    cheek=mix(cheek,tone((142,141,136),f),np.clip((.052-abs(z-3.739))/.007,0,1))
    # Keep the seeded random stream for the rest of the chair unchanged.
    for sx in (-1,1):
        cheek=bolt(cheek,.5+sx*.079/.292,(3.944-3.739)/.354,30)
    save('Jaw',cheek)
    R.bit_generator.state=restore
    canvas(256,256)
    oxide=noise(28,22)*.13+noise(W,H)*.096+noise(48,52)*.07
    dx=np.minimum(x,1-x)
    dy=np.minimum(y,1-y)
    grain=1+oxide+.09*noise(113,12)
    seam=np.abs(y-(3.944-3.84)/.354)
    light=grain-.56*exp((seam-.053)/.055)+.28*exp((seam-.148)/.026)
    light+=.23*exp((y-.80)/.021)-.36*exp((y-.851)/.043)
    r=np.hypot(x-.5,y-.294)
    light*=1-.57*exp((r-.193)/.037)+.24*exp((r-.229)/.021)
    light*=1+.18*exp((dx-.031)/.014)-.21*exp((dx-.077)/.021)-.29*exp(dy/.134)
    steel=tone((99,96,91),light)
    steel=mix(steel,tone((152,117,87),grain),np.maximum(0,oxide-.232)*2.2)
    save('Casting',steel)
    latch=tone((141,138,134),grain-.29*exp(dx/.083)-.34*exp(dy/.077))
    latch=bolt(latch,.5,.5,76)
    save('Hinge',latch)
    canvas(94,512)
    stamp=tone((59,78,67),1+.086*noise(22,19)+.068*noise(W,H)-.31*exp(np.minimum(x,1-x)/.069))
    for v in [.073,.572]:stamp=bolt(stamp,.5,v,31)
    save('Braces',stamp)
def wire():
    canvas(256,512)
    t=(x*7-y*8)%1
    f=1-.67*exp((t-.074)/.117)+.54*exp((t-.415)/.162)+.078*noise(W,H)
    f+=.15*np.cos((x*56-y*62)*2*pi)
    save('Hawser',tone((105,93,78),f))
    canvas(192,192)
    f=noise(79,79)*.053+noise(W,H)*.053
    a=tone((48,45,40),1+f)
    for i in range(7):
        j=(i%6)*pi/3
        u,v=.5+.295*np.cos(j)*(i<6),.5+.295*np.sin(j)*(i<6)
        for k in range(7):
            t=k*pi/3
            dx=x-u-.088*np.cos(t)*(k<6)
            dy=y-v-.088*np.sin(t)*(k<6)
            r=np.hypot(dx,dy)
            a=mix(a,tone((172,164,150),1+f-.45*exp((r-.045)/.009)-dy*4),(.051-r)*222)
    save('Strands',a)
def larch():
    canvas(1024,448)
    grain=y+.0036*noise(6,15)+.00158*noise(24,41)
    knots=0
    for _ in range(24):
        dy=(y-R.uniform(0,1))/.013
        dx=(x-R.uniform(.06,.94))/.009
        r=dx**2+dy**2
        grain+=dy*.008*np.exp(-r*.19)
        knots+=np.exp(-r*.71)*(.57+.139*np.cos(np.sqrt(r)*13))
    t=grain*750+.31*noise(9,19)
    f=1+.124*np.sin(t)+.066*np.sin(2.4*t)+.108*noise(11,119)+.069*noise(51,251)+.074*noise(W,H)-knots
    edge=np.minimum(y*4%1,1-y*4%1)
    f*=1-.75*exp(edge/.072)+.46*exp((edge-.109)/.041)
    f*=1-.22*exp(np.minimum(x,1-x)/.024)
    c=mix(tone((165,99,34),f),tone((144,119,82),f),.25+.23*noise(7,34))
    for i in range(4):
        for u in [.049,.951]:c=bolt(c,u,(i+.5)*.25,11,1.25)
    save('Larch',c)
if __name__=='__main__':
    enamel()
    panels()
    wire()
    larch()
