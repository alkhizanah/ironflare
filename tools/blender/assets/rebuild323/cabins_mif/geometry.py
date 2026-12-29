"""Small construction props. MifBlender authoring with explicit loop UVs & normals."""
import bpy, sys, json
from pathlib import Path
from mathutils import Vector as V
from collections import Counter
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh

root=Path.home()/'ssd/ironflare/rebuild323'
specs=json.loads((root/'spec.json').read_text())
quad=((0,0),(1,0),(1,1),(0,1))
tags='frbltu'
def face(p,m,uv=quad,n=None):
    verts=[tuple(round(float(v),7) for v in point) for point in p]
    ids=[vertices.setdefault(a,len(vertices)) for a in verts]
    assert len(set(ids))==len(p)==len(uv), (p,uv)
    faces.append(ids)
    uvs.append([tuple(map(float,q)) for q in uv])
    slots.append(names.index(m))
    normals.extend([tuple(V(q).normalized()) for q in n] if n else [(0.,0.,0.)]*len(p))
    budget[section]+=len(p)-2

def box(c,size,m,omit='',mats=None,uv=None):
    x,y,z=c
    w,d,h=[k/2 for k in size]
    p=[(x+a*w,y+b*d,z+e*h) for e in (-1,1) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for tag,idx in zip(tags,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]):
        if tag not in omit:
            face([p[i] for i in idx],(mats or {}).get(tag,m),(uv or {}).get(tag,quad))

def make(code,materials,build):
    global level,vertices,faces,uvs,normals,slots,names,section,budget
    spec=specs[code]
    tmp=Path.home()/('ssd/tmp/ironflare-mif-'+code)
    out=root/'mif'
    for key in sys.argv[sys.argv.index('--')+1:]:
        assert key in (code,code+'-medium',code+'-high')
        level=(code,code+'-medium',code+'-high').index(key)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version=0
        vertices={};faces=[];uvs=[];slots=[];normals=[];names=list(materials);budget=Counter();section='body'
        build(level)
        cap=int((1+.5*level)*spec['cap'])
        if not level:cap=min(cap,json.loads((root/'before'/(code+'.stats.json')).read_text())['triangles'])
        print(key,sum(budget.values()),cap,budget,flush=True)
        assert sum(budget.values())<=cap
        for fn,k in ((min,'lo'),(max,'hi')):
            bounds=[fn(vals) for vals in zip(*vertices)]
            assert all(abs(a-b)<.001 for a,b in zip(bounds,spec[k])),(bounds,spec[k])
        assert set(slots)==set(range(len(names)))
        for name,(rough,metal,specular) in materials.items():
            mat=bpy.data.materials.new(name)
            mat.use_nodes=True
            tree=mat.node_tree
            shader=tree.nodes.get('Principled BSDF')
            if isinstance(rough,str):
                ramp=tree.nodes.new('ShaderNodeTexImage')
                ramp.image=bpy.data.images.load(str(tmp/(rough+'.png')))
                ramp.image.colorspace_settings.name='Non-Color'
                ramp.image.pack()
                ramp.location=(-490,-290)
                tree.links.new(ramp.outputs['Color'],shader.inputs['Roughness'])
            else:
                shader.inputs['Roughness'].default_value=rough
            shader.inputs['Metallic'].default_value=metal
            shader.inputs['Specular IOR Level'].default_value=specular
            tex=tree.nodes.new('ShaderNodeTexImage')
            tex.image=bpy.data.images.load(str(tmp/(name+'.jpg')))
            tex.image.pack()
            tex.location=(-490,90)
            tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        res=op_create_mesh(dict(name=spec['asset'],vertices=list(vertices),faces=faces,uvs={'Layout':uvs},materials=names,materialIndices=slots,smooth=True))
        assert not res.get('zeroAreaFaces'),res
        mesh=bpy.data.objects[res['name']].data
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles)==sum(budget.values()) and len(mesh.loops)==len(normals)
        # Unspecified loops follow each face, even if the neighboring face shares its edge.
        for p in mesh.polygons:
            for i in p.loop_indices:
                if normals[i]==(0.,0.,0.):normals[i]=tuple(p.normal)
        mesh.normals_split_custom_set(normals)
        bpy.ops.wm.save_as_mainfile(filepath=str(out/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(out/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
