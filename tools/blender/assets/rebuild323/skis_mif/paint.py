"""Procedural, original Alpine surface studies. Run once with system Python before build.py."""
from pathlib import Path
from PIL import Image
import numpy as np
import random
D=Path('/home/siduck/ssd/tmp/skis_mif')
D.mkdir(exist_ok=True)
rng=np.random.default_rng(7575)
random.seed(7575)
u=random.uniform
def canvas(n):
 global N,x,y
 N=n
 y,x=np.mgrid[0:n,0:n].astype('f')/n
def noise(w,h=None):
 a=rng.normal(size=(h or w,w)).astype('f')
 return np.asarray(Image.fromarray(a).resize((N,N),Image.Resampling.BICUBIC))
def photo(name,rgb):
 im=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
 im.save(D/(name+'.jpg'),quality=93,subsampling=0)
def mix(a,b,k):
 return a+(np.float32(b)-a)*np.clip(k,0,1)[:,:,None]
def tone(c,f):
 return np.float32(c)*f[:,:,None]
def exp(a):
 return np.exp(-a*a)

def ash():
    # Each pair has its own varnish tone and wear pattern. Bake thin metal
    # running edges and a runner groove onto the reverse face of each blank.
    canvas(1024)
    b=x*6
    k=b.astype(int)
    u=b-k
    t=u+.031*noise(8,4)+.009*noise(44,17)+.004*noise(134,29)
    g=noise(65,8)*.092+.089*noise(291,11)+.093*noise(132,5)+.097*noise(N)
    g+=.091*np.cos(84*t+noise(54,6))+.064*np.sin(199*t)
    for i in range(26):
        j=i%6
        r=np.hypot((b-(j+rng.uniform(.07,.93)))/rng.uniform(.019,.046),(y-rng.uniform(.02,.98))/.008)
        g-=.47*exp(r)+.158*exp((r-1.317)/.309)
    shade=np.float32([(134,83,40),(143,87,39),(195,125,54),(188,119,51),(173,123,74),(178,126,75)])[k]
    f=1+g-.34*exp(y/.054)-.23*exp((1-y)/.169)
    dark=np.minimum(u,1-u)
    edge=1-.57*exp(dark/.067)+.23*exp((dark-.081)/.024)
    f*=edge
    f*=1-.22*exp((u-.257)/.008)-.16*exp((u-.718)/.007)-.18*exp((u-.53)/.009)
    pitting=noise(337,47)+.5*noise(651,134)+.5*noise(N)
    f*=1-np.clip(pitting-1.724,0,.69)
    old=.242*noise(38,13)+.16*noise(209,41)+.16*noise(N)+.14+.197*exp((1-y)/.29)
    face=mix(shade*f[:,:,None],tone((151,128,98),f),old)
    face=mix(face,(207,192,156),np.maximum(noise(439,168)-1.996,0))
    # Inlaid steel on the outer edge of the topsheet.
    face=mix(face,tone((191,181,150),1+.22*g),exp((dark-.023)/.008))
    ice=noise(318,396)*.17+.152*noise(142,143)+.085*noise(46,41)+.19*noise(N)
    catch=.365*exp((y-.177)/.049)+.157*exp((y-.092)/.21)+.48*exp((y-.457)/.059)+.417*exp(dark/.137)
    frost=tone((221,230,246),1+.068*noise(267)+.062*noise(N))
    top=mix(face,frost,(ice+catch-.801)*8)
    photo('Ash',top)
    rut=.5-u+.003*noise(41,8)
    factor=1-.77*exp(rut/.029)+.29*exp((rut-.032)/.012)
    photo('Base',mix(face*factor[:,:,None],frost,(ice+catch*.71-.812)*8))

def accessories():
    canvas(256)
    f=1+.098*noise(36)+.106*noise(111)+.162*noise(N)
    t=np.minimum(x,1-x)
    v=np.minimum(y,1-y)
    side=1-.59*exp((x-.212)/.069)+.5*exp((x-.325)/.06)-.51*exp((x-.82)/.088)
    photo('Edge',tone((104,71,42),side*f))
    photo('Snow',tone((209,215,232),.55*f+.45+.087*noise(53)+.058*noise(15)))
    photo('Grip',tone((70,58,53),f*(1+.39*exp((v-.073)/.021)-.396*exp((v-.115)/.019)+.128*np.sin(y*118))))
    photo('Steel',tone((109,107,106),f))
    photo('Ring',tone((47,40,35),f))
    photo('Brass',tone((177,149,111),f))
    photo('Leather',tone((83,48,31),f))
    band=tone((95,62,46),f*(1-.44*exp(v/.09)+.249*exp((v-.116)/.04)-.363*exp(t/.16)))
    thread=exp((v-.134)/.018)*((x*38)%1>.27)
    band=mix(band,(218,184,138),thread)
    loop=np.maximum(abs(t-.152)/.048,abs(y-.5)/.411)
    band=mix(band,tone((182,168,149),f),exp((loop-.98)/.292))
    snow=.34*noise(53,25)+.29*noise(N)+.2*noise(16,9)+1.122*exp(y/.163)-1.01
    photo('Cuff',mix(band,(234,236,242),7*snow))
    for name,xs in [('Toe',(.5,)),('Heel',(.212,.788))]:
        base=tone((75,68,62),f*(1-.54*exp(t/.092)+.344*exp((t-.103)/.033)-.34*exp(v/.09)))
        for a in xs:
            r=np.hypot(x-a,(y-(.198 if name=='Toe' else .503))*(1.839 if name=='Toe' else .811))
            highlight=(1+.414*np.sin(12*x)*np.cos(18*y)-.64*exp((r-.144)/.021)-.528*exp((r-.039)/.021))
            base=mix(base,tone((172,165,149),highlight),np.clip((.149-r)*47,0,1))
        photo(name,mix(base,(228,231,245),7*(snow+.102)))
    photo('Track',tone((65,49,38),f*(1-.59*exp((t-.11)/.06)+.53*exp(t/.07))))
ash()
accessories()
