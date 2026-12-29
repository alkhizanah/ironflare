"""Procedural, original Alpine surface studies. Run once with system Python before build.py."""
from pathlib import Path
from PIL import Image
import numpy as np
import random
D=Path('/home/siduck/ssd/tmp/alpine_mif')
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
def grain():
 # Spruce knots deflect grain locally. Heartwood under UV-bleached fibres.
 t=(x+.0022*noise(9,5)+.00087*noise(28,17)+.00047*noise(65,32))
 spots=0
 for i in range(28):
  a,b=u(.025,.975),u(.01,.99)
  dx,dy=(x-a)/u(.005,.013),(y-b)/u(.008,.024)
  r2=dx**2+dy**2
  t+=.006*dx*np.exp(-.19*r2)
  spots=spots+np.exp(-.52*r2)*(-.38-.15*np.cos(11*np.sqrt(r2)))
 base=noise(142,9)
 rings=np.sin(t*1120+.65*base+.7*noise(6,10))
 g=.103*rings+.046*np.sin(t*2920+.7*base)+.064*noise(315,25)+.116*base+.056*noise(32,6)+.055*noise(N)+.046*noise(494,83)+spots
 g-=np.maximum(0,noise(302,12)-1.36)*.26
 base=1+g
 wood=mix(tone((137,89,52),base),tone((140,119,106),base),.39+.35*noise(19,7)+noise(70,12)*.15)
 # Bleached splinters, hairline shakes and pockets of exposed resin.
 fissure=noise(387,19)+.41*noise(246,9)+.24*noise(N)
 wood*=np.clip(1-.43*np.maximum(fissure-1.48,0),.37,1)[:,:,None]
 wood=mix(wood,(195,170,140),noise(144,32)*.41+noise(308,96)*.31+.21*noise(N)-.75)
 # Blend along the timber grain across repeat boundaries.
 band=int(N*.052)
 other=wood[N-band:N].copy()
 wood[:band]=mix(wood[:band],other,(1-y[:band]*N/band)**2)
 return wood
def planks(w):
 i=(x*10).astype(int)
 t=(x*10+.009*noise(34,13)+.003*noise(125,136))%1
 nc=rng.uniform(.78,1.15,10)[i]
 a=(1-.79*exp((t-.016)/.036)+.35*exp((t-.076)/.029)-.42*exp((t-.978)/.037))
 a*=1-.17*exp((t-.03)/.12)
 for v in [.055,.52,.94]:
  r=np.hypot(((t-.18+.023*noise(10,4))%.67-.012)/.031,(y-v+.002*noise(15,6))/.0033)
  a*=1-.69*exp(r)
 return w*(nc*a)[:,:,None]
def roof():
 # Nine lead-coated steel pans. Folded seams trap snow on their leeward side.
 t=(x*9)%1
 ribs=exp((t-.026)/.034)+exp((t-.971)/.027)
 seam=exp((t-.075)/.123)+exp((t-.961)/.096)
 f=1+.036*noise(14,5)+.038*noise(196,6)+.038*noise(33,7)+.066*noise(N)+.05*noise(380,85)
 f+=.28*exp((t-.031)/.017)-.38*exp((t-.059)/.033)-.28*exp((t-.98)/.021)
 f+=.10*exp((t-.82)/.011)-.11*exp((t-.84)/.014)
 base=mix(tone((56,59,63),f),tone((112,78,58),f),np.maximum(.08*noise(92,12)+.3*ribs+noise(288,88)*.14-.22,0))
 flake=noise(276,213)*.164+noise(N)*.145+noise(125,102)*.105
 fall=noise(18,6)*.15+noise(53,16)*.085+noise(127,32)*.07
 # Rough deposits caught against folded seams, with bare, wind-scoured
 # panels in between. A separate stream leaves every unrelated pigment intact.
 # Advance the original paint stream by the old roof fields before glass and wood.
 for size in ((2,13),(11,58),(3,28)):rng.normal(size=size)
 new=np.random.default_rng(1001)
 def gust(w,h):
  return np.asarray(Image.fromarray(new.normal(size=(h,w)).astype('f')).resize((N,N),Image.Resampling.BICUBIC))
 storm=gust(29,15)*.015+gust(104,27)*.007+gust(347,107)*.004
 irregular=.019+.009*gust(12,2)+.009*gust(47,3)+.005*gust(134,11)+flake*.04
 toe=(irregular-(1-y))*.88
 toe-=.03*exp((x-.378)/.041)+.014*exp((x-.619)/.037)
 crust=.033-y+.008*gust(49,3)+.014*flake
 ribs=exp((t-.045+storm)/.048)+exp((t-.958+storm)/.046)
 strength=np.asarray([.88,1.03,.64,1.01,.79,.56,1.13,.81,1.0])[(x*9).astype(int)]
 ridge=(.7*ribs+.40*seam)*strength+.64*fall+.79*flake-.42*y-.914
 trails=.51*seam*strength+.14*ribs+.64*fall+.86*flake-.96*y-.489
 stray=.19*gust(19,7)+.08*gust(99,29)+.077*gust(183,68)
 feather=(.16+.16*exp((x-.751)/.062)+.17*exp((x-.074)/.092)+.20*exp((x-.45)/.033)+stray-y-.486)+.39*flake
 snow=np.maximum.reduce([ridge,trails,toe*17,crust*12,feather])
 cloud=1+.035*noise(19)+.015*noise(132)+.024*noise(N)
 shadow=.16*exp((snow+.055)/.055)+.15*exp((snow+.28)/.18)*exp((y-.039)/.068)
 photo('standing',mix(base*(1-shadow)[:,:,None],tone((218,229,241),cloud*(1-.13*exp(snow/.033))),snow*51+.18))
def glass():
 # Blue dusk, a fractured snowy ridge with fir silhouettes and warm linen curtains.
 clouds=noise(5,8)*.44+noise(15,24)*.22+noise(49)*.11+noise(121)*.076
 sky=mix(tone((48,60,76),1+.12*noise(11)),(170,181,192),.43*clouds+.091+.30*exp((x-.575)/.055)*exp((y-.476)/.106)+.72*exp((y-.231)/.127)-.065*exp((x-.435)/.051)*exp((y-.462)/.163))
 mt=.68+.11*np.sin(9*x+.3)+.042*noise(13,1)+.016*noise(65,2)+.004*noise(139,3)
 ridges=(mt-y+.17+noise(26,15)*.05+noise(95)*.026+noise(275)*.016)
 rock=mix(tone((39,44,51),1+.1*noise(45)),(142,155,164),np.maximum(0,ridges-.045)*4.6)
 sky=mix(sky,rock,(y-mt)*600)
 trees=.81+.045*noise(7,2)+.047*noise(93,3)+.014*noise(216,20)
 sky=mix(sky,tone((43,46,50),1+.13*noise(115,15)),(y-trees)*180)
 sky*=((1+.05*noise(N)+.023*noise(244,19))*(1-.47*exp((np.minimum(x,1-x)-(.478*(1-y)+.015))/.059)))[:,:,None]
 photo('panorama',sky)
 panes=sky[:,::-1].copy()
 hem=np.minimum(x,1-x)
 fold=.14*np.cos(176*x+2.2*np.sin(y*3.3))+.08*noise(55,4)+.03*noise(N)
 hemline=.115+.11*((y-.68)/.68)**2+.005*noise(9,5)
 panes=mix(panes,tone((199,185,165),.95+fold-.16*exp((hem-hemline)/.015)),(hemline-hem)*250)
 photo('glass',panes)
def masonry():
 ty=y*14+.088*noise(15,22)+.021*noise(96,54)+.009*noise(249)
 tx=x*5.6+np.floor(ty)*.45+.02*noise(15,19)+.018*noise(99,75)
 r=np.minimum(np.minimum(ty%1,1-ty%1),1.8*np.minimum(tx%1,1-tx%1))
 f=1+.105*noise(33)+.08*noise(83)+.085*noise(202)+.095*noise(N)+.06*noise(12)
 f*=1-.67*exp(r/.069)+.19*exp((ty%1-.098)/.06)
 f*=rng.uniform(.76,1.23,100)[(np.floor(tx)+np.floor(ty)*8).astype(int)%100]
 photo('rubble',tone((118,108,98),f))
def make():
 canvas(768)
 w=grain()
 # The aged boards on the shaded north wall have bleached to a
 # lighter finish than the oiled and sheltered door under the gable.
 board=planks(w)
 grey=board.mean(2,keepdims=True)
 photo('boards',(.83*board+.17*grey)*np.float32([1.226,1.266,1.309]))
 photo('door',(.50*board+.50*grey)*np.float32([1.009,.999,.985]))
 photo('timber',w*np.float32([.962,1.033,1.082]))
 photo('spruce',w*np.float32([1.034,1.093,1.11]))
 photo('bark',w*np.float32([.63,.70,.78]))
 masonry()
 canvas(1024)
 roof()
 canvas(640)
 glass()
 canvas(256)
 f=noise(9)*.038+noise(36)*.036+noise(102)*.03+noise(N)*.023
 photo('snow',tone((222,231,241),1+f))
 # The sheltered face of the cornice picks up the cool zinc below it.
 photo('ridge',tone((184,197,216),1+f*1.6))
 w=noise(8)*.069+noise(26)*.067+noise(93)*.058+noise(N)*.075+noise(137,18)*.044
 for m,c in {'iron':(71,69,67),'zinc':(113,119,126),'coal':(26,30,33)}.items():
  old=noise(35)+noise(123)*.67+noise(N)*.52
  photo(m,mix(tone(c,1+w),tone((135,97,70),1+w),old*.83-1.95))
 # Each deck board has a different knots-and-checks pattern. Bake the narrow
 # rebates and eave shade once so the three tiers share the same porch.
 canvas(1024)
 g=grain()
 t=x*17
 plank=np.floor(t).astype(int)
 across=t-plank
 tone_board=rng.uniform(.83,1.13,17)[plank]
 joint=(1-.65*exp(across/.031)-.52*exp((1-across)/.027)+.19*exp((across-.055)/.026))
 # Top row is the shaded threshold, lower row adjoins the stone foundation.
 ambient=1-.30*exp(y/.21)-.19*exp(y/.043)
 shade=1-.18*exp((np.minimum(x,1-x)-.029)/.051)*exp(y/.62)
 for row in [.055,.506,.915]:
  bolt=np.hypot((across-.24)/.026,(y-row)/.0028)
  joint*=1-.66*exp(bolt)
 photo('deck',g*np.float32([1.00,1.11,1.25])*(tone_board*joint*ambient*shade)[:,:,None])
if __name__=='__main__':make()
