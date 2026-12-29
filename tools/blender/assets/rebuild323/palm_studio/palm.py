"""Seventeen arched, folded palm fronds above a flared, ringed bole.
Coordinates are in the old model's local frame, in metres. The trunk
and the leaf attachment points stay fixed at every level of detail.
"""
from pathlib import Path
from math import tau,sin,cos,radians,pi
from mathutils import Vector,Quaternion
from studio.ops import materials

vertices=[]
polys=[]
texcoords=[]
soft=[]
kinds=[]
Z=Vector((0,0,1))
C=Vector((.917,.012,6.282))
def radial(a):
    return Vector((cos(a),sin(a),0))
def face(points,st,kind,weight):
    polys.append(list(range(len(vertices),len(vertices)+len(points))))
    vertices.extend(p.copy() for p in points)
    texcoords.extend(st)
    kinds.append(kind)
    soft.append(weight)
def count():return sum(len(p)-2 for p in polys)
def bole():
    # A swollen foot, shallow side bend, then a return to near vertical.
    n=(7,9,10)[tier]
    rows=[0,.046,.174,.354,.561,.755,.91,.965,1]
    if tier>=1:rows.extend([.082,.844])
    if tier==2:rows.extend([.259,.664,.938])
    rows.sort()
    def xy(t):
        return Vector((C.x*(.64*t+.36*t*t*(3-2*t))+.071*sin(pi*t)**2,
                       C.y*t-.173*sin(pi*t)**1.45,6.474*t))
    def coord(t,i):
        a=tau*(i%n)/n+.015*sin(6*t)
        heel=max(0,1-t/.084)
        width=.195-.064*t+.158*heel**1.69+.077*max(0,(t-.927)/.073)
        width*=1+.041*sin(3*a+2*t)+.03*cos(5*a-12*t)+.11*heel*sin(7*a+1.04)
        p=xy(t)+radial(a)*width
        p.z+=sin(t*pi)*.021*cos(3*a+19*t)
        return p
    for t,u in zip(rows,rows[1:]):
        for i in range(n):
            face([coord(t,i),coord(t,i+1),coord(u,i+1),coord(u,i)],
                 [(.005+.99*j/n,.003+.994*f) for j,f in ((i,t),(i+1,t),(i+1,u),(i,u))],0,.968)
bole()
print('Bole',count())

def sheaths():
    for i in range((10,12,12)[tier]):
        a=i*2.39996+.331
        d,s=radial(a),radial(a+.5*pi)
        A=C+.106*d+Z*(.098+.09*sin(a*2.46))
        B=C+d*(.297+.082*cos(a*3))-.151*Z
        D=C+d*(.602+.218*cos(i*11.2))-Z*(.935+.301*sin(2.671*i))+.066*s
        def row(p,w):return [p-w*s,p+w*s]
        pts=[(row(A,.164),0),(row(B,.201),.384),(row(D,.274),1)]
        if tier==0:pts.pop(1)
        for (low,u),(high,v) in zip(pts,pts[1:]):
            face([*low,*high[::-1]],
                 [((240*(i%6)+16.5+207*x)/1440,(992.5+147*y)/1152) for x,y in ((0,u),(1,u),(1,v),(0,v))],1,.51)
sheaths()
print('Skirt',count())
start=len(vertices)
# Each row specifies azimuth, horizontal reach, tip height relative to C,
# Bezier shoulder and elbow elevations, half-width, droop, sideways sweep,
# and the leaf maturity chart. First entry is the low eastern landmark.
ranks=[
    (-34,3.095,-2.363,.622,.063,1.062,.794,.119,1),
    (171,3.217,-.846,.991,.59,.981,.776,-.156,1),
    (-126,2.844,-1.326,.442,.119,.883,.693,.126,0),
    (77,2.694,-1.416,.821,.013,.976,.692,-.191,1),
    (-75,2.733,-1.392,.625,.301,.86,.658,.131,0),
    (12,3.116,.75,1.29,1.82,.947,.67,.183,1),
    (129,2.897,.41,1.642,1.74,.96,.712,-.237,2),
    (-154,3.095,.757,1.708,1.932,1.003,.675,.25,2),
    (-21,2.99,.063,1.302,1.15,1.011,.701,-.15,1),
    (-118,2.146,2.216,1.549,2.336,.843,.45,.22,2),
    (161,2.237,2.363,1.569,2.736,.822,.474,-.16,2),
    (17,2.364,2.358,1.414,2.524,.793,.465,-.14,2),
    (70,2.392,1.968,1.968,2.374,.785,.448,-.158,2),
    (-77,1.31,2.853,1.578,2.323,.774,.162,.103,3),
    (38,.932,2.882,1.45,2.495,.617,.28,.136,3),
    (212,1.816,2.414,1.521,2.825,.732,.414,-.22,2),
    (86,.642,3.143,1.456,2.331,.493,.208,.028,3)]
def frond(i,recipe):
    az,r,dz,k1,k2,width,drape,bow,atlas=recipe
    a=radians(az)
    d=radial(a)
    w=radial(a+pi*.5)
    age=atlas/3
    # Slightly different emergence heights prevent a single radial knot.
    A=C+.066*d+Z*(.065*age+.046*sin(3.14*i+.31)-.083)
    B=C+r*(.403-.282*age)*d+k1*Z+w*bow
    D=C+r*(.971-.199*age)*d+k2*Z-w*bow*.42
    E=C+r*d+Z*dz
    n=(4,6,8)[tier]
    if i<(9,4,3)[tier]:n+=1
    if i>=13:n-=1
    rows=[]
    for j in range(n+1):
        u=j/n
        t=u+.021*sin(tau*u)
        s=1-t
        P=A*s**3+3*B*t*s*s+3*D*t*t*s+E*t**3
        T=((B-A)*s*s+2*(D-B)*t*s+(E-D)*t*t).normalized()
        roll=.178*sin(i*4.71+t*3.11)+.071*cos(t*5.53)+.037*(2*t-1)
        if i==0:roll=.316*sin(t*3.41-.14)
        if i in (2,4,6,9):roll+=.275*sin(2.89*t)
        # Each half of the frond folds separately. Keep the rachis raised
        # and allow the outer ranks to droop beneath it under their own weight.
        side=Quaternion(T,roll)@w
        down=T.cross(side).normalized()
        weight=drape*(.475+.573*sin(t*2.718))
        ratio=.31 if j==0 else (.133 if j==n else min(1,.32+(1-u)*3.7))
        span=ratio*width
        row=[]
        for sign in (-1,0,1):
            fall=down*(.66*weight)+Z*(.49*weight)
            Pn=P+side*(sign*span*(1-.38*weight**2))-fall*(span*abs(sign))
            row.append((Pn,((360*atlas+180+175.5*sign*ratio)/1440,(6.5+975*u)/1152)))
        rows.append(row)
    for l,h in zip(rows,rows[1:]):
        for s in range(2):
            pts=[l[s],h[s],h[s+1],l[s+1]]
            face([p for p,uv in pts],[uv for p,uv in pts],1,.52)
for i,recipe in enumerate(ranks):frond(i,recipe)
print('Total',count())
# Fit only the canopy's outstretched tips. Do not translate the flared sole
# to compensate for an asymmetric crown, as that shifts the trunk at grade.
for ax in range(3):
    mid=C[ax]
    lo,hi=spec['lo'][ax],spec['hi'][ax]
    a=min(v[ax] for v in vertices[start:])
    b=max(v[ax] for v in vertices[start:])
    for v in vertices[start:]:
        k=(hi-mid)/(b-mid) if v[ax]>=mid else ((lo-mid)/(a-mid) if ax<2 else 1)
        v[ax]=mid+(v[ax]-mid)*k
mesh=bpy.data.meshes.new('Cocos nucifera | Arched foliage')
assert count()<=(426,639,852)[tier],count()
mesh.from_pydata(vertices,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Palm 043 | Coastal coconut',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
assert len(layer.data)==len(texcoords)
for j,t in enumerate(texcoords):
    layer.data[j].uv=t
sums={}
for f,w in zip(mesh.polygons,soft):
    if w:
        for j in f.vertices:
            key=tuple(vertices[j])
            sums.setdefault(key,Vector())
            sums[key]+=f.normal
normals=[]
for f,w in zip(mesh.polygons,soft):
    f.use_smooth=True
    for j in f.vertices:
        n=f.normal
        if w:
            n=n.lerp(sums[tuple(vertices[j])].normalized(),w).normalized()
        normals.append(n)
mesh.normals_split_custom_set(normals)
for mat_name,file,mask in [('Palm | Fibrous bole','cortex.jpg',False),('Palm | Split pinnae','palm.png',True)]:
    mat=materials.build_material(mat_name,'paper',overrides={
        'Roughness':.81 if not mask else .61,'Specular IOR Level':.145 if not mask else .08})[0]
    tree=mat.node_tree
    bsdf=tree.nodes['Principled BSDF']
    paint=tree.nodes.new('ShaderNodeTexImage')
    paint.location=(-616,248)
    paint.image=bpy.data.images.load(str(Path(work)/file))
    paint.image.pack()
    tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
    if mask:
        cut=tree.nodes.new('ShaderNodeMath')
        cut.operation='GREATER_THAN'
        cut.inputs[1].default_value=.422
        cut.location=(-351,-146)
        tree.links.new(paint.outputs['Alpha'],cut.inputs[0])
        tree.links.new(cut.outputs[0],bsdf.inputs['Alpha'])
    mesh.materials.append(mat)
for f,kind in zip(mesh.polygons,kinds):f.material_index=kind
mesh.update()
