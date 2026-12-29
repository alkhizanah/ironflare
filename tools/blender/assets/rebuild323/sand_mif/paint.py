"""Build a graded fill with damp freshly cut soil, clods and scattered quartz."""
import os
from pathlib import Path
from PIL import Image
import numpy as np

out=Path(os.environ['TMPDIR'])/'sand_mif'
out.mkdir(exist_ok=True)
rng=np.random.default_rng(722)
S=1024
def field(n,h=S,w=S,m=None):
    return np.asarray(Image.fromarray(rng.standard_normal((m or n,n),dtype='f')).resize((w,h),Image.Resampling.BICUBIC))
def fall(x):
    return np.exp(-x*x)
def sat(x):
    return np.clip(x,0,1)
y,x=np.indices((S,S),dtype='f')
u=x/S-.5
v=.5-y/S
a=np.arctan2(v,u)
r=np.hypot(u,v)
da=(a+1.125+np.pi)%(np.pi*2)-np.pi
# In terrain UV space the shovel is wide at its toe and rounded under
# the broken upper edge. Softened sand is denser than the adjacent bank.
crumble=field(125)
clay=field(14)*.6+field(38)*.4
powder=field(333)
d=np.hypot((r-.235)/.115,(da+.015)*(.78+r*2.3)/.465)+crumble*.038+.022*powder
fresh=sat((1.07-d)*10)
lip=fall((d-1.02)/.14)
debris=fall((r-.388)/.07)*fall(da/.36)
cut=(16+4*fall((r-.16)/.04))*fresh+10*debris
# Convex grain clusters. Relief is baked from local gradients and
# occlusion, leaving a single diffuse sample on the opaque bank.
flecks=field(490)
f=field(S)
rock=field(156)
bed=field(72)
stones=rock+.26*powder+.19*bed
raised=sat((stones-1.12)*2.2)*(1-.72*fresh)
clumps=sat((bed-1.21)*2.8)*(1-.87*fresh)
h=(raised*3.7+clumps*4.1+crumble*.84+1.35*powder+flecks*.55+bed*.6)
gy,gx=np.gradient(h)
shade=np.clip(14*(gx+gy),-52,58)*(1-.58*fresh)
shade+=-42*sat(np.roll(raised,(2,1),axis=(0,1))-raised)
shade+=-32*sat(np.roll(clumps,(3,3),axis=(0,1))-clumps)
shade+=(24*f+13*flecks+7*powder+4*rock)*(1-.43*fresh)
shade+=9*clay+4*field(5)+10*crumble+4*lip+15*clumps*field(49)
chip=raised*(21+field(70)*28)
# Equal-size flecks on the bank and ridge. Sample the mineral mix in
# world coordinates along the three projections, then bake to a single UV.
def mapped(a,x,y):
    return a[np.int32(y*356)%S,np.int32(x*356)%S]
def profile(seq):
    return np.interp(r,[0,.042,.089,.15,.196,.293,.367,.437,.477],seq).astype('f')
z=profile([1.622,1.562,1.393,1.164,1.052,.658,.34,.097,.002])
radius=profile([0,.183,.369,.542,.618,.908,1.178,1.368,1.504])
xx=.29*z+(radius+.07*(z/1.62)**2)*np.cos(a)
yy=.165*z+radius*.959*np.sin(a)
top=.28+.72*fall(r/.072)+.45*fall((r-.447)/.029)
front=np.sin(a)**4
side=np.cos(a)**4
def mix(material):
    return (mapped(material,xx,yy)*top+mapped(material,xx,z)*front+mapped(material,yy,z)*side)/np.sqrt(top**2+front**2+side**2)
# The back and steep flank have dry, pale mineral deposits. The fresh
# shovel pocket reveals brown moist sand with fewer scattered stones.
bleach=sat(.57+.45*np.cos(a-.95)+.11*clay)
bleach=sat((bleach-.25)*1.48)
washed=(14+4*clay)*bleach+6*fall(r/.122)
vein=sat((field(50)+clay-1.29)*2)
coarse=mix(shade+chip)
light=coarse*(1-.42*fresh)+field(S)*13+washed-cut+vein*8
colour=np.array([105,79,53],dtype='f')+light[:,:,None]
colour+=(field(53)*3+field(476)*6-7*raised+fresh*1.9)[:,:,None]*np.array([1,.3,-.63],dtype='f')
# Reserve a dull limestone patch in a corner outside the island.
colour[:96,:96]=np.array([122,105,90])+(f[:96,:96]*14+bed[:96,:96]*8+powder[:96,:96]*9)[:,:,None]
Image.fromarray(np.clip(colour,2,253).astype('B')).save(out/'Sandy fill.png')
# Only the narrow apron uses cutout transparency. Each fan tapers out
# into loose clusters, without putting alpha testing on the main pile.
h,w=64,1024
y,x=np.indices((h,w),dtype='f')
dust=field(1024,h,w,64)
chips=field(483,h,w,27)
fans=field(22,h,w,3)
edge=.39+.11*fans+.045*field(93,h,w,7)
k=sat(((edge-y/h)+(.155*dust+.17*chips)*sat(y/18))*11)
k[:6]=1
k[-2:]=0
tone=18*dust+17*chips+6*fans+7*field(78,h,w,8)
dust=np.array([100,74,50])+tone[:,:,None]
Image.fromarray(np.clip(np.dstack((dust,255*k)),0,255).astype('B')).save(out/'Loose grains.png')

