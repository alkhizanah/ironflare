"""Compare medians in the same material areas of the orientation sheets and studio shots."""
from pathlib import Path
import os
import numpy as np
from PIL import Image
import sys
from math import radians,cos,sin
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from review_cameras import ANGLES,CUSTOM
root=Path(os.environ.get('IRONFLARE_REVIEW',Path.home()/'ssd/ironflare/rebuild323'))/'asset'
ref=Path('zig-out/environment-review/rebuild323/references')
ident=sys.argv[1]
shot=Image.open(next(ref.glob(ident+'-*.png'))).convert('RGB')
h,d={'062':(1.16,1.0),'063':(8.997,3.4802),'064':(2.4,1.002),'074':(3.1,1.424),'075':(.56,1.5),'076':(2.2,.50)}[ident]
tilt=radians(CUSTOM.get(ident,{}).get('entry',ANGLES['entry'])[1])
w={'074':4.002,'075':4.04323}.get(ident,0)
scale=800/(max(1.25*(h*cos(tilt)+d*sin(tilt)),w)*1.12)
def area(x,y,z,w,b):
    X=400+x*scale
    Y=320-scale*((z-h/2)*cos(tilt)+y*sin(tilt))
    return tuple(round(t) for t in (X-w*scale/2,Y-b*scale/2,X+w*scale/2,Y+b*scale/2))
regions={
    '076':{
        'Film':((100,90,220,150),(-.65,-.046,1.89,.42,.202)),
        'Chevron':((241,200,260,230),(-.25,-.046,1.49,.085,.144)),
        'Post':((134,440,149,528),(-.76,.014,.425,.051,.297)),
        'Foot':((118,565,172,579),(-.76,-.249,.042,.201,.045))},
    '074':{
        'Post':((82,239,89,413),(-1.90,-.668,1.025,.044,.985)),
        'Top rail':((221,47,415,52),(0,-.66,3.022,1.915,.026)),
        'Toe board':((167,168,546,187),(0,-.628,2.076,2.30,.104)),
        'Clamp':((77,189,94,211),(-1.900,-.70,1.935,.093,.095)),
        'Rear brace':((350,319,354,324),(0,.64,1.078,.017,.021))},
    '075':{
        'Plank':((174,290,492,299),(0,-.67,.23,1.64,.043)),
        'Strap':((118,249,130,304),(-1.486,-.743,.325,.051,.22)),
        'Runner':((116,321,132,330),(-1.486,-.75,.05,.062,.055))},
    '062':{
        'Ivory':((263,138,366,213),(.0,-.455,.887,.24,.164)),
        'Upright':((130,133,139,217),(-.407,-.466,.89,.017,.177)),
        'Rail':((256,228,371,237),(0,-.49,.747,.246,.018)),
        'Tag':((260,299,350,324),(-.015,-.47,.562,.196,.05)),
        'Valve':((428,433,458,461),(.292,-.473,.269,.065,.065)),
        'Pallet':((292,512,337,542),(0,-.497,.084,.1,.06)),
        'Filler':((357,36,460,64),(.18,-.218,1.112,.205,.046))},
    '063':{
        'Mast':((248,451,269,575),(0,-.16,2.51,.218,1.48)),
        'Collar':((243,415,277,426),(0,-.205,3.80,.36,.10)),
        'Enamel':((270,627,313,694),(.38,-.65,.80,.47,.65)),
        'Vent':((198,635,243,679),(-.4,-.69,.80,.49,.5)),
        'Silver':((239,30,279,60),(0,-.21,8.746,.43,.28)),
        'Bezel':((232,24,285,28),(0,-.2,8.953,.48,.044))},
    '064':{
        'Enamel':((306,550,385,633),(.322,-.34,.47,.195,.24)),
        'Tube':((245,331,267,444),(0,-.055,1.14,.069,.36)),
        'Housing':((198,95,211,241),(-.176,-.155,1.94,.04,.47)),
        'Red':((239,76,275,111),(0,-.18,2.21,.115,.115)),
        'Amber':((239,161,275,198),(0,-.18,1.94,.115,.115)),
        'Green':((239,239,275,277),(0,-.18,1.67,.115,.115)),
        'Tire':((111,665,121,688),(-.477,-.49,.17,.031,.08))},
}[ident]
def med(im,rect):
    return '/'.join(map(str,np.median(np.asarray(im.crop(rect)),axis=(0,1)).round().astype(int)))
for label,(box,xyz) in regions.items():
    print(label,med(shot,box),end=' --> ')
    for ext in ('','-medium','-high'):
        path=root/(ident+ext+'-entry.png')
        if path.exists():print(med(Image.open(path),area(*xyz)),end=' ')
    print()

if ident in ('075','076'):
    areas={'075':{
        'Top tube':((1071,225,1331,237),(0,-.66,.47,1.39,.035)),
        'Lower tube':((1152,308,1341,315),(0,-.6,.158,1.1,.035))},
        '076':{
        'Reverse':((900,122,1050,324),(0,-.01,1.487,.59,.674)),
        'Saddle':((767,299,779,314),(-.76,-.121,1.15,.06,.056))}}[ident]
    for label,(box,xyz) in areas.items():
        print(label,med(shot,box),end=' --> ')
        for ext in ('','-medium','-high'):
            path=root/(ident+ext+'-back.png')
            if path.exists():print(med(Image.open(path),area(*xyz)),end=' ')
        print()
