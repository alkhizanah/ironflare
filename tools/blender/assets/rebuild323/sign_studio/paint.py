"""Reflective chevron film on a spun-edge zinc backplate."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scaffold_studio'))
from finishes import Surface, tint, mix, image, np, ImageDraw

s=Surface('sign',7724)
s.steel('Zinc',(154,152,148),.11)
s.steel('Tube',(89,87,86),.15)
s.steel('Rubber',(49,47,45),.045)
x,y,g,n=s.canvas(896,640)
lum=1+.052*n(17,11)+.057*n(72,56)+.037*n(211,126)+.046*g+.04*n(112,19)
chafe=n(112,86)+.52*g+.33*n(37)
back=tint((124,124,122),lum)
back=mix(back,tint((181,181,173),1+.17*g),.65*(chafe-1.77))
back=mix(back,tint((78,78,74),1+.07*g),.81*(-chafe-2.18))
s.save('Back',back)

x,y,g,n=s.canvas(1280,896)
# Folded left chevron with constant stroke width measured parallel to the road.
t=abs(y-.5)/.448
inner=.409+.445*t
outer=.151+.445*t
ink=(t<=1)&(x>outer)&(x<inner)
grain=1+.024*g+.018*n(59,46)+.014*n(7,7)+.017*np.sin(860*x+420*y)*np.cos(756*y)
color=mix(tint((242,170,0),grain),tint((27,26,25),grain+.054*g+.031*n(13,11)),ink)
dust=np.exp(-12*(1-y))*(.22+.083*n(12,6))
color=mix(color,(178,127,60),dust)
wear=n(329,193)+.55*g+.48*n(97,59)+1.4*np.exp(-36*(1-y))+.96*np.exp(-31*x)
color=mix(color,tint((87,71,51),1+.25*g),1.7*(wear-3.43))
im=image(color)
draw=ImageDraw.Draw(im)

def screw(d,a,b,r):
    for x,y,k,col in [(1,3,1.17,'#302b23'),(0,0,1.0,'#7d6e5b'),(-1,-1,.91,'#d8cebb'),
                      (0,1,.79,'#a49075'),(-1,-2,.61,'#c1b39d'),(-2,-3,.39,'#f3eee3')]:
        u=r*k
        d.ellipse((a+x-u,b+y-u,a+x+u,b+y+u),fill=col)
for u in (34,1246):
    for v in (33,863):
        screw(draw,u,v,9)
draw.line([(1001,765),(1098,689),(1133,660)],fill='#ffdb8a',width=1)
im.save(s.out/'Film.png')

x,y,g,n=s.canvas(320,128)
c=tint((192,187,177),1+.077*g+.067*n(13,5)+.033*n(42,4))
c*=1-.29*np.exp(-abs(np.minimum(x,1-x)-.277)*52)[:,:,None]
im=image(c)
draw=ImageDraw.Draw(im)
for i in (44,276):
    screw(draw,i,64,22)
im.save(s.out/'Saddle.png')

