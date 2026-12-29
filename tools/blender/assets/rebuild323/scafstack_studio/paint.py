"""Galvanized stock, exposed end grain, plate wraps, webbing and deep steel bores."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scaffold_studio'))
from finishes import Surface, image, tint, mix, np

s=Surface('scafstack',5885)
s.steel('Frame',(87,84,81),.52)
s.steel('Shoe',(148,139,128),.42)
s.timber('Wood',(164,117,71),6)
# Reserve five strips for plank edges and one patch for wider walking faces.
from PIL import Image
wood=np.array(Image.open(s.out/'Wood.png')).astype('f')
for row in range(5):
    offset=24*row
    wood[offset:offset+2]*=.39
    wood[offset+2]*=1.13
    wood[offset+23]*=.56
s.save('Wood',wood)

x,y,g,n=s.canvas(1024,192)
patches=.092*n(36,6)+.066*n(117,23)+.081*n(240,60)+.093*g
scratch=(np.abs(n(21,63))<.099)&(n(18,10)>.71)
grain=1+patches+.079*n(12,67)-.22*scratch
age=n(137,24)+.41*n(34,6)+.52*g
c=tint((148,145,139),grain)
c=mix(c,tint((110,65,36),1+.19*g),(age-2.14)*2.44)
c=mix(c,tint((218,210,200),1+.09*g),(-age-1.87)*2.)
s.save('Zinc',c)

x,y,g,n=s.canvas(224,192)
# V measures distance from the cut rim down the socket. The highlight and
# oxidation follow each rim segment even on the smallest tube mesh.
shade=np.clip(1-y*4.8,0,1)
c=tint((40,35,33),.18+.82*shade+.051*g)
rim=tint((196,179,155),1+.112*g+.091*n(22,11)+.16*np.exp(-abs(y-.027)*122))
rim=mix(rim,tint((91,62,38),1+.15*g),(n(32,12)+.59*g-1.28)*2.8)
edge=np.clip((.098+.004*n(14,3)-y)*170,0,1)
s.save('Bore',mix(c,rim,edge))

x,y,g,n=s.canvas(352,104)
p=np.hypot((x-.29)*1.83,(y-.84)*.65)+.013*n(17,5)+.004*g
lum=1+.139*np.sin(p*151)+.071*np.sin(p*304)+.081*g+.067*n(27,9)
lum-=.44*((np.abs(n(63,5))<.071)&(n(14,4)>1.41))
c=tint((160,118,78),lum)
# Folded galvanized tabs at each end of the plank.
for a in (.075,.925):
    falloff=np.hypot((x-a)*3.4,y-.49)
    tabs=tint((141,131,119),1+.112*g+.08*n(46,10)+.52*np.exp(-abs(falloff-.057)*125)-.56*(falloff<.039))
    c=mix(c,tabs,(np.abs(x-a)<.074))
s.save('End',c)

x,y,g,n=s.canvas(128,256)
w=np.minimum(x,1-x)
lum=1+.062*g+.063*n(12,37)+.033*np.sin(x*242)+.57*np.exp(-abs(w-.047)*69)
s.save('Band',tint((65,63,62),lum))

