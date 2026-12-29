"""One steelwork bay in its original left-handed shoring arrangement.
Only the near and left posts receive knees. Preserve the open underpass.
"""
from workshop import *
span=1.84
def triangle(a,b,c,n,k,uvs=((0,0),(1,1),(0,1))):
    a,b,c=map(V,(a,b,c))
    if (b-a).cross(c-a).dot(n)<0:
        face([a,c,b],k,[uvs[0],uvs[2],uvs[1]])
    else:face([a,b,c],k,uvs)
def stiffener(origin,u,v,width,height,d,k):
    p,u,v=map(V,(origin,u,v))
    n=u.cross(v).normalized()
    offsets=[V((0,0,0)),u*width,v*height]
    a,b=[[p+o+s*d*n for o in offsets] for s in (-1,1)]
    triangle(*a,-n,k);triangle(*b,n,k)
    face((a[1],a[2],b[2],b[1]),'edge')
def girder(x,y,alongx,small=False):
    halfwidth=.056 if small else .083
    hh=.082 if small else .115
    mid=2.978 if small else 2.955
    for s in (-1,1):
        z=mid+s*(hh-.014)
        if alongx:box((-1.74,y-halfwidth,z-.014),(1.74,y+halfwidth,z+.014),'edge','fbut')
        else:box((x-halfwidth,-1.76,z-.014),(x+halfwidth,1.76,z+.014),'edge','lrut')
    if alongx:box((-1.74,y-.012,mid-hh+.027),(1.74,y+.012,mid+hh-.027),'web','fb')
    else:box((x-.012,-1.76,mid-hh+.027),(x+.012,1.76,mid+hh-.027),'web','lr')
def pier(x,y):
    box((x-.16,y-.16,0),(x+.16,y+.16,.05),'pad','fblrt')
    box((x-.148,y-.148,.049),(x+.148,y+.148,.069),'web','fblrt',{'t':'sole'})
    for s in (-1,1):
        Y=y+s*.101
        box((x-.098,Y-.019,.068),(x+.098,Y+.019,3.07),'column','fblr')
        stiffener((x+s*.013,y,.069),(s,0,0),(0,0,1),.124,.145,.008,'web')
        for e in (-1,1):
            p=V((x+.12*s,y+.12*e,.069))
            if tier:
                rod(p,p+V((0,0,.034)),.024,'nut',6,2,'stud')
                rod(p+V((0,0,.032)),p+V((0,0,.102)),.013,'stud',6 if tier==2 else 4,2,'nut')
            else:
                beam(p,p+V((0,0,.083)),.033,.033,'stud',2,cap='nut')
    box((x-.013,y-.084,.068),(x+.013,y+.084,3.07),'web','lr')
    box((x-.14,y-.14,3.07),(x+.14,y+.14,3.095),'edge',mapface={'t':'cap'})
    # Side cleats join the beam ends to each rolled upright.
    for s in (-1,1):
        X=x+s*.107
        box((X-.014,y-.086,2.815),(X+.014,y+.086,3.071),'dark','fblru',{'l':'cleat','r':'cleat'})
    sy=1 if y>0 else -1
    Y=y+.128*sy
    box((x-.073,Y-.012,2.815),(x+.073,Y+.012,3.071),'dark','fblru',{'f':'cleat','b':'cleat'})
    if tier==2:
        for z in (2.874,3.012):
            sx=1 if x>0 else -1
            rod((x,y+sy*.14,z),(x,y+sy*.157,z),.021,'dark',6,2,'stud')
            rod((x+sx*.121,y,z),(x+sx*.144,y,z),.021,'dark',6,2,'stud')
def knee(x,y,alongx):
    d=V((1,0,0) if alongx else (0,1,0))
    n=V((-d.y,d.x,0))
    vertical=V((0,0,1))
    a=V((x,y,2.245))+d*.08
    b=a+(d+vertical)*.61
    c=a+vertical*.61
    for s in (-1,1):
        p=s*.026*n
        triangle(a+p-d*.07,b+p,c+p-d*.07,s*n,'gusset')
    # Folded diagonal straps bear directly on the web and lower flange.
    axis=(b-a).normalized()
    u=n*.048
    v=axis.cross(n)*.0448
    sec=[-u-v,u-v,u+v,-u+v]
    A=[a+o-d*.04 for o in sec]
    B=[b+o for o in sec]
    for i in range(4):
        face((A[i-1],A[i],B[i],B[i-1]),'edge' if i%2 else 'column',[(0,0),(0,1),(1,1),(1,0)])
    if tier:
        for t in (.16,.84):
            pt=a+(b-a)*t
            s=-1 if (y if alongx else -x)<0 else 1
            rod(pt+s*.045*n,pt+s*.069*n,.021,'dark',6,2,'stud')
def roof():
    box((-1.74,-1.74,3.06),(.62,1.74,3.074),'rib','fblr')
    for z,s in ((3.074,1),(3.06,-1)):
        plate((-.56,0,z),(0,0,s),(0,1.74,0),(1.18,0,0),'deck')
    for k in range(7):
        x=-1.64+k*.32+.065
        shape=[(x-.065,3.0739),(x-.049,3.095),(x+.049,3.095),(x+.065,3.0739)]
        a,b=[[(X,Y,Z) for X,Z in shape] for Y in (-1.70,1.70)]
        for i in range(3):
            face((a[i],a[i+1],b[i+1],b[i]),'rib' if i==1 else 'deck',[(0,0),(0,1),(1,1),(1,0)])
        face(a[::-1],'dark');face(b,'dark')
for x in (-span,span):
    for y in (-span,span):pier(x,y)
print('piers',count())
for t in (-span,span):
    girder(0,t,True)
    girder(t,0,False)
    knee(-span,t,True)
    knee(t,-span,False)
for x in (-.62,.62):girder(x,0,False,True)
roof()
print('TOTAL',tier,count())
assert count()<=(778,1167,1556)[tier],count()
finish('Shoring and pressed galvanized deck',Path(work)/'framebay.jpg')
