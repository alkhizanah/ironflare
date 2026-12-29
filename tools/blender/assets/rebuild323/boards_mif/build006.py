"""Build the three packed 006 boards tiers via MifBlender. Run paint006.py first."""

from math import cos, sin, tau
from mathutils import Vector as V
from pathlib import Path
from random import Random
import bpy, json, sys

sys.path.insert(0, "/home/siduck/ssd/ironflare/mif-test/blender-user/scripts/addons")
from MifBlender.ops_create import op_create_mesh
from MifBlender.ops_mesh import op_mesh_quality, op_clean_mesh

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
TMP = Path("/home/siduck/ssd/tmp/boards_mif_006")
SPEC = json.loads((OUT.parent / "spec.json").read_text())["006"]
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def material(name):
    m = bpy.data.materials.new("Tourmaline | " + name)
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = {
        "Gunmetal": 0.48,
        "Nickel": 0.39,
        "Enamel": 0.415,
        "Rubber": 0.65,
        "Padding": 0.63,
        "Powder": 0.59,
        "Harness": 0.68,
        "Ratchet": 0.38,
    }.get(name, 0.6)
    bs.inputs["Metallic"].default_value = {"Nickel": 0.54, "Gunmetal": 0.18, "Ratchet": 0.49}.get(name, 0)
    bs.inputs["Specular IOR Level"].default_value = 0.34 if name == "Powder" else 0.22
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-425, 227)
    tex.image = bpy.data.images.load(str(TMP / (name + ".jpg")))
    tex.image.pack()
    tree.links.new(tex.outputs[0], bs.inputs["Base Color"])
    return m.name


def idx(p):
    key = tuple(round(x, 6) for x in p)
    if key not in refs:
        refs[key] = len(verts)
        verts.append(key)
    return refs[key]


def poly(points, m, axis=Z, uv=None, smooth=False):
    if uv is None:
        n = (points[1] - points[0]).cross(points[2] - points[0]).normalized()
        if abs(n.dot(axis)) > 0.999:
            axis = X if abs(n.x) < 0.95 else Y
        a = axis.cross(n).normalized()
        b = n.cross(a)
        su, sv = 0.37, 0.63
        uv = [(0.21 + p.dot(a) / su, 0.37 + p.dot(b) / sv) for p in points]
    faces.append([idx(p) for p in points])
    uvs.append(uv)
    mats.append(names.setdefault(m, len(names)))
    shading.append(smooth)


def ringjoin(a, b, m, axis, skip=()):
    for i in range(len(a)):
        if i in skip:
            continue
        j = (i + 1) % len(a)
        poly([a[i], a[j], b[j], b[i]], m, axis)


def swept(rings, mat, close=(True, True), scales=None, smooth=False):
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            uv = None
            if scales:
                start, end = scales[k : k + 2]
                uv = [(0.015, start), (0.985, start), (0.985, end), (0.015, end)]
            poly([a[i], a[j], b[j], b[i]], mat, uv=uv, smooth=smooth)
    if close[0]:
        poly(rings[0][::-1], mat)
    if close[1]:
        poly(rings[-1], mat)


def rect(c, u, v):
    return [c - u - v, c + u - v, c + u + v, c - u + v]


def rail(c, d, length, w, h, m="Gunmetal", caps=(True, True), bevel=False):
    u = Z.cross(d).normalized() if d != Z else X
    v = d.cross(u)
    w *= 0.5
    h *= 0.5
    if bevel:
        r = min(w, h) * 0.19
        outline = [
            u * a + v * b
            for a, b in [
                (-w + r, -h),
                (w - r, -h),
                (w, -h + r),
                (w, h - r),
                (w - r, h),
                (-w + r, h),
                (-w, h - r),
                (-w, -h + r),
            ]
        ]
    else:
        outline = rect(V(), u * w, v * h)
    k = F.random()
    swept(
        [[c + d * t * length + p for p in outline] for t in (-0.5, 0.5)], m, caps, [k, k + length / 0.74]
    )


def drift(c, d, length, w, h, steps, rounded=False):
    side = Z.cross(d)
    rows = []
    for k in range(steps + 1):
        t = k / steps
        end = k == 0 or k == steps
        p = c + d * length * (t - 0.5)
        a = w * 0.5 * (0.89 if end else 1)
        b = h * (0.52 if end else F.uniform(0.78, 1.11))
        shape = [(-a, -0.004), (a, -0.004), (0.76 * a, b * 0.88), (-0.66 * a, b)]
        if rounded:
            shape = [
                (-a, -0.004),
                (a, -0.004),
                (a * 1.04, b * 0.39),
                (a * 0.72, b * 0.88),
                (-0.12 * a, b * 1.09),
                (-0.77 * a, b * 0.85),
                (-a * 1.05, b * 0.41),
            ]
        rows.append([p + side * x + Z * z for x, z in shape])
    swept(rows, "Powder", smooth=True)


def crown():
    # A wind-loaded crest slopes away from the lip of the beam. The hidden
    # underside seats inside the steel without averaging its normals into the snow.
    rng = Random(6028)
    count = [10, 14, 19][tier]
    rows = []
    for i in range(count + 1):
        end = i in (0, count)
        x = 1.949 * (i / count - 0.5) + (0 if end else rng.uniform(-0.026, 0.026))
        h = 0.124 if i == count // 2 else rng.uniform(0.081, 0.122)
        if end:
            h = 0.038
        front = -rng.uniform(0.083, 0.088)
        rear = rng.uniform(0.083, 0.088)
        crest = rng.uniform(-0.024, 0.014)
        shoulder = rng.uniform(0.451, 0.71)
        shape = [
            (front, rng.uniform(-0.021, -0.007), 0.018),
            (rng.uniform(-0.066, -0.032), h * shoulder, 0.235),
            (crest + 0.017, h, 0.578),
            (rear, rng.uniform(-0.017, -0.009), 0.019),
        ]
        if tier:
            shape.insert(-1, (rng.uniform(0.047, 0.078), h * rng.uniform(0.56, 0.86), 0.261))
        rows.append([(V((x, 0.152 + y, 2.284 + z)), (0.08 + 1.7 * x, v)) for y, z, v in shape])
    for a, b in zip(rows, rows[1:]):
        for k in range(len(a) - 1):
            points, uv = zip(a[k], b[k], b[k + 1], a[k + 1])
            poly(list(points), "Powder", uv=list(uv), smooth=True)
    for row in [rows[0], rows[-1][::-1]]:
        poly([p for p, uv in row], "Powder")


# Cross rails terminate just inside the upright posts. Bolts are baked on the
# fitted vertical tie strips so every tier has all thirty joint centres.
LEVELS=(.65,.959,1.268,1.577,1.886)


def foot_snow(x, start, end, width, depth, count):
    # A narrow crust settles over the top edge and curls onto both cheeks.
    rows=[]
    for j in range(count+1):
        t=j/count
        p=V((x,start+(end-start)*t,.0915))
        w=width*(.91 if j in (0,count) else F.uniform(.91,1.04))
        h=depth*(.34 if j in (0,count) else F.uniform(.77,1.08))
        rows.append([p+X*w,p+Z*h+X*F.uniform(-.014,.014),p-X*w])
    for a,b in zip(rows,rows[1:]):
        for j in (0,1):
            poly([a[j],b[j],b[j+1],a[j+1]],'Powder',smooth=True)
    for row in (rows[0],rows[-1][::-1]):
        poly(row,'Powder')


def rack():
    for s in (-1,1):
        x=.92*s
        rail(V((x,-.015,.049)),Y,.93,.139,.098,bevel=tier>0)
        rail(V((x,.162,1.127)),Z,2.104,.109,.125,caps=(False,False),bevel=tier>0)
        foot_snow(x,-.476,.112,.066,.042,(3,6,8)[tier])
        foot_snow(x,.211,.446,.066,.038,(2,3,4)[tier])
        if tier==2:
            for y in (-.429,.393):
                rail(V((x,y,.05)),Y,.093,.14,.1)
    rail(V((0,.152,2.23)),X,1.98,.179,.113,bevel=tier>0)
    crown()
    rail(V((0,-.28,.132)),X,1.876,.147,.096)
    for z in LEVELS:
        rail(V((0,.115,z)),X,1.768,.042,.042,caps=(False,False))
    for i in range(6):
        x=(i-2.5)*.288
        rows=[rect(V((x,.154,z)),X*.0175,Y*.021) for z in (.442,2.182)]
        swept(rows,'Riveted',(True,False),[0,1])
        rail(V((x,-.019,2.046)),Y,.31,.058,.065,caps=(True,False),bevel=tier==2)
        if tier:
            drift(V((x,-.091,2.079)),Y,.174,.066,.032,2)
        else:
            rows=[V((x,y,2.075)) for y in (-.178,-.012)]
            for j,p in enumerate(rows):
                rows[j]=[p+X*.033,p+Z*(.034-.009*j),p-X*.033]
            for j in (0,1):
                poly([rows[0][j],rows[1][j],rows[1][j+1],rows[0][j+1]],'Powder',smooth=True)
            poly(rows[0],'Powder')
            poly(rows[1][::-1],'Powder')
        if tier==2:
            rail(V((x,-.165,2.046)),Y,.026,.065,.072,'Gunmetal')


def shoe(cx):
    # Wrap the board in an individual three-sided steel shoe anchored to the low rail.
    shape = [
        (-0.165, -0.343),
        (0.165, -0.343),
        (0.165, -0.227),
        (0.147, -0.227),
        (0.147, -0.315),
        (-0.147, -0.315),
        (-0.147, -0.227),
        (-0.165, -0.227),
    ]
    swept([[V((cx + x, y, z)) for x, y in shape] for z in [0.168, 0.255]], "Gunmetal", (False, True))
    if tier:
        drift(V((cx, -0.323, 0.252)), X, 0.291, 0.047, 0.022, 3)
        rail(V((cx, -0.24, 0.207)), X, 0.28, 0.019, 0.069, "Rubber")
    else:
        rail(V((cx, -0.325, 0.257)), X, 0.282, 0.035, 0.015, "Powder")


def blade(z):
    return (
        -0.268
        + 0.246 * (z - 0.18)
        - max(z - 1.582, 0) ** 2 * 1.785
        - 0.026 * max(1 - (z - 0.18) / 0.151, 0) ** 2
    )


def deck(i, cx):
    # Longitudinal edge lines control sidecut. The laminate curves away from the rack at both ends.
    profile = [
        (0.179, 0.063),
        (0.215, 0.105),
        (0.294, 0.159),
        (0.425, 0.173),
        (0.72, 0.158),
        (1.055, 0.148),
        (1.43, 0.158),
        (1.628, 0.17),
        (1.73, 0.166),
        (1.807, 0.15),
        (1.866, 0.119),
        (1.904, 0.066),
        (1.915, 0.023),
    ]
    if tier:
        profile.extend([(0.246, 0.133), (1.548, 0.165), (1.772, 0.16), (1.888, 0.096)])
    if tier == 2:
        profile.extend([(0.196, 0.089), (0.348, 0.169), (1.684, 0.17), (1.836, 0.137), (1.912, 0.043)])
    profile.sort()
    loops = []
    for z, r in profile:
        p = V((cx, blade(z), z))
        loops.append(rect(p, X * r, Y * 0.0135))
    for k, (a, b) in enumerate(zip(loops, loops[1:])):
        v0, v1 = [0.006 + 0.988 * (profile[j][0] - 0.179) / 1.736 for j in [k, k + 1]]
        for j in range(4):
            q = (j + 1) % 4
            if j % 2 == 0:
                u0, u1 = [(i + j * 1.5 + t) / 6 for t in (0.006, 0.994)]
                mat = "Enamel"
            else:
                u0, u1 = 0.005, 0.995
                mat = "Maple"
            poly([a[j], a[q], b[q], b[j]], mat, uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    poly(loops[0][::-1], "Maple")
    poly(loops[-1], "Maple")


def binding(cx, z):
    normal=(-Y+.246*Z).normalized()
    up=normal.cross(X)
    rot=-.236 if z>1 else -.183
    u=X*cos(rot)+up*sin(rot)
    v=normal.cross(u)
    p=V((cx,blade(z)-.012,z))

    def local(x,y,n):
        return p+x*u+y*v+normal*n

    # Rockered sole and rounded heel. The highback wraps to the outside of
    # the ankle, then tips forward above the strap.
    count=(6,7,9)[tier]
    outline=[(.135*cos(tau*j/count),.079*sin(tau*j/count)-.018) for j in range(count)]
    rings=[[local(x*f,y*f,a) for x,y in outline] for a,f in [(-.007,1),(.058,.943)]]
    swept(rings,'Rubber',(False,False),[0,.349],smooth=True)
    poly(rings[-1],'Sole',uv=[(.5+3.59*x,.584+5.82*y) for x,y in outline])
    profile=[(.017,.086,.045,.023),(.14,.077,.044,.027),(.212,.063,.087,.026),
             (.245,.025,.132,.02)]
    if tier:
        profile.extend([(.181,.072,.058,.028),(.235,.047,.114,.023)])
    if tier==2:
        profile.extend([(.242,.037,.123,.021)])
    rows=[]
    for y,w,n,x in sorted(profile):
        rows.append((rect(local(x,y,n),u*w,-normal*.013),y))
    for (a,y0),(b,y1) in zip(rows,rows[1:]):
        for j in range(4):
            q=(j+1)%4
            uv=[(.007,y0/.249),(.993,y0/.249),(.993,y1/.249),(.007,y1/.249)]
            poly([a[j],a[q],b[q],b[j]],'Padding' if j==0 else 'Rubber',uv=uv,smooth=j in (1,3))
    poly(rows[-1][0],'Rubber')

    # One thick, cupped instep strap with a lowered heel-side anchor. The
    # visible top piping, inner lining and lower leather edges share a curve.
    path=[(-.108,.026),(-.115,.148),(-.042,.193),(.066,.19),(.112,.026)]
    if tier:
        path=[(-.108,.027),(-.12,.134),(-.025,.196),
              (.045,.198),(.104,.168),(.127,.116),(.112,.026)]
    if tier==2:
        path[1:1]=[(-.129,.083)]
        path[-1:-1]=[(.129,.076)]
    rows=[]
    for j,(x,n) in enumerate(path):
        ax,an=path[max(0,j-1)]
        bx,bn=path[min(len(path)-1,j+1)]
        outer=((bx-ax)*u+(bn-an)*normal).cross(v).normalized()
        offset=.003+.046*(n/.2)**1.4-.085*x
        rows.append(rect(local(x,offset,n),v*(.032+.014*n/.2),outer*.008))
    for k,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(4):
            if j==0: continue
            q=(j+1)%4
            t0,t1=k/(len(rows)-1),(k+1)/(len(rows)-1)
            uv=[(t0,.985),(t0,.015),(t1,.015),(t1,.985)]
            poly([a[j],a[q],b[q],b[j]],'Harness' if j==2 else 'Rubber',uv=uv,smooth=j==2)
    # Offset the convex pawl towards the free end of the dyed leather strap.
    center=local(.04,.043,.201)
    f=rect(center,u*.027,v*.021)
    b=rect(center+normal*.013,u*.027,v*.021)
    ringjoin(f,b,'Nickel',v)
    poly(b,'Ratchet',uv=[(.02,.02),(.98,.02),(.98,.98),(.02,.98)])
    if tier==2:
        swept([rect(center+v*y+normal*n,u*.004,-normal*.003)
               for y,n in [(-.018,.013),(.005,.02),(.021,.016)]],'Nickel',(False,False))


def build(key):
    global tier, verts, refs, faces, uvs, mats, names, shading, F
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    tier = ["006", "006-medium", "006-high"].index(key)
    F = Random(733)
    verts = []
    refs = {}
    faces = []
    uvs = []
    shading = []
    mats = []
    names = {}
    rack()
    for i, cx in enumerate([-0.50, 0.02, 0.52]):
        deck(i, cx)
        shoe(cx)
        for z in [0.654, 1.375]:
            binding(cx, z)
    cap = int(SPEC["cap"] * (1 + tier * 0.5))
    count = sum(len(f) - 2 for f in faces)
    print("TRIS", key, count, "CAP", cap, flush=True)
    assert count <= cap
    lo = V(map(min, zip(*verts)))
    hi = V(map(max, zip(*verts)))
    points = [
        [
            float(SPEC["lo"][k] + (p[k] - lo[k]) * (SPEC["hi"][k] - SPEC["lo"][k]) / (hi[k] - lo[k]))
            for k in range(3)
        ]
        for p in verts
    ]
    response = op_create_mesh(
        dict(
            name="Alpine | Tourmaline snowboard rack",
            vertices=points,
            faces=faces,
            uvs={"Decks and hardware": uvs},
            materials=[material(n) for n in names],
            materialIndices=mats,
            smooth=False,
        )
    )
    assert not response.get("zeroAreaFaces"), response
    ob = bpy.data.objects[response["name"]]
    me = ob.data
    for f, smooth in zip(me.polygons, shading):
        f.use_smooth = smooth
    me.update()
    op_clean_mesh(dict(object=ob.name, triangulate="ngons"))
    me.update()
    me.calc_loop_triangles()
    assert len(me.loop_triangles) == count and min(f.area for f in me.loop_triangles) > 0
    assert len(bpy.context.scene.objects) == 1 and all(
        img.packed_file for img in bpy.data.images if img.source == "FILE"
    )
    result = op_mesh_quality(dict(object=ob.name, gameReady=True))
    (TMP / (key + "-quality.json")).write_text(json.dumps(result, indent=1, default=str))
    for check in (
        "degenerateFaces",
        "looseVerts",
        "looseEdges",
        "nonManifoldEdges",
        "doubledFaces",
        "windingFlippedEdges",
        "insideOutParts",
        "zeroLengthEdges",
    ):
        assert not result["checks"][check]["count"], check
    assert not result["checks"]["tangents"]["nearZeroVertexInstances"]
    assert not result["checks"]["uv"]["nearZeroUvAreaFaces"]
    print("READBACK", ob.name, count, result.get("concerns"), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (key + ".blend")), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (key + ".glb")),
        export_format="GLB",
        export_image_format="AUTO",
        export_yup=True,
        export_animations=False,
    )


for key in sys.argv[sys.argv.index("--") + 1 :]:
    build(key)
