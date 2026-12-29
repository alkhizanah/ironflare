"""068. Interlocking Larsen sheets with a separate waler and corbel assembly."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'formwork_dfkit'))
from sections import *
from surface import Atlas,Material,np,tint,g,mix,sat
TOE=-7.2
HEAD=.392
GIRDERS=(-1.,-3.4,-5.8)
SEATS=(-3.2,-.6,2.,3.5)
COLUMNS=(-2.48,1.52)
class Excavation(Atlas):
    def __init__(self):
        super().__init__(2048,{'Scale':(.71,.23),'Weathering steel':(.75,.13),'Forgings':(.56,.25)},681)
        for i,k in enumerate(('soil','pit')):
            self.add(k,1024*i,0,1024,1344,'Scale')
        for i,k in enumerate(('web','flange','cap','return','lock')):
            self.add(k,0,1344+i*140,1520,140,'Scale' if k in ('return','lock') else 'Weathering steel')
        for i,k in enumerate(('post','upright')):
            self.add(k,1520+i*128,1344,128,704,'Weathering steel')
        for i,k in enumerate(('plate','bolt','knee')):
            self.add(k,1776,1344+i*234,272,234,'Forgings' if i<2 else 'Weathering steel')
    def uv(self,k,u,v):
        if k in ('post','upright'):u,v=v,1-u
        return super().uv(k,u,v)
    def paint(self,p):
        x,y,k,d=p.x,p.y,p.name,p.d
        e=p.e
        if k in ('pit','soil'):
            front=k=='pit'
            n=x*13%1
            # Unrolled U section. All four surfaces have equal chart density per metre.
            edge=np.minimum.reduce([abs(n-u) for u in (0,.18,.5,.68,1)])*(p.w-8)/13
            exposed=((n>.5)&(n<.68)) if front else (n<.18)
            recess=(n<.18) if front else ((n>.5)&(n<.68))
            flow=p.noise(3,55)
            bloom=p.noise(18,120)
            pits=1.26*p.stain+.74*p.m+.33*bloom+.41*flow
            grain=2.4*p.b+4*p.m+4*p.f+5*d+3.1*flow+3.2*bloom
            patina=tint([89,88,86] if front else [114,112,108],grain)
            # Burnish exposed fold lines, leave a dark scale edge on the protected side.
            light=10*exposed-11*recess+15*g(edge,.74)-9*g(edge-1.6,1.04)
            if front:
                for z in GIRDERS:light-=16*g(y-(HEAD-z+.15)/(HEAD-TOE),.042)
            light-=18*g(y,.034)
            leaf=sat((pits-2.16+.92*g(edge,1.65)+.32*exposed)*1.27)
            patina=mix(patina,tint([134,94,62],p.grain+8*d),leaf*.79)
            patina=mix(patina,tint([169,144,116],p.grain),sat((pits+1.39*g(edge,1.2)-3.44)*1.7))
            # Each channel has its own tide line, then dark embedded mud at the toe.
            bank=y-.82+.031*p.b+.018*p.m+.012*bloom+.015*p.f+.006*d
            oxide=sat(4.3*bank+.18*pits+.22)*sat(11*bank+1.11)
            black=sat(7.1*bank+.26*p.m+.28*p.f-.27)
            earth=tint([141,105,76],grain*1.65+12*p.f+10*d)
            earth=mix(earth,[75,57,47],black*.67)
            patina=mix(patina,earth,oxide)
            patina-=sat((y-.95)*15)[:,:,None]*7
            return patina+light[:,:,None]
        if k in ('return','lock'):
            dirt=sat((.21-x+.036*p.b+.014*p.stain)*6)
            v=mix(p.metal([61,60,59],1.28),tint([89,59,34],p.grain),dirt)
            v+=(22*g(y-.08,.029)-12*g(y-.12,.03)-31*g(y-.562,.078)+32*g(y-.666,.018))[:,:,None]
            if k=='return':
                # Side view of the seven crimped knuckles and the continuous rolled seam.
                for t in np.linspace(.046,.954,7):
                    a=(x-t)*7.6
                    b=(y-.538)*.32
                    r=np.hypot(a,b)
                    cut=(a>.01)&(b<-.002)
                    seam=np.where(cut,abs(a-.041)+abs(b+.014)*.5,abs(r-.057))
                    v=mix(v,[23,19,16],sat((.037-seam)*88))
                    v=mix(v,tint([161,130,93],p.grain),sat((.018-seam)*113))
            return v
        if k in ('post','upright'):
            # The rolled-section helper maps U along the member, here rotated.
            q=Material('vertical',p.h,p.w,670 if k=='post' else 674)
            v=q.metal([132,88,58] if k=='post' else [124,83,52],1.11)
            v+=(-28*g(q.y,.051)-27*g(q.y-1,.041)+20*g(q.y-.084,.013)+20*g(q.y-.918,.012))[:,:,None]
            if k=='post':
                for u in (.059,.941):
                    for t in (.284,.716):v=q.bolt(v,u,t,11,.65)
            return v.transpose((1,0,2))
        rgb={'cap':[119,88,67],'flange':[154,103,68],'web':[155,122,100],
             'plate':[144,100,74],'bolt':[79,62,49],'knee':[89,59,43]}[k]
        v=p.metal(rgb,1.12 if k!='bolt' else .56)
        v=mix(v,tint([168,99,52],p.grain*1.18),sat((p.m+.84*p.stain-.94)*.54))
        if k in ('web','plate','flange','cap'):
            v+=(-30*g(y,.16)-11*g(1-y,.1)+18*g(e-4,1.8)+5*p.stain)[:,:,None]
        if k=='plate':
            for u in (.241,.759):
                for w in (.253,.747):v=p.bolt(v,u,w,30,.75)
        if k=='bolt':v=p.bolt(v,.5,.5,91,.65)
        return v

def plates(m):
    # Two skins meet at the top cap and form a closed, folded toe.
    pitch=7.926/13
    lo=-3.963
    for j in range(13):
        a=lo+j*pitch
        points=[(a+u*pitch,v,(j+w)/13) for u,v,w in ((0,.097,0),(.32,.097,.18),(.50,-.20,.50),(.82,-.2,.68),(1,.097,1))]
        for (x,y,u),(xx,yy,v) in zip(points,points[1:]):
            for delta,n,k in ((0,-Y,'pit'),(.023,Y,'soil')):
                m.face(k,[(x,y+delta,TOE),(xx,yy+delta,TOE),(xx,yy+delta,HEAD),(x,y+delta,HEAD)],n,[(u,0),(v,0),(v,1),(u,1)])
            m.face('lock',[(x,y,TOE),(xx,yy,TOE),(xx,yy+.023,TOE),(x,y+.023,TOE)],-Z)
        # A folded hook and lap join each successive pair of sheets.
        for sign,base,f in [(-1,.097,.169),(1,-.177,.68)]:
            x=a+pitch*f
            outline=[(-.028,-.002),(-.028,.038),(.011,.044),(.022,.019),(.011,.011)]
            if m.t==2:outline.extend([(-.009,.017),(-.009,.031)])
            for (w,h),(u,v) in zip(outline,outline[1:]):
                d=V((sign*(v-h),w-u,0.))
                q=[(x+w,base+sign*h,z) for z in (TOE,HEAD)]+[(x+u,base+sign*v,z) for z in (HEAD,TOE)]
                m.face('lock',q,-sign*d)
            m.face('lock',[(x+w,base+sign*h,TOE) for w,h in outline[:4]],-Z)
    for s in (-1,1):
        m.block('lock',(s*3.977,-.04,-3.405),(.043,.32,7.59),'ud',{'r' if s==1 else 'l':'return'},grain=2)
        m.block('lock',(s*3.989,-.065,-3.405),(.022,.029,7.59),'ud')
    m.box('cap',-4,4,-.222,.12,.382,.48)
    print('sheet',m.count())

def structure(m):
    plates(m)
    for h in GIRDERS:
        m.rolled((-4,-.397,h),(4,-.397,h),.406,.375,.044,.048,caps=True)
        for x in SEATS:
            m.box('plate',x-.193,x+.193,-.63,-.578,h-.176,h+.176,'b')
            # A web stiffener bears against the plate, between the two flanges.
            m.box('knee',x-.039,x+.039,-.58,-.407,h-.145,h+.145,'udfb')
            pts=[V((x,-.19,h-.186)),V((x,-.526,h-.186)),V((x,-.19,h-.501))]
            for s in (-1,1):
                m.face('knee',[p+X*(s*.061) for p in pts],s*X,[(0,1),(1,1),(0,0)])
            for j,n in ((1,-Y-Z),(2,Y)):
                p,q=pts[j],pts[(j+1)%3]
                m.face('knee',[p-X*.061,p+X*.061,q+X*.061,q-X*.061],n)
            if m.t:
                for dx in (-.10,.10):
                    for dz in (-.086,.086):
                        p=V((x+dx,-.626,h+dz))
                        m.shaft('knee',p,p-Y*.052,.043,4 if m.t==1 else 6,'b',end='bolt',smooth=False)
    for x in COLUMNS:
        depth=-.632 if m.t==2 else -.654
        m.rolled((x,depth,-3.69),(x,depth,-1.098),.315,.192,.036,.052,up=Y,flange='post',body='upright',caps=True)
        if m.t==2:
            for h in (-1.25,-3.536):
                for dx in (-.069,.069):
                    p=V((x+dx,-.750,h))
                    m.shaft('bolt',p,p+Y*.027,.032,6,'a',smooth=False)

if __name__=='__main__':build('068',(1060,1590,2120),structure,Excavation())
