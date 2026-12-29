"""Individual curved fern fronds sharing one three-variety, two-sided atlas."""
import json
import os
import sys
from pathlib import Path
from math import sin, cos, pi, tau

import bpy
from mathutils import Vector as V

ROOT=Path.home()/'ssd/ironflare/rebuild323'
OUT=ROOT/'asset'
SPEC=json.loads((ROOT/'spec.json').read_text())['106']
ART=Path(os.environ['TMPDIR'])/'green_asset323/Dryopteris_106.png'
UP=V((0,0,1))

# Tip position, bow above chord, pinna spread, cant at apex, torsion, drift, colour.
# The left and right vaults are the oldest foliage. One pale, unfurling frond
# rises just right of centre, between two taller olive-green leaf silhouettes.
FRONDS=[
    (-.91,-.10,.012, .265,.169, .94, .32, .019,2),
    ( .75, .11,.046, .226,.145, .89,-.13,-.063,0),
    (-.47, .49,.143, .245,.153,-.54, .41, .038,0),
    ( .47,-.45,.117, .22, .149,-.60, .24,-.016,2),
    (-.26,-.58,.025, .218,.143, .41,-.21,-.023,0),
    ( .12, .61,.08,  .253,.163,-.76, .14,-.062,2),
    (-.81, .20,.333, .215,.14, -1.07, .28, .021,0),
    ( .69,-.12,.396, .20, .158,-.95,-.24, .052,0),
    ( .51, .39,.305, .164,.155, .59, .43,-.038,2),
    (-.43,-.34,.481, .118,.135, .72, .37,-.028,2),
    ( .31,-.47,.33,  .141,.14, -.52, .32, .07, 0),
    (-.52, .04,.743, .118,.141, .82, .26,-.039,0),
    ( .35, .23,.605, .135,.133,-.47, .36, .014,2),
    ( .18,-.14,.705, .079,.104, .35, .34,-.041,1),
    (-.06, .39,.563, .159,.129, .63, .19, .037,0),
]

def material():
    mat=bpy.data.materials.new('Dryopteris | forest fern')
    mat.use_nodes=True
    mat.use_backface_culling=False
    t=mat.node_tree
    shader=t.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.76
    shader.inputs['Specular IOR Level'].default_value=.13
    tex=t.nodes.new('ShaderNodeTexImage')
    tex.location=(-520,300)
    tex.image=bpy.data.images.load(str(ART))
    tex.image.pack()
    t.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    cut=t.nodes.new("ShaderNodeMath")
    cut.operation='GREATER_THAN'
    cut.inputs[1].default_value=.42
    cut.location=(-270,-100)
    t.links.new(tex.outputs['Alpha'],cut.inputs[0])
    t.links.new(cut.outputs[0],shader.inputs['Alpha'])
    return mat

class Fern:
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.uv=[]

    def strip(self,rows):
        for index,(center,edge,u,r,v) in enumerate(rows):
            n=len(self.verts)
            self.verts.extend((center-edge,center+edge))
            if index:
                self.faces.append((n-2,n-1,n+1,n))
                self.uv.extend((left,right,((u+r)/1024,v/1024),((u-r)/1024,v/1024)))
            left,right=((u-r)/1024,v/1024),((u+r)/1024,v/1024)

    def frond(self,i,steps):
        x,y,h,bow,width,bank,twist,drift,slot=FRONDS[i]
        along=V((x,y,0))
        side=along.cross(UP).normalized()
        root=along.normalized()*(.008+.014*(1-i/15))
        rows=[]
        for j in range(steps+1):
            f=j/steps
            # A slightly delayed extension makes the stipes stand clear at the crown.
            d=.54*f+.46*f*f
            z=.013*(1-f)+h*f+4*bow*f*(1-f)
            center=root*(1-f)+along*d+UP*z+side*drift*sin(pi*f)
            tangent=(along*(.54+.92*f)+UP*(h-.013+4*bow*(1-2*f))-root+side*(pi*drift*cos(pi*f))).normalized()
            lateral=tangent.cross(UP).normalized()
            angle=bank+twist*(f-.44)
            axis=lateral*cos(angle)+lateral.cross(tangent)*sin(angle)
            # Tightly trim transparent ends while leaving the full apex and the basal petiole.
            trim=min(1,.09+f*6.5,.057+(1-f)*3.63)
            rows.append((center,axis*width*trim,slot*320+160,158*trim,2+1019*f))
        self.strip(rows)

    def crown(self,n):
        for i in range(n):
            a=tau*i/n+.31
            start=V((cos(a),sin(a),0))*.024
            end=start*(1.78+.37*sin(i*2.7))+UP*(.088+.027*cos(i*2.42))
            side=UP.cross(start).normalized()*.044
            y=(i%5)*204
            self.strip([(start,side,992,31,4+y),(end,side,992,31,201+y)])

    def save(self,key,tier):
        for i in range(len(FRONDS)):
            self.frond(i,4+2*tier)
        self.crown(4+2*tier)
        lo,hi=map(V,[SPEC['lo'],SPEC['hi']])
        a,b=V(map(min,zip(*self.verts))),V(map(max,zip(*self.verts)))
        assert a.z>=-0.001, a
        # Pin the root to the origin even if the tip distribution is asymmetric.
        def fit(p):
            return (p.x*(hi.x/b.x if p.x>0 else lo.x/a.x),
                    p.y*(hi.y/b.y if p.y>0 else lo.y/a.y),
                    lo.z+(p.z-a.z)*(hi.z-lo.z)/(b.z-a.z))
        me=bpy.data.meshes.new('Wood fern')
        me.from_pydata([fit(p) for p in self.verts],[],self.faces)
        assert not me.validate(verbose=True)
        me.materials.append(material())
        uv=me.uv_layers.new(name='Fronds')
        uv.data.foreach_set('uv',[v for pair in self.uv for v in pair])
        for poly in me.polygons:
            poly.use_smooth=True
        me.update()
        me.calc_loop_triangles()
        assert len(me.loop_triangles)<=int(SPEC['cap']*(1+tier/2))
        ob=bpy.data.objects.new('Wood fern',me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active=ob
        ob.select_set(True)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',
                                  export_image_format='AUTO',use_selection=True,export_yup=True)

for key in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.unit_settings.system='METRIC'
    Fern().save(key,['106','106-medium','106-high'].index(key))
