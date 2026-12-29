"""Clipped trail boards on a square larch upright."""
from pathlib import Path
from math import pi,tau,sin,cos
from mathutils import Vector
from studio.ops import materials
from swatches import boards,uv

vertices=[]
polys=[]
texcoords=[]
soft=[]
def face(p,kind,st=None,blend=0):
    if st is None:st=((0,0),(1,0),(1,1),(0,1))
    assert len(p)==len(st)
    polys.append(list(range(len(vertices),len(vertices)+len(p))))
    vertices.extend(Vector(q) for q in p)
    texcoords.extend(uv(kind,*q) for q in st)
    soft.append(blend)

def count():return sum(len(p)-2 for p in polys)

def timber():
    p=[(-.08,-.072),(.08,-.072),(.09,-.062),(.09,.082),(.08,.092),(-.08,.092),(-.09,.082),(-.09,-.062)]
    for i,((x,y),(X,Y)) in enumerate(zip(p,p[1:]+p[:1])):
        k=.065 if i%2 else 1
        face([(x,y,.404),(X,Y,.404),(X,Y,2.561),(x,y,2.561)],
             'shaft' if i in (0,3,4,7) else 'shaft2',[(0,0),(0,k),(1,k),(1,0)])
    def rim(w,z):
        return [(-w,.01-w,z),(w,.01-w,z),(w,.01+w,z),(-w,.01+w,z)]
    low,middle,top=rim(.112,.154),rim(.112,.411),rim(.102,.423)
    for i in range(4):
        j=(i+1)%4
        face((low[i],low[j],middle[j],middle[i]),'shoe')
        face((middle[i],middle[j],top[j],top[i]),'plate')
    face(top,'plate')
timber()

def drift(cap=False):
    n=((8,10,10) if cap else (10,16,18))[tier]
    inner=2 if cap or not tier else 3
    rings=[]
    for k in range(inner):
        row=[]
        for i in range(n):
            t=tau*i/n
            a=sin(i*4.84+k*2.178)
            b=cos(i*2.473+k*.89)
            if cap:
                f=(1,.742)[k]*(1+.041*a)
                r=.114*f/(abs(sin(t))**5+abs(cos(t))**5)**.2
                x,y=r*cos(t),.01+r*sin(t)
                z=(2.545,2.615)[k]+.011*b+.009*a
            else:
                f=((1,.516) if inner==2 else (1,.769,.415))[k]
                r=f*(1+.061*a+.047*b)
                x,y=.524*r*cos(t),.46*r*sin(t)
                z=((0,.191) if inner==2 else (0,.086,.21))[k]
                if k:z+=.016*a+.018*b
            row.append((x,y,z))
        rings.append(row)
    hub=(.007,.004,spec['hi'][2]) if cap else (.014,-.011,.246)
    if not cap:
        bottom=rings[0]
        ymin,ymax=min(v[1] for v in bottom),max(v[1] for v in bottom)
        low,high=spec['lo'][1],spec['hi'][1]
        rings[0]=[(min(.528,max(-.532,x)),low+(high-low)*(y-ymin)/(ymax-ymin),z) for x,y,z in bottom]
    def add(*points):
        st=[(.5+x*(3.2 if cap else .9),.5+y*(3.2 if cap else 1)) for x,y,z in points]
        face(points,'snow',st,.94)
    for i in range(n):
        j=(i+1)%n
        for a,b in zip(rings,rings[1:]):add(a[i],a[j],b[j],b[i])
        add(rings[-1][i],rings[-1][j],hub)
drift()
drift(True)
print('Upright',count())

def board(k,l,r,z):
    front,rear=-.149,-.096
    center=[(l,z-.109),(r,z-.109),(r,z+.052),(r-.072,z+.109),(l,z+.109)] if k!=1 else [
            (l,z-.109),(r,z-.109),(r,z+.109),(l+.072,z+.109),(l,z+.052)]
    def cap(d,outline,texture,reverse=False):
        p=outline[::-1] if reverse else outline
        face([(x,d,h) for x,h in p],texture,[((x-l)/(r-l),.5+(h-z)/.218) for x,h in p])
    if tier==2:
        inset=[(x+(.005 if x<0 else -.005),h+(.005 if h<z else -.005)) for x,h in center]
        cap(front-.005,inset,f'face{k}')
    else:
        cap(front,center,f'face{k}')
    cap(rear,center,f'back{k}',True)
    for i,(x,h) in enumerate(center):
        j=(i+1)%len(center)
        X,H=center[j]
        end=abs(X-x)<.11
        st=((0,0),(1,0),(1,1),(0,1)) if end else ((0,0),(0,1),(1,1),(1,0))
        face([(x,front,h),(x,rear,h),(X,rear,H),(X,front,H)],'end' if end else 'edge',st)
        if tier==2:
            a,b=inset[i],inset[j]
            face([(x,front,h),(X,front,H),(b[0],front-.005,b[1]),(a[0],front-.005,a[1])],'edge')

def head(x,y,z,r,sign,n,truncate=False):
    def ring(y,r):
        return [(x+r*cos(tau*i/n),y,z-sign*r*sin(tau*i/n)) for i in range(n)]
    rim=ring(y,r)
    tip=ring(y+sign*r*.69,r*.77)
    for j in range(n):
        i=j-1
        if truncate:
            face((rim[i],rim[j],tip[j],tip[i]),'iron')
        else:
            face((rim[i],rim[j],(x,y+sign*r*.74,z)),'bolt',[(.07,.15),(.93,.15),(.5,.86)],.32)
    if truncate:
        face(tip,'bolt',[(.5+.49*cos(tau*i/n),.5+sign*.49*sin(tau*i/n)) for i in range(n)])

def saddle(z):
    # Continuous zinc saddle across the front of the shaft. Its two ears
    # carry individual bolts on either side of the timber.
    a,b=-.166,.166
    y,Y=-.097,-.066
    z0,z1=z-.045,z+.045
    for p in [[(a,y,z0),(a,Y,z0),(b,Y,z0),(b,y,z0)],
              [(a,y,z1),(b,y,z1),(b,Y,z1),(a,Y,z1)],
              [(a,y,z0),(a,y,z1),(a,Y,z1),(a,Y,z0)],
              [(b,y,z0),(b,Y,z0),(b,Y,z1),(b,y,z1)]]:face(p,'plate')
    for s in (-1,1):
        x=.12*s
        face(((x+.046,Y,z0),(x-.046,Y,z0),(x-.046,Y,z1),(x+.046,Y,z1)),'rear')
        d=-.156 if tier==2 else -.151
        face(((x-.033,d,z-.034),(x+.033,d,z-.034),(x+.033,d,z+.034),(x-.033,d,z+.034)),'washer')
        head(x,d,z,.021,-1,(6,6,8)[tier],tier>0)
        if tier:head(x,Y,z,.019,1,6,tier==2)

def crust(k,l,r,z):
    # Two banks of settled snow with a crumbled break. Small bare
    # shoulders leave both the cut corner and the toast-brown rim readable.
    n=(6,8,10)[tier]
    def section(i):
        f=i/n
        x=l+.009+(r-l-.018)*f
        d=.006*sin(12.3*i+4*k)
        h=.039+.009*cos(i*4.11-k)+.008*sin(i*1.33+k)
        if i in (0,n):h*=.37
        if i==(k*3+2)%(n-2)+1:h=.012
        return [(x,-.156+d,z-.008+.005*cos(i*2.41)),(x,-.129+d,z+h),(x,-.093+d*.5,z-.005)]
    for i in range(n):
        a,b=section(i),section(i+1)
        for j in (0,1):
            face((a[j],b[j],b[j+1],a[j+1]),'snow',[(i/n,j*.44),((i+1)/n,j*.44),
                 ((i+1)/n,(j+1)*.44),(i/n,(j+1)*.44)],.77)
    face(section(0),'snow',[(0,0),(.5,1),(1,0)])
    face(section(n)[::-1],'snow',[(0,0),(.5,1),(1,0)])
for k,(l,r,z) in enumerate(boards):
    board(k,l,r,z)
    saddle(z)
    crust(k,l+(.072 if k==1 else 0),r-(.072 if k!=1 else 0),z+.109)
if tier:
    for s in (-1,1):head(0,.01+s*.112,.306,.021,s,6)
print('Total',count())
mesh=bpy.data.meshes.new('Larch | wayfinder')
assert count()<=(300,486,648)[tier],count()
mesh.from_pydata(vertices,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Wayfinder 042 | Larch timber',mesh)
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
mat=materials.build_material('Wayfinder | Larch and zinc','paper',overrides={
    'Roughness':.84,'Specular IOR Level':.16})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
paint=tree.nodes.new('ShaderNodeTexImage')
paint.location=(-550,240)
paint.image=bpy.data.images.load(str(Path(work)/'wayfinder.jpg'))
paint.image.pack()
tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
mesh.update()
