"""Four wall forms seated on independent kickers and push-pull props."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sitekit as m
from sitekit import face,block,beam,lathe,V,X,Y,Z,cos,sin,tau

def bolt(o,axis,r,d,n,mat='pin'):
    lathe(V(o),axis,[(0,r),(d,r)],n,mat,'t',soft=False)
def tie(x,z,t):
    # Washer, hex nut and silver threaded tip. The cheapest washer is flush.
    o=V((x,-.074,z))
    if t:
        lathe(o,-Y,[(0,.072),(.016,.071)],8 if t==1 else 9,'tie','t')
    else:
        p=[o+V((.071*cos(j*tau/8),-.004,.071*sin(j*tau/8))) for j in range(8)]
        face(p,'tie',[(.5+.484*cos(j*tau/8),.5+.484*sin(j*tau/8)) for j in range(8)])
    bolt(o-Y*(.014 if t else .003),-Y,.036,.04,6 if t else 5,'pin')
    if t==2:bolt(o-Y*.052,-Y,.019,.035,5,'silver')
def panels(t):
    for i in range(4):
        m.region='shutters'
        a=i-2;b=a+.994
        l,r=a+.064,b-.064
        block(((a+b)/2,-.037,1.53),(r-l,.074,2.932),'dark','lrtu','ply'+str(i),rear='ply'+str(i+4))
        for x in (a+.032,b-.032):
            beam((x,-.023,0),(x,-.023,3.06),.164,.064,'right' if x<l else 'left',ends='t')
        for z in (.034,1.527,3.026):
            beam((l,-.024,z),(r,-.024,z),.153,.068,'chipped')
        for z in (.362,.777,1.069,1.897,2.242):
            block(((r+l)*.5,.024,z),(r-l,.049,.036),'wear','flr')
        m.region='ties'
        for x in (a+.295,b-.295):
            for z in (.95,2.45):tie(x,z,t)
    m.region='walers'
    for z in (.685,2.385):
        beam((-2,.119,z),(2,.119,z),.143,.139,'waler',ends='bt',corners=.009 if t else 0)
        for x in (-1.5,-.5,.5,1.5):
            block((x,.2,z),(.171,.029,.17),'brace','f',rear='plate')
            if t==2:
                for u in (-.039,.039):
                    if abs(x+u)>1 and abs(x+u)<1.5:continue
                    bolt((x+u,.212,z),Y,.024,.026,5)
def jacks(t):
    m.region='props'
    for side,x0,y,z in ((-1,1,-.157,2.05),(1,1.45,.251,2.37)):
        for x in (-x0,x0):
            foot=V((x,.866*side,.116));head=V((x,y,z))
            a=head-foot;L=a.length;n=(6,6,9)[t]
            block((x,.852*side if side==1 else -.848,.027),(.304,.304,.054),'brace','u',top='pad')
            block(foot-Z*.018,(.133,.134,.097),'socket','u')
            block(head-Y*side*.024,(.129,.135,.154),'socket','')
            # Separate tube and adjustment sleeve, with a threaded spindle.
            raw=[(0,.046),(.406,.046),(.4061,.063),(.573,.063),(.574,.036),(.689,.036),(.69,.041),(1,.041)]
            mats=['zinc','dark','collar','dark','thread','brace','zinc']
            if not t:
                raw=[(0,.045),(.408,.045),(.411,.064),(.571,.064),(.575,.037),(1,.037)]
                mats=['zinc','dark','collar','dark','zinc']
            lathe(foot,a,[(f*L,r) for f,r in raw],n,mats,soft=True)
            if side==1:
                toe=V((x,.758,.071));hinge=V((x,.224,.681))
                lathe(toe,hinge-toe,[(0,.032),((hinge-toe).length,.032)],n,'zinc')
                if t:block(hinge,(.102,.089,.099),'socket')
            if t:
                for q in (head,foot):
                    lathe(q-X*.086,X,[(0,.028),(.172,.028)],6,'silver','bt')

def deck(t):
    m.region='catwalk'
    for x in (-1.9,-.65,.65,1.9):
        beam((x,.043,2.78),(x,.861,2.78),.065,.067,'brace',ends='t')
        beam((x,.127,2.416),(x,.64,2.768),.048,.046,'brace')
        beam((x,.83,2.776),(x,.83,3.775),.051,.051,'rail',ends='t')
        if t==2:block((x,.832,2.817),(.086,.086,.082),'socket')
    for i in range(3):
        y=.212+i*.238
        beam((-1.976,y,2.847),(1.976,y,2.847),.228,.072,'wood',ends='bt')
    beam((-1.948,.794,2.932),(1.948,.794,2.932),.035,.118,'wood',ends='bt')
    for z in (3.334,3.748):
        beam((-1.928,.816,z),(1.928,.816,z),.052,.054,'rail',ends='bt')
def build(t):
    panels(t);jacks(t);deck(t)
m.make(build)
