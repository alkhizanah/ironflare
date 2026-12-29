"""Procedural, original Alpine surface studies. Run once with system Python before build.py."""
from pathlib import Path
from PIL import Image
import numpy as np
import random
D=Path('/home/siduck/ssd/tmp/ranger_mif')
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
 im.save(D/(name+'.jpg'),quality=89,subsampling=1)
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
 wood=mix(tone((136,93,56),base),tone((138,116,99),base),.41+.19*noise(23,8)+noise(81,15)*.114)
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
def wood():
 canvas(768)
 w=grain()
 photo('Counter',w*np.float32([1.577,1.42,1.137]))
 photo('Pine',w*np.float32([.986,.922,.871]))
 boards=planks(w)
 for name,c,t in [('Boards',(.584,.685,.801),boards),('Entry',(1.103,1.234,1.414),boards),('Heart',(.621,.675,.76),w),('Post',(.741,.775,.847),w),('Gold',(1.059,1.001,.904),w)]:
  if name in ('Boards','Entry','Post','Heart'):
   # Smaller broken highlights along the fibre direction temper long streaks.
   t=.78*t+.22*grain()
  photo(name,t*np.float32(c))
 lift=.21*noise(30,6)+.18*noise(78,14)+.13*noise(138,36)+.21*noise(N)
 photo('Red',mix(w*np.float32([1.49,1.069,1.244]),w*.7,lift*2.88-.687))
 canvas(192)
 r=np.hypot(.55-x,y-.33)+noise(32)*.012
 photo('End',tone((148,103,60),1+.16*np.sin(121*r)+.12*noise(88)+.19*noise(N)-.64*exp((x-.23+.16*y+.014*noise(1,22))/.014)))

def slate():
 canvas(1024)
 # The slate strips are staggered with unequal tile widths. Raised overlaps
 # catch old frost in the shaded lee and melt along exposed outer edges.
 t=y*9
 ty=t%1
 i=np.floor(t)
 s=17*x+i*.473+.034*noise(15,9)+.014*noise(144)
 a=s%1
 b=np.minimum(a,1-a)
 variation=rng.uniform(.777,1.174,(9,30))[i.astype(int),s.astype(int)%30]
 f=(1+.058*noise(37)+.068*noise(77,23)+.075*noise(148)+.08*noise(393)+.105*noise(N))
 f*=1-.62*exp(b/.032)+.211*exp((a-.046)/.018)-.32*exp(ty/.19)+.22*exp((ty-.907)/.049)-.38*exp((ty-.995)/.044)
 patch=.161*noise(19,29)+.1*noise(71,51)+.078*noise(97)+.094*noise(226)+.111*noise(N)
 snow=patch+.247*exp((ty-.846)/.142)+.135*exp(b/.075)+.258*exp((1-y)/.085)+.094*exp(y/.04)-.407
 frost=tone((232,235,251),1+.034*noise(269)+.048*noise(N))
 photo('Slate',mix(tone((122,121,127),f*variation),frost,snow*9))
 canvas(256)
 s=1+.141*noise(5)+.115*noise(17)+.135*noise(63)+.199*noise(N)
 photo('Rock',tone((84,78,71),s*(1+.143*np.sin(17*y+25*x+3*noise(6)))))
 hip=tone((107,108,115),s*(1-.29*exp(y/.102)+.15*exp((y-.956)/.029)))
 photo('Hip',mix(hip,(220,225,236),.49*exp((y-.904)/.1)+noise(24,8)*.23-.084))
 rock=tone((114,104,93),s*(1-.55*exp((1-y)/.308)-.157*exp(y/.103)))
 ice=(.11-y+.081*noise(14,7)+.03*noise(88))*13
 photo('Fieldstone',mix(rock,(212,216,226),ice))
 photo('Snow',tone((229,234,249),1+.041*noise(31)+.059*noise(N)))
 canvas(768)
 u=2*y+.055*noise(8,5)+.017*noise(42,8)
 v=x*10+.47*np.floor(u)+.06*noise(13,7)+.018*noise(78)
 i=np.minimum(u%1,1-u%1)
 j=np.minimum(v%1,1-v%1)
 r=((np.abs((u%1)-.5)*2)**4+(np.abs((v%1)-.5)*2)**4)**.25
 shade=rng.uniform(.74,1.23,36)[(np.floor(v)+np.floor(u)*12).astype(int)]
 f=1+.117*noise(29,7)+.124*noise(97,14)+.118*noise(201,21)+.195*noise(N)
 f*=1-.594*exp((r-.987)/.081)+.222*exp((u%1-.138)/.059)-.28*exp((u%1-.829)/.075)
 patch=.062*noise(46,5)+.029*noise(187,11)+.037*noise(N)
 photo('Stone',mix(tone((105,96,92),f*shade),tone((226,227,239),1+.049*noise(N)),(.119+patch-y)*29))

def sundries():
 canvas(384)
 f=1+.062*noise(18)+.041*noise(29,6)+.08*noise(83)+.09*noise(N)
 photo('Zinc',tone((131,134,141),f))
 photo('Iron',tone((44,42,41),f))
 photo('Bolt',tone((146,139,131),f))
 t=y*6
 q=t%1
 slat=(1-.42*exp((q-.157)/.116)+.247*exp((q-.931)/.075)-.176*exp(q/.143))
 photo('Blind',tone((131,128,127),slat*f))
 canvas(512)
 # Muted reflections along the lower panes, still dark inside.
 f=.111*noise(34,7)+.079*noise(79,28)+.092*noise(N)
 crest=.7+.06*noise(19,1)+.029*noise(71,2)+.01*noise(213,9)
 glass=mix(tone((68,68,71),1+f),tone((85,86,92),1+f*1.9),np.clip((y-crest)*30,0,1)*exp((y-.813)/.13))
 glass+=tone((26,27,29),np.maximum(noise(209,92)-1.34,0)*exp((y-.82)/.37))
 photo('Glass',glass)
 # Orange signal stripe is woven into the fabric. Triple stitched hems.
 edge=np.minimum.reduce([x,1-x,y,1-y])
 fold=np.sin(13*x+8*y+1.3*np.sin(7*y))*.098+np.sin(11*y+7*x)*.133
 f=1+fold+.109*noise(N)+.024*noise(97,29)+.063*noise(13)
 f+=.41*exp((edge-.016)/.021)-.43*exp((edge-.048)/.015)
 stripe=np.clip((.134-abs(x-.355))*500,0,1)
 fabric=mix(tone((41,40,41),f),tone((227,79,13),f),stripe)
 thread=(exp((edge-.032)/.004)+exp((abs(x-.355)-.117)/.003))*((x*38+y*26)%1>.24)
 photo('Signal',mix(fabric,(172,158,141),thread*.83))
wood()
slate()
sundries()
