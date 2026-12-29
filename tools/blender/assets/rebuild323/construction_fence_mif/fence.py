"""Twin welded panels, a pair of bridges and two rubber ballasts with steel shoes."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'crane_mif'))
from fabrication import Parts,build,square
def fence(name,tier):
    cells={j:(0,(j*64+2.5)/512,3/512,59/512,506/512) for j in range(4)}
    cells.update({4+j:(0,259/512,(128*j+3)/512,250/512,122/512) for j in range(4)})
    cells[8]=(0,260/512,389/512,121/512,117/512)
    cells[9]=(0,402/512,400/512,87/512,89/512)
    cells[10]=(1,2/512,2/256,508/512,124/256)
    cells[11]=(1,2/512,131/256,508/512,122/256)
    cells[12]=(1,.31,.515,.36,.462)
    m=Parts('construction_fence_mif',[('Welded zinc',.59,.54),('Ballast rubber',.88,.03)],cells)
    def ballast(x):
        # The zinc saddle bears directly on the flat top of the block. Molded
        # reflector pockets occupy their true height on each long side.
        prof=[(-.54,0),(.54,0),(.54,.079),(.416,.15),(-.416,.15),(-.54,.079)]
        if tier:
            prof=[(-.531,0),(.531,0),(.54,.009),(.54,.071),(.532,.084),(.423,.147),(.411,.15),(-.411,.15),(-.423,.147),(-.532,.084),(-.54,.071),(-.54,.009)]
        start=len(m.v)
        n=len(prof)
        for s in (-1,1):
            m.v.extend((x+s*.134,y,z) for y,z in prof)
        for i,(y,z) in enumerate(prof):
            j=(i+1)%n
            a=start+i;b=start+j
            length=abs(y-prof[j][0])
            if z==0 and prof[j][1]==0:continue
            m.face([a,b,b+n,a+n],11 if length>.65 else 12)
        uv=[(.5+y/1.08,z/.15) for y,z in prof]
        m.face(range(start+n-1,start-1,-1),10,uv[::-1])
        m.face(range(start+n,start+2*n),10,uv)
        m.box((x,0,.185),(.226,.107,.086),9,(5,),{0:5,2:5,1:6,3:6,4:6})
        if tier:
            m.box((x,0,.157),(.248,.139,.019),9,(5,),{4:5})
        if tier==2:
            for s in (-1,1):
                m.box((x,s*.043,.225),(.226,.025,.03),6,(5,))
    def frame(a,b,c,vertical,r,cell):
        # Longitudinal rolled edge facets. Tube ends terminate inside the
        # uprights, so only the lower post mouths need closing.
        w=.0042 if tier else .0
        ring=[(-r,-r),(r,-r),(r,r),(-r,r)] if not w else [
            (-r+w,-r),(r-w,-r),(r,-r+w),(r,r-w),
            (r-w,r),(-r+w,r),(-r,r-w),(-r,-r+w)]
        start=len(m.v)
        n=len(ring)
        for d in (a,b):
            m.v.extend((c+u,v,d) if vertical else (d,u,c+v) for u,v in ring)
        for j in range(n):
            k=start+j;l=start+(j+1)%n
            m.face((k,l,l+n,k+n),9 if w and j%2 else cell)
        if vertical:
            m.face(range(start+n-1,start-1,-1),9,[(.5+u/(2*r),.5+v/(2*r)) for u,v in ring[::-1]])
    for side in (-1,1):
        ballast(side*1.72)
        for index,x in enumerate((side*1.95,side*.05)):
            frame(.12,1.987,x,True,.0295,index)
            m.box((x,0,1.995),(.06,.066,.048),6,(5,))
        a,b=sorted((side*.0785,side*1.9215))
        frame(a,b,.24,False,.0295,2)
        frame(a,b,1.984,False,.0295,1)
        # The perpendicular mesh wires meet at the weld. A narrow, solid
        # section gives true subpixel coverage without a large alpha quad.
        n=(4,4,6)[tier]
        for j in range(1,10):
            x=a+j*(b-a)/10
            m.tube((x,-.002,.266),(x,-.002,1.958),.003,3,n)
        for z in (.62,1.12,1.62):
            m.tube((a,.002,z),(b,.002,z),.003,3,n)
    for z in (.648,1.548):
        m.box((0,0,z),(.204,.09,.092),9,(),{0:4,2:4,4:6})
        if tier:
            for x in (-.05,.05):
                # One through-bolt, exposed hexagons at both ends.
                m.tube((x,-.056,z),(x,.056,z),.017,6,6,True,False)
                if tier==2:
                    m.tube((x,-.049,z),(x,.049,z),.022,9,6,True,False)
    m.save(name,'Construction / Welded fence with ballast shoes',tier)
build('055',fence)
