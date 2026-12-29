"""One coconut palm with ridged, folding fronds. All cards follow the rachis curve."""
from pathlib import Path
import sys,math
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import tools as m
from tools import V,Z,tau,cos,sin,pi,face,make

# Offset of the end of each frond from the heart, elevation of the root and
# end, maximum additional bow, transverse reach, palette and torsion.
ARMS=[
(2.49,-1.06,6.24,3.84,1.085,.79,1,.22),
(.59,-2.01,6.28,4.88,.56,.70,2,-.19),
(-1.63,1.80,6.24,4.94,.47,.65,0,.16),
(-3.12,-.35,6.32,5.25,.79,.85,1,-.25),
(-.39,2.31,6.29,5.19,.73,.78,2,.32),
(2.65,.90,6.40,6.25,.75,.84,2,.22),
(1.12,2.49,6.45,6.00,.84,.79,3,-.16),
(-.87,-2.91,6.46,6.22,.83,.82,2,.19),
(-2.83,1.01,6.5,7.13,.91,.82,3,-.29),
(2.93,-.62,6.53,7.19,.78,.77,3,-.17),
(-2.04,-1.59,6.55,7.26,.94,.81,4,.31),
(-1.95,.42,6.51,8.79,.66,.78,4,.15),
(-.71,2.19,6.49,8.08,.88,.74,3,-.17),
(2.15,.98,6.51,8.79,.48,.72,5,.23),
(.99,-1.68,6.48,8.89,.31,.69,4,-.18),
(-.04,.71,6.54,9.43,.12,.51,6,.15),
(-.53,-1.39,6.52,9.05,.31,.63,5,-.4),
(.78,1.04,6.52,9.24,.22,.53,5,.26)]
CENTER=V((.9,.07,6.49))
def stem(z):
    t=z/6.60
    # Gentle S recovery near the crown. The lower bow matches the game trunk.
    return V((.9*(.5-.5*cos(pi*t))+.115*sin(pi*t),-.225*sin(pi*t)+.07*t,z))
def trunk(tier):
    m.region='trunk'
    n=(7,8,10)[tier]
    levels=[[0,.27,.91,2.72,4.53,5.93,6.27,6.59],
            [0,.16,.53,.96,2.13,3.28,4.42,5.49,5.97,6.31,6.59],
            [0,.119,.26,.53,.97,2.05,3.19,4.32,5.31,5.79,6.11,6.35,6.59]][tier]
    for j,z in enumerate(levels):
        r=.193-.058*(z/6.59)+.198*math.exp(-z*3.07)+.128*math.exp(-((z-6.36)/.38)**2)
        row=[]
        for i in range(n):
            a=tau*i/n
            d=r*(1+.043*cos(5*a+z*1.7)+.195*math.exp(-z*3.89)*sin(3*a+.22))
            row.append(stem(z)+V((cos(a)*d,sin(a)*d,0)))
        if j:
            for i in range(n):
                k=(i+1)%n
                face([last[i],last[k],row[k],row[i]],'bark',[(i/n,prev/6.59),((i+1)/n,prev/6.59),((i+1)/n,z/6.59),(i/n,z/6.59)],True)
        last=row;prev=z
    # Cap beneath the unfolding central spear.
    face(row,'bark',[(.5+.23*cos(tau*j/n),.942+.04*sin(tau*j/n)) for j in range(n)])

def samples(k,n):
    x,y,z,tip,bow,width,tag,twist=ARMS[k]
    out=V((x,y,0)).normalized()
    side=Z.cross(out)
    root=stem(z)
    def spine(f):
        p=root.lerp(CENTER+V((x,y,tip-CENTER.z)),f)
        p+=out*(.12*sin(pi*f)) + side*(.12*sin(pi*f)*sin(k*2.49))
        return p+Z*(bow*sin(f*pi))
    rows=[]
    for j in range(n+1):
        t=j/n
        p=spine(t)
        forward=(spine(t+.001)-spine(t-.001)).normalized()
        axis=Z.cross(forward).normalized()
        down=axis.cross(forward).normalized()
        down=down.lerp(-Z,.48 if k<11 else .16).normalized()
        # Wing tips point downward and the fold opens out toward the rachis tip.
        fold=(.84 if k<11 else .67 if k<15 else .29)+.14*sin(k*.75+2.7*t)
        def edge(sign):
            a=fold+sign*twist*(.19+t)
            return p+(axis*(sign*cos(a))+down*sin(a))*width*(1.32 if k<11 else 1.54)*(.75+.29*sin(pi*t))
        rows.append([edge(-1),p,edge(1)])
    return rows
def crown(tier):
    m.region='living fronds'
    n=(4,6,7)[tier]
    allrows=[samples(i,n) for i in range(len(ARMS))]
    # The envelope is measured on the original mesh including its masked tips.
    xyz=[p for rows in allrows for row in rows for p in row]
    for j in range(3):
        for sign,fn,key in [(1,max,'hi'),(-1,min,'lo')]:
            if j==2 and sign<0:continue
            factor=(m.SPEC[key][j]-CENTER[j])/(fn(p[j] for p in xyz)-CENTER[j])
            for p in xyz:
                d=p[j]-CENTER[j]
                if d*sign>0:p[j]=CENTER[j]+d*factor
    for i,rows in enumerate(allrows):
        for j in range(n):
            for side in (0,1):
                uv=[(j/n,side/2),((j+1)/n,side/2),((j+1)/n,(side+1)/2),(j/n,(side+1)/2)]
                face([rows[j][side],rows[j+1][side],rows[j+1][side+1],rows[j][side+1]],ARMS[i][6],uv,True)
    m.region='old leaf bases'
    count=(8,9,12)[tier]
    for i in range(count):
        a=tau*i/count+.39
        radial=V((cos(a),sin(a),0))
        cross=Z.cross(radial)
        h=6.17+.16*sin(i*5)
        base=stem(h)+.123*radial
        steps=4 if tier==2 else 2
        for j in range(steps+1):
            f=j/steps
            p=base+radial*(.54*f+.109*sin(pi*f))+Z*(.19*sin(pi*f)-(.47+.32*sin(i*3.71))*f)
            d=cross*(.31-.071*f)+.057*f*Z
            row=[p-d,p+d]
            if j:
                face([last[0],row[0],row[1],last[1]],7,[((j-1)/steps,0),(f,0),(f,1),((j-1)/steps,1)],True)
            last=row

def build(tier):trunk(tier);crown(tier)
make(build)
