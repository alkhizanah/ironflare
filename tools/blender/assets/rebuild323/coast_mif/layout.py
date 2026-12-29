"""Layout in local facade metres. Stations and floor levels follow islandkit/village.py."""
from pathlib import Path
from os import environ
TMP=Path(environ['TMPDIR'])/'coast_mif'
ROOT=Path('/home/siduck/ssd/ironflare/rebuild323')
# Floor count, quarter-turn, painted joinery.
variants={
 213:(1,0,(52,107,149)),214:(1,1,(74,103,69)),215:(1,2,(165,66,47)),
 216:(1,1,(49,88,126)),217:(2,0,(51,99,146)),218:(2,1,(66,102,65)),
 219:(2,2,(201,135,41)),220:(3,3,(36,114,119)),
 222:(1,0,(51,101,152)),223:(2,0,(51,101,152)),
 210:(1,0,(50,98,155)),206:(1,0,(44,90,139))}
layout=((('d',.31),('w',.76)),(('w',.5),),(('w',.23),('d',.69)),())
def facade(k,i):
    floors,spin,_=variants[k]
    if k==210:
        return 2.14,2.14,2.62,(
            [('d',-.55,.09,1.14,1.57,.57),('g',1.28,1.05,.60,.62,.3)],
            [('g',- .94,1.1,.55,.65,.27)],[],[])[i]
    if k==206:
        if i%2: return 4.32,2.12,3.5,[('g',x,1.65,.60,.70,0) for x in (-1.728,1.728)]
        return 2.12,4.32,3.5,[('b',0,.075,2.5,2.275,1.05)] if not i else [('w',0,1.7,.75,.90,0)]
    openings=[]
    for j in range(floors):
        for t,p in layout[(i-spin-j)%4]:
            if t=='w': a=(('s' if k==220 and (j,i) in [(2,2),(1,0)] else 'w'),1.01,.83,1.19)
            elif j==0: a=('d',.09,1.0,2.13)
            else: a=('u',.14,1.0,2.)
            kind,offset,width,height=a
            openings.append((kind,(p-.5)*4.28,3.3*j+offset,width,height,0))
    return 2.14,2.14,floors*3.3+.225,openings

def drains(k,i):
    span,_,h,ops=facade(k,i)
    if k==206: return [-3.79,3.79] if i%2 else []
    if k==210: return [.85] if i>=2 else []
    return [span-.32] if ops else [.60]

# Four wall elevations occupy the left part of one atlas. The right part
# contains plaster, sawn timber, forged metal and custom painted joinery.
tiles=['lime','trim','recess','sandstone','paint','stile','slat','door',
       'iron','gold','glass','lamp','timber','clay','tar','vault',
       'roof','hinge','green','pink','panel','blue','grille','landing']
