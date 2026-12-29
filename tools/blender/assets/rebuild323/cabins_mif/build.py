"""Five prefabricated site offices. Dimensions, doorways and stair pitch follow the game."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import geometry as geo
from geometry import face,box,quad
materials={
    'Folded_panels':(.66,.04,.2),'Column':(.58,.28,.24),'Zinc':(.56,.39,.25),
    'Sky_trim':(.44,.15,.2),'Safety':(.54,.16,.09),'Enamel':(.44,.09,.21),
    'Seal':(.83,0,.14),'Latch':(.37,.48,.34),'Smoke_glass':(.29,.09,.17),
    'Door':(.57,.12,.2),'Tread':(.65,.37,.23)}
def inset(x,y,z,w,h,side,profile,center):
    # Depth increases toward the viewer. A sloping gasket returns to recessed glazing.
    last=None
    for edge,depth,m in profile:
        ring=[(x-side*i*(w/2-edge),y+side*depth,z+j*(h/2-edge)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        if last:
            for i in range(4):
                k=(i+1)%4
                face([last[i],last[k],ring[k],ring[i]],m)
        last=ring
    face(last,center)
def window(x,y,z,w,h,side,split=False):
    profile=[(0,-.005,None),(0,.071,'Enamel'),(.069,.071,'Enamel'),(.083,.03,'Seal')]
    if geo.level:
        profile[1:2]=[(0,.061,'Enamel'),(.011,.071,'Enamel')]
        profile.insert(-1,(.069,.044,'Enamel'))
    if geo.level==2:profile.insert(-1,(.078,.044,'Seal'))
    inset(x,y,z,w,h,side,profile,'Smoke_glass')
    if split:
        box((x,y+side*.045,z),(.055,.029,h-.112),'Enamel','tub')
        if geo.level:
            box((x,y+side*.035,z),(.083,.014,h-.126),'Seal','tub')
    box((x,y+side*.046,z-h/2-.008),(w+.046,.088,.04),'Enamel','b' if side==-1 else 'f')
def cabin(x,z):
    geo.section='Units'
    box((x,1,z+1.654),(3.84,5.84,3.036),'Folded_panels','tu')
    box((x,1,z+.08),(3.96,5.98,.16),'Column')
    box((x,1,z+3.256),(3.96,5.98,.232),'Sky_trim',mats={'u':'Column'})
    for s in (-1,1):
        for t in (-1,1):
            box((x+1.9*s,1+2.9*t,z+1.65),(.16,.16,3.02),'Column','tu')
            if z>0:box((x+1.876*s,1+2.876*t,z-.014),(.179,.179,.034),'Column','tu')
            if z==0:
                box((x+1.887*s,1+2.887*t,.032),(.244,.244,.064),'Zinc','u')
            if geo.level:
                box((x+1.908*s,1+2.91*t,z+.155),(.174,.177,.175),'Zinc','u')
                box((x+1.908*s,1+2.91*t,z+3.073),(.174,.177,.14),'Zinc','t')
            if geo.level==2:
                for height in (.158,3.075):
                    box((x+1.91*s,1+3.004*t,z+height),(.055,.012,.055),'Latch','b' if t==-1 else 'f')
        if geo.level:
            box((x,1+2.991*s,z+3.287),(3.963,.028,.036),'Sky_trim','f' if s==1 else 'b')
            box((x+1.984*s,1,z+3.287),(.028,5.99,.036),'Sky_trim','l' if s==1 else 'r')
    # Standing seams on the long panels stop at the rolled base flashing.
    for side in (-1,1):
        for k in range(-2,3):
            yy=1+k*5.84/6
            xx=x+side*1.92
            for x1,x2,y1,y2 in [(0,.021,-.023,0),(.021,0,0,.023)]:
                a,b=(xx+x1*side,yy+y1),(xx+x2*side,yy+y2)
                if side<0:a,b=b,a
                face([(*a,z+.16),(*b,z+.16),(*b,z+3.14),(*a,z+3.14)],'Folded_panels',[(.107,0),(.121,0),(.121,1),(.107,1)])
    if geo.level==2 or z!=0:
        for i in range(-2,3):
            box((x+i*.648,1,z+3.38),(.045,5.94,.02),'Sky_trim','u')
    geo.section='Windows'
    window(x-1.105,-1.92,z+1.815,1.129,1.139,-1,True)
    window(x+1.36,-1.92,z+1.915,.662,1.014,-1)
    for dx in (-.925,.875):window(x+dx,3.92,z+1.825,1.15,1.072,1)
    geo.section='Doors'
    inset(x+.26,-1.92,z+1.29,1.115,2.26,-1,[(0,-.01,None),(0,.072,'Column'),(.055,.072,'Column'),(.074,.046,'Seal')],'Door')
    inset(x+.26,-1.966,z+1.8,.483,.493,-1,[(0,-.004,None),(0,.023,'Column'),(.027,.023,'Column'),(.039,.009,'Seal')],'Smoke_glass')
    box((x+.608,-1.978,z+1.22),(.071,.032,.203),'Latch','b')
    box((x+.553,-2.011,z+1.251),(.158,.053,.036),'Latch')
    if geo.level:
        for h in (.37,1.23,2.24):box((x-.229,-1.985,z+h),(.032,.033,.128),'Zinc','b')
        box((x+.26,-1.994,z+.168),(1.012,.107,.037),'Zinc','ub')
        box((x+.608,-1.997,z+1.177),(.026,.016,.037),'Seal','b')
def strut(a,b,y,thick,h,m,ends=False):
    p=[(x,y+q*thick/2,z+s*h/2) for x,z in [a,b] for q,s in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for i in range(4):
        j=(i+1)%4
        face([p[i],p[j],p[j+4],p[i+4]],m)
    if ends:
        face(p[3::-1],m)
        face(p[4:],m)
def footing(x,y,height,width):
    box((x,y,.016),(.26,.246,.076),'Zinc')
    box((x,y,(height-.027)/2),(width,width,height+.027),'Column','tu')
    if geo.level:
        box((x,y,.031),(.175,.175,.115),'Zinc','u')
        if geo.level==2:
            for dx in (-.1,.1):box((x+dx,y-.084,.07),(.035,.036,.032),'Latch','u')
def landing():
    geo.section='Landing'
    for i in range(14):
        box((-2.05+(i+.5)*12.3/14,-2.897,3.356),(12.3/14-.007,1.754,.088),'Zinc','rl',{'t':'Tread','u':'Tread'})
    # Continuous deep I-beam, open between cross joists.
    for y in (-3.763,-2.062):
        box((4.1,y,3.231),(12.3,.096,.252),'Zinc','tu')
        for z in (3.10,3.36):box((4.1,y,z),(12.34,.177,.037),'Column')
    for i in range(8):
        x=-1.99+i*12.18/7
        box((x,-2.9,3.22),(.128,1.703,.21),'Column','tfb')
        if geo.level:box((x,-2.9,3.118),(.166,1.61,.027),'Zinc','fb')
    for x in (-2,2,6,10.2):
        footing(x,-3.69,3.1,.14)
        box((x,-3.69,3.056),(.245,.24,.068),'Zinc','t')
    geo.section='Handrails'
    for i in range(7):
        x=-2.05+i*2.05
        box((x,-3.798,3.915),(.063,.063,1.106),'Safety','tu')
        box((x,-3.81,3.236),(.155,.08988,.203),'Zinc','b')
        if geo.level:
            box((x,-3.798,3.485),(.093,.09,.128),'Safety','u')
            for dx in (-.045,.045):
                for dz in (-.055,.055):box((x+dx,-3.843,3.236+dz),(.034,.0238,.034),'Latch','b')
    for z,w,h in [(4.465,.067,.067),(3.96,.043,.043),(3.478,.037,.151)]:
        box((4.1,-3.796,z),(12.36,w,h),'Safety')
        box((10.247,-2.918,z),(w,1.766,h),'Safety')
    for x in (10.247,-2.05):box((x,-2.05,3.918),(.068,.068,1.16),'Safety','u')
def stairs():
    geo.section='Stairs'
    for i in range(12):
        x=-8.95+i*.6;z=.26+i*3.4/12
        box((x,-2.91,z),(.6,1.552,.074),'Zinc','fb',{'t':'Tread','u':'Tread'})
        if geo.level:
            box((x-.273,-2.91,z+.022),(.056,1.55,.048),'Latch','r')
        for y in (-2.17,-3.65):
            box((x-.025,y,z-.083),(.539,.112,.106),'Column','t')
            if geo.level==2:
                box((x-.189,y,z-.148),(.16,.111,.061),'Zinc','t')
    for y in (-2.10,-3.73):
        strut((-9.248,.132),(-2.023,3.242),y,.092,.292,'Zinc',True)
        for dz in (-.132,.132):
            strut((-9.248,.132+dz),(-2.023,3.242+dz),y,.134,.037,'Column',True)
        box((-9.154,y,-.01706),(.31384,.236,.14),'Zinc')
        for dy in (-.087,.087):
            box((-9.247,y+dy,.075),(.041,.04,.045),'Latch','u')
        box((-9.133,y,.079),(.242,.163,.174),'Column','u')
        box((-2.087,y,3.208),(.214,.172,.237),'Zinc')
        for xx in (-2.169,-2.028):
            for zz in (3.16,3.25):
                box((xx,y+(-.089 if y<-3 else .089),zz),(.041,.02,.041),'Latch','b' if y<-3 else 'f')
        for i in (0,1,2):
            x=-7.15+i*2.4
            if y>-3 and i==2:continue
            height=.896+i*1.033
            footing(x,y,height,.097)
        for i in range(4):
            x=-9.25+2.4*i;z=.132+i*3.11/3
            top=1.164+i*(4.465-1.164)/3
            box((x,y,(z+top)*.5),(.057,.057,top-z),'Safety','tu')
            box((x,y,z+.075),(.093,.146,.183),'Zinc','u')
        for dz,h in [(0,.066),(-.527,.044)]:
            strut((-9.25,1.164+dz),(-2.05,4.465+dz),y,h,h,'Safety',True)
            box((-2.05,(y+(-3.798 if y<-3 else -2.05))/2,4.465+dz),(h,.102,h),'Safety','fb')
        if geo.level==2:
            for i in range(12):
                x=-8.95+i*.6;z=.132+(.3+i*.6)*3.11/7.2
                box((x,y+(-1 if y<-3 else 1)*.053,z),(.048,.022,.048),'Latch','b' if y<-3 else 'f')
def build(level):
    for x,z in [(0,0),(4.1,0),(8.2,0),(2.05,3.4),(6.15,3.4)]:cabin(x,z)
    landing()
    stairs()
geo.make('050',materials,build)
