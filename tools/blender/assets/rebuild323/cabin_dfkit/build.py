"""Snowbound log cabin. Run from the project root with Blender -- 008 008-medium 008-high."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
from random import Random
from math import pi, cos, sin, atan2, tau
import json

import bpy
from mathutils import Matrix, Vector as V

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent/'alpine_dfkit'),str(HERE.parents[2]/'kit')]
import dfkit as k
import paint

ROOT = Path('/home/siduck/ssd/ironflare/rebuild323')
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['008']
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
SKY,EDGE = 'Rime','Frost lip'
STONE,STACK = 'Granite','Smoke stone'
FIR,DARK,TRIM = 'Fir','Heartwood','Sash'
IRON,LEAD = 'Iron','Galvanized lead'


class Cabin:
    def __init__(self,tier):
        self.tier = tier
        self.verts,self.faces,self.uvs,self.roles,self.smooth = [],[],[],[],[]
        self.weld = {}
        self.stats = {}

    def face(self,m,pts,n,grain=Z,uv=None,group=None,seed=0):
        pts = list(map(V,pts))
        n = V(n).normalized()
        if uv is None:
            t = V(grain).normalized()
            if abs(n.dot(t))>.98:
                t = X if abs(n.x)<.7 else Y
            b = n.cross(t).normalized()
            t = b.cross(n).normalized()
            scale = paint.swatch[m][2]
            uv = [(p.dot(b)/scale+seed,p.dot(t)/scale+seed*.617) for p in pts]
            if m=='Reflection':
                bounds = [(min(q[j] for q in uv),max(q[j] for q in uv)) for j in range(2)]
                uv = [tuple(.014+.972*(q[j]-a)/max(b-a,1e-7) for j,(a,b) in enumerate(bounds)) for q in uv]
        if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(n)<0:
            pts.reverse()
            uv = uv[::-1]
        face = []
        for p in pts:
            key = (group,tuple(p))
            if group is None or key not in self.weld:
                self.weld[key] = len(self.verts)
                self.verts.append(tuple(p))
            face.append(self.weld[key])
        self.faces.append(face)
        self.uvs.extend(uv)
        self.roles.append(m)
        self.smooth.append(group is not None)

    def part(self,ob,m,grain,hide=(),seed=0):
        ob.data.update()
        for f in ob.data.polygons:
            if any(f.normal.dot(axis)>.997 for axis in hide):
                continue
            pts = [ob.data.vertices[i].co for i in f.vertices]
            self.face(m,pts,f.normal,grain,seed=seed)
        bpy.data.objects.remove(ob,do_unlink=True)

    def box(self,m,at,d,grain=None,hide=(),taper=(1,1),seed=0):
        ob = k.box(m,d,(at[0],at[1],at[2]-d[2]*.5),taper=taper)
        self.part(ob,m,grain if grain is not None else (X,Y,Z)[max(range(3),key=d.__getitem__)],hide,seed)

    def beam(self,m,a,b,w,d=None,ends=True,seed=0):
        v = V(b)-V(a)
        ob = k.box(m,(w,d or w,v.length))
        ob.data.transform(Matrix.Translation(a) @ Z.rotation_difference(v.normalized()).to_matrix().to_4x4())
        self.part(ob,m,v,() if ends else (v.normalized(),-v.normalized()),seed)

    def count(self):
        return sum(len(f)-2 for f in self.faces)

    def save(self,name):
        mesh = bpy.data.meshes.new('Cabin')
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        ob = bpy.data.objects.new('Alpine • eaves and porch',mesh)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        layer = mesh.uv_layers.new(name='Baked')
        layer.data.foreach_set('uv',[p for uv in self.uvs for p in uv])
        for key in sorted(set(self.roles)):
            mesh.materials.append(paint.material(key))
        for poly,key,smooth in zip(mesh.polygons,self.roles,self.smooth):
            poly.material_index = mesh.materials.find(key)
            poly.use_smooth = smooth
        assert not mesh.validate()
        for j in range(3):
            lo,hi = min(v.co[j] for v in mesh.vertices),max(v.co[j] for v in mesh.vertices)
            assert abs(lo-SPEC['lo'][j])<.002 and abs(hi-SPEC['hi'][j])<.002,(lo,hi)
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = self.count()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(name+'.glb')),export_format='GLB',
                                  export_image_format='JPEG',export_jpeg_quality=93,
                                  export_animations=False,export_yup=True)


def logs(c):
    # The two families interlock half a course apart. A dark sheathing plane closes the joints.
    n = (8,10,12)[c.tier]
    for s in (-1,1):
        for axis,constant,span in ((X,1.25+s*2.91,4.292),(Y,3.88*s,3.308)):
            side = Y if axis==X else X
            centre = side*constant+(Y*1.25 if axis==Y else V((0,0,0)))
            shift = .167 if axis==Y else 0
            facing = s*side
            c.face(DARK,[centre+axis*x+Z*h for x,h in [(-span+.43,.345),(span-.43,.345),
                                                        (span-.45,3.716),(-span+.45,3.716)]],facing,axis)
            for i in range(9 if axis==X else 8):
                rnd = Random(f'{axis}{s}{i}')
                z = .605+i*.362+shift
                r = rnd.uniform(.202,.209)
                m = 'Turned pine' if i%5 in (0,2,3) else 'Aged pine'
                a,b = -span+rnd.uniform(-.045,.041),span+rnd.uniform(-.051,.027)
                # Shorten the final tails under the overhanging roof deck.
                if axis==Y:
                    a += .047*(-1)**i
                    b -= .048*(-1)**i
                    if i==7:
                        a,b = -3.134,3.096
                else:
                    a -= .057*(-1)**i
                    b += .059*(-1)**i
                gaps = []
                if axis==X and s<0:
                    if i<8:
                        gaps.append((-.745,.745))
                    if 3<=i<=6:
                        gaps.extend([(-3.143,-1.617),(1.617,3.143)])
                elif (s<0 or axis==X) and (1.59<z<2.989):
                    gaps.append((-.728,.728))
                limits = [a]+[v for g in sorted(gaps) for v in g]+[b]
                angle = rnd.uniform(.01,.39)
                phase = rnd.random()
                for start,end in zip(limits[::2],limits[1::2]):
                    rings = []
                    for t in (start,end):
                        ring = []
                        for j in range(n):
                            u = tau*j/n+angle
                            ring.append(centre+axis*t+Z*(z+r*sin(u))+side*(r*cos(u)))
                        rings.append(ring)
                    for j in range(n):
                        u = tau*(j+.5)/n+angle
                        direction = side*cos(u)+Z*sin(u)
                        if direction.dot(facing)<-.35 and start!=a and end!=b:
                            continue
                        q = (j+1)%n
                        p = [rings[0][j],rings[0][q],rings[1][q],rings[1][j]]
                        uv = [((u0/n+angle/tau),v/paint.swatch[m][2]+phase)
                              for u0,v in ((j,start),(j+1,start),(j+1,end),(j,end))]
                        c.face(m,p,direction,uv=uv,group=('Log',str(axis),s,i,start))
                    for e,exposed in enumerate((start==a,end==b)):
                        if not exposed:
                            continue
                        rot = rnd.random()*tau
                        uv = [(.5+.49*cos(tau*j/n+rot),.5+.49*sin(tau*j/n+rot)) for j in range(n)]
                        cut = rings[e]
                        # Ease the ends of the posts that protrude below the porch and rear eave.
                        if c.tier==2 and axis==Y:
                            normal = axis*(e*2-1)
                            ctr = centre+axis*(end if e else start)+Z*z
                            ring = [ctr+(p-ctr)*.89+normal*.016 for p in cut]
                            for j in range(n):
                                q = (j+1)%n
                                c.face(m,[cut[j],cut[q],ring[q],ring[j]],normal,
                                       uv=[(j/n,.328),((j+1)/n,.328),((j+1)/n,.351),(j/n,.351)])
                            cut = ring
                        c.face('Cut ends',cut,axis*(e*2-1),uv=uv)
    # Vertical gable siding is recessed into the projecting corner logs.
    for s in (-1,1):
        x = 3.915*s
        c.face('Siding',[(x,-1.85,3.412),(x,4.33,3.412),(x,1.25,6.41)],s*X,Z)
        c.box(DARK,(x,1.25,3.536),(.162,6.137,.147),Y,(-s*X,))
        if c.tier:
            for j in range(-10,11,2 if c.tier==1 else 1):
                y = 1.25+j*.254
                h = 6.364-.904*abs(1.25-y)
                if h>3.737:
                    c.box(FIR,(x+s*.019,y,(h+3.7)/2),(.043,.045,h-3.7),Z,(-s*X,Z,-Z),seed=j*.151)


def foundations(c):
    for x,y,w,d,h in [(0,1.25,8.25,6.21,.476),(-3.726,-3.238,1.112,2.66,.298),
                       (3.726,-3.238,1.112,2.66,.298),(0,-4.62,2.044,.76,.181),
                       (4.476,1.218,1.003,2.386,1.201)]:
        c.box(STONE,(x,y,(h-1)/2),(w,d,h+1),Z,(-Z,))
    c.box(DARK,(0,-3.132,.329),(8.536,2.66,.168),X,(-Z,))
    c.box('Walkway',(0,-3.14,.43),(8.523,2.692,.091),Y,(-Z,))
    c.box(DARK,(0,-4.698,.163),(2.124,.572,.199),X,(-Z,))
    c.box(FIR,(0,-4.728,.249),(2.182,.524,.071),X,(-Z,))
    c.box(FIR,(0,-4.476,.425),(2.183,.227,.108),X,(-Z,))
    if c.tier:
        for i in range(-20,21,2 if c.tier==1 else 1):
            x = i*.203
            c.box(DARK,(x,-3.14,.474),(.008,2.687,.009),Y,(X,-X,Y,-Y,-Z))
        for x in (-4.18,-3.28,3.28,4.18):
            c.beam(DARK,(x,-4.52,.25),(x,-1.89,.25),.111,ends=False)
        c.box(TRIM,(0,-4.487,.365),(8.51,.073,.084),X,(Y,))


def openings(c):
    def panel(m,x,z,w,h,d,t,grain,skip=True):
        centre = origin+u*x+n*d+Z*z
        size = (w,t,h) if abs(u.x)>.9 else (t,w,h)
        c.box(m,centre,size,grain,(-n,) if skip else ())
    for centre,n,w,h,shutters in [
        ((-2.38,-1.66,2.242),-Y,1.36,1.36,False),((2.38,-1.66,2.242),-Y,1.36,1.36,False),
        ((0,4.16,2.178),Y,1.32,1.29,True),((-3.88,1.25,2.194),-X,1.302,1.29,True)]:
        origin = V(centre)
        u = Z.cross(n)
        if n==-X:
            panel(DARK,0,.84,1.533,.211,.115,.209,u)
        panel(DARK,0,0,w+.218,h+.219,.073,.117,Z)
        c.face('Reflection',[origin+u*(x*w)+Z*(z*h)+n*.146 for x,z in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],n,Z)
        for s in (-1,1):
            panel(FIR,s*(w+.111)/2,0,.137,h+.136,.173,.282,Z)
            panel(FIR,0,s*(h+.127)/2,w+.411,.142,.205,.356 if s<0 else .276,u)
            if c.tier:
                panel(TRIM,s*(w-.041)/2,0,.051,h,.184,.101,Z)
                panel(TRIM,0,s*(h-.04)/2,w,.05,.187,.11,u)
                panel(DARK,0,s*(h+.26)/2,w+.292,.045,.224,.207,u)
            if shutters:
                a = s*(w/2+.49)
                panel('Oxide red',a,.021,.65,h+.236,.25,.117,Z)
                for v in (-1,1):
                    panel('Oxide red',a,.52*v,.646,.095,.336,.065,u)
                    if c.tier:
                        panel(IRON,a-s*.083,.52*v,.477,.049,.376,.03,u)
                    if c.tier==2:
                        if v==1:
                            panel(DARK,a+s*.302,.014,.045,h+.217,.311,.058,Z)
                        panel(IRON,a-s*.327,.52*v,.049,.16,.367,.075,Z)
        panel(TRIM,0,0,.053,h,.184,.09,Z)
        panel(TRIM,0,0,w,.053,.196,.108,u)
    origin,u,n = V((0,-1.66,.476)),X,-Y
    panel(DARK,0,1.41,1.59,2.887,.084,.126,Z)
    panel('Siding',0,1.392,1.328,2.74,.184,.098,Z)
    for side in (-1,1):
        panel(FIR,.724*side,1.401,.156,2.837,.192,.344,Z)
        panel(IRON,.361,1.358+side*.831,.638,.093,.272,.068,X)
        panel(IRON,.659,1.358+side*.831,.058,.213,.314,.073,Z)
        if c.tier:
            panel(TRIM,side*.632,1.38,.054,2.736,.258,.096,Z)
            panel(FIR,0,1.373+1.324*side,1.327,.087,.268,.084,X)
    panel(FIR,0,2.836,1.81,.158,.201,.357,X)
    panel(FIR,0,.034,1.59,.074,.291,.436,X)
    panel(IRON,-.503,1.283,.086,.259,.259,.066,Z)
    panel(IRON,-.436,1.317,.198,.046,.321,.092,X)


def porch(c):
    # Four posts, two open guard sections, two end returns and an unobstructed centre.
    for x in (-4.1,-1.35,1.35,4.1):
        c.box(FIR,(x,-4.284,1.777),(.225,.225,2.68),Z,(Z,-Z),seed=.325*x)
        for s in (-1,1):
            if abs(x+s*.55)<4.15:
                c.beam(FIR,(x,-4.284,2.477),(x+s*.605,-4.284,3.076),.136,.145,False)
        if c.tier:
            c.box(DARK,(x,-4.284,.527),(.252,.252,.106),Z,(Z,-Z))
            c.box(TRIM,(x,-4.284,3.001),(.292,.273,.114),X,(Z,-Z))
            c.beam(FIR,(x,-4.284,2.545),(x,-3.64,3.191),.128,.133,False)
    c.box(DARK,(0,-4.283,3.119),(9.674,.225,.21),X)
    for s in (-1,1):
        for a,b in [((s*1.35,-4.284,0),(s*4.1,-4.284,0)),((s*4.1,-4.284,0),(s*4.1,-1.723,0))]:
            a,b = V(a),V(b)
            for z,w in ((.565,.095),(1.423,.128)):
                c.beam(FIR,a+Z*z,b+Z*z,w,ends=False)
            for i in range(1,6):
                p = a.lerp(b,i/6)
                c.box(TRIM,p+Z*.989,(.082,.082,.812),Z,(Z,-Z),seed=i*.087)
            if c.tier:
                c.beam(TRIM,a+Z*1.496,b+Z*1.496,.067,.156,False)


def chimney(c):
    # Tapered hearth, square flue and stone weathering cap on the original east gable.
    for z,h,w,d,m in [(1.178,.112,1.12,2.48,STONE),(1.762,1.126,1.019,1.883,STACK),
                      (2.321,.114,1.073,1.981,STONE),(5.083,4.55,.793,1.027,STACK),
                      (7.27,.131,.865,1.088,STONE),(7.363,.139,.979,1.176,STACK)]:
        c.box(m,(4.436,1.25,z),(w,d,h),Z,(-Z,))
    c.box(STONE,(4.436,1.25,2.6),(.974,1.85,.585),Z,(-Z,),(.831,.561))
    rng = Random(275)
    rings = []
    for w,d,z in ((.489,.585,7.422),(.418,.528,7.513),(.242,.315,7.538)):
        p = []
        for i in range(8+4*c.tier):
            a = tau*i/(8+c.tier*4)
            r = max(abs(cos(a)),abs(sin(a)))
            p.append((4.436+w*cos(a)/r,1.25+d*sin(a)/r,z+rng.uniform(-.016,.003)))
        rings.append(p)
    rings[-1][0] = (*rings[-1][0][:2],7.54306)
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):
            j = (i+1)%len(a)
            c.face(SKY,[a[i],a[j],b[j],b[i]],Z,X,group='Hearth cap')
    c.face(SKY,rings[-1],Z,X,group='Hearth cap')
    # Folded apron and counter-flashing fit the planes of both roof pitches.
    for s in (-1,1):
        pitch = .872 if s<0 else .898
        z = lambda d: 6.46-pitch*d
        y = lambda d: 1.25+s*d
        section = [(y(.442),z(.442)-.026),(y(.868),z(.868)+.195),(y(.873),z(.873)+.265),
                   (y(.53),z(.53)+.279),(y(.531),z(.531)+.485),(y(.467),z(.467)+.494)]
        a = [(3.916,v,h) for v,h in section]
        b = [(4.962,v,h) for v,h in section]
        for i in range(len(a)):
            j = (i+1)%len(a)
            normal = (V(a[j])-V(a[i])).cross(X)*s
            c.face(LEAD,[a[i],a[j],b[j],b[i]],normal,X)
        c.face(LEAD,a,-X,Z)
        c.face(LEAD,b,X,Z)
        for o in (-1,1):
            x = 4.436+o*.398
            def corner(a,d,h):
                return (x+o*a,y(d),z(d)+h)
            p = [corner(.003,0,.438),corner(.003,.55,.46),corner(.003,.55,.196),corner(.003,0,.117)]
            c.face(LEAD,p,X*o,Z)
            q = [corner(.002,.535,.272),corner(.002,0,.249),corner(.171,0,.228),corner(.171,.535,.25)]
            c.face(LEAD,q,Z,X)
            c.face(IRON,[q[2],q[3],corner(.171,.535,.044),corner(.171,0,.09)],X*o,Z)
            if c.tier:
                c.beam(IRON,corner(.014,0,.437),corner(.014,.54,.452),.046,.038,False)
                c.beam(LEAD,corner(.15,0,.239),corner(.15,.649,.256),.043,.059,False)
        if c.tier==2:
            c.box(IRON,(4.433,y(.561),z(.561)+.435),(.923,.051,.07),X)
    if c.tier:
        for i in range(12):
            z = 3.094+i*.347
            if 5.61<z<6.84:
                continue
            c.box(STACK,(4.436,1.25,z),(.826,1.071,.071),Z,(Z,-Z))
        for s in (-1,1):
            c.box(LEAD,(4.433,1.25+s*.563,2.97),(.948,.17,.111),X)
    if c.tier==2:
        for j in range(3):
            offsets = (-.67,0,.67) if j%2==0 else (-.775,-.32,.32,.775)
            for i,t in enumerate(offsets):
                w = (.324 if i in (0,3) else .619) if j==1 else .637
                c.box(STACK,(4.949,1.25+t,1.401+.342*j),(.085,w,.316),Z,(-X,),seed=.74*i+.173*j)


def roof(c):
    # The porch boards meet behind the lower edge of the main roof, under the rake.
    # Each tuple gives the high edge and low edge in the YZ cross-section.
    spans = [((1.25,6.46),(-1.777,3.819)),((1.25,6.46),(5.052,3.05)),
             ((-1.499,3.716),(-4.719,3.114))]
    for lane,((y0,z0),(y1,z1)) in enumerate(spans):
        side = 1 if lane==1 else -1
        axis = V((0,y1-y0,z1-z0))
        normal = V((0,side*(z0-z1),abs(y1-y0))).normalized()
        def at(x,t,h):
            return V((x,y0,z0))+axis*t+Z*h
        # Board deck, shake facing and both edge returns. All boards overlap the bearing beams.
        for h,m,n in [(0,'Shake',normal),(-.132,DARK,-normal)]:
            c.face(m,[at(x,q,h) for x,q in [(-5.058,0),(5.058,0),(5.058,1),(-5.058,1)]],n,axis)
        for t in (0,1):
            c.face(DARK,[at(x,t,h) for x,h in ((-5.058,0),(5.058,0),(5.058,-.132),(-5.058,-.132))],
                   Y*side*(t*2-1),X)
        for s in (-1,1):
            x = 5.034*s
            c.beam(FIR,at(x,0,-.099),at(x,1.009,-.099),.207,.23)
            c.beam(DARK,at(x,0,.005),at(x,1.01,.005),.252,.083)
            if c.tier:
                c.beam(TRIM,at(x+s*.092,0,-.125),at(x+s*.092,1.009,-.125),.065,.046)
        # Eave rail and dark flashing reveal at the gauge change.
        c.box(FIR if lane else DARK,at(0,1,-.089),(10.231,.145,.184),X)
        c.box('Shake',at(0,1,.005),(10.216,.176,.053),X)
        for i in range(-6,7):
            x = .777*i
            c.beam(DARK if lane<2 else FIR,at(x,.021 if lane==2 else .739,-.166),
                   at(x,1.01,-.166),.135,.168)
        if c.tier:
            for x in (-4.51,4.51):
                c.beam(FIR,at(x,0,-.211),at(x,1.012,-.211),.184,.153)
            for t in (.308,.631,.868):
                if lane<2:
                    for s in (-1,1):
                        c.beam(FIR,at(3.78*s,t,-.194),at(5.04*s,t,-.194),.121,.161)
        # Sculpt one continuous snow mantle per roof plane. The fold has its own exposed edge.
        strips = (27,31,45)[c.tier]
        rng = Random(824+lane)
        sections = []
        for i in range(strips+1):
            x = -5.061+10.122*i/strips
            uneven = .041*sin(3*x+lane)+.022*sin(6.2*x-.24*lane)
            ridge = .227+.036*sin(3.97*x)+.027*sin(2.1*x)
            if lane==2:
                ridge = .116+.032*sin(1.51*x)
            lip = max(.048,(.152 if not lane else .127)+uneven+rng.uniform(-.055,.049))
            if i in (0,strips):
                lip *= .65
            end = 1+rng.uniform(-.006,.034)
            if lane==1:
                end = 1+.1283/(y1-y0) if i==strips//2 else 1+rng.uniform(-.003,.026)
            if lane==0:
                end -= .003
            # Relieve the leading edge in small thawed patches, leaving shingles exposed.
            if i not in (0,strips,strips//2) and sin(2.45*x+lane*1.7)+.61*sin(7.52*x-lane)+rng.uniform(-.52,.46)>.84:
                end -= .013 if lane==0 else .027
                lip *= .62
            p = [at(x,0,ridge)]
            if c.tier:
                p.append(at(x,.234,.18+.022*sin(2.73*x+lane)))
            if c.tier==2:
                p.append(at(x,.659,.166+rng.uniform(-.024,.035)))
            p += [at(x,.868,.174+.61*uneven),at(x,end-.023,lip),at(x,end,.009)]
            sections.append(p)
        for p,q in zip(sections,sections[1:]):
            for j in range(len(p)-1):
                last = j==len(p)-2
                c.face(EDGE if last else SKY,[p[j],q[j],q[j+1],p[j+1]],
                       Y*side if last else normal,axis,group=('Powder',lane))
        for j in (0,-1):
            p = sections[j]
            x = p[0].x
            pts = [at(x,0,-.027)]+p+[at(x,.987,-.037)]
            c.face(EDGE,pts,X*(1 if j else -1),axis)
        # A narrow ridge strip masks the ends of the paired verge boards.
        if lane==0:
            c.box(DARK,(0,1.25,6.432),(10.282,.172,.154),X,(-Z,))
            c.box(DARK,(0,y1-.077,z1-.088),(10.196,.079,.053),X,(Y,))
        # Thin intermittent melt tongues and ice fingers hanging below the lip.
        if lane!=0:
            count = (5,8,14)[c.tier]
            for i in range(count):
                x = rng.uniform(-4.76,4.76)
                length = rng.uniform(.078,.315)
                y = y1+side*.08
                for k0 in range(1 if c.tier<2 else 2):
                    a = x+k0*.071
                    h = length*(1-.48*k0)
                    tip = (a+.005,y,z1-h)
                    root = [(a-.027,y-.024,z1+.051),(a+.027,y-.015,z1+.061),(a,y+.027,z1+.047)]
                    for j in range(3):
                        q,r = V(root[j]),V(root[(j+1)%3])
                        c.face(EDGE,[q,r,tip],(r-q).cross(V(tip)-q)*-1,Z,group=('Icicle',lane,i,k0))


def build(label):
    tier = ['008','008-medium','008-high'].index(label)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    paint.cache.clear()
    c = Cabin(tier)
    for fn in (foundations,logs,openings,porch,chimney,roof):
        start = c.count()
        fn(c)
        c.stats[fn.__name__] = c.count()-start
    cap = int(SPEC['cap']*(1+tier*.5))
    print(label,c.count(),cap,c.stats,flush=True)
    assert c.count()<=cap
    c.save(label)


for item in sys.argv[sys.argv.index('--')+1:]:
    build(item)
