import bpy,sys,math,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import charts
hi,lo,out,size=sys.argv[sys.argv.index("--")+1:]; size=int(size)
bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=hi); H=[o for o in s.objects if o.type=="MESH"][0]
bpy.context.view_layer.objects.active=H; H.select_set(True); bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
bpy.ops.wm.obj_import(filepath=lo,forward_axis="Y",up_axis="Z"); W=[o for o in s.objects if o.type=="MESH" and o is not H][0]
print("bounds",[round(x,3) for x in H.dimensions],[round(x,3) for x in W.dimensions])
for o in s.objects: o.select_set(False)
W.select_set(True); bpy.context.view_layer.objects.active=W
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(75))
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT"); charts.unwrap(W,int(os.environ.get("CHARTS","70")),0.002)
s.render.engine="CYCLES"; s.cycles.device="CPU"; s.cycles.samples=4; s.render.threads_mode="FIXED"; s.render.threads=8
m=bpy.data.materials.new("low"); m.use_nodes=True; W.data.materials.clear(); W.data.materials.append(m); T=m.node_tree; B=T.nodes["Principled BSDF"]
hm=H.data.materials[0]; ht=hm.node_tree; hb=[x for x in ht.nodes if x.type=="BSDF_PRINCIPLED"][0]; ho=[x for x in ht.nodes if x.type=="OUTPUT_MATERIAL"][0]; hs=[x.from_socket for x in ho.inputs["Surface"].links][0]
em=ht.nodes.new("ShaderNodeEmission")
col=hb.inputs["Base Color"].links[0].from_socket; mr=[x for x in ht.nodes if x.type=="TEX_IMAGE" and x.image and x.image.colorspace_settings.name!="sRGB"]
mrt=hb.inputs["Roughness"].links[0].from_node; mrs=mrt.inputs[0].links[0].from_socket if mrt.type!="TEX_IMAGE" else mrt.outputs[0]
H.select_set(True); W.select_set(True); bpy.context.view_layer.objects.active=W
bk=dict(use_selected_to_active=True,cage_extrusion=0.012,max_ray_distance=0.03,margin=12,margin_type="ADJACENT_FACES")
im={}
def go(name,srgb,kind,sock=None):
    i=bpy.data.images.new(name,size,size); i.colorspace_settings.name="sRGB" if srgb else "Non-Color"
    n=T.nodes.new("ShaderNodeTexImage"); n.image=i; T.nodes.active=n
    if sock: ht.links.new(sock,em.inputs[0]); ht.links.new(em.outputs[0],ho.inputs["Surface"])
    else: ht.links.new(hs,ho.inputs["Surface"])
    bpy.ops.object.bake(type=kind,**bk); i.pack(); im[name]=n
go("color",True,"EMIT",col); go("mr",False,"EMIT",mrs); go("normal",False,"NORMAL")
T.links.new(im["color"].outputs[0],B.inputs["Base Color"])
sp=T.nodes.new("ShaderNodeSeparateColor"); T.links.new(im["mr"].outputs[0],sp.inputs[0]); T.links.new(sp.outputs[1],B.inputs["Roughness"]); T.links.new(sp.outputs[2],B.inputs["Metallic"])
nm=T.nodes.new("ShaderNodeNormalMap"); T.links.new(im["normal"].outputs[0],nm.inputs[1]); T.links.new(nm.outputs[0],B.inputs["Normal"])
H.select_set(False)
bpy.ops.export_scene.gltf(filepath=out,use_selection=True,export_image_format="JPEG",export_jpeg_quality=93,export_tangents=True)
