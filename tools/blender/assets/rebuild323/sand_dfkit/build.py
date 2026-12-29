"""Asymmetric heap. The near shoulder is scooped out, with spoil slumped beneath."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from forge import *
from math import exp,hypot
from random import Random

def build(t):
    rng=Random(7136)
    # Sample more densely along the lip to preserve the indentation on mobile.
    angles=[-180,-154,-129,-108,-92,-83,-76,-69,-61,-49,-31,-11,9,34,65,94,123,150]
    levels=[(1,-.14),(.969,.002),(.807,.163),(.685,.415),(.527,.72),(.367,1.057),(.279,1.288),(.158,1.503),(.108,1.579)]
    if t:
        angles+=[-169,-140,-101,-87,-55,22,77,111]
        levels+=[(.43,.94)]
    if t==2:
        angles+=[-73,-38,45,166]
        levels+=[(.892,.059)]
    angles.sort()
    levels.sort(reverse=True)
    n=len(angles)
    # Physical radius from the measured crest to each point of the irregular toe.
    cx,cy=.42467,.20480
    toe=[]
    for deg in angles:
        a=deg*pi/180
        r=1+.032*sin(5*a+.55)+.037*sin(3*a+.4)+.021*sin(8*a+.58)+.041*sin(13*a-.4)
        toe.append((1.69*r*cos(a),1.60*r*sin(a)))
    extents=list(zip(*toe))
    toe=[[(c-min(v))/(max(v)-min(v))*(hi-lo)+lo for c,v,lo,hi in zip(p,extents,SPEC['lo'],SPEC['hi'])] for p in toe]
    rows=[]
    for j,(r,z) in enumerate(levels):
        row=[]
        for i,(a,b) in enumerate(toe):
            angle=angles[i]*pi/180
            radius=r
            if j>1:radius=r*(1+.024*sin(4*angle+z*3)+rng.uniform(-.026,.026))
            x=cx+(a-cx)*radius
            y=cy+(b-cy)*radius
            if j>1:
                x+=.019*r*sin(31*y+1.45*j)-.19*r*(z>1.4)
                y+=.017*r*cos(20*x-.2*j)
            if j==1:
                x+=.008*sin(11*angle);y+=.006*sin(7*angle)
            jitter=.008 if j<2 else (.025 if z>1.45 else .032)
            h=z+rng.uniform(-jitter,jitter) if j else z
            if j>=2:
                u=(x-.623+.107*(y+.59))/.335
                v=(y+.589)/.367
                # Stiff edge of the cut and rolled spoil on the apron.
                d=u*u+v*v
                k=max(0,1-d**1.34)**1.38
                h-=.192*k
                y+=.046*k
                h+=.076*exp(-((y+1.036)/.18)**2-((x-.687)/.315)**2)
            row.append((V((x,y,min(1.613,h))),((x+1.73)/3.46,(y+.005+1.67)/3.34)))
        rows.append(row)
    summit=(V((cx,cy,1.6222)),((cx+1.73)/3.46,(cy+.005+1.67)/3.34))
    tris=[]
    def patch(p):
        xyz,uv=zip(*p)
        # Flatten each local tangent plane for a constant grain size. Preserve
        # the projected centre and some continuity between adjoining facets.
        a,b,c=xyz
        n=(b-a).cross(c-a).normalized()
        spin=n.rotation_difference(Z)
        ctr=(a+b+c)/3
        chart=[ctr+(spin@(v-ctr)).lerp(v-ctr,.115) for v in xyz]
        us=[(v.x+1.73)/3.46 for v in chart]
        vs=[(v.y+1.675)/3.34 for v in chart]
        def fit(seq):
            off=max(0,.006-min(seq))-max(0,max(seq)-.994)
            return [v+off for v in seq]
        face(xyz,'sand',list(zip(fit(us),fit(vs))),True)
        tris.append(xyz)
    for i in range(n):
        l=(i+1)%n
        for j in range(1,len(rows)):
            a,b,c,d=rows[j-1][i],rows[j-1][l],rows[j][l],rows[j][i]
            if (a[0]-c[0]).length<(b[0]-d[0]).length:
                patch([a,b,c]);patch([a,c,d])
            else:patch([a,b,d]);patch([d,b,c])
        patch([rows[-1][i],rows[-1][l],summit])
    # Clods sit partly within the actual triangulated slope.
    def ground(x,y):
        q=V((x,y,0))
        for a,b,c in tris:
            m=(b-a).cross(c-a)
            if abs(m.z)<1e-7:continue
            f=(q-a).cross(c-a).z/m.z
            g=(b-a).cross(q-a).z/m.z
            if min(f,g,1-f-g)>=-1e-6:
                return a.z+f*(b.z-a.z)+g*(c.z-a.z)
        raise ValueError(q)
    spots=[(.37,-1.24,.073),(.178,-1.31,.051),(-.817,-.991,.047),(-.153,-1.225,.064),(.819,-1.084,.043),
           (-1.147,.21,.059),(.49,1.215,.056),(.99,-.311,.046),(-.341,1.183,.045),(-.624,-1.12,.038)]
    for x,y,r in spots[:(5,4,9)[t]]:
        p=V((x,y,ground(x,y)))
        loop=[]
        for j in range(4):
            a=j*pi/2+.286
            loop.append(p+r*V((cos(a)*1.16,sin(a),rng.uniform(-.35,.15))))
        for summit,sign in [(p+V((.13,-.08,.97))*r,1),(p-Z*r,-1)]:
            for j in range(4):
                face([loop[j-1],loop[j],summit][::sign],'pebble',[(0,0),(1,0),(.47,1)],True)
main(build)
