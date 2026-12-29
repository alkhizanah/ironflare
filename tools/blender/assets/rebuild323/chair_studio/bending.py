"""Profiled stock, end plates and smooth-shaded tube bends with transported UVs."""
from math import tau,pi,cos,sin
from pathlib import Path
from mathutils import Vector as V
from studio.ops import materials
import json
regions=json.loads((Path(work)/'regions.json').read_text())
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
vertices=[]
faces=[]
uvs=[]
smooth=[]
slots=[]
normals=[]
grades={'Fir enamel':(.53,.21),'Galvanized':(.47,.57),'Bench and trim':(.69,.023)}
def slot(name):
    if name in ('zinc','wire','iron','jaw','hinge','end'):return 1
    if name.startswith('fir') or name in ('strap','joint'):return 0
    return 2

def face(points,key,uv=None,ns=None):
    x,y,w,h=regions[key]
    n=len(vertices)
    vertices.extend(points)
    faces.append(tuple(range(n,n+len(points))))
    slots.append(slot(key))
    smooth.append(ns is not None)
    normals.extend(ns or [(0.,0.,0.)]*len(points))
    st=uv or [(0,0),(1,0),(1,1),(0,1)]
    uvs.extend([(x+s*w,y+t*h) for s,t in st])

def count(label):
    print(label,sum(len(f)-2 for f in faces))

def tube(path,radius,key,n,caps=(False,False),end=None):
    path=[V(p) for p in path]
    lengths=[0]
    for a,b in zip(path,path[1:]):
        lengths.append(lengths[-1]+(b-a).length)
    rings=[]
    nrows=[]
    axis=None
    for j,p in enumerate(path):
        a=(p-path[j-1]).normalized() if j else V()
        b=(path[j+1]-p).normalized() if j+1<len(path) else V()
        direction=(a+b).normalized()
        if axis is None:
            axis=(Z if abs(direction.z)<.75 else X).cross(direction).normalized()
        else:
            axis=previous.rotation_difference(direction)@axis
        previous=direction.copy()
        second=direction.cross(axis)
        rv=radius[j] if isinstance(radius,(tuple,list)) else radius
        ns=[axis*cos(tau*i/n)+second*sin(tau*i/n) for i in range(n)]
        nrows.append(ns)
        rings.append([p+rv*q for q in ns])
    for k,(A,B) in enumerate(zip(rings,rings[1:])):
        lo,hi=lengths[k]/lengths[-1],lengths[k+1]/lengths[-1]
        for i in range(n):
            j=(i+1)%n
            face([A[i],A[j],B[j],B[i]],key,[(lo,i/n),(lo,(i+1)/n),(hi,(i+1)/n),(hi,i/n)],
                 [nrows[k][i],nrows[k][j],nrows[k+1][j],nrows[k+1][i]])
    uv=[(.5+.492*cos(tau*i/n),.5+.492*sin(tau*i/n)) for i in range(n)]
    if caps[0]:face(rings[0][::-1],end or key,uv[::-1])
    if caps[1]:face(rings[-1],end or key,uv)

def rounded(w,h,c=0):
    a,b=w/2,h/2
    if c==0:return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),
            (a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]

def stock(center,profile,depth,key,front=None,back=None,U=X,W=Z,caps=(True,True),plank=False):
    D=U.cross(W)
    first=[V(center)+U*x+W*z-D*depth/2 for x,z in profile]
    last=[q+D*depth for q in first]
    xs,ys=zip(*profile)
    uv=[((x-min(xs))/(max(xs)-min(xs)),(z-min(ys))/(max(ys)-min(ys))) for x,z in profile]
    if caps[0]:face(first[::-1],back or key,uv[::-1])
    if caps[1]:face(last,front or key,uv)
    for j,(a,b) in enumerate(zip(profile,profile[1:]+profile[:1])):
        k=(j+1)%len(first)
        u=None
        if plank:
            # Map the broad varnished face across the entire rail. Edge strips
            # use an uninterrupted portion of the grain, clear of bolt heads.
            t0,t1=(0,1) if a[1]==b[1]==max(ys) else (.09,.32)
            u=[(0,t0),(0,t1),(1,t1),(1,t0)]
        face([first[j],first[k],last[k],last[j]],key,u)

def box(center,width,depth,height,key,c=0,front=None,back=None):
    stock(center,rounded(width,height,c),depth,key,front,back)

def build():
    n=sum(len(f)-2 for f in faces)
    print('Tier',tier,n)
    assert n<=(738,1107,1476)[tier],(n,tier)
    for k,(lo,hi) in enumerate(zip(spec['lo'],spec['hi'])):
        # Tube endpoints are shared by adjacent faces. Remap each point once.
        a=min(v[k] for v in vertices)
        b=max(v[k] for v in vertices)
        print('axis',k,a,b)
        if k==0:
            assert abs(a-lo)<.003 and abs(b-hi)<.003
        for v in {id(p):p for p in vertices}.values():
            v[k]=lo+(v[k]-a)*(hi-lo)/(b-a)
    mesh=bpy.data.meshes.new('Carrier | four slats')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    assert not mesh.validate()
    obj=bpy.data.objects.new('Fixed grip carrier',mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load(str(Path(work)/'carrier.jpg'))
    atlas.pack()
    for key,(rough,metal) in grades.items():
        mat=materials.build_material(key,'paper',overrides={
            'Roughness':rough,'Specular IOR Level':.36,'Metallic':metal})[0]
        tree=mat.node_tree
        bsdf=tree.nodes['Principled BSDF']
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-530,180)
        tex.image=atlas
        tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
        mesh.materials.append(mat)
    for f,s,index in zip(mesh.polygons,smooth,slots):
        f.material_index=index
        f.use_smooth=s
    layer=mesh.uv_layers.new()
    for j,u in enumerate(uvs):layer.data[j].uv=u
    mesh.normals_split_custom_set(normals)
    mesh.update()
