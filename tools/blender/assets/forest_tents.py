"""Build the Forest Camp canvas tents with the forest kit's existing material layers.

OUT=... blender -b --factory-startup -P tools/blender/assets/forest_tents.py
"""
import math
import json
import struct
import zlib
import os
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "coastkit"))
from ck import write_glb

OUT = Path(os.environ["OUT"])
CANVAS, WOOD, METAL = 56, 88, 24
FLY = (94, 124, 114)
EDGING = (40, 77, 80)
BINDING = (205, 153, 86)
LINEN = (197, 190, 151)
OCHRE = (156, 105, 72)
TIMBER = (122, 90, 65)
CORD = (140, 121, 91)
SHADOW = (39, 49, 49)


def pack_cloth(path):
    # A single-channel albedo bake. The existing albedo sample supplies edge
    # tension, stitch shadows and a fine crossweave at both levels of detail.
    width, height = 64, 32
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            u, v = (x+.5)/width, (y+.5)/height
            edge = min(v, 1-v)
            seam = min(abs(u-t) for t in (.04,.28,.52,.76,.96))
            weave = ((x+y)%2-.5)*3 + math.sin(x*1.31+y*.11)*1.4
            fold = 0
            for anchor in (.04,.28,.52,.76,.96):
                line = u - anchor - .25 * edge
                fold += math.exp(-((line*.99 + .02)/.022)**2) * math.exp(-edge*8)
                fold -= .50 * math.exp(-(line/.027)**2) * math.exp(-edge*7)
            # Broad folds taper from the seams into quiet central panels.
            bias = (u + .22*math.sin(v*4.6+u*2.0)) * 19
            dye = 10*math.sin(u*18+v*2) + 5*math.sin(v*9-u*5) + 13*math.sin(bias)*math.exp(-edge*3)
            g = 232 + dye + weave + 38*fold
            if seam < .011:
                g -= 24 if y%4 else 6
            if path.name.startswith("walltent"):
                # Four sewn widths across the fly and sidewalls. Broad rope
                # creases originate at each seam where the panels take load.
                lane = (x + 3) % 16
                hem = y in (10, 23)
                crease = lane - (1.5 + abs(y - 16) * .34)
                gather = math.exp(-(crease / 1.6) ** 2)
                g = 231 + (3 if (x+3)//16 % 2 else -5) + (y-16)*.54
                g += 9 * math.sin(x*.42 + y*.15) - 24*gather
                if lane == 0:
                    g -= 57
                if lane == 1:
                    g += 15 if y % 3 else -12
                if hem:
                    g -= 24 if x % 4 else 9
                # The front doorway already occupies this part of the UV
                # layout. On the closed end it makes a roll-up service flap.
                # A bound screen sits in the shadow of the tied canvas roll.
                if ".lod1" in path.name:
                    # Preserve the dominant seams and valance at a distance;
                    # individual stitches and canvas grain fall below a pixel.
                    g = 232 if (x//16)%2 else 224
                    if lane == 0 or hem:
                        g = 200
                    if lane == 1:
                        g = 241
                if ".lod1" in path.name and 24 <= x <= 39 and 11 <= y <= 16:
                    edge_x = min(x-24, 39-x)
                    if y == 16:  # canvas rolled above the opening
                        g = 140 if x in (26, 36) else 248
                    elif y == 15:
                        g = 118 if x in (26, 36) else 180
                    elif edge_x < 1 or y == 11:
                        g = 130
                    elif edge_x == 1:
                        g = 221
                    else:  # crossed fibers in the inset screen
                        g = 92 + 21*((x+y)%2) + (y-12)*3
                g = round(g / 4) * 4
            rows.append(round(max(0,min(255,g))))

    if path.name == "walltent.glb":
        # The low LOD retains the small cloth tile. At player distance the
        # full bake needs resolution for the stitching, cord and layered flap.
        base = rows
        old_stride = width + 1
        width, height = 128, 128
        rows = bytearray()
        for y in range(height):
            rows.append(0)
            for x in range(width):
                # Sample the existing textile; the larger image is reserved
                # for the closure detail and uses a small palette of dye tones.
                i, j = x//2, y//4
                value = base[j*old_stride + i+1]
                value = round(value / 12) * 12
                left, right, sill, head = 47, 80, 41, 63
                if left-1 <= x <= right+1 and sill-1 <= y <= head+1:
                    # Thin shadow on the underside and outside the binding.
                    value = 135
                    if left <= x <= right and sill <= y <= head:
                        value = 204
                        inset = min(x-left, right-x, y-sill, head-y)
                        if inset == 0:
                            value = 242 if y == head or x == left else 173
                        elif inset == 1:
                            value = 155 if (x+y)%4 else 220
                        else:
                            value = 95 + 17*(x%3 == 0) + 11*(y%3 == 0)
                            # Canvas hangs from the top rail, pulled back to
                            # the right, revealing the mesh in the lower left.
                            diagonal = head - 4 - (x-left)*.54
                            if y >= diagonal:
                                value = 210 + round(12*math.sin(x*.55+y*.26))
                                if y-diagonal < 1.4:
                                    value = 144
                    # Rolled top cover: cylindrical light, lower cast shadow,
                    # two dark webbing loops, and short visible tie ends.
                    if left-1 <= x <= right+1 and head-2 <= y <= head+1:
                        value = (120, 217, 246, 190)[y-(head-2)]
                    if x in (left+4, right-4) and head-4 <= y <= head+1:
                        value = 92 if y < head else 134
                rows.append(max(0,min(255,value)))

    def chunk(kind, data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">2I5B",width,height,8,0,0,0,0)) +
           chunk(b"IDAT",zlib.compress(rows,9)) + chunk(b"IEND",b""))
    data = path.read_bytes()
    jslen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+jslen])
    blob = bytearray(data[28+jslen:])
    doc["images"] = [{"bufferView":len(doc["bufferViews"]),"mimeType":"image/png"}]
    doc["bufferViews"].append({"buffer":0,"byteOffset":len(blob),"byteLength":len(png)})
    doc["samplers"] = [{"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497}]
    doc["textures"] = [{"sampler":0,"source":0}]
    doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"] = {"index":0}
    blob.extend(png)
    blob.extend(bytes(-len(blob)%4))
    doc["buffers"][0]["byteLength"] = len(blob)
    header = json.dumps(doc,separators=(",",":")).encode()
    header += b" " * (-len(header)%4)
    path.write_bytes(struct.pack("<4sII",b"glTF",2,28+len(header)+len(blob))+
                     struct.pack("<I4s",len(header),b"JSON")+header+
                     struct.pack("<I4s",len(blob),b"BIN\0")+blob)


class Tent:
    def __init__(self, low):
        self.low = low
        self.vertices = []
        self.index = []
        self.seen = {}

    def face(self, points, rgb, outward, layer=255):
        pts = [Vector(p) for p in points]
        normal = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
        if normal.dot(Vector(outward)) < 0:
            pts.reverse()
            normal.negate()
        group = []
        for p in pts:
            # Keep the cloth weave at the scale of a handspan, on both LODs.
            u = p.z if abs(normal.x) > abs(normal.z) else p.x
            v = p.y if abs(normal.y) < .85 else p.z
            shade = .89 + .10 * min(1, p.y / 2.1) + .018 * math.sin(3 * u + 1.4 * p.y)
            color = tuple(round(c * shade) for c in rgb) + (layer,)
            # The kit stores UVs as normalized 16-bit values about 0.5.
            # Use one repeat across the broad fly so the baked folds never tile.
            uv = (u*12, (v - (1.5 if abs(normal.y) < .85 else 0))*10) if layer == 255 else (u*2, v*2)
            vertex = (tuple(p), tuple(normal), color, uv)
            if vertex not in self.seen:
                self.seen[vertex] = len(self.vertices)
                self.vertices.append(vertex)
            group.append(self.seen[vertex])
        for j in range(1, len(group) - 1):
            self.index.extend((group[0], group[j], group[j + 1]))

    def rod(self, a, b, radius, rgb, layer, sides=4):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        ref = Vector((1, 0, 0)) if abs(axis.x) < .8 else Vector((0, 1, 0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u)
        offsets = [radius * (u * math.cos(i * math.tau / sides) + v * math.sin(i * math.tau / sides)) for i in range(sides)]
        for i, s in enumerate(offsets):
            t = offsets[(i + 1) % sides]
            self.face([a+s, a+t, b+t, b+s], rgb, s+t, layer)

    def fly(self, half_width, half_length, foot, peak, cloth, across=False):
        # Tension from the ridge and guy points creates a shallow catenary sag.
        def point(side, h, z):
            span = max(0, 1 - (z / half_length) ** 2)
            # Fabric bows in between tie-outs, while the bias-cut lower
            # panels take a little more tension near each corner.
            buckle = math.sin(math.pi * h) * math.cos(z / half_length * math.pi * 2) * .055
            x = side * ((1-h) * (half_width - .065 * span) + buckle)
            y = foot + h * (peak-foot) - (.10*h + .045*(1-h)) * span
            return (z, y, x) if across else (x, y, z)

        heights = [0, .105, .135, 1] if self.low else [0, .10, .127, .57, .975, 1]
        stations = [-1, 0, 1] if self.low else [-1, -.55, 0, .55, 1]
        colors = [EDGING, BINDING, cloth] if self.low else [EDGING, BINDING, cloth, cloth, EDGING]
        for side in (-1, 1):
            out = (0, 1, side) if across else (side, 1, 0)
            for row, (bottom, top) in enumerate(zip(heights, heights[1:])):
                for i, (l, r) in enumerate(zip(stations, stations[1:])):
                    z0, z1 = l * half_length, r * half_length
                    rgb = tuple(round(c * (1.045 if i % 2 else .955)) for c in colors[row])
                    self.face([point(side,bottom,z0), point(side,bottom,z1), point(side,top,z1), point(side,top,z0)], rgb, out)
            if not self.low:
                # Narrow sewn webbing lies along the two outer panel joins.
                for z in (-.55*half_length, .55*half_length):
                    q = [point(side, h, z+dz) for h,dz in ((.13,-.011),(.13,.011),(.975,.011),(.975,-.011))]
                    shift = Vector(out).normalized() * .004
                    self.face([Vector(p)+shift for p in q], tuple(round(c*.76) for c in cloth), out, CANVAS)

            # A small screen-printed pair of peaks marks the doorward panel.
            # Both LODs keep the print, which stays legible past the campfire.
            if not across:
                for offset, height in ((.15,.125),(.42,.085)):
                    profile = [(0,0),(.17,height),(.34,0),(.26,0),(.17,height*.52),(.08,0)]
                    ink = tuple(round(c*.88) for c in LINEN)
                    pts = [Vector(point(side,.27+h,offset+z)) + Vector(out).normalized()*.012 for z,h in profile]
                    self.face([pts[i] for i in (0,1,4,5)], ink, out)
                    self.face([pts[i] for i in (1,2,3,4)], ink, out)

    def save(self, name, budget):
        count = len(self.index) // 3
        assert count <= budget, (name, count, budget)
        path = OUT / (name + (".lod1" if self.low else "") + ".glb")
        write_glb(str(path), self.vertices, self.index, uv_scale=64)
        pack_cloth(path)
        print(f"{path.name}: {count} triangles, {len(self.vertices)} vertices")


def ridge_tent(low):
    m = Tent(low)
    m.fly(1.43, 1.86, .13, 2.17, FLY)
    for side in (-1, 1):
        m.face([(side*1.22,0,-1.68),(side*1.22,0,1.68),(side*1.22,.17,1.68),(side*1.22,.17,-1.68)], EDGING, (side,0,0))
        z = side*1.68
        out = (0, 0, side)
        # The header and folded flaps frame the dark inner screen.
        def end(points, rgb, inset=0):
            m.face([(x,y,z-side*inset) for x,y in points], rgb, out)
        end([(-1.38,.08),(1.38,.08),(0,2.12)], SHADOW, .018)
        end([(-.44,1.52),(0,2.12),(.44,1.52)], LINEN)
        for s in (-1,1):
            end([(s*1.38,.08),(s*.67,.08),(s*.46,.86),(s*.03,1.57),(s*.44,1.52)], LINEN)
            if not low:
                end([(s*.67,.08),(s*.60,.08),(s*.36,.82),(s*.03,1.57),(s*.46,.86)], BINDING, -.009)
                m.rod((s*1.37,.27,z),(s*1.87,.08,z+side*.23),.015,CORD,CANVAS,3)
        # Taut guylines and a short ridge extension anchor each end.
        if not low:
            m.rod((0,2.13,z),(0,2.13,side*2.03),.035,TIMBER,WOOD,5)
            m.rod((0,2.12,side*2.02),(0,.06,side*2.42),.016,CORD,CANVAS,3)
    m.save("tent", 64 if low else 238)


def wall_tent(low):
    m = Tent(low)
    m.fly(2.04, 2.32, 1.61, 2.93, OCHRE, across=True)
    for side in (-1,1):
        out = (side,0,0)
        def gable(points, rgb):
            m.face([(side*2.10,y,z) for z,y in points],rgb,out)
        gable([(-1.82,.27),(1.82,.27),(1.82,1.62),(-1.82,1.62)], LINEN)
        gable([(-1.82,1.62),(1.82,1.62),(0,2.82)], LINEN)
        gable([(-1.82,.06),(1.82,.06),(1.82,.27),(-1.82,.27)], EDGING)
        z = side*1.82
        def front(x0,x1,y0,y1,rgb,offset=0):
            zz = z+side*offset
            m.face([(x0,y0,zz),(x1,y0,zz),(x1,y1,zz),(x0,y1,zz)],rgb,(0,0,side))
        # Separate dark lower splash cloth and warm linen upper wall panels.
        front(-2.10,2.10,.06,.27,EDGING)
        front(-2.10,2.10,.27,1.63,LINEN)
        for x in (-1.34,1.34):
            front(x-.37,x+.37,.78,1.27,EDGING,.008)
            front(x-.30,x+.30,.84,1.20,SHADOW,.018)
            if not low:
                front(x-.015,x+.015,.84,1.20,LINEN,.024)
        if side>0:
            front(-.50,.50,.075,1.48,SHADOW,.028)
            for s in (-1,1):
                m.face([(s*.58,.11,z+.032),(s*.44,.11,z+.032),(s*.27,.83,z+.08),(s*.48,1.47,z+.04)],OCHRE,(0,0,1))
    # The shallow rain visor over the door and its little weighted front hem.
    m.face([(-1.97,1.65,1.84),(1.97,1.65,1.84),(1.97,1.47,2.50),(-1.97,1.47,2.50)],FLY,(0,1,0))
    m.face([(-1.97,1.47,2.50),(1.97,1.47,2.50),(1.97,1.40,2.50),(-1.97,1.40,2.50)],BINDING,(0,0,1))
    for x in (-1.86,1.86):
        m.rod((x,.03,2.47),(x,1.46,2.47),.028,TIMBER,WOOD,3 if low else 5)
    m.rod((1.30,2.14,-.90),(1.30,4.08,-.90),.07,SHADOW,METAL,4 if low else 7)
    m.rod((1.30,4.02,-.90),(1.30,4.12,-.90),.115,SHADOW,METAL,4 if low else 7)
    if not low:
        for x in (-2.10,2.10):
            for s in (-1,1):
                m.rod((x,1.56,s*1.75),(x*1.28,.05,s*2.1),.014,CORD,CANVAS,3)
    m.save("walltent",142 if low else 392)


OUT.mkdir(parents=True, exist_ok=True)
for low in (False,True):
    ridge_tent(low)
    wall_tent(low)
