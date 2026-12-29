"""Two tandem skids, seven top boards each. Datum of every lower chime is 150 mm."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'crane_mif'))
from fabrication import Parts,build,cos,sin,tau

def drums(name,tier):
    cells={}
    for i in range(4):
        cells[i]=(0,3/1024,(i*256+3)/1024,634/1024,249/1024)
        cells[4+i]=(0,644/1024,(i*256+4)/1024,248/1024,248/1024)
    cells[8]=(0,900/1024,4/1024,120/1024,120/1024)
    cells[9]=(0,900/1024,132/1024,120/1024,120/1024)
    for i in range(8):
        cells[10+i]=(1,3/512,(64*i+2)/512,506/512,60/512)
    for i in range(4):cells[18+i]=(1,(128*i+3)/512,450/512,119/512,60/512)
    m=Parts('drums_mif',[('Rolled enamel',.59,.56),('Pallet pine',.86,.01)],cells)
    for j,(yy,depth) in enumerate([(-.52,.96),(.5,1.)]):
        # Long axis along X, three base runners, nine blocks, and cross
        # bearers under all seven spaced deck boards. The pair is 40 mm apart.
        for t in (-1,0,1):
            y=yy+t*(depth/2-.071)
            m.box((0,y,.013),(2.2,.136,.026),16,(1,3,5),{4:15})
            for s in (-1,0,1):
                m.box((1.026*s,y,.058),(.148,.136,.065),15,(4,5)+((1,) if s==1 else (3,) if s==-1 else ()),{0:19+(s+t+1)%3,2:19+(s+2*t)%3})
                if s:
                    # One uninterrupted cut face across the stacked timber
                    # ends. Grain breaks at the two actual lap joints.
                    k=len(m.v)
                    m.v.extend((1.1*s,y+v*.068,z) for v,z in [(-s,0),(s,0),(s,.114),(-s,.114)])
                    m.face(range(k,k+4),18)
            m.box((0,y,.102),(2.2,.136,.0244),15,(1,3,5))
        for i in range(7):
            x=(i-3)*2.2/7
            m.box((x,yy,.132),(2.2/7-.028,depth,.036),14,(),{0:19+(i+j)%3,2:19+(i+2*j)%3,4:10+(3*i+j)%4})
            # Deck board UVs run parallel to the grain, from nail to nail.
            index=-2
            uv=m.u[index]
            m.u[index]=uv[1:]+uv[:1]
    def bung(x,y,z,r,n):
        start=len(m.v)
        ring=[(cos(tau*k/n+.18),sin(tau*k/n+.18)) for k in range(n)]
        for h in (1.002,z):
            m.v.extend((x+a*r,y+b*r,h) for a,b in ring)
        for k in range(n):
            a=start+k;b=start+(k+1)%n
            m.face((a,b,b+n,a+n),9)
        m.face(range(start+n,start+2*n),8,[(.5+.49*a,.5+.49*b) for a,b in ring])
    straight={}
    for i,(x,y,ang) in enumerate([(-.52,-.5,.23),(.52,-.5,2.89),(-.52,.5,-.41),(.52,.5,3.51)]):
        n=(10,15,20)[tier]
        # Rolled lip on the recessed lid and two slim pressed ribs. Keep
        # the three broad side panels straight between pressings.
        rings=[(.150,.299),(.166,.294),(.426,.294),(.44,.306),(.454,.294),
               (.711,.294),(.725,.306),(.739,.294),(1.02,.299),(1.004,.282)]
        if tier:rings.insert(-2,(1.005,.294))
        if tier==2:rings.insert(1,(.159,.301))
        start=len(m.v)
        for j,(h,r) in enumerate(rings):
            for k in range(n):
                a=tau*k/n+ang
                m.v.append((x+r*cos(a),y+r*sin(a),h))
            if not j:continue
            for k in range(n):
                a=start+(j-1)*n+k;b=start+(j-1)*n+(k+1)%n
                v0=(rings[j-1][0]-.15)/.87
                v1=(h-.15)/.87
                if j==len(rings)-1:v0,v1=.997,.97
                # Large faces must not inherit the two adjacent crease
                # normals. Keep a true cylindrical normal across each wall.
                if h-rings[j-1][0]>.1:
                    straight[len(m.f)]=(x,y)
                m.face([a,b,b+n,a+n],i,[(k/n,v0),((k+1)/n,v0),((k+1)/n,v1),(k/n,v1)],j<len(rings)-1)
        lid=start+(len(rings)-1)*n
        m.face(range(lid,lid+n),i+4,[(.5+.5*cos(tau*k/n),.5+.5*sin(tau*k/n)) for k in range(n)])
        bung(x-.193*cos(ang),y-.193*sin(ang),1.0195,.039,6)
        if tier:bung(x+.193*cos(ang),y+.193*sin(ang),1.014,.024,6)
    def round_walls(mesh):
        normals=[(0.,0.,0.)]*len(mesh.loops)
        for fi,(x,y) in straight.items():
            for li in mesh.polygons[fi].loop_indices:
                v=mesh.vertices[mesh.loops[li].vertex_index].co
                nx,ny=v.x-x,v.y-y
                r=(nx*nx+ny*ny)**.5
                normals[li]=(nx/r,ny/r,0.)
        mesh.normals_split_custom_set(normals)
    m.save(name,'Construction / Four drums on timber skids',tier,round_walls)
build('054',drums)
