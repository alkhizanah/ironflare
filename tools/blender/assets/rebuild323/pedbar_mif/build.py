"""Pedestrian barrier. Four clamps bridge the panel ends and the square-tube posts."""
import sys
from pathlib import Path
from math import pi,tau,sin,cos
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cabins_mif'))
import geometry as g
from geometry import box,face
materials={m:(.59,.07,.17) for m in ['Post0','Post1','Tube','Picket']}
materials.update(Chevron=(.48,.17,.075),Ballast=(.84,0,.19),Socket=(.68,.23,.18),Clip=(.49,.44,.33),Steel=(.44,.47,.24))
def foot(x):
    a=[(x+i*.09,j*.13,0) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    b=[(u,v,.042) for u,v,_ in a]
    c=[(x+(u-x)*.88,v*.91,.055) for u,v,_ in a]
    for p,q in [(a,b),(b,c)]:
        for i in range(4):
            j=(i+1)%4
            face((p[i],p[j],q[j],q[i]),'Ballast')
    face(c,'Ballast')
    if g.level:face(a[::-1],'Ballast')
def fastener(x,z,s,n):
    a=[(x+.017*cos(tau*i/n),s*.039,z+.017*sin(tau*i/n)) for i in range(n)]
    b=[(u,s*.05,w) for u,_,w in a]
    for i in range(n):
        j=(i+1)%n
        p=[a[i],a[j],b[j],b[i]]
        face(p if s<0 else p[::-1],'Steel')
    p=b if s<0 else b[::-1]
    face(p,'Steel',[(.5+(u-x)/.036,.5+(w-z)/.036) for u,_,w in p])
def build(level):
    for i,s in enumerate((-1,1)):
        g.section='Feet'
        foot(s*.8)
        box((s*.8,0,.111),(.061,.059,.125),'Socket','tu')
        if level:
            box((s*.8,0,.175),(.073,.073,.036),'Socket','u')
            box((s*.8,0,.063),(.08,.08,.022),'Socket','u')
        g.section='Uprights'
        box((s*.97,0,.61),(.06,.06,.98),'Post'+str(i),mats={'t':'Steel','u':'Socket'})
        if level:box((s*.971,0,1.075),(.055,.066,.049),'Steel','u')
        g.section='Panel clamps'
        for z in (.678,.922):
            box((s*.929,0,z),(.084,.081,.067),'Steel','r' if s==1 else 'l',mats={'f':'Clip','b':'Clip'})
            if level:
                fastener(s*.929,z,-1,6 if level==2 else 4)
                if level==2:fastener(s*.929,z,1,6)
    g.section='Rails'
    for z in (.2,1.07):box((0,0,z),(1.882,.058,.06),'Tube','rl')
    for i in range(-5,6):box((i*.16,0,.425),(.026,.026,.394),'Picket','tu')
    g.section='Reflector'
    box((0,0,.8),(1.882,.044,.36),'Tube','rl',mats={'f':'Chevron','b':'Chevron'},uv={'b':[(1,0),(0,0),(0,1),(1,1)]})
    if level:box((0,0,.62),(1.883,.05,.015),'Tube','rlt')
g.make('067',materials,build)
