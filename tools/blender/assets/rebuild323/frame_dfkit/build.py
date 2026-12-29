"""057. Model the occupied 4 m cells independently from the primary beam grid."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'formwork_dfkit')]
from sections import *
from steel import Mill,press,column

H=3.6
def node(i,j):return V((4*i-2,2-4*j,0))
CELLS={(i,j) for i in range(5) for j in range(3)}
SETBACK={(0,2),(4,2)}
DECKS=(CELLS-{(0,0)},CELLS-SETBACK-{(1,0),(2,1),(4,0)})
def structure(m):
    B=m.box
    t=m.t
    for i in range(6):
        for j in range(4):
            x,y,_=node(i,j)
            top=H if j==3 and i in (0,5) else 2*H
            B('stone',x-.30,x+.30,y-.30,y+.30,0,.137,'d')
            B('foot',x-.236,x+.236,y-.236,y+.236,.137,.168,'d')
            column(m,x,y,.168,top-.097,.282,.28)
            if t or i in (0,5) or j in (0,3):
                for dx in (-.184,.184):
                    for dy in (-.184,.184):
                        p=V((x+dx,y+dy,.168))
                        m.shaft('stud',p,p+Z*.073,.036,6 if t==2 else 4,'b',end='bolt',smooth=False)
                        if t==2:m.shaft('bolt',p,p+Z*.033,.05,6,'b',smooth=False)
            for level in ([H] if top==H else [H,2*H]):
                # A wide column head accepts incoming webs on each of four faces.
                B('shoe' if level==top else 'plate',x-.177,x+.177,y-.175,y+.175,level-.399,level-.094,'du' if level<top else 'd')
                if t:
                    B('flange',x-.19,x+.19,y-.19,y+.19,level-.426,level-.397,'u')
                if t==2:
                    for axis in [X,Y]:
                        for side in [-1,1]:
                            if not ((axis==X and ((i==0 and side==-1) or (i==5 and side==1))) or (axis==Y and ((j==0 and side==1) or (j==3 and side==-1)))):continue
                            for z in [level-.179,level-.314]:
                                c=V((x,y,z))+side*.172*axis
                                m.shaft('stud',c,c+side*.038*axis,.027,5,'b',end='bolt',smooth=False)
    print('columns',m.count())
    for level,cells in enumerate(DECKS):
        z=(level+1)*H
        members=set()
        for i,j in sorted(CELLS-(SETBACK if level else set())):
            members.update([((i,j),(i+1,j)),((i,j+1),(i+1,j+1)),((i,j),(i,j+1)),((i+1,j),(i+1,j+1))])
        assert len(members)==(34 if level else 38)
        for a,b in sorted(members):
            p=node(*a)+Z*(z-.241)
            q=node(*b)+Z*(z-.241)
            u=(q-p).normalized()
            m.rolled(p+u*.171,q-u*.171,.231,.292,.028,.025)
            if t:
                for r in (p+u*.199,q-u*.199):
                    m.bar('cap',r-u*.026,r+u*.026,.182,.238,'du',faces={'l':'plate','r':'plate'})
        for i,j in sorted(cells):
            x,y,_=node(i,j)
            cut=((i,j+1) not in cells,(i,j-1) not in cells)
            side=((i-1,j) not in cells,(i+1,j) not in cells)
            if t:cut=side=(True,True)
            press(m,x+.021,x+3.979,y-3.979,y-.021,z-.095,z,cut,side)
            if t:
                for d in ([2.] if t==1 else [1.333,2.667]):
                    m.rolled((x+.029,y-d,z-.187),(x+3.971,y-d,z-.187),.11,.184,.018,.016)
        print('floor',level,m.count())
    # Leave the original five sparsely braced bays open everywhere else.
    for level,i,j in [(0,1,0),(0,3,2),(1,0,0),(1,2,2),(1,4,0)]:
        x,y,_=node(i,j)
        if j:y-=4
        a,b=(.15,3.85) if (i+level)%2==0 else (3.85,.15)
        p=V((x+a,y,H*level+.134))
        q=V((x+b,y,H*(level+1)-.383))
        m.bar('brace',p,q,.082,.078)
        for r in (p,q):
            h=r.z+(.074 if r==p else -.026)
            B('brace',r.x-.108,r.x+.108,y-.062,y+.062,h-.092,h+.092,'lr')
    # Six spare beams lying west of the projecting three front bays.
    for k in range(6):
        x=1.20+.50*k
        m.rolled((x,-9.,3.72),(x,-7.,3.72),.246,.24,.029,.022,
                 flange='rail' if k%2==0 else 'tread',body='web' if k%2==0 else 'stud',caps=True)
    print('spares and bracing',m.count())

def stairs(m):
    B=m.box
    t=m.t
    for lev,x in enumerate([-2.,14.]):
        z=H*lev
        lo,hi=(z+H,z) if lev else (z,z+H)
        for k in range(12):
            left=x+.2+k*.3 if not lev else x+3.5-k*.3
            surface=z+(k+1)*.3
            B('tread',left+.004,left+.296,.26,1.64,surface-.071,surface,grain=1)
            if t:
                xlip=left+(.273 if lev else .023)
                B('edge',xlip-.019,xlip+.019,.267,1.633,surface-.082,surface+.002,'fb')
        for y in (.21,1.69):
            if lev:a,b=(x+.2,y,lo-.10),(x+3.8,y,hi+.016)
            else:a,b=(x+.2,y,lo+.02),(x+3.8,y,hi-.10)
            if t:m.rolled(a,b,.104,.30,.022,.022,caps=True)
            else:m.bar('flange',a,b,.104,.30,hide='')
        # The landings meet the flange at the top and bridge the 200 mm sill gap.
        xend=x+.2 if lev else x+3.8
        u=-1 if lev else 1
        l,r=sorted((xend,xend+u*.242))
        B('tread',l,r,.202,1.698,z+H-.094,z+H,'lr')
        for y in (.18,1.722):
            for j in range(4):
                v=x+.20+1.2*j
                h=lo+(hi-lo)*j/3
                B('rail',v-.028,v+.028,y-.028,y+.028,h-.064,h+1.021,'ud')
            for dh in ([.523,1.] if t else [1.]):
                m.bar('rail',(x+.182,y,lo+dh),(x+3.818,y,hi+dh),.051,.051,hide='')
    print('stairs',m.count())

def balustrades(m):
    t=m.t
    supports=set()
    def run(a,b,z):
        p=V((*a,z))
        q=V((*b,z))
        if (p-q).length<.1:return
        for dz in (.535,1.074):
            m.bar('rail',p+dz*Z,q+dz*Z,.056,.052,'')
        n=round((q-p).length/2)
        for j in range(n+1):
            v=p.lerp(q,j/n)
            supports.add(tuple(round(c,5) for c in v))
    for level in (1,2):
        z=level*H
        run((2 if level==1 else -2,2.05),(18,2.05),z)
        run((-2 if level==1 else 2,-10.05),(18 if level==1 else 14,-10.05),z)
        run((-2.05,-2 if level==1 else 2),(-2.05,-10 if level==1 else -6),z)
        run((18.05,2),(18.05,-10 if level==1 else -6),z)
    for x,y,z in sorted(supports):
        m.box('rail',x-.031,x+.031,y-.031,y+.031,z-.11,z+1.066,'du')
        if t==2:m.box('brace',x-.067,x+.067,y-.067,y+.067,z-.096,z-.045,'d')

def model(m):
    structure(m)
    stairs(m)
    balustrades(m)

if __name__=='__main__':build('057',(7212,11034,14712),model,Mill())
