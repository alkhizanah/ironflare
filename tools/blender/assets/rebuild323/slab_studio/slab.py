"""Studio 035. Jointed granite, chipped shoulder and local seepage."""
from studio.ops import materials
from mathutils import Vector
from pathlib import Path
from layout import *

vertices=[]
faces=[]
coords=[]
smoothing=[]

def vertex(p):
    vertices.append(Vector(p))
    return len(vertices)-1

def face(ids,tex,w):
    # Split the less planar quads explicitly. Preserve the joint lip normals.
    if len(ids)==4:
        a,b,c,d=[vertices[j] for j in ids]
        def score(a,b,c,d):
            return (b-a).cross(c-a).normalized().dot((c-a).cross(d-a).normalized())
        tris=((0,1,2),(0,2,3)) if score(a,b,c,d)>=score(b,c,d,a) else ((1,2,3),(1,3,0))
        for tri in tris:
            face([ids[k] for k in tri],[tex[k] for k in tri],w)
        return
    faces.append(ids)
    coords.extend(tex)
    smoothing.append(w)

def body(i,cols,peak,crown):
    stalks=[[vertex(p) for v,p in col] for s,col in cols]
    center=vertex(peak)
    def snow(idx):
        x,y,z=vertices[idx]
        return uv(6,(x+1.23)/2.38,(y+.69)/1.39)
    for k,(s,col) in enumerate(cols):
        j=(k+1)%len(cols)
        a,b=stalks[k],stalks[j]
        t=cols[j][0] if j else 1
        for n in range(len(a)-1):
            u,v=col[n][0],col[n+1][0]
            ids=(a[n],b[n],b[n+1],a[n+1])
            if not i and u>=.835:
                tc=list(map(snow,ids))
            else:
                tc=[uv(i,s,u),uv(i,t,u),uv(i,t,v),uv(i,s,v)]
            w=.75 if u>.61 else (.245 if not i and .17<u<.46 else .41)
            face(ids,tc,w)
        ids=(a[-1],b[-1],center)
        tc=list(map(snow,ids)) if not i else [uv(i,s,col[-1][0]),uv(i,t,col[-1][0]),uv(i,(s+t)*.5,1)]
        face(ids,tc,.92 if crown else .44)

body(0,[outer(j,f,tier) for j,f in samples(tier)],(-.03,-.034,.545),True)
for i,(x,y,rx,ry,h,theta,base) in enumerate(FRAGS,1):
    n=(5,5,6)[tier]-(i==2)
    cold=i in (1,4)
    rings=[(0,0,.86),(.372,.48,1.06),(.769,.897,.677)]
    if tier:
        rings.insert(2,(.626,.719,.833))
    if tier==2 and cold:
        rings.append((.86,.966,.518))
    cols=[]
    for j in range(n):
        a=tau*j/n+.41*i
        column=[]
        for t,z,r in rings:
            scale=r*(1+.113*sin(3*a+z*2+i)+.071*cos(4*a-3*z))
            u=cos(a+t*.21)*scale
            v=sin(a+t*.21)*scale
            dx,dy=rx*u,ry*v
            zz=h*z+base*(1-z)+z*h*(.129*u+.078*v+.05*sin(a*3-i*.67))
            if i==5:
                # A joint chip leans out of the high end, its heel buried
                # in the outcrop. The old upright shape read as a pillar.
                dx*=.86+.23*z
                dy*=.86+.36*z
                zz+=z*(.042*v+.012*u)
            column.append((t,(x+dx*cos(theta)-dy*sin(theta)+(.052 if i==5 else -.017)*z,
                               y+dy*cos(theta)+dx*sin(theta)+(.051 if i==5 else .006)*z,zz)))
        cols.append((j/n,column))
    body(i,cols,(x+.027,y+.082,h*1.058) if i==5 else (x-.047,y+.009,h*1.026),cold)
for axis,(lo,hi) in enumerate(zip(spec['lo'],spec['hi'])):
    a,b=min(p[axis] for p in vertices),max(p[axis] for p in vertices)
    for p in vertices:
        p[axis]=lo+(p[axis]-a)*(hi-lo)/(b-a)
mesh=bpy.data.meshes.new('Split slab')
mesh.from_pydata(vertices,[],faces)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Runoff | Alpine 035',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
for j,tc in enumerate(coords):
    layer.data[j].uv=tc
normals=[]
for f,w in zip(mesh.polygons,smoothing):
    f.use_smooth=True
    for vi in f.vertices:
        avg=mesh.vertices[vi].normal
        d=avg.dot(f.normal)
        normals.append(f.normal.lerp(avg,w if d>.15 else .31).normalized())
mesh.normals_split_custom_set(normals)
mesh.update()
mat=materials.build_material('Granite | diagonal fault','paper',overrides={
    'Roughness':.83,'Specular IOR Level':.2})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
grain=tree.nodes.new('ShaderNodeTexImage')
grain.location=(-550,240)
grain.image=bpy.data.images.load(str(Path(work)/'slab.jpg'))
grain.image.pack()
tree.links.new(grain.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
triangles=sum(len(f.vertices)-2 for f in mesh.polygons)
print('Slab',triangles)
assert triangles<=(334,501,668)[tier]
