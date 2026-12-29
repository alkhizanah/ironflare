"""Horizontal steel tank, -Y delivery side. All geometry in metres."""
from charts import W,H,CHART
from math import cos,sin,pi,sqrt
from mathutils import Vector

vertices,faces,materials,uvs,soft=[],[],[],[],[]
cache={}
UV=[(0,0),(1,0),(1,1),(0,1)]
def face(points,tag,uv=None,smooth=False):
    if uv is None:
        uv=UV if len(points)==4 else [(.5+.49*cos(2*pi*i/len(points)),.5+.49*sin(2*pi*i/len(points))) for i in range(len(points))]
    x,y,w,h=CHART[tag]
    uvs.extend([((x+4+(w-8)*a)/W,(y+4+(h-8)*b)/H) for a,b in uv])
    ix=[]
    for pt in points:
        p=tuple(round(c,7) for c in pt)
        if p not in cache:
            cache[p]=len(vertices)
            vertices.append(p)
        ix.append(cache[p])
    assert len(set(ix))==len(ix)
    faces.append(ix)
    materials.append(0 if tag=='skin' else 2 if tag in ('post','wood','snow','rubber','cap') else 1)
    soft.append(smooth)

def count():return sum(len(p)-2 for p in faces)
def plane(l,r,f,b,z):
    return [(l,f,z),(r,f,z),(r,b,z),(l,b,z)]
def bridge(a,b,tag,skip=(),smooth=False,wrap=False):
    for i in range(len(a)):
        if i in skip:continue
        j=(i+1)%len(a)
        uv=[((i+u)/len(a),v) for u,v in UV] if wrap else UV
        face([a[i],a[j],b[j],b[i]],tag,uv,smooth)
def box(l,r,f,b,z,t,tag,skip='',label=''):
    lo,hi=plane(l,r,f,b,z),plane(l,r,f,b,t)
    if 'd' not in skip:face(lo[::-1],tag)
    if 'u' not in skip:face(hi,tag)
    for j,k in enumerate('frbl'):
        if k in skip:continue
        pts=[lo[j],lo[(j+1)%4],hi[(j+1)%4],hi[j]]
        uv=[(v,1-u) for u,v in UV] if tag=='wood' else UV
        if tag=='post' and (l<0) != (j==2):
            uv=[(1-u,v) for u,v in uv]
        face(pts,'pin' if k in label else tag,uv)

def tank():
    n=(13,17,19)[tier]
    def ring(x,r):
        return [(x,-r*cos(i*2*pi/n-pi/2),.6+r*sin(i*2*pi/n-pi/2)) for i in range(n)]
    # The straps share their heel loops with the shell. This buries the turned
    # edges perfectly even on the coarsest silhouette.
    strips=[(-.452,.330),(-.21,.330),(-.204,.342),(-.163,.342),(-.157,.330),
            (.157,.330),(.163,.342),(.204,.342),(.21,.330),(.452,.330)]
    for k,((x,r),(X,R)) in enumerate(zip(strips,strips[1:])):
        tag='skin' if k in (0,4,8) else ('hoop' if k in (2,6) else 'rim')
        a,b=ring(x,r),ring(X,R)
        for i in range(n):
            j=(i+1)%n
            uv=[(.5+(x+(X-x)*s)/.904 if tag=='skin' else s,(i+t)/n) for s,t in UV]
            face([a[i],b[i],b[j],a[j]],tag,uv,tag!='rim')
    for s in (-1,1):
        path=[(.452,.33),(.468,.342),(.489,.317)]
        if tier:path+=[(.512,.236)]
        if tier==2:path=[(.452,.33),(.461,.342),(.477,.342),(.489,.317),(.514,.227)]
        def project(vs):return [(.5+y/.701,.5+(z-.6)/.701) for x,y,z in vs]
        for k,((xa,ra),(xb,rb)) in enumerate(zip(path,path[1:])):
            a,b=ring(s*xa,ra),ring(s*xb,rb)
            for i in range(n):
                j=(i+1)%n
                P=[a[i],b[i],b[j],a[j]][::s]
                if rb<=.317:face(P,'head',project(P),True)
                else:face(P,'rim',smooth=bool(k))
        for i in range(n):
            P=[b[i],(.534*s,0,.6),b[(i+1)%n]][::s]
            face(P,'head',project(P),True)
    # Octagonal bolted service cover. The cylinder end remains dished behind it.
    def cover(x,r):
        return [(x,r*cos(2*pi*i/8+pi/8),.6+r*sin(2*pi*i/8+pi/8)) for i in range(8)]
    front=.55775 if tier<2 else .552
    bridge(cover(.509,.115),cover(front,.112),'zinc')
    outer=cover(front,.112)
    face(outer,'boss',[(.5+y/.225,.5+(z-.6)/.225) for x,y,z in outer])
    if tier==2:
        for j in range(8):
            a=(j+.5)*pi/4
            fastener(.552,.55775,.082*cos(a),.6+.082*sin(a),.0083)

def fastener(x0,x1,y,z,r):
    def loop(x):
        return [(x,y+r*cos(i*pi/3),z+r*sin(i*pi/3)) for i in range(6)]
    bridge(loop(x0),loop(x1),'rim')
    face(loop(x1),'zinc')

def stand():
    for s in (-1,1):
        x=.381*s
        box(x-.061,x+.061,-.393,.391,.173,.264,'wood','fb')
        for k in (-1,1):
            y=.42*k-(.004 if tier and k>0 else 0)
            box(x-.074,x+.074,y-.075,y+.075,0,.444,'post','du')
            # Each knee seats a tangent on the underside of the cylindrical shell.
            profile=[(.083,.262),(.35,.262),(.35,.439),(.302,.473),(.224,.355),(.137,.295)]
            if not tier:profile=[(.096,.262),(.35,.262),(.35,.439),(.301,.469),(.208,.341)]
            def cheek(X):
                return [(X,k*y,z) for y,z in profile][::k]
            L,R=cheek(x-.057),cheek(x+.057)
            face(L[::-1],'wood')
            face(R,'wood')
            bridge(L,R,'wood',skip=(0,1) if k>0 else (len(profile)-2,len(profile)-3))
            # Slumped caps follow the timber edge before rising to a small
            # off-centre shelf. The downslope side is scoured back.
            rim=plane(x-.074,x+.074,y-.075,y+.075,.444)
            h=.479-.003*s+.002*k
            shelf=[(x+u*s,y+v*k,h+d) for u,v,d in [
                (-.043,-.032,-.008),(.023,-.048,-.011),
                (.044,.016,-.005),(-.026,.036,-.002)]]
            if s*k<0:shelf.reverse()
            a=min(range(4),key=lambda i:shelf[i][0]+shelf[i][1])
            shelf=shelf[a:]+shelf[:a]
            bridge(rim,shelf,'snow',smooth=True)
            if tier==2:
                for j in range(4):
                    face([shelf[j-1],shelf[j],(x-.006*s,y+.004*k,h+.005)],'snow',smooth=True)
            else:face(shelf,'snow',smooth=True)
            if tier:
                box(x-.078,x+.078,y-.079,y+.079,.196,.255,'belt','du')
    # Through-tenoned bed timber touches the toes of both straps at z=.258.
    # It rests flush inside the two end rails and leaves the front feet clear.
    box(-.338,.338,-.078,.078,.185,.263,'wood','lr')
    box(-.38,.38,.375,.451,.18,.254,'wood','lr')
    # Open pan with flared sides and a folded upper edge.
    low=plane(-.249,.249,-.492,-.214,0)
    high=plane(-.258,.258,-.505,-.209,.087)
    inner=plane(-.245,.245,-.493,-.221,.087)
    base=plane(-.235,.235,-.48,-.227,.013)
    bridge(low,high,'pan')
    if tier:bridge(high,inner,'rim')
    else:inner=high
    bridge(inner,base,'soot')
    face(base,'soot')
    box(.423,.495,-.443,-.36,.333,.441,'zinc','l','r')

def hardware():
    # Tensioning plates on both sides of each hoop.
    for x in (-.1835,.1835):
        for s in (-1,1):
            f,b=sorted((s*.325,s*.364))
            box(x-.034,x+.034,f,b,.51,.578,'zinc',('b' if s<0 else 'f')+('' if tier else 'd'),'fb')
    n=(5,7,10)[tier]
    def circle(z,r):
        return [(.086+r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for i in range(n)]
    collar=[(.899,.065),(.971,.065),(.975,.057),(1.029,.057),(1.032,.042),(1.078,.042)]
    if not tier:collar=[(.901,.067),(.971,.065),(1.029,.053),(1.078,.043)]
    for i,((a,r),(b,R)) in enumerate(zip(collar,collar[1:])):
        bridge(circle(a,r),circle(b,R),'cap' if i==(2 if tier else 1) else 'zinc',smooth=i%2==0,wrap=True)
    face(circle(*collar[-1]),'zinc')
    # A continuously turning elbow. The final tangent is vertical at the lug,
    # then the hose falls down the right rim into the front post valve.
    start=Vector((.086,0,1.078))
    control=Vector((.370,-.095,1.078))
    turn=Vector((.452,-.352,.964))
    lug=Vector((.456,-.356,.660))
    def elbow(t):
        u=1-t
        return u**3*start+3*t*u*u*control+3*u*t*t*turn+t**3*lug
    steps=(5,8,11)[tier]
    path=[elbow(j/steps) for j in range(steps+1)]
    if tier:path.append(Vector((.459,-.369,.545)))
    path.append(Vector((.461,-.397,.418)))
    # Seat the back of the clamp inside the rolled shoulder.
    box(.428,.486,-.377,-.302,.645,.675,'zinc','b','r')
    n=(4,5,6)[tier]
    rings=[]
    for j,pos in enumerate(path):
        tangent=(Vector(path[min(j+1,len(path)-1)])-Vector(path[max(j-1,0)])).normalized()
        norm=tangent.cross(Vector((0,1,0))).normalized()
        other=tangent.cross(norm)
        r=.0215 if j<=max(1,steps//3) else .018
        rings.append([Vector(pos)+(norm*cos(i*2*pi/n)+other*sin(i*2*pi/n))*r for i in range(n)])
    high=max(p.z for row in rings for p in row)
    for row in rings[:2]:
        for p in row:p.z+=1.0995-high
    for j in range(len(path)-1):
        if j<max(1,steps//3):
            bridge(rings[j],rings[j+1],'zinc',smooth=True)
        else:
            for i in range(n):
                k=(i+1)%n
                points=[row[m] for row,m in ((rings[j],i),(rings[j],k),(rings[j+1],k),(rings[j+1],i))]
                face(points,'rubber',[(max(0,min(1,(p.z-.412)/.70)),(i+v)/n)
                                      for p,v in zip(points,(0,1,1,0))],True)
    face(rings[0][::-1],'zinc')
    # The taper intersects the actual polygonal shell and extends into a
    # broken granular trace painted in the same unwrapped shell coordinates.
    n=(8,13,18)[tier]
    rim=[]
    for j in range(n):
        a=pi+j*2*pi/n
        r=1+.12*sin(3*a+.3)+.084*cos(5*a)
        x=-.038+.129*r*cos(a)
        y=.024+.085*r*sin(a)+.017*cos(3*a)
        rim.append((x,y,.589+sqrt(.33**2-y*y)))
    peak=(.018,.022,.966)
    if tier:
        shelf=[(-.117,.009,.938),(-.048,-.025,.947),(.014,-.039,.952),
               (.053,.055,.957),(-.041,.077,.941)]
        for j in range(n):
            a,b=round(j*5/n)%5,round((j+1)*5/n)%5
            section=[rim[j],rim[(j+1)%n],shelf[b]]
            if a!=b:section.append(shelf[a])
            face(section,'snow',smooth=True)
        for j in range(5):face([shelf[j-1],shelf[j],peak],'snow',smooth=True)
    else:
        for j in range(n):face([rim[j-1],rim[j],peak],'snow',smooth=True)

def drum():
    for part in (tank,stand,hardware):
        before=count()
        part()
        print(part.__name__,count()-before)
    return count()

def finish():
    n=drum()
    if n>limit:
        raise ValueError((n,limit))
    mesh=bpy.data.meshes.new('drum | pine enamel')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new('drum 013',mesh)
    bpy.context.scene.collection.objects.link(obj)
    albedo=bpy.data.images.load('/home/siduck/ssd/tmp/drum_studio/drum013.jpg')
    albedo.pack()
    for label,roughness,metalness in [('Enamel',.495,.095),('Zinc',.57,.34),('Spruce and snow',.79,0)]:
        mat=bpy.data.materials.new('drum | '+label)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-320,390)
        tx.image=albedo
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',materials)
    mesh.polygons.foreach_set('use_smooth',soft)
    uv=mesh.uv_layers.new(name='drum')
    uv.data.foreach_set('uv',[e for pair in uvs for e in pair])
    assert not mesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        v=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(v,spec[label])),(label,v)
    return n

result=finish()

