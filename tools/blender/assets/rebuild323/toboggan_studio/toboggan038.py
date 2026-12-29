"""Alpine bentwood sled. Metres, -Y front."""
from charts import CHART,SIZE
from mathutils import Vector
from math import sin,cos,pi,sqrt

vertices,faces,uvs,materials,smooth=[],[],[],[],[]
ids={}
UV=[(0,0),(1,0),(1,1),(0,1)]
def face(p,tag,uv=None,soft=False):
    if uv is None:
        uv=UV if len(p)==4 else [(.5+.475*cos(j*2*pi/len(p)),.5+.475*sin(j*2*pi/len(p))) for j in range(len(p))]
    x,y,w,h=CHART[tag]
    uvs.extend([((x+4+(w-8)*u)/SIZE,(y+4+(h-8)*v)/SIZE) for u,v in uv])
    indices=[]
    for pt in p:
        pt=tuple(round(a,7) for a in pt)
        if pt not in ids:
            ids[pt]=len(vertices)
            vertices.append(pt)
        indices.append(ids[pt])
    assert len(set(indices))==len(indices)
    faces.append(indices)
    smooth.append(soft)
    materials.append({'iron':2,'snow':1,'hemp':3,'wrap':3}.get(tag,0))
def count():return sum(len(p)-2 for p in faces)

from math import atan2
X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
def square(w,h,c=0):
    a,b=w/2,h/2
    if not c:return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
def disk(n,r):
    return [(r*cos(2*pi*i/n),r*sin(2*pi*i/n)) for i in range(n)]
def sweep(path,section,tags,cap='butt',caps=(True,True),smoothly=()):
    # Every station consists of its centre and an orthogonal transverse frame.
    rows=[[Vector(p)+v*a+w*b for a,b in section] for p,v,w in path]
    uv=[(.5+a/(2*max(abs(x) for x,y in section)),.5+b/(2*max(abs(y) for x,y in section))) for a,b in section]
    lengths=[0.]
    for i in range(1,len(path)):
        lengths.append(lengths[-1]+(Vector(path[i][0])-Vector(path[i-1][0])).length)
    if caps[0]:face(rows[0][::-1],cap,uv[::-1])
    if caps[1]:face(rows[-1],cap,uv)
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        t,u=[d/lengths[-1] for d in lengths[i:i+2]]
        for j in range(len(a)):
            k=(j+1)%len(a)
            tag=tags if type(tags)==str else tags[j]
            if tag=='iron' and t>.73:tag='runner'
            if tag is None:continue
            # Outside faces use height as v on both sides.
            l,r=((1,0) if j%4==3 else (0,1))
            face([a[j],a[k],b[k],b[j]],tag,[(t,l),(t,r),(u,r),(u,l)],j in smoothly)

def runners():
    # The integrated steel shoe follows the underside of the same continuously
    # bent section. Compute the endpoint from the height of its outer corner.
    def arc(x,a):
        p=(x,-.284-.173*sin(a),.0192+.154*(1-cos(a)))
        b=atan2(.154*sin(a),.173*cos(a))
        return p,X,Vector((0,sin(b),cos(b)))
    lo,hi=2,2.5
    for i in range(23):
        mid=(lo+hi)*.5
        p,_,normal=arc(0,mid)
        if p[2]-.021*normal.z<.27749:lo=mid
        else:hi=mid
    for sign in [-1,1]:
        x=.20*sign
        n=(7,10,13)[tier]
        path=[((x,.4787,.0192),X,Z)]+[arc(x,lo*k/n) for k in range(n-1)]
        # Ease the last two stations across the end grain. Adjust the final
        # centre to preserve the original top height at all three levels.
        path.append(arc(x,lo-.095))
        p,v,w=arc(x,lo)
        path.append(((x,p[1],.27749+.015*w.z),v*.77,w*(.015/.021)))
        sweep(path,square(.05,.042),['iron','cheek','runner','cheek'],smoothly=(0,2))
        path=[((x,y,z),X,Z) for y,z in [(.46,.184),(-.291,.184),(-.371,.191),(-.444,.209)]]
        sweep(path,square(.047,.037),['rail','rail','railTop','rail'],caps=(True,False),smoothly=(0,2))
        for y in (-.25,.31):
            path=[((x,y,z),X,Y) for z in (.039,.168)]
            sweep(path,square(.041,.066,.003 if tier==2 else 0),'post',caps=(False,False))

def seat():
    for j in range(5):
        x=(j-2)*.073
        path=[((x,y,.185),X,Z) for y in (.46,-.32)]
        section=square(.061,.030,.0038 if tier else 0)
        tags=['side']*len(section)
        tags[len(tags)//2]=f'ash{j}'
        if tier:
            tags[3]=tags[5]=f'ash{j}'
        sweep(path,section,tags,cap='end')
    for y in (-.25,.31):
        path=[((x,y,.209),Y,Z) for x in (-.224,.224)]
        section=square(.04,.021,.0027 if tier==2 else 0)
        tags=['side']*len(section)
        tags[len(tags)//2]='batten'
        sweep(path,section,tags)
    n=(6,8,10)[tier]
    sweep([((x,-.447,.211),Y,Z) for x in (-.194,.194)],disk(n,.0158),'bar',caps=(False,False),smoothly=range(n))

def tow():
    # A cord loop around each shoulder, with the pull line tied to the inner turn.
    n=(9,12,16)[tier]
    def cord(t):
        return Vector((.183*sin(1.255*t)/sin(1.255),-.49628+.026*t**6,.067+.145*t*t))
    path=[]
    for k in range(n+1):
        t=k*2/n-1
        d=(cord(t+.001)-cord(t-.001)).normalized()
        b=d.cross(Y).normalized()
        path.append((cord(t),b.cross(d),b))
    m=(4,5,6)[tier]
    sweep(path,disk(m,.0065),'hemp',caps=(False,False),smoothly=range(m))
    for sign in (-1,1):
        x=.20*sign
        corners=[(-.025,-.024),(.025,-.024),(.025,.024),(-.025,.024)]
        if tier:corners=square(.05,.048,.006)
        for j,(a,b) in enumerate(corners):
            c,d=corners[(j+1)%len(corners)]
            def loop(q,r,w):return (x+q,-.449+r+.24*w,.211+w-.26*r+.12*q*sign)
            face([loop(a,b,-.009),loop(c,d,-.009),loop(c,d,.009),loop(a,b,.009)],'wrap')
        n=(5,6,7)[tier]
        # The knot meets the free cord at its exact endpoint.
        path=[(((.183+.34*(z-.212))*sign,-.471+.18*(z-.212),z),X,Y) for z in (.195,.228)]
        sweep(path,disk(n,.013),'wrap',cap='wrap')
        if tier==2:
            path=[((u*sign,-.471,.212+(.185-u)*.64),Y*sign,Z) for u in (.168,.2)]
            sweep(path,disk(5,.014),'wrap',cap='wrap')

def snow():
    for j,(x,y,z,a,b) in enumerate([(-.198,.44,.2025,.022,.015),(.199,-.111,.2025,.017,.048),
                (-.216,.148,.2025,.008,.029),(.195,-.255,.2195,.018,.013)]):
        n=(5,7,9)[tier]
        pts=[]
        for k in range(n):
            t=2*pi*k/n
            r=1+.17*sin(3*t+j)
            pts.append((x+a*r*cos(t),y+b*r*sin(t),z-.00045))
        top=(x,y+.19*b,z+.0056)
        for k in range(n):face([pts[k-1],pts[k],top],'snow',soft=True)

def make():
    for fn in (runners,seat,tow,snow):
        before=count()
        fn()
        print(fn.__name__,count()-before)
    n=count()
    if n>limit:raise ValueError((tier,n,limit))
    objmesh=bpy.data.meshes.new('038 | bentwood sled')
    objmesh.from_pydata(vertices,[],faces)
    objmesh.update()
    obj=bpy.data.objects.new('038 | toboggan',objmesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/toboggan_studio/toboggan038.jpg')
    atlas.pack()
    for name,roughness,metalness in [('Varnished ash',.625,0),('Snow',.81,0),('Wear strips',.47,.5),('Hemp',.83,0)]:
        mat=bpy.data.materials.new('038 | '+name)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-325,375)
        tx.image=atlas
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metalness
        if name=='Varnished ash':bs.inputs['Specular IOR Level'].default_value=.19
        objmesh.materials.append(mat)
    objmesh.polygons.foreach_set('material_index',materials)
    objmesh.polygons.foreach_set('use_smooth',smooth)
    uv=objmesh.uv_layers.new(name='Toboggan')
    uv.data.foreach_set('uv',[v for pair in uvs for v in pair])
    assert not objmesh.validate(verbose=True)
    for label,op in [('lo',min),('hi',max)]:
        bounds=list(map(op,zip(*vertices)))
        assert all(abs(a-b)<.002 for a,b in zip(bounds,spec[label])),(label,bounds)
    return n

result=make()
