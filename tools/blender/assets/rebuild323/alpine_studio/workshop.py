"""Offline material painter and mesh tools for the Alpine Studio recipes."""
from math import *
import numpy as np
from random import Random
from mathutils import Vector as V
import bpy
recipes={}
rng=Random(141+number)
rand=rng.uniform
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
palette={
    'cedar':('895c3e','grain'),'larch':('ab7b54','grain'),'oak':('784a30','grain'),
    'fir':('634331','grain'),'clad':('926846','boards'),'deck':('a8784b','boards'),
    'end':('c69664','rings'),'metal':('414955','steel'),'flash':('91979a','steel'),
    'sash':('334151','glass'),'roof':('41454b','seam'),'snow':('edf3ff','snow'),'ice':('b1c7db','snow'),
    'iron':('2a3036','steel'),'bronze':('c68840','steel'),'glass':('354555','glass'),
    'stone':('786e63','rock'),'block':('81786d','stone'),'dark':('3b302a','grain'),
    'stucco':('d9c6a6','rock'),'pine':('3a5947','boards'),'jade':('385b4d','steel'),
    'red':('b43e24','paint'),'sky':('347ba3','paint'),'saffron':('edaf44','paint'),
    'pumpkin':('df6528','paint'),'oxblood':('852f23','weave'),'web':('dec99f','weave'),
    'slate':('555654','rock'),'granite':('827d72','rock'),'gneiss':('6b6964','rock'),
    'chrome':('c0c7c8','steel'),'blue':('35758a','steel'),'seat':('39404a','weave')}
def texture(key):
    base,kind=palette[key]
    color=np.array(list(bytes.fromhex(base)))/255
    R=np.random.default_rng(682+sum(map(ord,key)))
    n={'seam':1024,'glass':384,'boards':512,'grain':384,'stone':384,'snow':128,'steel':128}.get(kind,256)
    v,u=np.mgrid[:n,:n]/n
    def noise(a,b=None):
        b=b or a
        grid=R.normal(size=(b,a))
        x=u*a;y=v*b
        i=x.astype(int);j=y.astype(int)
        x-=i;y-=j
        return ((1-x)*grid[j,i]+x*grid[j,(i+1)%a])*(1-y)+y*((1-x)*grid[(j+1)%b,i]+x*grid[(j+1)%b,(i+1)%a])
    grit=R.standard_normal(u.shape)
    clouds=noise(5)*.57+noise(11)*.32+noise(24)*.23+noise(48)*.19+noise(92)*.15+grit*.13
    c=1+.10*clouds+.027*grit
    if kind in ('boards','grain'):
        # Dark knots and fibres displaced around the pith. U runs along the board.
        p=v+.003*noise(5,11)+.0013*noise(11,34)
        for i in range(10):
            x=(u-R.uniform(.08,.92))*.8
            y=v-R.uniform(.05,.95)
            r=np.sqrt(x*x+3*y*y)
            p+=y*np.exp(-r*r*290)
            c-=np.exp(-r*r*5300)*.45+.11*np.exp(-r*r*780)*np.cos(r*425)
        c+=.11*noise(5,99)+.08*noise(31,257)+.051*np.sin(p*740+noise(6,8)*4)
        c-=.23*(np.sin(p*420+noise(6,11)*1.6)>.978)
        c+=.08*noise(4,27)
        if kind=='boards':
            row=np.floor(v*8).astype(int)
            s=v*8%1
            c+=R.normal(0,.081,8)[row]-.45*(s<.042)+.16*((s>.042)&(s<.069))-.21*np.exp(-s*13)
            d=np.hypot((u*3+.51)%1-.5,(s-.22)*.25)
            c-=.56*(d<.011)
    elif kind=='rings':
        r=np.hypot(u-.47,v-.55)+clouds*.009
        c+=.115*np.sin(212*r)+.04*np.sin(395*r)-.25*(r>.435)
        c-=.51*((abs(np.sin(np.arctan2(v-.55,u-.47)*3.5+clouds*.04))<.028)&(r>.25))
    elif kind in ('rock','stone'):
        c+=.16*clouds+.075*noise(147)+.05*grit
        p=8*v+1.3*noise(3)+.3*clouds
        c+=.07*np.sin(p*4)-.13*(np.sin(p*4)>.91)
        if kind=='stone':
            t=4*v+.025*clouds
            s=(2.5*u+.44*np.floor(t)+.012*clouds)%1
            c-=.41*((s<.032)|(t%1<.075))
            c+=.17*((t%1>.075)&(t%1<.13))
    elif kind=='seam':
        s=8*v%1
        c+=.052*noise(3,149)
        c+=.055*np.cos(v*16*pi)
    elif kind=='glass':
        c=.57+.9*v+.14*clouds+.2*(np.sin((u+v*.56)*13)>.87)
        c-=.3*np.exp(-10*np.minimum(1-v,u))
    elif kind=='weave':
        c+=.053*np.sin(v*512)+.053*np.sin(u*495)
    elif kind=='snow':
        c=1+.029*clouds+.013*grit
    else:
        c+=.05*noise(10,89)+.19*(clouds+grit*.36>1.36)
    px=np.empty((n,n,4),dtype=np.float32)
    px[:,:,:3]=np.clip(color*c[:,:,None],.01,1)
    finish_paint(px,kind,key,u,v,clouds,noise,grit,R)
    px[:,:,3]=1
    img=bpy.data.images.new('Alps • '+key,n,n,alpha=False)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    mat=bpy.data.materials.new(key)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    bs=nodes.get('Principled BSDF')
    tx=nodes.new('ShaderNodeTexImage')
    tx.location=(-450,200);tx.image=img
    mat.node_tree.links.new(tx.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value={'glass':.23,'steel':.43,'seam':.53}.get(kind,.79)
    if kind in ('steel','seam'):bs.inputs['Metallic'].default_value=.24
    return mat

verts=[];faces=[];paints=[];maps=[];smooth=[]
def face(v,mat,axis=None,uv=None,soft=False):
    v=list(map(V,v))
    if uv is None:
        kind=palette[mat][1]
        n=(v[1]-v[0]).cross(v[-1]-v[0]).normalized()
        if axis is None or abs(n.dot(axis))>.998:
            axis=max([b-a for a,b in zip(v,v[1:]+v[:1])],key=lambda a:a.length).normalized()
        side=n.cross(axis).normalized()
        along=side.cross(n)
        uv=[(p.dot(along),p.dot(side)) for p in v]
        if kind in ('rings','glass'):
            x0,y0=map(min,zip(*uv));x1,y1=map(max,zip(*uv))
            uv=[((x-x0)/max(.001,x1-x0),(y-y0)/max(.001,y1-y0)) for x,y in uv]
        else:
            a,b={'boards':(3.3,1.75),'grain':(2.2,.95),'seam':(4,4.8),'rock':(1.25,1.25),'stone':(1.39,.83),'weave':(.25,.25)}.get(kind,(1.3,1.3))
            du,dv=(0,0) if kind in ('boards','seam','stone','rock') else (rand(0,1),rand(0,1))
            uv=[(x/a+du,y/b+dv) for x,y in uv]
    faces.append(tuple(range(len(verts),len(verts)+len(v))))
    verts.extend(v);paints.append(mat);maps.extend(uv);smooth.append(soft)
def skin(a,b,m,axis=None,soft=False,skip=()):
    for i in range(len(a)):
        if i in skip:continue
        j=(i+1)%len(a)
        face([a[i],a[j],b[j],b[i]],m,axis,soft=soft)
def solid(a,b,m,axis=None,ends=None,skip=()):
    if (V(a[1])-V(a[0])).cross(V(a[-1])-V(a[0])).dot(V(b[0])-V(a[0]))<0:a=a[::-1];b=b[::-1]
    skin(a,b,m,axis,skip=skip)
    if -1 not in skip:face(a[::-1],ends or m,axis)
    if -2 not in skip:face(b,ends or m,axis)
def bar(a,b,w,h,m,ref=None,skip=()):
    a,b=V(a),V(b);axis=(b-a).normalized()
    ref=ref if ref is not None else (Z if abs(axis.z)<.99 else Y)
    x=axis.cross(ref).normalized()*w*.5
    y=axis.cross(x).normalized()*h*.5
    ring=[-x-y,x-y,x+y,-x+y]
    solid([a+p for p in ring],[b+p for p in ring],m,axis,skip=skip)
def box(c,d,m,axis=None,skip=()):
    center=V(c);x,y,z=d
    if axis is None:axis=[X,Y,Z][d.index(max(d))]
    a=[center+V((i*x,j*y,-z))*.5 for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    solid(a,[p+Z*z for p in a],m,axis,skip=skip)
def beam(xz,y,depth,m,axis=Z):
    solid([(x,y-depth/2,z) for x,z in xz],[(x,y+depth/2,z) for x,z in xz],m,axis)
def pipe(a,b,r,m,k=8,ends=None,closed=True,soft=False):
    a,b=V(a),V(b);axis=(b-a).normalized()
    x=axis.cross(Z if abs(axis.z)<.91 else X).normalized()*r
    y=axis.cross(x)
    ring=[x*cos(2*pi*i/k)+y*sin(2*pi*i/k) for i in range(k)]
    p=[a+v for v in ring];q=[b+v for v in ring]
    skin(p,q,m,axis,soft)
    if closed:face(p[::-1],ends or m);face(q,ends or m)
def drift(c,rx,ry,h,k=8):
    c=V(c)
    a=[];b=[]
    for i in range(k):
        t=i*2*pi/k;u=V((rx*cos(t),ry*sin(t),0))*rand(.86,1.1)
        a.append(c+u);b.append(c+u*rand(.48,.77)+Z*h*rand(.53,.88))
    skin(a,b,'snow',soft=True)
    for i in range(k):face([b[i-1],b[i],c+Z*h],'snow',soft=True)
def finish():
    lo,hi=V(spec['lo']),V(spec['hi'])
    a=V(tuple(map(min,zip(*verts))));b=V(tuple(map(max,zip(*verts))))
    pts=[tuple(v) for v in verts]
    assert (lo-a).length<.0004 and (hi-b).length<.0004,(a,b)
    mesh=bpy.data.meshes.new(spec['asset']);mesh.from_pydata(pts,[],faces);mesh.update()
    count=sum(len(f)-2 for f in faces)
    assert count<=spec['cap'],(count,spec['cap'])
    materials=list(dict.fromkeys(paints))
    for m in materials:mesh.materials.append(texture(m))
    for f,m,s in zip(mesh.polygons,paints,smooth):
        f.material_index=materials.index(m);f.use_smooth=s
    layer=mesh.uv_layers.new(name='Joinery')
    layer.data.foreach_set('uv',np.array(maps,dtype=np.float32).ravel())
    import bmesh
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
    bm.to_mesh(mesh);bm.free();mesh.update()
    obj=bpy.data.objects.new(spec['asset'],mesh)
    bpy.context.scene.collection.objects.link(obj)
    count=sum(len(f.vertices)-2 for f in mesh.polygons)
    return {'triangles':count,'materials':materials}
