"""Twenty open scaffold pipes and five boards on a pair of steel skids."""
from pathlib import Path
import sys
from random import Random
from math import tau
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scaffold_mif'))
from stock import ws,box,V,X,Y,Z,face,rings


def pipe(i,j,t):
    rng=Random(207+5*j+i)
    left=-2.012+rng.uniform(.01,.166)
    right=2.006-rng.uniform(.02,.168)
    y=.619-i*.124-(j%2)*.055
    z=.16+.111*j
    a,b=V((left,y,z)),V((right,y,z))
    sides=(8,12,16)[t]
    # Reverse the bore normal so the open interior shades independently.
    for key,rad,inward in [('Zinc',.060,False),('Bore',.0515,True)]:
        p,q=rings(a,b,rad,sides,tau/4)
        for k in range(sides):
            low,high=k/sides,(k+1)/sides
            if not inward:
                row=(i*2+j*3)%5
                low=(row+.015+.97*low)/5
                high=(row+.015+.97*high)/5
            quad=[p[k-1],p[k],q[k],q[k-1]]
            uv=[(0,low),(0,high),(1,high),(1,low)]
            if inward:
                quad.reverse()
                uv.reverse()
            face(quad,key,uv=uv,smooth=True)
    for centre,n in [(a,-X),(b,X)]:
        uv=[(0,0),(1,0),(1,1),(0,1)]
        face([centre+.0625*((2*u-1)*Y+(2*v-1)*Z) for u,v in uv],'Rim',n,uv)


def planks(t):
    for i,(left,right) in enumerate([(-2.02967,1.876),(-1.866,2.01356),(-1.998,1.954),(-1.936,1.985),(-1.981,1.899)]):
        y=-.207 if i<3 else -.529
        z=.141+.083*(i%3)
        y0,y1=y-.148,y+.148
        z0,z1=z-.041,z+.041
        start=len(ws.faces)
        box(((left+right)/2,y,z),(right-left,.296,.082),'Timber','Endgrain',sideuv=(0,i*.2+.005,1,.19))
        for k in range(start,start+2):
            ws.corners[k]=[(x,(i+.045+.91*v)*.2) for x,v in ws.corners[k]]
        if t:
            for x in (left+.042,right-.042):
                # Thin raised steel end protections on the wearing surface.
                box((x,y,z1+.001),(.079,.295,.002),'Zinc',drop='yzY')
        if t==2:
            for x in (left+.0055,right-.0055):
                box((x,y1-.018,z),(.011,.037,.082),'Zinc',drop='Zz')


def skids(t):
    for x in (-1.5,1.5):
        box((x,0,.05),(.14,1.5,.1),'Channels',drop='z')
        for y in (-.715,-.022,.715):
            box((x,y,.33),(.096,.060 if y<0 and abs(y)<.1 else .07,.46),'Channels',drop='z')
        # The band bears on the top crowns. The return bends run down to
        # the two steel uprights on the tube compartment only.
        outline=[(.007,.367),(.007,.498),(.023,.539),(.055,.554),(.574,.554),(.633,.54),(.678,.488),(.68,.361)]
        if t:
            outline=[(.007,.367),(.007,.491),(.010,.514),(.020,.534),(.041,.550),(.068,.554),(.574,.554),(.613,.546),(.633,.54),(.66,.52),(.678,.488),(.68,.361)]
        for (y0,h0),(y1,h1) in zip(outline,outline[1:]):
            face([(x-.044,y0,h0),(x+.044,y0,h0),(x+.044,y1,h1),(x-.044,y1,h1)],'Strap')
        box((x,.616,.545),(.113,.072,.025),'Channels',drop='z')
        if t:
            box((x,.619,.555),(.088,.038,.01),'Strap',drop='z')
        if t==2:
            for y in (-.022,.715,-.715):
                box((x,y,.119),(.111,.063,.044),'Channels',drop='z')


for name in sys.argv[sys.argv.index('--')+1:]:
    t=ws.reset(name)
    for j in range(4):
        for i in range(5):
            pipe(i,j,t)
    planks(t)
    skids(t)
    print(name,ws.count())
    ws.export({'Bore':(.93,), 'Zinc':(.53,.46), 'Channels':(.66,.41), 'Strap':(.49,.5),'Rim':(.57,.34,True)})
