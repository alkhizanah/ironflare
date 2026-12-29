"""Alpine MifBlender candidates. Run paint.py, then blender -b -t 1 --factory-startup -P build.py -- 001 001-medium 001-high"""
from pathlib import Path
from mathutils import Vector as V
from math import *
import random as rand
import json,sys,bpy
sys.path.insert(0,'/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons')
from MifBlender.ops_create import op_create_mesh
SRC=Path(__file__).resolve().parent
OUT=Path('/home/siduck/ssd/ironflare/rebuild323/mif')
PIGMENT=Path('/home/siduck/ssd/tmp/alpine_mif')
spec=json.loads((OUT.parent/'spec.json').read_text())
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
U=rand.uniform
def material(m):
 mat=bpy.data.materials.new('Alpine | '+m)
 mat.use_nodes=True
 tree=mat.node_tree
 node=tree.nodes.new('ShaderNodeTexImage')
 node.image=bpy.data.images.load(str(PIGMENT/(m+'.jpg')))
 node.image.pack()
 node.location=(-620,260)
 bs=tree.nodes.get('Principled BSDF')
 bs.inputs['Roughness'].default_value={'glass':.24,'zinc':.41,'orange':.41,'standing':.60}.get(m,.77)
 bs.inputs['Specular IOR Level'].default_value=.22
 tree.links.new(node.outputs[0],bs.inputs['Base Color'])
 return mat.name
def face(pts,m,uv=None,axis=None):
 p=[V(a) for a in pts]
 if uv is None:
  n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
  t=axis if axis is not None else (Z if abs(n.z)<.89 else X)
  a=t.cross(n).normalized()
  if not a.length:a=(Z if abs(n.z)<.85 else X).cross(n).normalized()
  b=n.cross(a)
  scale={'boards':1.81,'door':1.81,'rubble':2.6,'timber':1.34,'spruce':1.48,'bark':1.6,'granite':1.0}.get(m,1.73)
  uv=[(.263+q.dot(a)/scale,.03+q.dot(b)/(6.52 if m in ('boards','door') else (scale*(1.54 if m in ['spruce','timber'] else 1)))) for q in p]
 def index(q):
  key=tuple(q)
  if key not in indices:indices[key]=len(pts3);pts3.append(q)
  return indices[key]
 faces.append([index(q) for q in p]);uvs.append([list(t) for t in uv]);mats.append(names.setdefault(m,len(names)))
def join(a,b,m,axis=None):
 for i in range(len(a)):
  j=(i+1)%len(a)
  face([a[i],a[j],b[j],b[i]],m,axis=axis)
def solid(a,b,m,caps=True,axis=None):
 join(a,b,m,axis)
 if caps:face(a[::-1],m);face(b,m)
def box(c,d,m='timber',axis=None,caps=True,omit=''):
 x,y,z=d
 if axis is None and m in ('timber','spruce','bark','boards'):axis=[X,Y,Z][list(d).index(max(d))]
 a=[V(c)+X*(i*x*.5)+Y*(j*y*.5)-Z*z*.5 for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 b=[v+Z*z for v in a]
 for i,label in enumerate('frbl'):
  if label in omit:continue
  j=(i+1)%4
  face([a[i],a[j],b[j],b[i]],m,axis=axis)
 if caps and 'd' not in omit:face(a[::-1],m)
 if caps and 'u' not in omit:face(b,m)
def frame(a,b,guide):
 z=(V(b)-V(a)).normalized()
 x=guide.cross(z).normalized()
 if not x.length:x=Y.cross(z).normalized()
 return x,z.cross(x),z
def beam(a,b,w,h,m='timber',g=Z,caps=True):
 x,y,z=frame(a,b,g)
 def ring(q):return [V(q)+x*(w*i/2)+y*(h*j/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 solid(ring(a),ring(b),m,caps,z)
def cyl(a,b,r,m='iron',n=8,r2=None,caps=True,ends=None,phase=0):
 x,y,z=frame(a,b,Z)
 def ring(q,R):return [V(q)+R*(x*cos(phase+i*tau/n)+y*sin(phase+i*tau/n)) for i in range(n)]
 e,f=ring(a,r),ring(b,r if r2 is None else r2)
 join(e,f,m,z)
 if caps:
  for t in [e[::-1],f]:
   face(t,ends or m,[(.5+.49*cos(i*tau/n),.5+.49*sin(i*tau/n)) for i in range(n)] if ends else None)
def drift(c,rx,ry,h,n=8,m='snow'):
 c=V(c)
 a=[];b=[]
 for i in range(n):
  t=i*tau/n+U(-.13,.13)
  v=V((rx*cos(t),ry*sin(t),0))*U(.92,1.05)
  a.append(c+v-Z*h*.1)
  b.append(c+v*U(.59,.85)+Z*h*U(.49,.81))
 # Keep the outer footprint but use fewer interior stations at a distance.
 lip=range(0,n,2 if tier==0 and h>.12 else 1)
 for i in range(n):
  j=(i+1)%n
  if j not in lip:face([a[i],a[j],b[i]],m)
  else:face([a[i],a[j],b[j],b[i if i in lip else i-1]],m)
 for i,k in enumerate(lip):face([b[lip[i-1]],b[k],c+Z*h],m)
def window(x,y,z,w,h,s=-1,side=False,shutter=False):
 def world(dx,dy,dz):
  return V((x+dx,y+s*dy,z+dz) if not side else (x+s*dy,y+dx,z+dz))
 def trim(dx,dy,dz,l,d,h_,m):
  box(world(dx,dy,dz),(l,d,h_) if not side else (d,l,h_),m,omit=("l" if s>0 else "r") if side else ("f" if s>0 else "b"))
 p=[world(dx*w/2,.039,dz*h/2) for dx,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 if (s==1)!=side:p.reverse()
 face(p,'glass',[(.995,.995),(.005,.995),(.005,.005),(.995,.005)])
 for k in [-1,1]:
  trim(k*w*.5,.08,0,.089,.18,h+.08,'spruce')
  trim(0,.087,k*h*.5,w+.22,.23,.096,'spruce')
  if shutter:
   trim(k*(w*.75+.067),.059,0,w*.45,.115,h+.014,'green')
   for t in [-1,1]:trim(k*(w*.75+.067),.135,h*t*.335,w*.43,.05,.083,'iron')
 trim(0,.065,0,w,.07,.052,'timber')
 trim(0,.065,0,.048,.078,h,'timber')
def door(y,z,w,h):
 box((0,y-.04,z+h*.5),(w,.1,h),'door',Z,caps=bool(tier),omit='b')
 for k in [-1,1]:
  box((k*(w*.5+.063),y-.1,z+h*.5),(.146,.18,h+.155),'spruce',omit='bud')
  box((0,y-.127,z+h*.5+k*h*.31),(w*.94,.081,.112),'iron',omit='b')
  if tier:
   for x in [-w*.38,w*.38]:
    cyl((x,y-.16,z+h*.5+k*h*.31),(x,y-.195,z+h*.5+k*h*.31),.028,'zinc',5)
 box((0,y-.112,z+h+.07),(w+.345,.213,.139),'spruce',omit='b')
 box((w*.37,y-.138,z+h*.47),(.089,.122,.247),'iron' if tier else 'zinc',omit='b')
 if tier:
  box((w*.30,y-.202,z+h*.49),(.199,.078,.049),'zinc')
def shell(s):
 yf,yb=-3.13,5.07
 c=V((0,0,6.51));v=V((s*2.562,0,-6.38));n=V((s*6.38,0,2.562)).normalized()
 def p(t,y,h=0):return c+v*t+Y*y+n*h
 top=[p(0,yf),p(1,yf),p(1,yb),p(0,yb)]
 if s<0:top.reverse()
 face(top,'standing',[(.0001,.9999),(.0001,.0001),(.9999,.0001),(.9999,.9999)])
 lower=[q-.154*n if abs(q.x)>.05 else V((0,q.y,6.51-.154/n.z)) for q in top]
 for i in range(3):face([lower[i],lower[i+1],top[i+1],top[i]],'bark',axis=v.normalized())
 face(lower[::-1],'bark')
 beam(p(1,yf,.01),p(1,yb,.01),.106,.114,'iron')
 def rafter(y,depth,width,height,finish):
  # Intersect each face of each rafter with the gable bisector at x=0.
  def ring(i):
   edge=[]
   for x0,y0 in [(-1,-1),(1,-1),(1,1),(-1,1)]:
    offset=depth-s*x0*width*.5
    yy=y+y0*height*.5
    edge.append(p(.999,yy,offset) if i else V((0,yy,6.51+offset/n.z)))
   return edge
  solid(ring(0),ring(1),finish,False,v.normalized())
  face(ring(1),finish)
 for y in [yf-.035,yb+.035]:
  # Two outer trimmers with a stepped rebate and an inner lining at each gable.
  rafter(y,-.156,.263,.233,'spruce')
  rafter(y+.105*copysign(1,y),-.049,.063,.055,'bark')
  if tier:
   rafter(y+.105*copysign(1,y),-.251,.051,.045,'timber')
  if tier==2:
   for t in [.23,.939]:
    a=p(t,y,-.155)
    cyl(a,a+Y*copysign(.145,y),.029,'iron',5)
 for i in range(1,9):
  y=yf+(yb-yf)*i/9
  q=p(.012,y)
  d=p(1,y)
  for k in (-1,1):
   pts=[q+Y*.023*k,d+Y*.023*k,d+.041*n,q+.041*n]
   face(pts if s*k<0 else pts[::-1],'iron',axis=v.normalized())
 # The ridge is a wind-rounded crown with lobes that rest on the pans. Run
 # the same station field on both slopes so the ridge never opens at the apex.
 # Keep the existing random stream for the porch, sill and footing drifts.
 for _ in range(2*([12,20,26][tier]+1)+(20 if tier else 0)):rand.random()
 seg=[7,15,17][tier]
 row=[]
 for i in range(seg+1):
  t=i/seg
  end=i in (0,seg)
  y=yf-.161+(yb-yf+.322)*t
  if not end:y+=.119*sin(45*t)
  h=.104+.031*sin(17*t+.81)+.017*cos(43*t+.22)
  if end:h=.084
  edge=.036+.008*sin(18*t+1.7*s)+.009*sin(37*t+.21)+.002*s
  if end:edge=.071
  def station(x,z,shift=0):return V((s*x,y+shift,z))
  spread=(1 if i==seg else -1) if end else 0
  radius=.159+.016*sin(29*t+s)+(.051 if end else 0)
  half=[station(0,6.51+h),station(radius*.54,6.48+.85*h,spread*.009),
        station(radius,6.51-4.67*edge+.021*sin(29*t+1.7*s),spread*.018),
        p(edge,y-spread*.025,-.012)]
  row.append(half)
 for a,b in zip(row,row[1:]):
  for k in range(3):
   f=[a[k],a[k+1],b[k+1],b[k]]
   face(f if s>0 else f[::-1],'snow' if k!=2 else 'ridge')
 for r,sign in ((row[0],-1),(row[-1],1)):
  f=[p(0,r[0].y),*r]
  face(f if s*sign>0 else f[::-1],'snow')
 # Each rake catches a different wind lip. Taper the far edge into the
 # metal, leaving patches of the warm timber visible through the snow.
 for edge,sign in ((yf,-1),(yb,1)):
  stations=[.022,.116,.229,.446,.641,.811,.997]
  if tier:stations=sorted(stations+[.052,.318,.716])
  if tier==2:stations=sorted(stations+[.137,.556,.943])
  run=[]
  for j,t in enumerate(stations):
   phase=.37*s+1.5*sign
   w=.081+.034*sin(26*t+phase)+.014*cos(67*t-1.43*phase)
   h=.048+.039*sin(22*t-phase)+.023*sin(54*t)
   # An exposed lower rake sheds snow in short slides. Above it, the
   # partial cap turns onto the verge rather than ending in a cut fin.
   deposit=((1-t)**2)*.071
   h=max(.006,h+deposit)
   if j==0:w,h=.135,.119
   if j==len(stations)-1:w,h=.021,.006
   if t>.12 and sin(29*t-1.52*phase)<-.69:w,h=.014,.001
   outside=.146+.028*sin(23*t+phase)
   run.append([p(t,edge+sign*(outside-1.53*w),-.013),
               p(t,edge+sign*(outside-.44*w),h),
               p(t,edge+sign*outside,-.014-.013*cos(37*t))])
  for a,b in zip(run,run[1:]):
   for k in range(2):
    f=[a[k],b[k],b[k+1],a[k+1]]
    face(f if s*sign>0 else f[::-1],'snow')
def aframe():
 box((0,-.212,-.336),(4.92,10.45,1.3278),'rubble',omit='d')
 # The entrance deck slips between the two rafters.
 outline=[(-2.43,-5.48),(2.43,-5.48),(2.43,-3.35),(2.10,-3.11),(2.10,-2.51),(-2.10,-2.51),(-2.10,-3.11),(-2.43,-3.35)]
 a=[V((x,y,.313)) for x,y in outline]
 b=[q+.112*Z for q in a]
 join(a,b,'timber',X)
 def deck(surface):
  face(surface,'deck',[(q.x/4.86+.5,(q.y+5.48)/2.97) for q in surface])
 if tier==2:face(b,'bark',axis=Y)
 else:deck(b)
 box((0,-5.449,.312),(4.863,.08,.061),'bark',omit='b')
 box((2.66,-4.73,-.293),( .59,1.475,1.405),'boards',Z,omit='d')
 y=-2.61
 for s in [1,-1]:
  shell(s)
  for y0,side in [(y,-1),(4.74,1)]:
   if s<0:
    tri=[(-2.42,y0,.16),(2.42,y0,.16),(0,y0,6.19)]
    if side<0:face(tri,'panorama',[(.001,.001),(.999,.001),(.5,.999)])
    else:face(tri[::-1],'boards')
    box((0,y0+side*.045,.318),(4.76,.17,.25),'bark',caps=False,omit='b' if side<0 else 'f')
   beam((s*.055,y0+side*.074,6.04),(s*2.38,y0+side*.074,.27),.164,.174,'timber',Y,False)
  drift((s*1.864,-4.834+.131*s,.422),.536+.057*s,.386-.044*s,.129+.033*s,7+2*tier)
  drift((s*2.447,.72,-.032),.282,3.96,.376,8+4*tier)
  # A dark turned-down fascia closes the gap under the lowest metal seam.
  edge=[V((s*2.555,y,z)) for y,z in [(-3.13,-.09),(5.07,-.09),(5.07,.139),(-3.13,.139)]]
  face(edge if s>0 else edge[::-1],'bark',axis=Y)
  box((s*1.442,y-.056,1.477),(.108,.148,2.233),'timber',omit='bud')
  box((s*.686,y-.056,3.436),(.101,.141,1.137),'timber',omit='bud')
 door(y,.426,1.19,2.18)
 window(0,4.75,2.325,1.19,1.063,1)
 box((0,y-.092,2.822),(2.731,.218,.173),'timber',omit='b')
 box((0,y-.084,3.973),(1.848,.186,.123),'timber',omit='b')
 box((0,y-.079,4.408),(.105,.148,3.182),'timber',omit='bud')
 drift((0,4.894,-.045),2.1,.53,.562,8+tier*2)
 drift((2.66,-4.73,.397),.286,.708,.21,6+tier)
 drift((0,4.869,1.841),.583,.093,.084,7+tier)
 # Collar, open cap and concentric stovepipe at the original installation.
 # Invert the fitting transform at the stove axis.
 a=V((.82,3.05,0))
 bounds=spec['001']
 for i in (0,1):
  low=min(p[i] for p in pts3)
  high=max(p[i] for p in pts3)
  a[i]=low+(a[i]-bounds['lo'][i])*(high-low)/(bounds['hi'][i]-bounds['lo'][i])
 n=[8,10,12][tier]
 def pipe(z0,z1,r,m,r2=None,caps=False):
  cyl(a+Z*z0,a+Z*z1,r,m,n,r2,caps)
 pipe(4.01,7.408,.134,'iron')
 pipe(7.39,7.58,.099,'coal')
 if not tier:pipe(7.367,7.432,.151,'iron',.151,True)
 pipe(7.548,7.7,.216,'iron',.039,True)
 # The sleeve follows the steep zinc plane all the way around the flue.
 # A raised octagonal soaker sheds water past the rubber boot, with a
 # folded lower lip clear of the standing seam on its right.
 def flashing(x,y,h):
  xx=a.x+x
  return V((xx,a.y+y,6.51-xx*6.38/2.562+h))
 outline=[(-.201,-.199),(-.176,-.24),(.227,-.24),(.253,-.193),
          (.253,.194),(.229,.24),(-.173,.24),(-.201,.195)]
 plate=[flashing(x,y,.044) for x,y in outline]
 face(plate,'zinc',[(.48+1.86*x,.5+1.94*y) for x,y in outline])
 for i,j in ((1,2),(3,4),(5,6),(7,0)):
  face([plate[j],plate[i],plate[i]-Z*.052,plate[j]-Z*.052],'iron')
 mouth=[];throat=[]
 for i in range(n):
  theta=tau*i/n
  mouth.append(flashing(.183*cos(theta),.208*sin(theta),.042))
  throat.append(a+V((.145*cos(theta),.145*sin(theta),5.063)))
 join(mouth,throat,'iron',Z)

 if tier:
  pipe(7.363,7.428,.153,'iron',.153,True)
  pipe(7.538,7.576,.224,'iron',.211)
  pipe(5.029,5.098,.166,'zinc',.148)
  normal=V((6.38,0,2.562)).normalized()
  for s in (-1,1):
   q=flashing(.222,.172*s,.043)
   cyl(q,q+.014*normal,.025,'iron',5)
 if tier==2:
  # Expose individual deck ends and the lower lip at the sill.
  for i in range(17):
   x=(i-8)*.285
   end=-3.34 if abs(x)>2.02 else -2.62
   a=[V((x+sign*.138,y,z)) for sign,y,z in [(-1,-5.48,.414),(1,-5.48,.414),(1,-5.48,.45),(-1,-5.48,.45)]]
   b=[q+Y*(end+5.48) for q in a]
   face(a,'timber')
   for j in (1,2,3):
    k=(j+1)%4
    if j==2:deck([a[k],a[j],b[j],b[k]])
    else:face([a[k],a[j],b[j],b[k]],'bark',axis=Y)
  box((0,4.851,1.693),(1.498,.222,.086),'bark')
  # A pair of broad mortises on the window frame and a projecting weather cap.
  for sign in [-1,1]:
   for z in [1.791,2.855]:cyl((sign*.594,4.942,z),(sign*.594,4.974,z),.025,'iron',5)
  box((0,4.87,2.912),(1.48,.243,.045),'timber')
def build(key):
 global faces,pts3,indices,mats,uvs,names,tier
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.context.preferences.filepaths.save_version=0
 tier=['001','001-medium','001-high'].index(key)
 faces=[];pts3=[];indices={};mats=[];uvs=[];names={}
 rand.seed(509)
 # Reserve the old crest samples so the approved porch and sill keep their shapes.
 for _ in range(28):rand.random()
 data=spec['001']
 aframe()
 cost=sum(len(f)-2 for f in faces)
 cap=[887,1387,1850][tier]
 print('TRIS',key,cost,cap,flush=True)
 assert cost<=cap,cost
 lo=V(map(min,zip(*pts3)));hi=V(map(max,zip(*pts3)))
 verts=[[float(data['lo'][i]+(p[i]-lo[i])*(data['hi'][i]-data['lo'][i])/(hi[i]-lo[i])) for i in range(3)] for p in pts3]
 res=op_create_mesh(dict(name='Alpine / A-frame',vertices=verts,faces=faces,uvs={'Alpine grain':uvs},materials=[material(m) for m in names],materialIndices=mats,smooth=[i in (names['snow'],names['ridge']) and len(f)<=4 for f,i in zip(faces,mats)]))
 assert not res.get('zeroAreaFaces'),res
 obj=bpy.data.objects[res['name']]
 obj.data.calc_loop_triangles()
 assert len(obj.data.loop_triangles)==cost
 assert all(t.packed_file for t in bpy.data.images if t.type=='IMAGE' and t.source=='FILE')
 bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(key+'.blend')),compress=True)
 bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',export_image_format='AUTO',export_yup=True,export_animations=False)
for key in sys.argv[sys.argv.index('--')+1:]:build(key)
