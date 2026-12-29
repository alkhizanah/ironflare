"""Asset Studio local Blender build. All profiles in metres and authored in world axes."""
import bpy
from mathutils import Vector as V
from math import pi, cos, sin, tau
from pathlib import Path
import os,json,sys

base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
out=Path.home()/'ssd/ironflare/rebuild323/asset'
tmp=Path(os.environ['TMPDIR'])/'sitekit_asset'
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
rect=[(0,0),(1,0),(1,1),(0,1)]
def face(points,tile,uv=None,normal=None,ns=None):
    points=list(map(V,points))
    if uv is None:
        uv=rect if len(points)==4 else [(.5+.49*cos(i*tau/len(points)),.5+.49*sin(i*tau/len(points))) for i in range(len(points))]
    n=(points[1]-points[0]).cross(points[2]-points[0]).normalized()
    if normal is not None and n.dot(normal)<0:
        points=points[::-1];uv=uv[::-1];ns=ns[::-1] if ns else None
    assert n.length>.99,(points,tile)
    mi,x,y,w,h=charts[tile]
    ids=[]
    for p,(u,v) in zip(points,uv,strict=True):
        k=tuple(round(q,6) for q in p)
        if k not in index:index[k]=len(index)
        ids.append(index[k])
        uvs.extend((x+w*u,y+h*v))
    polys.append(ids);materials.append(mi)
    normals.extend(ns or [(-n if normal is not None and n.dot(normal)<0 else n)]*len(points))
    groups.setdefault(group,set()).update(ids)

def block(c,size,tile,skip='',axes=(X,Y,Z),special=None):
    a,b,d=[v*r*.5 for v,r in zip(axes,size)]
    c=V(c)
    for f,u,v,q in [('f',a,d,-b),('r',b,d,a),('b',-a,d,b),('l',-b,d,-a),('t',a,b,d),('d',a,-b,-d)]:
        if f not in skip:face([c+q+u*i+v*j for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],(special or {}).get(f,tile))
def axis(p,q):
    d=(V(q)-V(p)).normalized()
    a=(Z if abs(d.z)<.98 else Y).cross(d).normalized()
    return a,d.cross(a),d
def beam(p,q,w,h,tile,skip='td'):
    block((V(p)+V(q))*.5,(w,h,(V(q)-V(p)).length),tile,skip,axis(p,q))
def lathe(c,ax,rings,n,front=None,rear=None,phase=0,soft=True):
    """Rows give axial station, radius and map used to reach that station."""
    a,b,d=axis((0,0,0),ax)
    angles=[tau*i/n+phase for i in range(n)]
    dirs=[a*cos(t)+b*sin(t) for t in angles]
    ends=[(.5+.495*cos(t),.5+.495*sin(t)) for t in angles]
    for j,(s,r,tile) in enumerate(rings):
        pts=[V(c)+d*s+k*r for k in dirs]
        if j==0:
            if rear:face(pts,rear,ends,-d)
        else:
            dr=(r-r0);dh=(s-s0)
            ns=[(k*dh-d*dr).normalized() for k in dirs]
            for i in range(n):
                h=(i+1)%n;u,v=i/n,(i+1)/n
                face([prev[i],prev[h],pts[h],pts[i]],tile,[(u,0),(v,0),(v,1),(u,1)],ns=[ns[i],ns[h],ns[h],ns[i]] if soft else None)
        prev=pts;s0=s;r0=r
    if front:face(pts,front,ends,d)
def rod(p,q,r,n,tile,caps='',phase=0):
    d=V(q)-V(p)
    lathe(p,d,[(0,r,None),(d.length,r,tile)],n,tile if 't' in caps else None,tile if 'd' in caps else None,phase)

def octagon(w,h,r):
    x,y=w*.5,h*.5
    return [(-x+r,-y),(x-r,-y),(x,-y+r),(x,y-r),(x-r,y),(-x+r,y),(-x,y-r),(-x,-y+r)]
def cabinet(c,u,v,rings,front,back=None):
    """Loft a formed sheet casing from rear to front, in its own axial plane."""
    d=u.cross(v);c=V(c)
    prev=None
    for s,w,h,r,tile in rings:
        outline=octagon(w,h,r) if r else [((a-.5)*w,(b-.5)*h) for a,b in rect]
        pts=[c+u*x+v*y+d*s for x,y in outline]
        uv=[(.5+x/w,.5+y/h) for x,y in outline]
        if prev is None:
            if back:face(pts,back,uv,-d)
        else:
            assert len(prev)==len(pts)
            for j in range(len(pts)):
                tex=tile[j-1] if isinstance(tile,list) else tile
                if tex:face([prev[j-1],prev[j],pts[j],pts[j-1]],tex)
        prev=pts
    if front:face(pts,front,uv,d)

def cable(pts,r,tile,n=3):
    """Continuous cable with a transport frame, clear of the rail."""
    pts=list(map(V,pts));prev=None
    a=axis(pts[0],pts[1])[0]
    for i,p in enumerate(pts):
        d=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        b=d.cross(a).normalized();a=b.cross(d).normalized()
        ns=[a*cos(t*tau/n)+b*sin(t*tau/n) for t in range(n)]
        ring=[p+r*k for k in ns]
        if prev:
            for j in range(n):
                face([prev[j-1],prev[j],ring[j],ring[j-1]],tile)
        prev=ring

def pack():
    print(key,'tris',sum(len(f)-2 for f in polys), 'budget',cap,flush=True)
    assert sum(len(f)-2 for f in polys)<=cap
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    mesh=bpy.data.meshes.new(stem+' | '+spec['asset'])
    mesh.from_pydata(list(index),[],polys)
    assert not mesh.validate(verbose=True)
    mesh.uv_layers.new(name='Site equipment').data.foreach_set('uv',uvs)
    ob=bpy.data.objects.new(spec['asset'],mesh)
    bpy.context.scene.collection.objects.link(ob)
    for k,v in groups.items():ob.vertex_groups.new(name=k).add(sorted(v),1,'REPLACE')
    for i,(name,rough,metal) in enumerate(palette):
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        graph=mat.node_tree
        node=graph.nodes.get('Principled BSDF')
        node.inputs['Roughness'].default_value=rough
        node.inputs['Metallic'].default_value=metal
        node.inputs['Specular IOR Level'].default_value=.037 if name.endswith('microprismatic film') else .23
        img=graph.nodes.new('ShaderNodeTexImage'); img.location=(-475,300)
        masked=name.endswith('cut rims')
        path=tmp/(f'{stem}-{i}'+('.png' if masked else '.jpg'))
        img.image=bpy.data.images.load(str(path));img.image.pack();img.image.filepath='//'+path.name
        graph.links.new(img.outputs['Color'],node.inputs['Base Color'])
        if masked:
            cut=graph.nodes.new('ShaderNodeMath')
            cut.operation='GREATER_THAN'
            cut.inputs[1].default_value=.45
            cut.location=(-260,-90)
            graph.links.new(img.outputs['Alpha'],cut.inputs[0])
            graph.links.new(cut.outputs[0],node.inputs['Alpha'])
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',materials)
    mesh.polygons.foreach_set('use_smooth',[True]*len(polys))
    mesh.update()
    mesh.normals_split_custom_set(normals)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(key+'.blend')),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(out/(key+'.glb')),export_format='GLB',use_selection=True,export_yup=True,export_image_format='AUTO',export_normals=True,export_texcoords=True)
for key in sys.argv[sys.argv.index('--')+1:]:
    stem,_,suffix=key.partition('-');level=['','medium','high'].index(suffix)
    spec=json.loads((out.parent/'spec.json').read_text())[stem]
    palette,charts=json.loads((tmp/f'{stem}.json').read_text())
    cap=spec['cap']*(level+2)//2
    index={};uvs=[];polys=[];materials=[];normals=[];groups={}
    group='Frame'
    script=base/(spec['asset'].split('/')[1]+'.py')
    exec(compile(script.read_text(),str(script),'exec'))
    pack()
