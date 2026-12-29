"""All coordinates in metres, measured from the centre of the original modules."""
from pathlib import Path

WORK = Path('/home/siduck/ssd/tmp/coast_dfkit')
OUT = Path('/home/siduck/ssd/ironflare/rebuild323/dfkit')
# Floors, turn of the original entry front, paint
BLUE = (58,112,157)
GREEN = (83,116,74)
SCHEDULE = {
    213:(1,0,BLUE), 214:(1,1,GREEN), 215:(1,2,(163,64,48)),
    216:(1,1,(44,92,146)), 217:(2,0,BLUE), 218:(2,1,GREEN),
    219:(2,2,(192,133,52)), 220:(3,3,(38,129,138)),
    222:(1,0,BLUE), 223:(2,0,BLUE), 206:(1,0,(44,91,141)), 210:(1,0,BLUE)
}
# Asset-specific structural dimensions. A single wall chart covers all floors.
def elevation(i, side):
    if i==206:
        return (4.38 if side%2==0 else 8.72), 5.72
    if i==210:
        return 4.32,3.24
    return 4.32, SCHEDULE[i][0]*3.3+.20

def openings(i,side):
    if i==210:
        return [[('arch',-.55,.085,1.21,1.60), ('eye',1.28,1.045,.67,.64)],
                [('eye',-.94,1.08,.62,.67)],[],[]][side]
    if i==206:
        return [[('dock',0,.065,2.66,2.43)],
                [('port',x,1.48,.65,.72) for x in (-1.86,1.86)],
                [('port',0,1.62,.91,.87)],
                [('port',x,1.48,.65,.72) for x in (-1.86,1.86)]][side]
    floors,spin,_ = SCHEDULE[i]
    result=[]
    for f in range(floors):
        key=(side-spin-f)%4
        if key in (0,2):
            sign=1 if key==0 else -1
            result.append(('landing' if f else 'entry', -.813*sign, f*3.3+(.14 if f else .09),1.085,2.08 if f else 2.20))
        if key!=3:
            x=[1.08,0,-1.105][key]
            closed=i==220 and (f==1 and key==1 or f==2 and key==2)
            result.append(('closed' if closed else 'win',x,f*3.3+.985,.88,1.235))
    return result

# Texel rectangles relative to lower left of joinery atlas.
CHART={'leaf':(0,0,192,512),'panel':(192,0,256,512),'pane':(448,0,320,448),
       'rail':(768,0,128,512),'iron':(896,0,128,256),'brass':(896,256,128,256),
       'lime':(0,512,512,512),'tiles':(512,512,512,512)}
