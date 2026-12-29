"""058. Open shoring bay with rolled knees and a seven-rib partial deck."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'formwork_dfkit'),str(D.parent/'frame_dfkit')]
from sections import *
from steel import Mill,press,column

def gusset(m,c,a,b,width,k):
    """Folded triangular plate with the two square edges concealed in the joint."""
    axis=a.cross(b).normalized()
    uv=[(0,0),(1,0),(0,1)]
    lands=[]
    for s in (-1,1):
        p=c+s*axis*width*.5
        m.face(k,[p,p+a,p+b],axis*s,uv)
        lands.append((p+a,p+b))
    m.face('flange',[*lands[0],*lands[1][::-1]],a.normalized()+b.normalized())

def knee(m,c,u,facing):
    # Match original 610 mm diagonal at the front and far left on X,
    # and at the near ends of both side beams on Y.
    p=c+.077*u
    lo=p-Z*.594
    hi=p+u*.594
    m.bar('web',lo-Z*.024,hi+u*.024,.114,.108)
    gusset(m,p+facing*.059,u*.598,-Z*.598,.024,'gusset')
    if m.t:
        m.bar('flange',lo-Z*.011+facing*.082,hi+u*.011+facing*.082,.027,.097)
        if m.t==2:
            gusset(m,p-facing*.061,u*.60,-Z*.60,.024,'gusset')
            for a,b in ((.145,.145),(.19,.586),(.596,.182),(.32,.321)):
                pos=p+facing*.068+u*(a*.598)-Z*(b*.598)
                m.shaft('stud',pos,pos+facing*.028,.021,5,'b',end='bolt',smooth=False)

def model(m):
    B=m.box
    t=m.t
    for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
        x,y=1.84*sx,1.84*sy
        B('stone',x-.16,x+.16,y-.16,y+.16,0,.078,'d')
        B('foot',x-.15,x+.15,y-.15,y+.15,.078,.101,'d')
        column(m,x,y,.101,3.07,.188,.203)
        B('cap',x-.14,x+.14,y-.14,y+.14,3.068,3.095)
        for a in (-.119,.119):
            for b in (-.119,.119):
                p=V((x+a,y+b,.101))
                if t==2:
                    m.shaft('stud',p,p+.11*Z,.016,4,'b',end='bolt',smooth=False)
                    m.shaft('stud',p,p+.041*Z,.027,6,'b',end='bolt',smooth=False)
                else:m.shaft('stud',p,p+.082*Z,.024,4 if not t else 6,'b',end='bolt',smooth=False)
        for u in (X*sx,Y*sy):
            c=V((x,y,2.917))
            f=.101 if abs(u.y)>.5 else .094
            m.bar('plate',c+u*(f-.003),c+u*(f+.025),.165,.304,'lu')
            if t:
                for z in (2.844,2.99):
                    p=V((x,y,z))+u*(f+.023)
                    m.shaft('stud',p,p+.029*u,.026,5,'b',end='bolt',smooth=False)
            # Cleat on the exposed face of the base, welded to the plate.
            foot=V((x,y,.101))
            origin=foot+u*(.096 if abs(u.y)>.5 else .009)
            gusset(m,origin,u*(.052 if abs(u.y)>.5 else .135),Z*.128,.024,'flange')
            if t:
                gum=foot-u*(.096 if abs(u.y)>.5 else .009)
                gusset(m,gum,-u*(.052 if abs(u.y)>.5 else .135),Z*.128,.023,'flange')
    print('posts',m.count())
    for s in (-1,1):
        v=s*1.84
        m.rolled((-1.831,v,2.943),(1.831,v,2.943),.164,.226,.025,.022)
        m.rolled((v,-1.741,2.943),(v,1.741,2.943),.171,.226,.025,.022)
        knee(m,V((-1.84,v,2.838)),X,s*Y)
        knee(m,V((v,-1.84,2.838)),Y,s*X)
        m.rolled((s*.62,-1.764,2.97),(s*.62,1.764,2.97),.118,.17,.019,.017)
    print('joists',m.count())
    press(m,-1.758,.62,-1.762,1.762,3.055,3.095)
if __name__=='__main__':build('058',(778,1167,1556),model,Mill(True))
