"""Assemble one winter hearth with a fixed, captured animated core."""
from pathlib import Path
from math import sin, cos, tau, radians, atan2
from random import Random
from mathutils import Vector
from studio.ops import materials
from layout import COURSE, JOINTS, FROST, uv, fire_uv
from hearth_flame import flame

points=[]
polys=[]
st=[]
blend=[]
def vert(p):
    points.append(Vector(p))
    return len(points)-1

def face(ids,tcs,s=.56):
    polys.append(tuple(ids))
    st.extend(tcs)
    blend.append(s)

def ring(a,r,z):
    return Vector((cos(a)*r,sin(a)*r,z))

def strips(rows,levels,us,tile,s):
    n=len(us)-1
    for l,(row,nxt) in enumerate(zip(rows,rows[1:])):
        for k in range(n):
            j=(k+1)%n
            face((row[k],row[j],nxt[j],nxt[k]),
                 [uv(tile,u,v) for u,v in ((us[k],levels[l]),(us[k+1],levels[l]),
                  (us[k+1],levels[l+1]),(us[k],levels[l+1]))],s)
    for k in range(n):
        j=(k+1)%n
        face((rows[-1][k],rows[-1][j],rows[-1][n]),
             [uv(tile,us[k],levels[-1]),uv(tile,us[k+1],levels[-1]),
              uv(tile,.5*(us[k]+us[k+1]),1)],s+.1)

def fieldstone(i):
    h,dep,offset,lean,_=COURSE[i]
    angle=radians((JOINTS[i]+JOINTS[i+1])/2)
    arc=radians(JOINTS[i+1]-JOINTS[i])/2
    # Asymmetric angular plan. Midpoints preserve the layered fractures and
    # the little projecting toe when a close mesh replaces the distance mesh.
    contour=[(0,0,.95),(.123,-.75,.88),(.199,-.984,.54),(.305,-.96,-.68),
             (.375,-.71,-.94),(.5,0,-1),(.625,.76,-.97),(.700,.97,-.58),
             (.808,.953,.61),(.88,.68,.96)]
    if tier==0:
        del contour[-1],contour[1]
    elif tier==1:
        del contour[-1]
    else:
        contour.insert(5,(.432,-.39,-1.01))
        contour.insert(8,(.657,.879,-.839))
    # In local coordinates +x follows the course anticlockwise and +y points
    # into the heat. The front quartz block and rear spire have distinct ridges.
    def p(x,y,z):
        a=angle+arc*x
        rad=.844+offset-dep*y-.031*x*x
        return ring(a,rad,z)
    rows=[]
    us=[u for u,x,y in contour]+[1.]
    shoulder=.627+.083*cos(i*13.45) if i!=2 else .46
    bands=[(0,.935,.0),(.44,1.,shoulder),(.746,.796+.091*sin(i*21.41),.904)]
    if tier:
        bands.insert(1,(.136,1.,.213))
    for v,scale,z in bands:
        row=[]
        for u,x,y in contour:
            rng=Random(893*i+int(u*1000))
            xx=x*scale+.12*sin(i*21)*z+.035*rng.uniform(-1,1)
            yy=y*scale+.14*cos(i*4)*z+.061*rng.uniform(-1,1)
            if i==2 and v>.7:
                xx=.60*xx-.27
                yy=.64*yy
                z0=.79
            else:
                z0=z
            m=Random(1287*i+int(u*1000)+int(v*100))
            if v>.2:
                yy+=.083*m.uniform(-1,1)
                xx+=.063*m.uniform(-1,1)
            top=h+lean*xx+.031*sin(i*7)*yy
            elev=0 if z==0 else z0*top+m.uniform(-.017,.017)
            row.append(vert(p(xx,yy,elev)))
        rows.append(row)
    peak=p(-.364 if i==2 else .11*sin(i*2),.17*cos(i*7),h)
    rows[-1].append(vert(peak))
    levels=[b[0] for b in bands]
    strips(rows,levels,us,i,.42 if i!=2 else .34)
    if i not in FROST:
        return
    # Attach the little ridges of wind-packed snow to the surface itself.
    # Hand taper both ends and tuck the perimeter underneath the rock.
    def on_face(a,b):
        n=next(k for k,t in enumerate(us[1:]) if t>=a)
        f=(a-us[n])/(us[n+1]-us[n])
        def along(row):
            return points[row[n]].lerp(points[row[n+1]],f)
        if b<=levels[-1]:
            pos=along(rows[-2]).lerp(along(rows[-1]),(b-levels[-2])/(levels[-1]-levels[-2]))
        else:
            pos=along(rows[-1]).lerp(peak,(b-levels[-1])/(1-levels[-1]))
        return pos
    a,b,r,d=FROST[i]
    cnt=(5,7,9)[tier]
    ridge=[]
    for j in range(cnt):
        f=j/(cnt-1)
        ds=1-abs(f*2-1)**2.31
        u=a+r*(f-.5)*1.67
        ids=[]
        for k in (-1,0,1):
            v=b+k*(.023+d*.84*ds)+.014*sin(33*j+i+k)
            lift=(.013+.004*sin(j*3+i))*ds-.003 if k==0 else -.017
            ids.append(vert(on_face(u,v)+ring(angle,lift*.75,lift)))
        ridge.append(ids)
    for j in range(cnt-1):
        for k in range(2):
            q=[(j,k),(j+1,k),(j+1,k+1),(j,k+1)]
            face([ridge[a][b] for a,b in q],[uv(19,a/(cnt-1),b*.5) for a,b in q],.9)

def lump(seed,where,w,d,h,angle,tile,n,tiers):
    rows=[]
    if tiers==1:
        levels=[(0,1.,0)]
    elif tiers==2:
        levels=[(0,1.,0),(.65,.76,.67)]
    else:
        levels=[(0,.96,0),(.41,1.02,.44),(.77,.7,.85)]
    offset=seed*1.239
    for l,(v,size,z) in enumerate(levels):
        row=[]
        for k in range(n):
            rng=Random(10088*seed+k*409)
            alpha=k*tau/n+offset+.16*rng.uniform(-1,1)
            f=size*rng.uniform(.72 if tile==19 else .82,1.22)
            xx=w*(cos(alpha)*f+z*.098*sin(seed))
            yy=d*(sin(alpha)*f+z*.181*cos(seed))
            zz=z*h*(1+.154*sin(alpha*2.5+seed))
            row.append(vert(where+Vector((cos(angle)*xx-sin(angle)*yy,sin(angle)*xx+cos(angle)*yy,zz))))
        rows.append(row)
    rows[-1].append(vert(where+Vector((w*.187*cos(seed),d*.18*sin(seed),h))))
    strips(rows,[v for v,s,z in levels],[k/n for k in range(n+1)],tile,.85 if tile==19 else .42)

for i in range(12):
    fieldstone(i)
# A few remaining drifts lie against the cold outside, well below the crown.
for i,(j,w,d,h,shift) in enumerate(((1,.122,.072,.052,-.018),(3,.107,.07,.047,.035),
        (4,.143,.067,.066,-.066),(6,.098,.064,.055,.01),(8,.13,.091,.049,.054),
        (9,.131,.089,.071,-.032),(11,.119,.063,.041,-.017))):
    a=radians(JOINTS[j])+shift
    lump(i+33,ring(a,.925,0),w,d,h,a+tau*.25,19,(5,6,8)[tier],2)
# Fit the rough outer packing and its snow to the original pivot and extents.
# All hot elements are still in untouched object coordinates.
for axis in (0,1):
    lo,hi=spec['lo'][axis],spec['hi'][axis]
    low,high=min(p[axis] for p in points),max(p[axis] for p in points)
    for p in points:
        p[axis]=lo+(p[axis]-low)*(hi-lo)/(high-low)
print('Outer course',sum(len(p)-2 for p in polys))
# Trampled ash, barely above ground at the ring, cupped under the hottest coals.
def ash():
    n=(16,20,24)[tier]
    center=vert((0,0,.214))
    inner=[]
    outer=[]
    for k in range(n):
        a=k*tau/n
        inner.append(vert(ring(a,.136+.013*cos(18*a),.170+.014*sin(5*a))))
        outer.append(vert(ring(a,.796,.006+.005*cos(4*a))))
    for i in range(n):
        j=(i+1)%n
        for ids in ((center,inner[i],inner[j]),(inner[i],outer[i],outer[j],inner[j])):
            face(ids,[uv(15,.5+.61*points[v].x,.5+.61*points[v].y) for v in ids],.95)
ash()

for i,(a,r,w,d,h) in enumerate((
    (351,.53,.12,.094,.126),(33,.515,.138,.101,.15),(58,.408,.107,.11,.106),
    (86,.551,.13,.101,.127),(126,.451,.131,.112,.12),(156,.551,.148,.091,.142),
    (184,.407,.097,.09,.083),(217,.54,.127,.106,.144),(259,.507,.104,.092,.102),
    (284,.346,.081,.101,.106),(317,.519,.123,.096,.137))):
    angle=radians(a)
    lump(46+i,ring(angle,r,.048),w,d,h*1.16,angle+1.34,16,(5,5,6)[tier],2 if tier==0 else 3)

def billet(i,foot,apex,radius):
    # Lean four split lengths together. Two pass below the crossing and two
    # rest on it. Preserve the opposed cut ends and visible patches of bark.
    n=(7,8,10)[tier]
    start,end=Vector(foot),Vector(apex)
    axis=(end-start).normalized()
    up=Vector((0,0,1))
    y=axis.cross(up).normalized()
    x=y.cross(axis).normalized()
    steps=((0,1),(0,.51,1),(0,.31,.73,1))[tier]
    rows=[]
    for t in steps:
        row=[]
        for k in range(n):
            a=tau*(k/n-.5)+(.14,-.42,.33,.12)[i]
            radius0=radius*(1+.06*cos(3*a+12*i)-.244*t*t)
            v=cos(a)*x+sin(a)*y
            p=start.lerp(end,t)+radius0*v+axis*(.003+.013*t)*sin(2*a+i)
            if cos(a)>.676 and i!=2:
                p-=x*(cos(a)-.676)*radius0
            if .1<t<.92:
                p+=.005*v*sin(a*7+i*3+t)
            row.append(vert(p))
        rows.append(row)
    for l,(a,b) in enumerate(zip(rows,rows[1:])):
        for k in range(n):
            j=(k+1)%n
            face((a[k],a[j],b[j],b[k]),
                 [uv(12+i%3,t,u/n) for t,u in ((steps[l],k),(steps[l],k+1),
                  (steps[l+1],k+1),(steps[l+1],k))],.46)
    for t,row in enumerate((rows[0][::-1],rows[-1])):
        face(row,[uv(17+t,.5+.44*(points[j]-(end if t else start)).dot(x)/radius,
                        .5+.44*(points[j]-(end if t else start)).dot(y)/radius) for j in row],0)

billet(0,(.446,.185,.139),(-.036,-.022,.307),.065)
billet(1,(-.181,.48,.134),(.011,-.032,.31),.065)
billet(2,(-.280,-.453,.137),(.037,-.128,.428),.071)
billet(3,(.489,-.201,.135),(-.071,-.089,.376),.062)

for i in range((9,13,16)[tier]):
    a=i*2.399+.62
    rng=Random(i*517)
    r=rng.uniform(.164,.288) if i%3 else rng.uniform(.53,.643)
    where=ring(a,r,.109 if i%3 else .042)
    lump(83+i,where,rng.uniform(.082,.14),rng.uniform(.072,.109),rng.uniform(.072,.124),
         a+1.,20 if i%3 else 16,(5,5,5)[tier],2 if tier==2 and i<1 else 1)
hot=len(polys)
for i,f in enumerate(flame()):
    face([vert(p) for p,c in f],[fire_uv(i,k) for k in range(3)],0)

mesh=bpy.data.meshes.new('Hearth fieldstone and split fir')
mesh.from_pydata(points,[],polys)
mesh.update()
assert not mesh.validate()
obj=bpy.data.objects.new('Alpine 016 | Thaw',mesh)
bpy.context.scene.collection.objects.link(obj)
layer=mesh.uv_layers.new()
for j,t in enumerate(st):
    layer.data[j].uv=t
normals=[]
for f,w in zip(mesh.polygons,blend):
    f.use_smooth=True
    for vi in f.vertices:
        normals.append(f.normal.lerp(mesh.vertices[vi].normal,w).normalized())
mesh.normals_split_custom_set(normals)
for name,filename,emit in (('Hearth | ash and quartz','winter.jpg',0),
                            ('Hearth | firelight','fire.png',1.8)):
    mat=materials.build_material(name,'paper',overrides={
        'Roughness':.865,'Specular IOR Level':.18})[0]
    tree=mat.node_tree
    bsdf=tree.nodes['Principled BSDF']
    bump=tree.nodes.new('ShaderNodeTexImage')
    bump.location=(-550,240)
    bump.image=bpy.data.images.load(str(Path(work)/filename))
    bump.image.pack()
    tree.links.new(bump.outputs['Color'],bsdf.inputs['Base Color'])
    if emit:
        tree.links.new(bump.outputs['Color'],bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value=emit
    mesh.materials.append(mat)
for j in range(hot,len(mesh.polygons)):
    mesh.polygons[j].material_index=1
mesh.update()
triangles=sum(len(f.vertices)-2 for f in mesh.polygons)
print('Hearth',triangles)
assert triangles<=(1115,1672,2230)[tier],triangles
