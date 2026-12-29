"""Compact meshes with per-face atlas coordinates. Lengths in metres, Z up."""
from pathlib import Path
from math import sin,cos,tau,pi
from mathutils import Vector as V
from collections import Counter
import sys,json,bpy
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
from plan import *
SPEC=json.loads((ROOT/'spec.json').read_text())[ID]
def init(level):
    global tier,verts,faces,uvs,smoothing,budget,region
    tier=level
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    verts={};faces=[];uvs=[];smoothing=[];budget=Counter();region='frame'
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
uv4=[(0,0),(1,0),(1,1),(0,1)]
def face(points,m,uv=uv4,smooth=False):
    ox,oy,w,h=PATCH[m]
    ids=[];tex=[]
    for q,(u,v) in zip(points,uv,strict=True):
        ids.append(verts.setdefault(tuple(round(float(k),7) for k in q),len(verts)))
        tex.append(((ox+2+u*(w-4))/2048,1-(oy+2+(1-v)*(h-4))/1024))
    uvs.append(tex);faces.append(ids);smoothing.append(smooth)
    budget[region]+=len(ids)-2

def cap(ring,m,invert=False):
    n=len(ring)
    uv=[(.5+.49*cos(tau*i/n),.5+.49*sin(tau*i/n)) for i in range(n)]
    face(ring[::-1] if invert else ring,m,uv[::-1] if invert else uv)

def lathe(origin,axis,profile,n,m,ends='',arc=0,soft=True):
    # A profile of (axial offset,radius[,texture V]); optional per-strip materials.
    axis=axis.normalized()
    v=axis.cross(X if abs(axis.x)<.86 else Y).normalized()
    u=v.cross(axis)
    for j,q in enumerate(profile):
        z,r=q[:2]
        f=q[2] if len(q)>2 else j/(len(profile)-1)
        ring=[origin+axis*z+(u*cos(tau*i/n+arc)+v*sin(tau*i/n+arc))*r for i in range(n)]
        if not j:
            if 'b' in ends:cap(ring,m if isinstance(m,str) else m[0],True)
        else:
            mat=m if isinstance(m,str) else m[j-1]
            for i in range(n):
                k=(i+1)%n
                v0,v1=(bot,f) if isinstance(m,str) else (0,1)
                face([prev[i],prev[k],ring[k],ring[i]],mat,[(i/n,v0),((i+1)/n,v0),((i+1)/n,v1),(i/n,v1)],soft)
        prev=ring;bot=f
    if 't' in ends:cap(ring,m if isinstance(m,str) else m[-1])
def rod(a,b,r,n,m,ends='',soft=True):
    a,b=V(a),V(b)
    lathe(a,b-a,[(0,r),((b-a).length,r)],n,m,ends,soft=soft)
def block(center,size,m,omit='',front=None,top=None,rear=None):
    x,y,z=center;w,d,h=[q*.5 for q in size]
    p=[V((x+i*w,y+j*d,z+k*h)) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for tag,ind in zip('frbltu',[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]):
        if tag not in omit:
            mat={'f':front,'t':top,'b':rear}.get(tag)
            face([p[i] for i in ind],mat or m)
def strip(a,b,width,depth,m,up=Z,half=False):
    # Formed angle iron on the inner bay faces, box-section on the ties.
    d=b-a
    v=d.cross(up).normalized()*depth*.5
    u=v.cross(d).normalized()*width*.5
    p=[a-u-v,a+u-v,a+u+v,a-u+v]
    for j in range(2 if half else 4):
        i=(j+1)%4
        face([p[j],p[i],p[i]+d,p[j]+d],m,[(0,0),(0,1),(1,1),(1,0)])

def save(stem):
    pts=list(verts)
    cap=int(SPEC['cap']*(1+tier*.5)) if tier else min(SPEC['cap'],json.loads((ROOT/'before'/f'{ID}.stats.json').read_text())['triangles'])
    print('MifBlender',stem,sum(budget.values()),cap,budget,flush=True)
    assert sum(budget.values())<=cap
    for fn,key in [(min,'lo'),(max,'hi')]:
        bounds=[fn(v) for v in zip(*pts)]
        assert all(abs(q-t)<.0015 for q,t in zip(bounds,SPEC[key])),(bounds,SPEC[key])
    m=bpy.data.materials.new(MAT)
    m.use_nodes=True
    nodes=m.node_tree
    tex=nodes.nodes.new('ShaderNodeTexImage')
    im=bpy.data.images.load(str(TMP/f'{ID}.jpg'))
    im.pack()
    tex.image=im
    tex.location=(-510,120)
    bs=nodes.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.71
    bs.inputs['Specular IOR Level'].default_value=.147
    nodes.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    res=op_create_mesh(dict(name='Construction | '+ASSET,vertices=pts,faces=faces,uvs={ASSET:uvs},materials=[m.name],materialIndices=[0]*len(faces),smooth=smoothing))
    assert not res.get('zeroAreaFaces'),res
    obj=bpy.data.objects[res['name']]
    mesh=obj.data
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==sum(budget.values())
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(stem+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(stem+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
def make(build):
    for stem in sys.argv[sys.argv.index('--')+1:]:
        init([ID,ID+'-medium',ID+'-high'].index(stem))
        build(tier)
        save(stem)

def beam(a,b,w,h,key,up=Z,ends='',corners=0):
    # Trim an arbitrary-length section from a painted steel strip.
    a,b=V(a),V(b)
    d=(b-a).normalized()
    if abs(d.dot(up))>.99:up=X
    u=up.cross(d).normalized()
    v=d.cross(u)
    x,y=.5*w,.5*h
    e=corners
    sec=[(-x,-y),(x,-y),(x,y),(-x,y)]
    if e:sec=[(-x+e,-y),(x-e,-y),(x,-y+e),(x,y-e),(x-e,y),(-x+e,y),(-x,y-e),(-x,-y+e)]
    front=[a+i*u+j*v for i,j in sec]
    rear=[b+i*u+j*v for i,j in sec]
    extent=min(.994,max(.1,(b-a).length/2.72))
    for i in range(len(sec)):
        ratio=.18 if e and i%2==0 else 1
        m=key if isinstance(key,str) else key[((i-1)%len(sec))//(2 if e else 1)]
        face([front[i-1],front[i],rear[i],rear[i-1]],m,[(0,0),(0,ratio),(extent,ratio),(extent,0)])
    if 'b' in ends:cap(front,key if isinstance(key,str) else key[0],True)
    if 't' in ends:cap(rear,key if isinstance(key,str) else key[0])
