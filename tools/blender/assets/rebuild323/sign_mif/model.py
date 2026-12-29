"""A shallow sheet steel tray on two square posts with formed saddles."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scaffold_mif'))
from stock import ws,V,X,Y,Z,face,tube,rings,box


def panel(t):
    rows=[]
    for y,inset in [(-.041,.023),(-.028,0),(.012,0),(.023,.021)]:
        w,h=1-inset,.71-inset
        d=.031-inset*.45
        bevel=[(-w+d,-h),(w-d,-h),(w,-h+d),(w,h-d),(w-d,h),(-w+d,h),(-w,h-d),(-w,-h+d)]
        row=[V((x,y,1.49+z)) for x,z in bevel]
        if rows:
            for j in range(8):
                face([row[j-1],row[j],rows[-1][j],rows[-1][j-1]],'Fold')
        else:
            face(row,'Film',-Y,uv=[(.5+.5*x/w,.5+.5*z/h) for x,z in bevel])
        rows.append(row)
    face(row,'Back',Y,uv=[(.5+.5*x/w,.5+.5*z/h) for x,z in bevel])
    if t:
        for x in (-.915,.915):
            for z in (.854,2.126):
                p=V((x,-.041,z))
                a,_=rings(p,p-Y,.014,6 if t==1 else 8)
                for k in range(len(a)):
                    face([a[k-1],a[k],p-Y*.007],'Saddle',-Y)


def support(x,t):
    # Low weighted rubber foot. The two steps shade the moulded shoulder.
    prev=None
    for w,d,z in ((.16,.25,0),(.158,.247,.078),(.139,.228,.104)):
        poly=[V((x+u*w,v*d,z)) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        if prev:
            for i in range(4):
                face([prev[i-1],prev[i],poly[i],poly[i-1]],'Rubber')
        prev=poly
    face(poly,'Rubber',Z)
    box((x,.065,.8),(.09,.09,1.404),'Posts',drop='z')
    if t==2:
        box((x,.065,.119),(.124,.124,.043),'Posts',drop='z')
    section=[(-.126,.023),(-.126,.042),(-.056,.042),(-.054,.12),
             (.054,.12),(.056,.042),(.126,.042),(.126,.023)]
    for i,(a,b) in enumerate(zip(section,section[1:])):
        u,v=a
        p,q=b
        face([(x+u,v,1.099),(x+u,v,1.201),(x+p,q,1.201),(x+p,q,1.099)],
             'Lug' if i in (1,5) else 'Saddle',uv=[(0,0),(0,1),(1,1),(1,0)])
    if t:
        for d in (-.091,.091):
            tube((x+d,.042,1.15),(x+d,.062,1.15),.016,4 if t==1 else 6,'Fold',(False,True),flat=True)
    if t==2:
        for z in (1.099,1.201):
            face([(x+section[j][0],section[j][1],z) for j in [0,1,2,5,6,7]],'Saddle',Z if z>1.15 else -Z)
            face([(x+section[j][0],section[j][1],z) for j in [2,3,4,5]],'Saddle',Z if z>1.15 else -Z)


for name in sys.argv[sys.argv.index('--')+1:]:
    t=ws.reset(name)
    panel(t)
    for x in (-.76,.76):
        support(x,t)
    print(name,ws.count())
    ws.export({'Fold':(.56,.4),'Posts':(.69,.28),'Lug':(.66,.43),'Saddle':(.56,.38),
               'Back':(.70,.3),'Rubber':(.92,),'Film':(.71,.14)})
