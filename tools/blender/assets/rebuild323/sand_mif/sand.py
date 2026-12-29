"""Small excavated fill pile with a displaced ridge and a single shovel cut."""
import sys,random
from math import exp
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'crane_mif'))
from fabrication import Parts,build,tau,cos,sin,Vector,SPEC,bpy
from mathutils.bvhtree import BVHTree

# Each ring has a physical radius, height, and distance from the summit
# in texture space. Extra stations at the blade lip prevent a cone there.
LEVELS=[(1.69,-.0045,.50),(1.504,.0003,.477),(1.368,.097,.437),
        (1.178,.34,.367),(.908,.658,.293),(.618,1.052,.196),
        (.542,1.164,.15),(.369,1.393,.089),(.183,1.562,.042)]
def sand(name,tier):
    m=Parts('sand_mif',[('Sandy fill',.95,.0),('Loose grains',.96,.0)],{0:(0,0,0,1,1),1:(1,0,0,1,1),2:(0,.004,.004,.084,.084)})
    mat=bpy.data.materials[m.mats[1]]
    nodes=mat.node_tree.nodes
    gate=nodes.new('ShaderNodeMath')
    gate.operation='GREATER_THAN'
    gate.inputs[1].default_value=.4
    gate.location=(-300,-50)
    mat.node_tree.links.new(nodes['Image Texture'].outputs['Alpha'],gate.inputs[0])
    mat.node_tree.links.new(gate.outputs[0],nodes['Principled BSDF'].inputs['Alpha'])
    n=(16,24,31)[tier]
    blade=[-.464,-.286,0,.275,.46]
    if tier:blade=[-.48,-.323,-.226,0,.205,.328,.47]
    if tier==2:blade=[-.504,-.354,-.286,-.185,-.054,.111,.244,.328,.483]
    step=(tau+blade[0]-blade[-1])/(n+1-len(blade))
    angles=blade+[blade[-1]+step*j for j in range(1,n-len(blade)+1)]
    uv=[]
    def surface(ids,smooth=True):
        m.face(ids,0,[uv[i] for i in ids],smooth)
    for j,(radius,z,q) in enumerate(LEVELS):
        for i,t in enumerate(angles):
            t=(t+tau*.5)%tau-tau*.5
            a=t-1.125
            shoulder=min(1,abs(t)*2.)
            a+=.19*step*sin(j*3.127+i*.9+.877)*shoulder
            if j<2 or j==8:a-=.037*sin(j*1.042+i*4.52)
            f=max(0.,z)/1.6222
            warp=.045*sin(5*a+f*4.9)+.026*sin(8*a-8.02*f)+.023*cos(14*a+f*4.81)
            rho=radius+warp*(.5+.48*shoulder)+.018*cos(23*a-j*4.16)
            if j==0:rho+=.059*sin(13*a+1)
            # The compacted blade seat is bounded by steep side lips.
            # Ejected material sags forward below it.
            blade_width=(.32,.33,.32,.31,.285,.36,.315,.3,.23)[j]
            cut=exp(-((t+.034*cos(j*1.68))/blade_width)**4)
            rho+=cut*(0,.013,.074,.081,-.085,-.186,.024,.018,0)[j]
            cx=.473*f**1.06
            cy=.268*f**1.22
            x=cx+(rho+.072*f**2)*cos(a)
            y=cy+rho*.959*sin(a)
            dz=.031*sin(6.36*a+j*3.07)+.022*cos(9.87*a-j)
            if j==8:dz=.024*sin(7.22*a)+.026*cos(5.14*a)
            if j<2:dz=0 if j==0 else .0015*sin(13*a)
            if j==3:dz+=cut*.068
            if j==6:dz+=cut*.06
            m.v.append((x,y,z+dz))
            uv.append((.5+q*cos(a),.5+q*sin(a)))
        if j==0:continue
        for i in range(n):
            p=(j-1)*n+i
            k=(j-1)*n+(i+1)%n
            if j==1:
                u0=i/n
                u1=(i+1)/n
                m.face([p,k,k+n,p+n],1,[(u0,0),(u1,0),(u1,1),(u0,1)],True)
            else:
                surface([p,k,k+n,p+n])
    top=len(m.v)
    m.v.extend([(.46,.233,1.6222),(.0,.0,-.14)])
    uv.extend([(.5,.5),(.5,.5)])
    for i in range(n):
        surface([top-n+i,top-n+(i+1)%n,top])
        surface([n+(i+1)%n,n+i,top+1],False)
    spec=SPEC['072']
    for j in (0,1):
        lo=min(p[j] for p in m.v)
        hi=max(p[j] for p in m.v)
        for i,v in enumerate(m.v):
            p=list(v)
            p[j]=spec['lo'][j]+(v[j]-lo)*(spec['hi'][j]-spec['lo'][j])/(hi-lo)
            m.v[i]=tuple(p)
    # Drop each half-buried stone directly onto the local slope. Locations
    # are shared by level, with additional spalls exposed in the finer tiers.
    hits=BVHTree.FromPolygons(m.v,m.f)
    sites=[(-1.74,.133,.065),(-1.32,.08,.061),(-1.424,.046,.054),(-2.15,.072,.046),
           (-.496,.60,.055),(-.657,.415,.05),(1.32,.235,.059),(2.639,.354,.06),
           (-1.233,.213,.046),(-1.796,.827,.042),(2.932,.12,.051),(-2.224,.473,.048),
           (1.053,.116,.04),(2.955,.73,.044),(-.884,.16,.04),(-1.53,.84,.03),
           (.224,.293,.04),(-2.003,1.306,.033)]
    rng=random.Random(72)
    for a,z,r in sites[:(8,12,18)[tier]]:
        d=Vector((cos(a),sin(a),0))
        point,normal,idx,dist=hits.ray_cast(d*2.5+Vector((.13,.03,z)),-d)
        center=point+normal*.12*r
        u=normal.cross(Vector((0,0,1))).normalized()
        v=normal.cross(u)
        k=len(m.v)
        phase=rng.random()*tau
        for j in range(4):
            t=j*tau/4+phase
            m.v.append(tuple(center+r*(u*cos(t)*rng.uniform(1,1.28)+v*sin(t)+normal*rng.uniform(-.23,.23))))
        m.v.extend([tuple(center+r*(normal*.81+u*.23)),tuple(center-r*normal*.72)])
        for i in range(4):
            p=k+i
            q=k+(i+1)%4
            m.face([p,q,k+4],2,[(0,0),(1,0),(.62,1)],True)
            m.face([q,p,k+5],2,[(0,0),(1,0),(.32,1)],True)
    m.save(name,'Construction / Excavated sand',tier)
build('072',sand)

