"""Orange pedestrian barrier. All measurements in metres. Z is up."""
from workshop import *

def ballast(x,i):
    def section(inset,z):
        a=.090-inset
        b=.130-inset
        t=.012 if tier==2 else 0
        if t:
            pts=[(-a+t,-b),(a-t,-b),(a,-b+t),(a,b-t),(a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t)]
        else:
            pts=[(-a,-b),(a,-b),(a,b),(-a,b)]
        return [(x+j,k,z) for j,k in pts]
    base=section(0,0)
    shoulder=section(0,.042)
    top=section(.012,.055)
    for a,b,k in [(base,shoulder,'pad'+str(i)),(shoulder,top,'bevel')]:
        for j in range(len(a)):
            face([a[j-1],a[j],b[j],b[j-1]],k)
    face(top,'rubber',[(.5+(j-x)/.16,.5+k/.24) for j,k,z in top])

for i,s in enumerate((-1,1)):
    x=.8*s
    ballast(x,i)
    box((x-.03,-.03,.044),(x+.03,.03,.17),'socket'+str(i),'fblr')
    if tier:
        for z,k in [(.055,'ferrule'),(.15,'steel')][:tier]:
            box((x-.034,-.034,z),(x+.034,.034,z+.02),k,'fblrt' if z<.1 else 'fblru')
    x=.97*s
    box((x-.03,-.03,.12),(x+.03,.03,1.10),'post'+str(i),mapface={'t':'cap','u':'end'})
    # Folded galvanised saddles overlap the panel and the square tube.
    for z in (.674,.925):
        x=.921*s
        start=len(vertices)
        box((x-.039,-.036,z-.031),(x+.039,.036,z+.031),'steel',
            'fbtul' if s>0 else 'fbtur',{'f':'clamp','b':'clamp'})
        for pt in vertices[start:]:
            if pt.x*s>.95:pt.y*=.0299/.036
        if tier:
            rod((x,-.045,z),(x,.045,z),.0185,'nut',6,3,'bolt')
        if tier==2:
            rod((x,-.031,z),(x,-.038,z),.024,'steel',6,2,'cap')

for z,k in [(.17,'lower'),(1.04,'upper')]:
    box((-.94,-.03,z),(.94,.03,z+.06),k,'fbut')
for j in range(11):
    x=(j-5)*.16
    box((x-.013,-.013,.23),(x+.013,.013,.62),'rod'+str((j+j//3)%3),'fblr')
box((-.94,-.022,.62),(.94,.022,.98),'rim','fbut',{'f':'front','b':'rear'})
print('TOTAL',tier,count())
assert count()<=(228,342,456)[tier],count()
finish('Enamel and reflective sheeting',Path(work)/'pedbar.jpg')
