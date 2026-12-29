"""024 Alpine outcrop. Blender -- 024 024-medium 024-high. Units in metres."""
from pathlib import Path
import json
from random import Random
import sys
import tempfile

import bpy
from mathutils import Vector as V

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parents[2]/'kit')]
import dfkit as k
from minerals import ROCK,SNOW,PERIOD,bake,material,atlas

ROOT = Path.home()/'ssd/ironflare/rebuild323'
OUT = ROOT/'dfkit'
SPEC = json.loads((ROOT/'spec.json').read_text())['024']
LO,HI = SPEC['lo'],SPEC['hi']

# The core splits along a single joint. Columns 3-6 turn INTO the stone,
# then reverse back out around the splinter on the right of the split.
CORE = [
 [(-1.03,-.16),(-.64,-.51),(-.27,-.63),(.19,-.62),(.37,-.51),
  (.47,-.42),(.52,-.55),(.82,-.54),(1.161,-.38),(1.325,.033),
  (1.238,.638),(.85,.928),(.06,1.053),(-.72,.81),(-1.062,.406)],
 [(-1.035,-.27,.58),(-.58,-.57,.73),(-.24,-.68,.37),(.275,-.634,.489),(.397,-.56,.71),
  (.658,-.037,.76),(.56,-.438,.586),(.96,-.49,.72),(1.204,-.347,.594),(1.314,.167,.523),
  (1.137,.694,.85),(.63,1.023,.78),(-.075,1.093,.579),(-.765,.769,.571),(-1.054,.229,.814)],
 [(-.768,-.26,1.317),(-.5,-.444,1.47),(-.058,-.577,1.146),(.422,-.523,1.321),(.506,-.416,1.192),
  (.784,.198,1.303),(.697,-.389,1.193),(.784,-.445,1.478),(1.028,-.219,1.419),(1.102,.156,1.358),
  (.91,.604,1.393),(.571,.771,1.61),(-.184,.85,1.485),(-.605,.645,1.405),(-.842,.244,1.161)],
 [(-.291,.003,1.818),(-.14,-.241,1.882),(.162,-.241,1.961),(.471,-.191,1.904),(.549,.001,1.943),
  (.568,.304,1.92),(.654,.048,1.764),(.751,-.084,1.724),(.814,.098,1.823),(.745,.288,1.89),
  (.546,.503,1.95),(.284,.526,1.943),(.05,.471,1.955),(-.195,.368,1.903),(-.307,.168,1.839)]]
BUTTRESS = [
 [(-1.379,-.679),(-1.206,-.953),(-.932,-.961),(-.541,-.783),(-.384,-.325),
  (-.531,.23),(-.891,.481),(-1.323,.328),(-1.416,-.13)],
 [(-1.46652,-.632,.646),(-1.368,-.836,.43),(-1.131,-.954,.492),(-.474,-.841,.622),(-.328,-.464,.459),
  (-.497,.178,.722),(-.863,.419,.818),(-1.289,.253,.537),(-1.439,-.173,.419)],
 [(-1.37,-.684,1.055),(-1.296,-.803,1.069),(-.958,-.837,1.156),(-.54,-.716,1.073),(-.422,-.447,.913),
  (-.59,.133,1.11),(-.896,.294,1.19),(-1.258,.095,1.037),(-1.301,-.318,1.282)],
 [(-1.268,-.526,1.222),(-1.124,-.614,1.238),(-.941,-.55,1.28),(-.676,-.569,1.226),(-.614,-.343,1.29),
  (-.681,-.072,1.347),(-.93,.053,1.416),(-1.149,-.035,1.37),(-1.207,-.283,1.354)]]
SHELF = [
 [(.054,-.86),(.314,-.93),(.963,-1.001),(1.309,-.86),(1.34,-.647),(1.29,-.171),(.821,-.072),(.222,-.28)],
 [(.082,-.801,.162),(.317,-.962,.325),(.94,-.978,.232),(1.301,-.957,.327),
  (1.41032,-.674,.492),(1.298,-.228,.421),(.913,-.105,.454),(.396,-.28,.274)],
 [(.223,-.715,.391),(.456,-.939,.461),(.825,-.995,.476),(1.217,-.927,.544),
  (1.384,-.634,.565),(1.194,-.307,.689),(.847,-.264,.748),(.44,-.467,.604)]]
FOOT = [
 [(-1.108,.399),(-.367,.379),(-.128,.664),(-.369,1.072),(-.792,1.10269),(-1.078,.895)],
 [(-1.083,.551,.238),(-.464,.41,.358),(-.23,.688,.264),(-.48,1.007,.24),(-.898,1.067,.205),(-1.093,.876,.148)],
 [(-.92,.54,.403),(-.679,.467,.491),(-.377,.677,.395),(-.538,.884,.39),(-.816,.925,.338),(-.986,.75,.311)]]

# Section cuts across the whole connected drift, from the lower sheltered
# recess up the talus to the pocket inside the joint. The bottom lip buries
# into the shelf at irregular depths, exposing a little bare rock near centre.
DRIFT = [
 [(-.91,-.933,.002),(-.582,-.975,.001),(-.127,-1.04223,0),(.407,-.953,.001),(.247,-.808,.144),(.59,-.861,.399),(.751,-.911,.392),(1.117,-.886,.434),(1.293,-.637,.418)],
 [(-.928,-.902,.055),(-.532,-.966,.058),(-.198,-.916,.083),(.121,-.963,.091),(.223,-.912,.323),(.534,-.968,.51),(.811,-1.006,.455),(1.087,-.941,.56),(1.361,-.642,.571)],
 [(-.89,-.799,.03),(-.54,-.723,.132),(-.244,-.743,.19),(-.002,-.747,.284),(.297,-.752,.507),(.535,-.794,.562),(.805,-.817,.628),(1.067,-.779,.691),(1.324,-.536,.579)],
 [(-.768,-.481,.015),(-.438,-.403,.074),(-.239,-.589,.256),(.037,-.504,.398),(.331,-.598,.669),(.554,-.502,.737),(.833,-.497,.861),(1.105,-.54,.732),(1.19,-.402,.488)],
 [(-.67,-.37,.005),(-.428,-.324,.068),(-.223,-.47,.199),(.117,-.452,.31),(.44,-.35,.734),(.609,-.193,.981),(.837,-.122,.713),(1.089,-.199,.518),(1.165,-.31,.451)]]
LEE = [
 [(-.916,.736,.248),(-.855,.862,.25),(-.639,.838,.272),(-.471,.793,.219)],
 [(-.918,.753,.296),(-.821,.933,.361),(-.668,.956,.395),(-.457,.816,.277)],
 [(-.852,.651,.316),(-.809,.716,.405),(-.687,.699,.431),(-.485,.721,.337)]]
# Broken, shallow remnants against the exposed heels.
TOE = [
 [(-1.385,-.711,.0),(-1.239,-.999,0),(-.938,-1.0,0),(-.638,-.939,0)],
 [(-1.287,-.581,.061),(-1.187,-.937,.054),(-.989,-.92,.086),(-.61,-.783,.047)]]
HEEL = [
 [(-.82,1.101,.0),(-.399,1.097,0),(-.157,1.087,0),(.419,1.041,0)],
 [(-.793,1.024,.04),(-.398,.98,.082),(-.118,.895,.112),(.416,.918,.034)]]


class Cliff:
    def __init__(self):
        self.points = []
        self.tris = []

    def row(self,pts):
        start = len(self.points)
        self.points.extend(V(p) for p in pts)
        return list(range(start,len(self.points)))

    def polygon(self,key,indices,uv):
        if len(indices)==3:
            self.tris.append((key,indices,uv))
            return
        p = [self.points[i] for i in indices]
        diag = (p[0]-p[2]).length < (p[1]-p[3]).length
        for sel in ([(0,1,2),(0,2,3)] if diag else [(0,1,3),(1,2,3)]):
            self.tris.append((key,[indices[i] for i in sel],[uv[i] for i in sel]))

    def rock(self,number,sections):
        # DFKit cuts a concave plan for the crest. Its extrusion gives the
        # plinth, rim and cap topology. Move the lower vertices onto the
        # foundation profile and loft the two through the fracture shoulders.
        outline = [pt[:2] for pt in sections[-1]]
        blank = k.sweep('Granite cut',outline,1,axis='z')
        n = len(outline)
        base = self.row([(*p,0) for p in sections[0]])
        rings = [base]+[self.row(row) for row in sections[1:]]
        side = []
        peak = self.row([(.237,.185,2.02672)])[0] if number==0 else None
        for f in blank.data.polygons:
            if len(f.vertices)==4:
                a,b = (i for i in f.vertices if i<n)
                side.append(a if (a+1)%n==b else b)
            elif min(f.vertices)>=n:
                ix = [rings[-1][i-n] for i in f.vertices]
                def chart(i):
                    v = self.points[i].xy/PERIOD[ROCK]+V((.386,.594))
                    return V((v.x,atlas(v.y,0)))
                if peak is not None and all(
                        (self.points[ix[(k+1)%3]]-self.points[ix[k]]).cross(
                        self.points[peak]-self.points[ix[k]]).z>=0 for k in range(3)):
                    for j in range(3):
                        ids = [ix[j],ix[(j+1)%3],peak]
                        self.polygon(ROCK,ids,[chart(i) for i in ids])
                else:
                    self.polygon(ROCK,ix,[chart(i) for i in ix])
        assert len(side)==n
        bpy.data.objects.remove(blank,do_unlink=True)
        u = [[.0,.793,.701,.4][number]]
        for i in range(n):
            u.append(u[-1]+(self.points[rings[1][i]]-self.points[rings[1][(i+1)%n]]).xy.length/PERIOD[ROCK])
        def wall(column,vid):
            j = column%n
            q = self.points[vid]
            r = self.points[rings[1][j]]
            a = self.points[rings[1][(j-1)%n]]
            b = self.points[rings[1][(j+1)%n]]
            along = (b-a).xy.normalized()
            scale = .77 if number==0 and j in (0,1,2,3,9,10,11,12,13) else .27
            # Shear toward the actual rise of the stone. Use a straight
            # unwrap within the undercut so the facing lips remain separate.
            s = u[column]+scale*(q-r).xy.dot(along)/PERIOD[ROCK]
            return V((s,atlas(.032+q.z*.462,number)))
        for lower,upper in zip(rings,rings[1:]):
            for i in side:
                b = (i+1)%n
                ids = [lower[i],lower[b],upper[b],upper[i]]
                uv = [wall(j,v) for j,v in zip((i,i+1,i+1,i),ids)]
                self.polygon(ROCK,ids,uv)

    def snow(self,sections):
        rows = [self.row(section) for section in sections]
        for a,b in zip(rows,rows[1:]):
            for j in range(len(a)-1):
                if sections is DRIFT and b is rows[-1] and j<2:
                    continue
                ids = [a[j],a[j+1],b[j+1],b[j]]
                uv = [V((self.points[i].x,self.points[i].y+.31*self.points[i].z))/PERIOD[SNOW] for i in ids]
                self.polygon(SNOW,ids,uv)

    def fracture(self,cap):
        rng = Random(7075)
        while len(self.tris)<cap-1:
            edges = {}
            for i,(key,ids,uv) in enumerate(self.tris):
                for j in range(3):
                    a,b = sorted((ids[j],ids[(j+1)%3]))
                    edges.setdefault((a,b),[]).append((i,j))
            def priority(edge):
                a,b = edge
                key = self.tris[edges[edge][0][0]][0]
                scale = 1.55 if key==SNOW else 1.
                if max(self.points[i].z for i in edge)<.01:
                    return 0
                return scale*(self.points[a]-self.points[b]).length
            edge = max(edges,key=priority)
            p,q = [self.points[i] for i in edge]
            f = rng.uniform(.39,.61)
            pos = p.lerp(q,f)
            fall = self.tris[edges[edge][0][0]][0]==SNOW
            slope = V((0,0,0))
            for i,j in edges[edge]:
                a,b,c = [self.points[t] for t in self.tris[i][1]]
                slope += (b-a).cross(c-a).normalized()
            slope.normalize()
            roughness = rng.uniform(-.075,.087) if not fall else rng.uniform(-.044,.068)
            pos += slope*roughness*min((p-q).length,.65)
            pos = V(tuple(min(hi,max(lo,v)) for lo,v,hi in zip(LO,pos,HI)))
            new = self.row([pos])[0]
            for i,j in edges[edge]:
                key,ids,uv = self.tris[i]
                a,b,c = j,(j+1)%3,(j+2)%3
                st = uv[a].lerp(uv[b],f if ids[a]==edge[0] else 1-f)
                self.tris[i] = (key,[ids[a],new,ids[c]],[uv[a],st,uv[c]])
                self.tris.append((key,[new,ids[b],ids[c]],[st,uv[b],uv[c]]))

    def save(self,label,files):
        mesh = bpy.data.meshes.new('Veined granite')
        used = sorted({i for t in self.tris for i in t[1]})
        remap = {i:j for j,i in enumerate(used)}
        mesh.from_pydata([self.points[i] for i in used],[],[[remap[i] for i in t[1]] for t in self.tris])
        mesh.update()
        assert not mesh.validate()
        ob = bpy.data.objects.new('Alpine • outcrop',mesh)
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        layer = mesh.uv_layers.new(name='Strike')
        layer.data.foreach_set('uv',[v for t in self.tris for uv in t[2] for v in uv])
        for key in (ROCK,SNOW):
            mesh.materials.append(material(key,files[key]))
        for p,(key,_,_) in zip(mesh.polygons,self.tris):
            p.material_index = mesh.materials.find(key)
            p.use_smooth = True
        mesh.update()
        normals = []
        for p in mesh.polygons:
            for i in p.vertices:
                fac = .48 if p.material_index==0 else .94
                normals.append(p.normal.lerp(mesh.vertices[i].normal,fac).normalized())
        mesh.normals_split_custom_set(normals)
        mesh.update()
        for i in range(3):
            lo,hi = min(p[i] for p in self.points),max(p[i] for p in self.points)
            assert abs(lo-LO[i])<.002 and abs(hi-HI[i])<.002,(i,lo,hi)
        bpy.context.scene['recipe'] = SPEC['asset']
        bpy.context.scene['triangles'] = len(self.tris)
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(label+'.blend')),compress=True)
        bpy.ops.export_scene.gltf(filepath=str(OUT/(label+'.glb')),export_format='GLB',
                                  export_image_format='AUTO',export_animations=False,export_yup=True)


def build(label,files):
    tier = ['024','024-medium','024-high'].index(label)
    k.lpm.reset()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.temporary_directory = '/home/siduck/ssd/tmp'
    cliff = Cliff()
    for j,profile in enumerate([CORE,BUTTRESS,SHELF,FOOT]):
        cliff.rock(j,profile)
    cliff.snow(DRIFT)
    cliff.snow(LEE[::-1])
    cliff.snow(TOE)
    cliff.snow(HEEL[::-1])
    cap = int(SPEC['cap']*(1+.5*tier))
    print('LOW',len(cliff.tris),flush=True)
    if tier:
        cliff.fracture(cap-2)
    print('OUTCROP',label,len(cliff.tris),cap,flush=True)
    assert len(cliff.tris)<=cap
    cliff.save(label,files)


with tempfile.TemporaryDirectory(dir='/home/siduck/ssd/tmp',prefix='outcrop_dfkit_') as folder:
    files = {key:bake(Path(folder),key) for key in (ROCK,SNOW)}
    for label in sys.argv[sys.argv.index('--')+1:]:
        build(label,files)
