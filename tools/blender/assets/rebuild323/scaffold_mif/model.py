"""Single-bay work platform with a six-rung ladder and split metal couplers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stock import ws,X,Y,Z,V,face,box,tube


def scaffold(t):
    n=(5,6,8)[t]
    px,py=1.927,.642
    for sx in (-1,1):
        x=sx*px
        for sy in (-1,1):
            y=sy*py
            box((x-.001,y,.013),(.148,.140,.026),'Feet',drop='z')
            tube((x,y,.024),(x,y,3.10),.037,(6,8,10)[t],'Yellow',(False,True))
            for i,z in enumerate((.211,1.914,2.53,3.035)):
                r=(.060,.065,.057,.056)[i]
                h=(.055,.070,.034,.043)[i]
                sides=4 if i==2 and not t else (5,6,7)[t]
                tube((x,y,z-h),(x,y,z+h),r,sides,'Coupler',(True,True))
                if (i==1 and t) or (i==0 and t==2):
                    tube((x,y,z-h-.038),(x,y,z-h),r*.91,5,"Coupler",(True,False))
                if i==1 or (i!=2 and t):
                    tube((x+.038*sx,y,z),(x+.072*sx,y,z),.025,4,'Bolt',(False,True),flat=True)
                if t==2 and i!=2:
                    tube((x,y+.032*sy,z),(x,y+.070*sy,z),.020,4,'Bolt',(False,True),flat=True)
        for z in (.211,1.914,3.035):
            tube((x,-py,z),(x,py,z),.026,n,'Yellow')
    for sign in (-1,1):
        y=sign*py
        for z in (.211,1.914,2.53,3.035):
            tube((-px,y,z),(px,y,z),.022 if z>2 else .026,n,'Yellow')
        # Upstand with a turned metal edging protecting the long cut.
        box((0,sign*.598,2.059),(3.775,.036,.193),'Boards','Ends',drop='zZ',sideuv=(.004,.505,.992,.237))
        box((0,sign*.598,2.160),(3.779,.048,.014),'Lip',drop='z')
    for j in range(4):
        y=(j-1.5)*.288
        box((0,y,1.972),(3.927,.281,.066),'Boards','Ends',sideuv=(.01,.25*j+.006,.98,.239))
        if t:
            for x in (-1.93,1.93):
                box((x,y,2.006),(.064,.282,.004),'Galvanized',drop='zXx')
    tube((-px,.677,.234),(px,.677,1.918),.025,n+1,'Galvanized')
    for x in (1.609,1.889):
        tube((x,-.69,.007),(x,-.69,1.93),.015,(4,5,6)[t],'Yellow')
    for j in range(6):
        z=.298+.299*j
        tube((1.609,-.69,z),(1.889,-.69,z),.013,(4,5,6)[t],'Yellow')
    for x in (1.609,1.889):
        tube((x,-.69,1.906),(x,-.619,1.906),.022,4,'Galvanized')


for name in sys.argv[sys.argv.index('--')+1:]:
    tier=ws.reset(name)
    scaffold(tier)
    print(name,ws.count())
    ws.export({'Coupler':(.59,.38),'Galvanized':(.57,.43),'Bolt':(.61,.44),'Feet':(.72,.31),'Yellow':(.67,)})
