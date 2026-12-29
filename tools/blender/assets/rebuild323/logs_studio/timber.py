"""Three rows of full roundwood with nested cross-sections and snow in the crotches."""
from pathlib import Path
from math import sin, cos, tau, pi, sqrt
from random import Random
from mathutils import Vector
from studio.ops import materials
from layout import STEMS, CENTERS, SKID, BASE, SOLE, uv, POCKETS, DRIFTS

verts=[]
polys=[]
tex=[]
weights=[]
def point(p):
    verts.append(Vector(p))
    return len(verts)-1

def face(ids,coords,weight):
    polys.append(tuple(ids))
    tex.extend(coords)
    weights.append(weight)

def timber(index):
    radius,near,far,bark,_=STEMS[index]
    support=index>14
    exterior=index in (0,5,6,10,11,14)
    if support:
        n=(8,10,12)[tier]
    elif tier==0:
        n=12 if index>=11 else 11
    else:
        n=16 if tier==2 and index>=11 else 14
    middle=(tier==2 and not support) or (tier==1 and exterior)
    steps=(0,.47,1) if middle else (0,1)
    phase=-pi*.5+(pi/n if support else .14*sin(index*57.))
    if not support:
        cx,cz,r=CENTERS[index]
    end_ids=[]
    for t in steps:
        ids=[]
        for j in range(n):
            a=phase+tau*j/n
            # Irregular cambium, a few millimeters of taper and a saw drift.
            x,z=cos(a),sin(a)
            if support:
                rr=radius*(1+.025*cos(3*a+index+t*.41))
                h=SKID*max(-1,min(1,z/cos(pi/n)))
                pos=(near+(far-near)*t,(-.515 if index==15 else .507)+x*rr,SOLE+SKID+h)
            else:
                variation=.015*cos(3*a+index*.95)+.011*sin(5*a-.82*index+t*.315)
                taper=(t-.5)*.048*cos(7.26*index)
                bulge=sin(t*pi)*(.013+.01*sin(a*4-index))
                rr=radius*(1+variation+taper+bulge)
                y=near+(far-near)*t+.006*sin(index*7+t*5)*x+.006*cos(index*3+t*2)*z
                x0=cx+x*rr+.004*(t-.5)*sin(index*13)+.005*sin(pi*t)*cos(index)
                z0=cz+z*rr+.002*sin(t*3+index)+.004*(t-.5)*cos(index*7)
                pos=(x0,y,z0)
            ids.append(point(pos))
        end_ids.append(ids)
    # Main stems point along +Y. The cross skids use +X and a mirrored local basis.
    for l,(lo,hi) in enumerate(zip(end_ids,end_ids[1:])):
        for j in range(n):
            k=(j+1)%n
            ids=(lo[j],hi[j],hi[k],lo[k])
            st=[uv(bark,1-t if (index in (3,7,8,12,16)) else t,s)
                for t,s in ((steps[l],j/n),(steps[l+1],j/n),(steps[l+1],(j+1)/n),(steps[l],(j+1)/n))]
            if support:
                ids=ids[::-1]
                st.reverse()
            face(ids,st,.94)
    for e,ids in enumerate((end_ids[0],end_ids[-1])):
        page=8+index
        extra=(0,5,6,10,11,12,13,14,15,16)
        if e and index in extra:
            page=25+extra.index(index)
        rotation=(.53*index+.1 if not e else .84*index+2.86)
        tc=[uv(page,.5+.5*cos(phase+tau*j/n+rotation),.5+.5*sin(phase+tau*j/n+rotation)) for j in range(n)]
        if bool(e)!=support:
            ids=ids[::-1]
            tc.reverse()
        face(ids,tc,0.)

for i in range(15):
    timber(i)
# Preserve the original saw-cut range. Both skids are level and have the
# precise original sole in every tier, including the flattened contact facets.
logs=list(verts)
for i in (15,16):
    timber(i)
low,high=min(v.y for v in logs),max(v.y for v in logs)
for v in logs:
    v.y=spec['lo'][1]+(spec['hi'][1]-spec['lo'][1])*(v.y-low)/(high-low)

def cover(i,columns,segments,fn):
    rows=[]
    for j in range(segments+1):
        t=j/segments
        row=[]
        for k in range(columns):
            f=k/(columns-1)
            row.append(point(fn(t,f)))
        rows.append(row)
    for j in range(segments):
        for k in range(columns-1):
            q=((j,k),(j,k+1),(j+1,k+1),(j+1,k))
            face([rows[a][b] for a,b in q],
                 [uv(7,.03+.94*(a/segments if i%2 else 1-a/segments),b/(columns-1)) for a,b in q],.96)

def trough(i):
    # Natural saddles on adjoining curved surfaces. Wind leaves punctures at
    # alternating ends. The front and rear taper deep into each hollow.
    left,right=11+i,12+i
    x1,z1,r1=CENTERS[left]
    x2,z2,r2=CENTERS[right]
    center=(x1+x2+r1-r2)/2
    line=(z1+r1+z2+r2)/2
    # Preserve the lee troughs through all levels. Extra samples round
    # the crests rather than moving them or extending them to the ends.
    samples=((0,1,2,3,4,5,6), (0,.5,1,2,3,4,4.5,5,6),
             (0,.5,1,2,2.5,3,4,4.5,5,6))[tier]
    def patch(t,f):
        k=2*f-1
        q=samples[round(t*(len(samples)-1))]
        j=min(5,int(q))
        u=q-j
        y,sway,w,loss=[a+(b-a)*u for a,b in zip(DRIFTS[i][j],DRIFTS[i][j+1])]
        wind=sin(y*17+5*i+.79*k)+.61*sin(y*37+2*i-k*1.38)
        x=center+k*w*(1+.069*wind)+sway
        y+=.023*sin(i*7+4*f+16.6*y)
        z=line-loss+.008*wind-.012*abs(k)
        if t in (0,1):
            z=line-.172
        if f in (0,1):
            cx,cz,r=(x1,z1,r1) if f==0 else (x2,z2,r2)
            z=cz+sqrt(max(.0001,r*r-(x-cx)**2))-.020
        return x,y,z
    cover(i,4 if tier==2 else 3,len(samples)-1,patch)

for j in range(3):
    trough(j)

def tucked(i,stem,sign,front,back):
    # A short heap of snow remains at each outside contact, descending from
    # the shoulder into the gap against the next tier.
    cx,cz,r=CENTERS[stem]
    def patch(t,f):
        spread=sin(pi*t)**.58
        w=.008+spread*(.042+.019*sin(14*t+i))
        x=cx+sign*.011+w*(2*f-1)+.015*sin(22*t+i)
        y=front+(back-front)*t+.018*cos(6*f+i)
        z=cz+sqrt(max(.001,r*r-(x-cx)**2))-.027
        if f==.5:
            z+=spread*(.041+.014*sin(17*t+i*4))
        return x,y,z
    cover(i,3,(3,4,5 if i==1 else 6)[tier],patch)

for j,data in enumerate(POCKETS):
    tucked(j,*data)
# The upper envelope is set by the deepest channel, preserving both skid soles.
scale=(spec['hi'][2]-BASE)/(max(v.z for v in verts)-BASE)
for v in verts:
    if v.z>BASE:
        v.z=BASE+(v.z-BASE)*scale
triangles=sum(len(p)-2 for p in polys)
print('Roundwood',triangles)
assert triangles<=(796,1194,1592)[tier],triangles
mesh=bpy.data.meshes.new('Crosscut pine')
mesh.from_pydata(verts,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Alpine 021 | Snow hollows',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
for j,t in enumerate(tex):
    layer.data[j].uv=t
# Keep cap normals out of the side interpolation: otherwise every straight
# trunk develops a fictitious highlight bulge along its full length.
sums=[Vector() for _ in verts]
for f,w in zip(mesh.polygons,weights):
    if w:
        for j in f.vertices:
            sums[j]+=f.normal
normals=[]
for f,w in zip(mesh.polygons,weights):
    f.use_smooth=True
    for j in f.vertices:
        normals.append(f.normal.lerp(sums[j].normalized(),w).normalized())
mesh.normals_split_custom_set(normals)
mat=materials.build_material('Roundwood | Pine and rime','paper',overrides={
    'Roughness':.839,'Specular IOR Level':.19})[0]
tree=mat.node_tree
bsdf=tree.nodes['Principled BSDF']
paint=tree.nodes.new('ShaderNodeTexImage')
paint.location=(-550,240)
paint.image=bpy.data.images.load(str(Path(work)/'pine.jpg'))
paint.image.pack()
tree.links.new(paint.outputs['Color'],bsdf.inputs['Base Color'])
mesh.materials.append(mat)
mesh.update()
