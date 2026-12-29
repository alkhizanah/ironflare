"""Studio scene recipe: lifted joint planes, weathered ridges and connected snowpack."""
from studio.ops import materials
from formation import BLOCKS, XS, YS, samples, side_samples, point, snow_point, uv
from mathutils import Vector

vertices=[]
faces=[]
coords=[]
smoothing=[]

def vertex(p):
    vertices.append(Vector(p))
    return len(vertices)-1

def face(indices,texcoords,smooth=.68):
    faces.append(indices)
    coords.extend(texcoords)
    smoothing.append(smooth)

def block(i):
    angles=side_samples(i,tier)
    rows=samples(i,tier)
    loops=[[vertex(point(i,a,v)) for a in angles] for v in rows[:-1]]
    # Correct for unequal superellipse edge lengths. Most of the correction
    # follows the entire column to keep the faults continuous across ledges.
    lengths=[]
    for loop in loops:
        s=[0.]
        for k,idx in enumerate(loop):
            nxt=loop[(k+1)%len(loop)]
            s.append(s[-1]+(vertices[idx]-vertices[nxt]).length)
        lengths.append([x/s[-1] for x in s])
    def offset(n,k):
        return .55*lengths[n][k]+.45*lengths[1][k]
    top=vertex(point(i,0,rows[-1]))
    for k in range(len(angles)):
        j=(k+1)%len(angles)
        for n,(r,q) in enumerate(zip(loops,loops[1:])):
            lo,hi=rows[n][0],rows[n+1][0]
            face((r[k],r[j],q[j],q[k]),
                 [uv(i,offset(n,k),lo),uv(i,offset(n,k+1),lo),
                  uv(i,offset(n+1,k+1),hi),uv(i,offset(n+1,k),hi)],.48 if n==0 else .58)
        r=loops[-1]
        a,b=offset(-1,k),offset(-1,k+1)
        face((r[k],r[j],top),
             [uv(i,a,rows[-2][0]),uv(i,b,rows[-2][0]),uv(i,(a+b)*.5,1)],.87)

def snowfall():
    # One open ground skirt curving into a saddle. Refine only the gullies
    # and runs of snow exposed between steps, leaving buried polygons coarse.
    ids=[[vertex(snow_point(x,y)) for x in range(len(XS))] for y in range(len(YS))]
    for y in range(len(YS)-1):
        for x in range(len(XS)-1):
            p=(ids[y][x],ids[y][x+1],ids[y+1][x+1],ids[y+1][x])
            c=[uv(10,*((vertices[j].x/2.64+.5,vertices[j].y/1.86+.5))) for j in p]
            if tier==2 and 1<=y<=7 and 2<=x<=8:
                m=sum((vertices[j] for j in p),Vector())/4
                m.z+=.009*math.sin(y*37.1+x*6.4)+.006
                mid=vertex(m)
                center=uv(10,m.x/2.64+.5,m.y/1.86+.5)
                for i in range(4):
                    j=(i+1)%4
                    face((p[i],p[j],mid),[c[i],c[j],center],1.)
            else:
                face(p,c,1.)

for i in range(len(BLOCKS)):
    block(i)
snowfall()
for axis,(lo,hi) in enumerate(zip(spec['lo'],spec['hi'])):
    a,b=min(p[axis] for p in vertices),max(p[axis] for p in vertices)
    for p in vertices:
        p[axis]=lo+(p[axis]-a)*(hi-lo)/(b-a)
mesh=bpy.data.meshes.new('Windward granite')
mesh.from_pydata(vertices,[],faces)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Outcrop | Alpine 007',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
for j,tc in enumerate(coords):
    layer.data[j].uv=tc
normals=[]
for f,w in zip(mesh.polygons,smoothing):
    f.use_smooth=True
    for vi in f.vertices:
        normals.append(f.normal.lerp(mesh.vertices[vi].normal,w).normalized())
mesh.normals_split_custom_set(normals)
mesh.update()
mat=materials.build_material('Granite | winter saddle','paper',overrides={
    'Roughness':.83,'Specular IOR Level':.2})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
grain=tree.nodes.new('ShaderNodeTexImage')
grain.location=(-550,240)
grain.image=bpy.data.images.load(texture)
grain.image.pack()
tree.links.new(grain.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
triangles=sum(len(f.vertices)-2 for f in mesh.polygons)
print('Outcrop',triangles)
assert triangles<=(777,1165,1554)[tier]
