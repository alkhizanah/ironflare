"""Closed head drums on two separate pallets with continuous cross bearers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from fabricate import *

def build(md):
    t=md.t
    def timber(x,y,z,w,d,h,kind,index=0):
        corners=[V((x+s*w/2,y+q*d/2,z)) for s,q in ((-1,-1),(1,-1),(1,1),(-1,1))]
        top=[p+Z*h for p in corners]
        if kind=='Deck':
            a=index%7
            lo,hi=(a+.008)/7,(a+.992)/7
            md.face(top,'Deck',[(lo,0),(hi,0),(hi,1),(lo,1)])
        elif kind!='Block':md.face(top,'Rough',[(0,0),(0,3),(1,3),(1,0)])
        if kind in ('Deck','Bearer'):md.face(corners[::-1],'Rough')
        for i in range(4):
            span=(corners[i]-corners[i-1]).length
            end=span==min(d,w) or (kind=='Deck' and i%2) or (kind!='Deck' and i%2==0)
            p=[corners[i-1],corners[i],top[i],top[i-1]]
            off=(index*.183+i*.119)%1
            if end:
                md.face(p,'End',[(off,0),(off+.42,0),(off+.42,h/span*.87),(off,h/span*.87)])
            else:
                md.face(p,'Rough',[(.038,off),(.038,off+span/.97),(.038+h*2.1,off+span/.97),(.038+h*2.1,off)])
    for row,(cy,d) in enumerate(((-.52,.96),(.5,1.0))):
        for i in range(3):
            y=cy+(i-1)*(d/2-.07)
            timber(0,y,0,2.2,.12,.024,'Skid',i+row)
            for j in range(3):
                timber((j-1)*1.03,y,.024,.14,.12,.061,'Block',i+j+row)
            timber(0,y,.085,2.2,.12,.024,'Bearer',i+row)
        for j in range(7):
            timber((j-3)*2.2/7,cy,.109,2.2/7-.028,d,.041,'Deck',j+row*3)
    assert md.triangles()==444
    def drum(x,y,m,angle,turn):
        origin=V((x,y,0))
        # A continuous spin profile with a trapped top seam and rolled heel.
        # Low receives the two hoop highlights baked into the body coat.
        prof=[(.301,.15),(.295,.165)]
        if t:
            for z in (.432,.716):
                prof.append((.295,z-.015))
                if t==2:prof.append((.306,z))
                prof.append((.295 if t==2 else .303,z+.012 if t==2 else z+.002))
        prof.extend([(.295,1.002),(.303,1.015),(.295,1.02),(.285,.994)])
        n=(14,16,20)[t]
        v=[V((cos(k*tau/n+turn),sin(k*tau/n+turn),0)) for k in range(n)]
        rings=[[origin+q*r+Z*z for q in v] for r,z in prof]
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            r0,z0=prof[i];r1,z1=prof[i+1]
            slope=(r0-r1)/(z1-z0)
            for k in range(n):
                j=(k+1)%n
                u0,u1=k/n,(k+1)/n
                v0,v1=(z0-.15)/.87,(z1-.15)/.87
                normal=[]
                for q in (v[k],v[j],v[j],v[k]):
                    normal.append((q*(1 if z1>z0 else -1)+Z*(slope if z1>z0 else -slope)).normalized())
                md.face([a[k],a[j],b[j],b[k]],m,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)],normal)
        md.face(rings[-1],m+' lid',[(.5+q.x*.498,.5+q.y*.498) for q in v])
        for size,off,h in ((.043,-.203,.024),(.024,.209,.015)):
            c=origin+V((cos(angle)*off,sin(angle)*off,.994))
            k=6
            low=[c+V((size*cos(angle+tau*j/k),size*sin(angle+tau*j/k),0)) for j in range(k)]
            high=[p+Z*h for p in low]
            for j in range(k):md.face([low[j-1],low[j],high[j],high[j-1]],'Zinc',[(0,.91),(1,.91),(1,.997),(0,.997)])
            md.face(high,'Zinc',[(.5+.49*(p.x-c.x)/size,.5+.49*(p.y-c.y)/size) for p in high])
    drum(-.52,-.5,'Red',.168,.227)
    drum(.52,-.5,'Ochre',2.843,1.667)
    drum(-.52,.5,'Slate',-.317,.57)
    drum(.52,.5,'Putty',3.548,-.951)
    props={m:(.461,.179) for m in ('Red','Ochre','Slate','Putty','Red lid','Ochre lid','Slate lid','Putty lid')}
    props['Zinc']=(.399,.64)
    md.save('Closed head drums',props)
run('054',build)

