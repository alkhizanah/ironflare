"""Extruded steelwork in Blender's Z-up scene. Use directional UV charts
with the first coordinate running along the extrusion axis.
"""
import bpy
from mathutils import Vector as V
from math import sin,cos,pi,tau
from pathlib import Path
from studio.ops import materials
from swatches import uv
vertices=[]
polys=[]
texcoords=[]
soft=[]

def face(p,kind,st=None,w=0):
    if st is None:st=((0,0),(1,0),(1,1),(0,1))[:len(p)]
    assert len(st)==len(p)
    polys.append(list(range(len(vertices),len(vertices)+len(p))))
    vertices.extend(V(v) for v in p)
    texcoords.extend(uv(kind,*pair) for pair in st)
    soft.append(w)

def count():return sum(len(f)-2 for f in polys)
def box(a,b,k,show='fblrut',mapface=None):
    x,y,z=a
    X,Y,Z=b
    assert x<X and y<Y and z<Z,(a,b)
    p=[(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)]
    for tag,ids in [('f', (0,1,5,4)),('b',(2,3,7,6)),('l',(3,0,4,7)),('r',(1,2,6,5)),('t',(4,5,6,7)),('u',(3,2,1,0))]:
        if tag not in show:continue
        pts=[V(p[i]) for i in ids]
        special=mapface and tag in mapface
        kind=mapface[tag] if special else k
        long=(pts[1]-pts[0]).length>=(pts[3]-pts[0]).length
        face(pts,kind,None if long or special else [(0,0),(0,1),(1,1),(1,0)])
def beam(a,b,width,height,k,caps=0,n=0,cap=None,scale=1.):
    a,b=V(a),V(b)
    f=(b-a).normalized()
    x=V((1,0,0)) if abs(f.x)<.77 else V((0,1,0))
    v=f.cross(x).normalized()
    u=v.cross(f)
    if n:sec=[u*width*cos(tau*i/n)+v*height*sin(tau*i/n) for i in range(n)]
    else:sec=[(u*(width*i)+v*(height*j))*.5 for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    root=[a+d for d in sec]
    tip=[b+d*scale for d in sec]
    m=len(sec)
    for i in range(m):
        j=(i+1)%m
        s,t=(i/m,(i+1)/m) if n else (0,1)
        face((root[i],root[j],tip[j],tip[i]),k,[(0,s),(0,t),(1,t),(1,s)],.915 if n>=5 and k!='nut' else 0)
    tex=[(.5+.488*cos(tau*i/m),.5+.488*sin(tau*i/m)) for i in range(m)]
    if caps&1:face(root[::-1],cap or k,tex[::-1])
    if caps&2:face(tip,cap or k,tex)
def rod(a,b,r,k,n=6,caps=0,cap=None,scale=1.):beam(a,b,r,r,k,caps,n,cap,scale)
def plate(p,n,u,v,k):
    p,n,u,v=map(V,(p,n,u,v))
    if u.cross(v).dot(n)<0:u=-u
    face((p-u-v,p+u-v,p+u+v,p-u+v),k)
def disk(center,normal,r,k,n=8):
    f=V(normal).normalized()
    x=V((1,0,0)) if abs(f.x)<.8 else V((0,1,0))
    v=f.cross(x).normalized()
    u=v.cross(f)
    pts=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
    face([V(center)+r*(x*u+y*v) for x,y in pts],k,[(.5+.496*x,.5+.496*y) for x,y in pts])
def finish(label,image):
    mesh=bpy.data.meshes.new(label)
    mesh.from_pydata(vertices,[],polys)
    mesh.update()
    assert not mesh.validate()
    obj=bpy.data.objects.new(label,mesh)
    bpy.context.scene.collection.objects.link(obj)
    layer=mesh.uv_layers.new()
    assert len(layer.data)==len(texcoords)
    for j,t in enumerate(texcoords):layer.data[j].uv=t
    sums={}
    for f,w in zip(mesh.polygons,soft):
        if w and not isinstance(w,list):
            for j in f.vertices:
                key=tuple(vertices[j])
                sums.setdefault(key,V())
                sums[key]+=f.normal
    normals=[]
    for f,w in zip(mesh.polygons,soft):
        f.use_smooth=True
        for i,j in enumerate(f.vertices):
            n=f.normal
            if isinstance(w,list):n=w[i]
            elif w:n=n.lerp(sums[tuple(vertices[j])].normalized(),w).normalized()
            normals.append(n)
    mesh.normals_split_custom_set(normals)
    mat=materials.build_material(label,'paper',overrides={
        'Roughness':.775,'Specular IOR Level':.183})[0]
    tree=mat.node_tree
    bsdf=tree.nodes['Principled BSDF']
    paint=tree.nodes.new('ShaderNodeTexImage')
    paint.location=(-550,240)
    paint.image=bpy.data.images.load(str(image))
    paint.image.pack()
    tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
    mesh.materials.append(mat)
    mesh.update()
