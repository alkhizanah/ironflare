"""Reflective chevron film, weathered zinc folds and kicked-up road dust."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scaffold_mif'))
from materials import Bake,np

b=Bake('076')
n=b.noise


def bolt(pic,x,y,w,h,rad):
    d=np.hypot((x-.5)*w,(y-.5)*h)
    shading=146-74*(y-.5)*h/rad-29*(x-.5)*w/rad
    shading+=n(b.w,b.h)*8-42*(d>rad*.77)
    pic-=np.exp(-(d/rad)**2*.63)[:,:,None]*106
    pic[d<rad]=([12,8,1]+shading[:,:,None])[d<rad]


x,y=b.tile(1024,720)
grain=5*n(1024,720)+3*n(141,90)+1.3*n(24,18)
prism=np.sin(x*926+y*651)*np.sin(x*925-y*650)
film=[243,169,1]+(grain+7*prism)[:,:,None]
# Tip and notch at 16% and 41% of total width including the folded sheet.
a=np.abs(y-.5)/.462
p=.149+.433*a
mask=(x>=p)&(x<p+.258)&(a<1)
film[mask]=([24,24,23]+(.5*grain+1.1*prism)[:,:,None])[mask]
dust=n(187,147)+.56*n(89,65)+.32*n(644,462)
corners=np.maximum(0,(np.abs(x-.5)-.31)*4.5)
film[(dust>3.07-1.56*corners*y**10)&(y>.8)]*=.53
film[(np.abs(y+.91*x-1.60)<.0012)&(x>.808)&(x<.94)]+=75
film-=np.exp(-np.minimum.reduce([x,1-x,y,1-y])*333)[:,:,None]*62
bolt(film,.5+np.abs(x-.5)-.468,.5+np.abs(y-.5)-.463,1024,720,8)
b.save('Film',film)
x,y=b.tile(800,560)
patina=5*n(23,24)+4*n(130,80)+4*n(149,6)+7*n(800,560)
water=n(46,41)+.32*n(211,141)
patina+=14*((water>1.61)&(water<2.28))+12*(n(800,560)>1.76)
patina-=34*np.exp(-np.minimum.reduce([x,1-x,y,1-y])*157)
patina-=50*np.exp(-((np.abs(x-.5)-.387)/.044)**2)*np.clip((y-.46)*26,0,1)
b.save('Back',[126,125,121]+patina[:,:,None])
x,y=b.tile(640,52)
edges=np.minimum(y,1-y)
b.save('Fold',b.metal([177,174,170])+(35*np.exp(-((edges-.09)/.043)**2)-37*np.exp(-edges*21))[:,:,None])
x,y=b.tile(256,144)
arm=b.metal([204,188,171])+(-47*np.exp(-np.minimum(y,1-y)*24)+40*np.exp(-((y-.04)/.02)**2))[:,:,None]
bolt(arm,x,y,256,144,38)
b.save('Lug',arm)
b.save('Saddle',b.metal([201,192,181]))
x,y=b.tile(64,688)
wear=n(52,444)+n(36,138)*.7+.31*n(31,27)
dust=np.clip(wear+2.55*y**7-2.28,0,1)
shade=7*n(26,93)+6*n(64,650)+4*n(15,8)+52*dust
shade+=30*np.exp(-np.minimum(x,1-x)*46)+47*np.exp(-y*4)
b.save('Posts',[77,77,78]+shade[:,:,None]+dust[:,:,None]*[50,26,2])
x,y=b.tile(256,84)
dust=np.clip(n(140,48)+n(54,24)*.6+2.9*y**7-1.98,0,1)
b.save('Rubber',[48,47,47]+(9*n(256,84)+5*n(12,6)+7*n(35,18))[:,:,None]+dust[:,:,None]*[137,104,71])
