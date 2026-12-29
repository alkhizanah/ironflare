"""Procedural, original Alpine surface studies. Run once with system Python before base.py."""
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
import random
D=Path('/home/siduck/ssd/tmp/base_mif_004')
D.mkdir(exist_ok=True)
rng=np.random.default_rng(4413)
random.seed(4413)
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


def patinated():
    # Lengthwise rolled mill finish with galvanic freckles, oxide pits and a
    # machined edge. Rivet heads are registered to the strap UV layout.
    canvas(512)
    pores=noise(235,198)+noise(108,76)*.43+noise(N)*.55
    cloud=noise(13,11)*.078+noise(89,16)*.058+noise(142,68)*.052+noise(N)*.092
    streak=1+cloud+.069*noise(213,17)
    pits=np.maximum(0,pores-1.55)+np.maximum(0,noise(39,41)+pores*.51-1.79)
    for name,c in [('Iron',(82,81,79)),('Spun',(143,145,147)),('Marine',(98,136,164)),('Coal',(27,32,36))]:
        albedo=mix(tone(c,streak),tone((133,83,46),streak),.72*pits)
        albedo=mix(albedo,(195,195,191),-pores-2.17)
        photo(name,albedo)
    # The rim receives bright machined edges and a dull groove shadow. Keep this
    # palette separate from the exterior sheaves, which are in full daylight.
    collar=streak*(1+.121*noise(7,31)+.098*noise(8,86))
    photo('Bearing',mix(tone((99,97,94),collar),tone((131,94,69),streak),.41*pits))
    f=streak+.32*exp((y-.943)/.032)-.33*exp((y-.854)/.059)-.18*exp((y-.079)/.077)
    enamel=mix(tone((111,137,161),f),tone((142,115,93),f),.69*pits)
    lip=exp((y-.941)/.06)+.48*exp((y-.059)/.051)
    flange=mix(enamel,tone((183,186,181),f),lip)
    for i in range(3):
        dx=(x-(i+.5)/3)*18
        dy=y-.53
        r=np.hypot(dx,dy)
        flange*=1-.49*exp(r/.173)[:,:,None]
        flange=mix(flange,tone((191,188,176),streak-.33*np.sin(np.arctan2(dy,dx))),(r<.083))
    photo('Flange',flange)
    # Bolt plates placed above the post shoes and bolted to the trestle.
    k=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    sheet=tone((87,79,71),streak-.56*exp(k/.017)+.44*exp((k-.025)/.009))
    sheet=mix(sheet,tone((128,83,50),streak),.67*pits)
    for i in [.178,.822]:
        for j in [.148,.852]:
            r=np.hypot(x-i,y-j)
            sheet*=1-.47*exp(r/.139)[:,:,None]
            q=np.arctan2(y-j,x-i)
            hexagon=r*np.cos((q+np.pi/6)%(np.pi/3)-np.pi/6)
            sheet=mix(sheet,tone((153,151,145),streak-.37*np.sin(q)-.23*exp((r-.076)/.019)),(r<.099))
            sheet=mix(sheet,tone((129,126,121),streak-.26*np.sin(q)-.35*exp((hexagon-.052)/.007)),hexagon<.061)
    photo('Plate',sheet)
    # Twisted haul rope, transverse to the direction of the U coordinate.
    strand=(x*10+y*7)%1
    rope=streak-.52*exp((strand-.092)/.086)+.33*exp((strand-.408)/.14)
    photo('Rope',tone((81,84,86),rope))

def masonry():
    canvas(640)
    light=noise(11)*.095+noise(38)*.084+noise(107)*.089+noise(222)*.064+noise(N)*.076
    f=1+light
    photo('Footing',tone((92,90,88),f+.06*noise(202,8)))
    # The pedestal uses hand-laid broken courses, pale chipped edges and dark mortar.
    ty=y*7+.071*noise(12,14)+.023*noise(68,51)+.01*noise(228)
    tx=x*4+np.floor(ty)*.48+.041*noise(9,12)+.012*noise(78,82)
    dx,dy=abs(tx%1-.5),abs(ty%1-.5)
    r=.5-((1.05*dx)**6+dy**6)**(1/6)
    f*=1-.56*np.clip((.067-r)*27,0,1)+.23*exp((ty%1-.109)/.052)-.21*exp((ty%1-.887)/.049)
    f*=rng.uniform(.81,1.18,150)[(np.floor(tx)+np.floor(ty)*11).astype(int)%150]
    photo('Schist',tone((140,130,119),f))

def glazing():
    canvas(640)
    haze=noise(16)*.061+noise(85)*.046+noise(N)*.038
    edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
    fir=.49+.044*noise(9,1)+.025*noise(51,2)+.067*noise(105,3)
    sky=mix(tone((34,39,45),.91+haze),tone((22,23,27),1+haze*1.5),(y-fir)*26)
    # Faint workshop reflections, a partial dusty sill, winter condensation.
    frost=noise(22,17)*.23+noise(104)*.209+noise(433)*.18
    sky=mix(sky,(108,119,129),haze+.04+frost*.17+exp((y-.93)/.08)*.28)
    sky*=1-.49*exp(edge/.042)[:,:,None]
    m=np.minimum(abs(x-.5),abs(y-.5))
    trim=tone((84,62,43),1+haze+.28*exp((m-.018)/.003))
    sky=mix(sky,trim,(.022-m)*340)
    sky=mix(sky,(205,219,229),(y-.951+frost*.024)*85)
    photo('Glazing',sky)
    # Original three-mountain enamel plate.
    logo=Image.new('RGB',(1024,256),(67,94,130))
    d=ImageDraw.Draw(logo)
    for l,a,b,r in [(41,233,100,422),(590,790,85,989),(276,511,45,769)]:
        d.polygon([(l,226),(a,b),(r,226)],fill=(224,233,237))
        d.polygon([(a,b),(a-30,b+72),(a+29,b+51),(r-144,226),(r,226)],fill=(150,180,205))
    logo=np.asarray(logo).astype('f')
    canvas(1024)
    n=(1+.035*noise(N)+.024*noise(131)+.033*noise(18))[:256,:]
    photo('Peaks',logo*n[:,:,None])

def walkway():
    canvas(512)
    f=1+.06*noise(12)+.07*noise(146)+.11*noise(N)
    u=(x*19+y*19)%1
    v=(x*19-y*19)%1
    r=np.minimum(u,1-u)
    q=np.minimum(v,1-v)
    f*=1-.43*exp(r/.12)-.39*exp(q/.115)+.28*exp((u-.153)/.064)+.27*exp((v-.159)/.065)
    f*=1+.27*exp((x-.035)/.009)+.27*exp((x-.962)/.009)
    frost=noise(9)*.23+noise(39)*.12+noise(201)*.15+.61*exp(np.minimum(x,1-x)/.107)-.37
    photo('Grating',mix(tone((108,102,97),f),tone((190,204,214),f),frost))
    canvas(768)
    dust=noise(12)*.081+noise(104)*.05+noise(N)*.039
    tracks=1+dust-.21*exp(((abs(x-.5)-.26)/.038))-.13*exp(((abs(x-.5)-.245)/.08))
    tracks*=1-.27*exp(np.minimum(x,1-x)/.095)-.2*exp(np.hypot((x-.5)*1.5,y-.721)/.142)
    photo('Ice',tone((165,175,185),tracks))
    flake=.024*noise(16)+.029*noise(33)+.034*noise(93)+.038*noise(227)+.037*noise(N)
    # Wind ripples collect in small hollows on the broad planes, with fresher
    # snow on the crests and a denser blue-grey layer beside the fascia.
    ripples=.049*noise(57,102)+.062*noise(157,214)+.045*noise(261,63)
    # Fine pockets in the crust break up the sunlit planes.
    chips=noise(196,116)+.48*noise(89,65)+.74*noise(490,288)
    ripples-=.073*np.maximum(chips-1.31,0)
    # Low wind-ridges with an illuminated crest and a blue sheltered edge.
    # Use a separate stream so the original edge crust stays unchanged.
    state=rng.bit_generator.state
    bank=noise(24,8)*.58+noise(96,31)*.51+noise(197,81)*.38+noise(464,178)*.29
    waves=bank-np.roll(bank,3,axis=1)
    layer=1.024+.66*flake+.72*np.clip(ripples,-.298,.18)+.082*waves
    # Compressed snow around each roof socket. The broad roof and the
    # drifts share world-space UVs, but only the roof covers these positions.
    for xx,yy in [(2.087,1.089),(2.681,2.838)]:
        d=np.hypot((abs(x-.5)*15.4-xx)/.314,((.5-y)*9.2-yy)/.427)
        layer+=.082*exp((d-1.13)/.29)-.364*exp(d/.83)
    shade=np.maximum(1-layer,0)
    photo('Snow',tone((234,243,260),layer)-tone((24,14,0),shade))
    rng.bit_generator.state=state
    clumping=.052*noise(19,4)+.048*noise(45,8)+.056*noise(107,18)+.045*noise(210,37)
    level=y+.32*clumping+.044*noise(13,2)
    frost=tone((240,246,265),1.079+flake+clumping)
    crust=tone((189,201,219),1+flake+.91*clumping)
    photo('Cornice',mix(frost,crust,np.clip((level-.53)*2.12,0,1)**1.7))
def make():
    canvas(768)
    w=grain()
    # Aged heartwood is less reflective and more uniform than fresh sawn fir.
    fir=w*.44+w.mean(axis=2)[:,:,None]*np.float32([1.31,.937,.657])*.56
    # A strip of pale sapwood lies under the exposed quarter-sawn return.
    sap=exp((x-.32)/.186)
    photo('Fir',fir*np.float32([.782,.789,.756])*(1+.134*sap)[:,:,None])
    photo('Dark',w*np.float32([.69,.72,.77]))
    siding=planks(w)
    gray=siding.mean(axis=2)
    photo('Boards',np.stack([gray*1.029,gray*.999,gray*.991],axis=2)+siding*.038)
    # The horizontal sill boards sit in a sheltered, damp recess. Keep
    # their darker oil stain distinct from the two higher vertical gables.
    photo('Apron',np.stack([gray*.557,gray*.546,gray*.563],axis=2)+siding*.023)
    masonry()
    patinated()
    glazing()
    walkway()
if __name__=='__main__':make()
