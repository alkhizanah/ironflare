"""Twenty-foot pressed steel dry freight boxes. Metres. Twin doors at positive X."""
from charts import CHART, SIZE, UNITS
from math import sin,cos,pi
from mathutils import Vector as V

vertices,faces,uvs,materials,smooth=[],[],[],[],[]
ids={}
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
UV=[(0,0),(1,0),(1,1),(0,1)]
metal={'rod','plate','pivot','catch','lock','cam','lever','clip','zinc'}
def face(p,tag,normal,uv=None,soft=False):
    p=list(map(V,p))
    if uv is None:uv=UV if len(p)==4 else [(.5+.475*cos(j*2*pi/len(p)),.5+.475*sin(j*2*pi/len(p))) for j in range(len(p))]
    if (p[1]-p[0]).cross(p[2]-p[0]).dot(normal)<0:
        p.reverse()
        uv=uv[::-1]
    x,y,w,h=CHART[tag]
    uvs.extend([((x+4+(w-8)*u)/SIZE,(y+4+(h-8)*v)/SIZE) for u,v in uv])
    indices=[]
    for pt in p:
        pt=tuple(round(a,6) for a in pt)
        if pt not in ids:
            ids[pt]=len(vertices)
            vertices.append(pt)
        indices.append(ids[pt])
    assert len(set(indices))==len(indices)
    faces.append(indices)
    smooth.append(soft)
    materials.append(1 if tag in metal else 2 if tag in ('dark','seal') else 0)
def count():return sum(len(p)-2 for p in faces)

# Axis names identify the outward normal of a component in the assembly.
def block(a,b,tag,sides='lrnfdu',over=None,grain=None):
    l,n,d=a;r,f,u=b
    assert l<r and n<f and d<u
    surfaces={
        'l':((l,f,d),-Y*(f-n),Z*(u-d),-X),'r':((r,n,d),Y*(f-n),Z*(u-d),X),
        'n':((l,n,d),X*(r-l),Z*(u-d),-Y),'f':((r,f,d),-X*(r-l),Z*(u-d),Y),
        'd':((l,n,d),X*(r-l),Y*(f-n),-Z),'u':((l,n,u),X*(r-l),Y*(f-n),Z)}
    for k in sides:
        o,h,v,w=surfaces[k]
        p=[V(o)+h*s+v*t for s,t in UV]
        label=(over or {}).get(k,tag)
        uv=[(t,1-s) for s,t in UV] if (grain=='z' and k in 'lrnf') or (grain=='y' and k in 'ud') else UV
        if label.startswith('@'):
            socket(V(o),h,v,w,k=='u')
        else:face(p,label,w,uv)

def socket(o,h,v,N,top):
    # Through the cast lip into a dark, blind twistlock cavity.
    def local(u,t):return o+h*u+v*t
    if top:
        hole=[(.18,.38),(.28,.257),(.72,.257),(.82,.38),(.82,.62),(.72,.743),(.28,.743),(.18,.62)]
    else:
        hole=[(.274,.349),(.374,.196),(.626,.196),(.726,.349),(.726,.651),(.626,.804),(.374,.804),(.274,.651)]
    lip='plateau' if top else 'casting'
    inner=[local(u,t) for u,t in hole]
    outer=[local(u,t) for u,t in UV]
    for k in range(4):
        a,b=k,(k+1)%4
        i,j,m=2*k,(2*k+1)%8,(2*k+2)%8
        face([outer[a],inner[j],inner[i]],lip,N,[UV[a],hole[j],hole[i]])
        face([outer[a],outer[b],inner[m],inner[j]],lip,N,[UV[a],UV[b],hole[m],hole[j]])
    c=local(.5,.5)-N*.036
    if (tier and top) or tier==2:
        ring=[p-.037*N for p in inner]
        for i in range(8):
            face([inner[i-1],inner[i],ring[i],ring[i-1]],'dark',c-inner[i])
        face(ring,'dark',N,hole)
    else:
        for i in range(8):face([inner[i-1],inner[i],c],'dark',N)

def profile(n):
    yield 0,0
    for j in range(n):
        for q,r in ((.18,0),(.335,1),(.665,1),(.82,0)):
            yield (j+q)/n,r
    yield 1,0

def envelope():
    # UV position follows the projected sheet so lettering remains legible
    # over the folded returns. The enamel does not alternate between channels.
    for s in (-1,1):
        def side(u,a,v):return ((2.85-u*5.70)*s,(1.132+.069*a)*s,.157+v*2.288)
        p=list(profile(13))
        for (a,h),(b,j) in zip(p,p[1:]):
            face([side(a,h,0),side(b,j,0),side(b,j,1),side(a,h,1)],'face' if s<0 else 'reverse',s*Y,
                 [(a,0),(b,0),(b,1),(a,1)])
    def end(u,a,v):return (-2.945-.06*a,1.058-2.116*u,.157+v*2.288)
    p=list(profile(5))
    for (a,h),(b,j) in zip(p,p[1:]):
        face([end(a,h,0),end(b,j,0),end(b,j,1),end(a,h,1)],'fixed',-X,[(a,0),(b,0),(b,1),(a,1)])
    p=list(profile(13 if unit=='049' else 7))
    def roof(u,a,v):return (-2.942+5.884*u,-1.117+v*2.234,2.532+a*.039)
    for (a,h),(b,j) in zip(p,p[1:]):
        face([roof(a,h,0),roof(b,j,0),roof(b,j,1),roof(a,h,1)],'roof',Z,[(a,0),(b,0),(b,1),(a,1)])
    face([(-2.94,-1.12,.072),(2.94,-1.12,.072),(2.94,1.12,.072),(-2.94,1.12,.072)],'dark',-Z)
    for s in (-1,1):
        n,f=sorted((1.078*s,1.218*s))
        for d,u,tag in ((.018,.17,'sill'),(2.438,2.576,'rail')):
            block((-2.847,n,d),(2.849,f,u),tag,('n' if s<0 else 'f')+'du')
        for x in (-2.602,2.602):
            n,f=sorted((1.113*s,1.219*s))
            block((x-.132,n,2.04),(x+.132,f,2.212),'edge',('n' if s<0 else 'f')+'lrud',{'n':'vent','f':'vent'})
        for x in (-1.4,1.4):
            n,f=sorted((1.208*s,1.232*s))
            block((x-.19,n,.025),(x+.19,f,.149),'edge',('n' if s<0 else 'f')+('lru' if tier else 'u'),{'n':'fork','f':'fork'})
    for s in (-1,1):
        e='r' if s>0 else 'l'
        l,r=(2.9,2.995) if s>0 else (-3.016,-2.898)
        for d,u in ((.017,.17),(2.438,2.575)):
            block((l,-1.06,d),(r,1.06,u),'jamb' if s>0 else 'rail',e+'ud',grain='y')

def corners():
    for s in (-1,1):
        for t in (-1,1):
            e='r' if s>0 else 'l'
            side='n' if t<0 else 'f'
            l,r=(2.842,3.024) if s>0 else (-3.022,-2.842)
            n,f=sorted((t*1.04,t*1.222))
            block((l,n,.12),(r,f,2.47),'post','lrnf',{'r':'jamb'} if s>0 else None,grain='z')
            for h in (0,1):
                d,u=(2.457,2.59) if h else (0,.133)
                l,r=(2.84,3.034) if s>0 else (-3.035,-2.84)
                n,f=sorted((1.038*t,1.228*t))
                over={side:'@slot' if tier==2 else 'slot',e:'@slot' if tier else 'slot','u':'@top'}
                block((l,n,d),(r,f,u),'edge',e+side+('u' if h else 'd'),over)


def doors():
    # Recessed gasket sits behind the separate leaf returns and wraps the jambs.
    block((2.894,-1.064,.159),(2.943,1.064,2.45),'seal','r')
    for s in (-1,1):
        a,b=sorted((s*.036,s*1.016))
        p=[(2.96,a,.197),(2.96,b,.197),(2.96,b,2.413),(2.96,a,2.413)]
        face(p,'doors',X,[(.5+y/2.04,(z-.197)/2.216) for x,y,z in p])
        block((2.934,a,.197),(2.96,b,2.413),'edge','nfdu' if tier else ('n' if s>0 else 'f'))
        u,v=sorted((s*.035,s*.061))
        block((2.958,u,.197),(2.989,v,2.413),'jamb','rnf' if tier else 'r',grain='z')
        for h in (.545,1.765):
            u,v=sorted((s*.096,s*.966))
            block((2.958,u,h-.045),(2.981,v,h+.045),'brace','rnfdu' if tier else 'rdu',grain='y')
        for z in (.393,1.311,2.214):
            u,v=sorted((s*.972,s*1.186))
            block((2.955,u,z-.066),(3.042,v,z+.066),'jamb','rnfdu' if tier else 'rdu',{'r':'hinge'})
    block((-3.018,.728,.762),(-2.946,.954,1.031),'zinc','lnfdu' if tier else 'l',{'l':'plate'})
    block((2.96,-.994,.705),(2.974,-.788,.948),'zinc','rnfdu' if tier else 'r',{'r':'plate'})
    if tier:
        block((2.941,-.014,.175),(2.978,.014,2.438),'seal','rnf',grain='z')

def rod(x,y,r,z,t,n,tag='rod'):
    def ring(a,h):return V((x+r*cos(a),y+r*sin(a),h))
    for j in range(n):
        a,b=j*2*pi/n,(j+1)*2*pi/n
        face([ring(a,z),ring(b,z),ring(b,t),ring(a,t)],tag,V((cos(a),sin(a),0)),
            [(0,j/n),(0,(j+1)/n),(1,(j+1)/n),(1,j/n)],True)

def locks():
    for y in (-.753,-.302,.302,.753):
        s=1 if y>0 else -1
        rod(3.009,y,.030,.09,2.502,(4,6,8)[tier])
        for z in (.102,2.494):
            # Each end of the bar disappears into a forged keeper on the sill.
            block((2.991,y-.069,z-.036),(3.051,y+.069,z+.036),'zinc',
                  'rnfdu' if tier else 'rdu',{'r':'cam'})
            if tier==2:
                # Raised socket shoulder directly over each cam head.
                block((3.048,y-.032,z-.032),(3.059,y+.032,z+.032),'zinc','rnf',{'r':'clip'})
        for z in (.253,2.34):
            block((2.953,y-.079,z-.063),(3.054,y+.079,z+.063),'zinc',
                  'rnfdu' if tier else 'rdu',{'r':'lock'})
        # Zinc pivot and throw lever face outwards on both leaves.
        h=1.144
        reach=.212 if abs(y)>.5 else .342
        a,b=sorted((y,y+s*reach))
        block((3.014,a,h-.022),(3.054,b,h+.022),'zinc','rnfdu' if tier else 'rdu',{'r':'lever'})
        block((2.96,y-.06,h-.069),(3.06,y+.06,h+.069),'zinc','rnfdu' if tier else 'rdu',{'r':'pivot'})
        catch=y+s*reach*.61
        block((2.956,catch-.035,h-.081),(3.058,catch+.035,h+.081),'zinc','rnfdu' if tier else 'rdu',{'r':'catch'})
        if tier==2:
            for z in (.253,2.34):
                block((3.042,y-.037,z-.062),(3.059,y+.037,z+.062),'zinc','rnf',{'r':'clip'})

def make():
    for fn in (envelope,corners,doors,locks):
        at=count()
        fn()
        print(fn.__name__,count()-at)
    n=count()
    if n>limit:raise ValueError((unit,tier,n,limit))
    prefix=unit+' | '+UNITS[unit][0]
    mesh=bpy.data.meshes.new(prefix+' dry freight')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(prefix+' dry freight',mesh)
    bpy.context.scene.collection.objects.link(obj)
    atlas=bpy.data.images.load('/home/siduck/ssd/tmp/containers_studio/'+unit+'.jpg')
    atlas.pack()
    for label,rough,metallic,level in [(' enamel',.755,.04,.176),(' galvanised hardware',.696,.275,.31),(' recesses',.91,0,.095)]:
        mat=bpy.data.materials.new(prefix+label)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        tx=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tx.location=(-340,375)
        tx.image=atlas
        mat.node_tree.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Metallic'].default_value=metallic
        bs.inputs['Specular IOR Level'].default_value=level
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',materials)
    mesh.polygons.foreach_set('use_smooth',smooth)
    uv=mesh.uv_layers.new(name='Freight')
    uv.data.foreach_set('uv',[x for pair in uvs for x in pair])
    assert not mesh.validate(verbose=True)
    for key,f in [('lo',min),('hi',max)]:
        values=list(map(f,zip(*vertices)))
        assert max(abs(a-b) for a,b in zip(values,spec[key]))<.002
    return n

result=make()
