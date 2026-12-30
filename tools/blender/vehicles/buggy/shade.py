import math

import bpy

import kit

DUST = (0.56, 0.45, 0.31)
STEEL = (0.52, 0.52, 0.53)

SPEC = {
    "frame": dict(weld=True, color=(0.03, 0.03, 0.035), rough=0.42, dust=0.75, wear=0.5, wearc=(0.35, 0.34, 0.33)),
    "paint": dict(color=(0.02, 0.36, 0.40), rough=0.13, dust=0.62, wear=0.55, wearc=(0.62, 0.62, 0.6)),
    "paint2": dict(color=(0.82, 0.80, 0.74), rough=0.14, dust=0.62, wear=0.45, wearc=(0.3, 0.3, 0.3)),
    "stripe": dict(color=(0.03, 0.035, 0.04), rough=0.14, dust=0.6, wear=0.4, wearc=(0.6, 0.6, 0.6)),
    "steel": dict(color=(0.42, 0.42, 0.43), rough=0.38, metal=1, dust=0.55, wear=0.3, wearc=(0.7, 0.7, 0.7)),
    "zinc": dict(color=(0.62, 0.61, 0.57), rough=0.32, metal=1, dust=0.35, wear=0.2, wearc=(0.8, 0.8, 0.8)),
    "alu": dict(color=(0.66, 0.67, 0.68), rough=0.34, metal=1, dust=0.55, wear=0.2, wearc=(0.85, 0.85, 0.85), bump="brush"),
    "cast": dict(color=(0.36, 0.36, 0.36), rough=0.58, metal=1, dust=0.7, wear=0.25, wearc=(0.6, 0.6, 0.6), bump="cast"),
    "dark": dict(color=(0.045, 0.045, 0.05), rough=0.6, dust=0.7, wear=0.2, wearc=(0.3, 0.3, 0.3), bump="cast"),
    "pipe": dict(color=(0.58, 0.45, 0.32), rough=0.3, metal=1, dust=0.3, wear=0.1, wearc=(0.8, 0.7, 0.6), heat=True),
    "chrome": dict(color=(0.82, 0.83, 0.85), rough=0.1, metal=1, dust=0.15, wear=0),
    "anod": dict(color=(0.75, 0.12, 0.03), rough=0.3, metal=1, dust=0.35, wear=0.25, wearc=(0.8, 0.8, 0.8)),
    "spring": dict(color=(0.95, 0.30, 0.03), rough=0.34, dust=0.4, wear=0.35, wearc=(0.4, 0.4, 0.4)),
    "rubber": dict(color=(0.032, 0.032, 0.034), rough=0.85, dust=0.6, wear=0),
    "tyre": dict(color=(0.036, 0.035, 0.035), rough=0.88, dust=0.5, wear=0, wheel=True, bump="rubber"),
    "rim": dict(color=(0.60, 0.61, 0.62), rough=0.32, metal=1, dust=0.55, wear=0.35, wearc=(0.8, 0.8, 0.8), wheel=True),
    "rim2": dict(color=(0.03, 0.03, 0.033), rough=0.38, dust=0.6, wear=0.45, wearc=(0.6, 0.6, 0.6), wheel=True),
    "rimc": dict(color=(0.95, 0.30, 0.03), rough=0.28, dust=0.5, wear=0.4, wearc=(0.7, 0.7, 0.7), wheel=True),
    "bolt": dict(color=(0.7, 0.69, 0.64), rough=0.3, metal=1, dust=0.35, wear=0, wheel=True),
    "seat": dict(color=(0.05, 0.05, 0.055), rough=0.82, dust=0.5, wear=0, bump="weave"),
    "seat2": dict(color=(0.02, 0.27, 0.30), rough=0.8, dust=0.45, wear=0, bump="weave"),
    "belt": dict(color=(0.62, 0.09, 0.04), rough=0.78, dust=0.4, wear=0, bump="weave"),
    "canvas": dict(color=(0.26, 0.24, 0.15), rough=0.9, dust=0.5, wear=0, bump="weave"),
    "grip": dict(color=(0.03, 0.03, 0.032), rough=0.72, dust=0.25, wear=0, bump="weave"),
    "mesh": dict(color=(0.05, 0.05, 0.055), rough=0.5, metal=0, dust=0.6, wear=0.4, wearc=(0.5, 0.5, 0.5), bump="perf"),
    "plate": dict(color=(0.50, 0.51, 0.52), rough=0.42, metal=1, dust=0.75, wear=0.3, wearc=(0.8, 0.8, 0.8), bump="tread"),
    "lens": dict(color=(0.85, 0.88, 0.9), rough=0.12, dust=0.12, wear=0, bump="lens"),
    "amber": dict(color=(0.95, 0.55, 0.08), rough=0.12, dust=0.12, wear=0, bump="lens"),
    "red": dict(color=(0.75, 0.012, 0.01), rough=0.14, dust=0.08, wear=0, bump="lens"),
    "whip": dict(color=(0.10, 0.85, 0.80), rough=0.3, dust=0, wear=0),
    "wood": dict(color=(0.3, 0.2, 0.1), rough=0.7, dust=0.4, wear=0.2, wearc=(0.4, 0.3, 0.2)),
    "missile": dict(color=(0.30, 0.31, 0.22), rough=0.42, dust=0.45, wear=0.4, wearc=(0.5, 0.5, 0.5)),
    "tip": dict(color=(0.55, 0.10, 0.03), rough=0.38, dust=0.35, wear=0.3, wearc=(0.5, 0.5, 0.5)),
    "can": dict(color=(0.24, 0.26, 0.14), rough=0.5, dust=0.6, wear=0.6, wearc=(0.35, 0.2, 0.12)),
    "rope": dict(color=(0.55, 0.50, 0.40), rough=0.9, dust=0.5, wear=0, bump="weave"),
}


class Tree:
    def __init__(self, m):
        self.t = m.node_tree
        self.t.nodes.clear()

    def n(self, kind, **inputs):
        props = {k[1:]: inputs.pop(k) for k in list(inputs) if k.startswith("_")}
        node = self.t.nodes.new(kind)

        for k, v in props.items():
            setattr(node, k, v)

        for k, v in inputs.items():
            socket = node.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else node.inputs[k.replace("_", " ")]

            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, socket)
            else:
                socket.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 and socket.type == "RGBA" else v

        return node

    def m(self, op, a, b=0.0, c=0.0, clamp=False):
        return self.n("ShaderNodeMath", _operation=op, _use_clamp=clamp, i0=a, i1=b, i2=c).outputs[0]

    def mix(self, k, a, b):
        node = self.t.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"

        for socket, v in ((node.inputs[0], k), (node.inputs[6], a), (node.inputs[7], b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, socket)
            else:
                socket.default_value = (*v, 1) if isinstance(v, tuple) else v

        return node.outputs[2]

    def lerp(self, k, a, b):
        return self.m("ADD", self.m("MULTIPLY", a, self.m("SUBTRACT", 1.0, k)), self.m("MULTIPLY", b, k))

    def ramp(self, x, lo, hi):
        return self.n("ShaderNodeMapRange", _clamp=True, _interpolation_type="SMOOTHSTEP", i0=x, i1=lo, i2=hi, i3=0.0, i4=1.0).outputs[0]


def build(name, spec, image, dirt, ground=0.3):
    m = kit.mat(name)
    t = Tree(m)
    s = dict(metal=0, dust=0.5, wear=0.2, wearc=STEEL, wheel=False, bump=None, heat=False, weld=False, soil=((0.115, 0.078, 0.047), (0.27, 0.195, 0.125)), caked=None) | spec
    geo = t.n("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    sep = t.n("ShaderNodeSeparateXYZ", i0=geo.outputs["Normal"])
    at = t.n("ShaderNodeSeparateXYZ", i0=pos)
    up = sep.outputs[2]
    wide = t.n("ShaderNodeAmbientOcclusion", _samples=16, Distance=0.45).outputs[1]
    cav = t.n("ShaderNodeAmbientOcclusion", _samples=16, Distance=0.05).outputs[1]
    big = t.n("ShaderNodeTexNoise", Vector=pos, Scale=5.0, Detail=5.0, Roughness=0.62).outputs[0]
    fine = t.n("ShaderNodeTexNoise", Vector=pos, Scale=70.0, Detail=4.0, Roughness=0.7).outputs[0]
    streak = t.n("ShaderNodeTexNoise", Vector=t.n("ShaderNodeMapping", Vector=pos, Scale=(38, 38, 4)).outputs[0], Scale=1.0, Detail=3.0).outputs[0]
    soft = t.n("ShaderNodeBevel", _samples=8, Radius=0.012).outputs[0]
    edge = t.m("SUBTRACT", 1.0, t.n("ShaderNodeVectorMath", _operation="DOT_PRODUCT", i0=soft, i1=geo.outputs["Normal"]).outputs[1])
    convex = t.m("MULTIPLY", t.ramp(edge, 0.015, 0.12), t.ramp(cav, 0.55, 0.9))
    chips = t.ramp(t.m("ADD", t.m("MULTIPLY", convex, 0.62), t.m("MULTIPLY", fine, 0.75)), 0.78, 0.86)
    specks = t.ramp(t.m("ADD", fine, t.m("MULTIPLY", big, 0.35)), 0.86, 0.9)
    worn = t.m("MULTIPLY", t.m("MAXIMUM", chips, t.m("MULTIPLY", specks, 0.7)), min(1, s["wear"] * 1.7), clamp=True)

    if s["wheel"]:
        lay = t.m("MULTIPLY_ADD", big, 0.9, -0.2)
    else:
        lay = t.m("ADD", t.m("MULTIPLY", t.ramp(up, -0.1, 1.0), t.m("MULTIPLY_ADD", big, 1.3, -0.22)), t.m("MULTIPLY", t.ramp(at.outputs[2], 0.95, 0.25), t.m("MULTIPLY_ADD", streak, 0.75, 0.05)))

    crevice = t.m("MULTIPLY", t.ramp(cav, 0.9, 0.35), 0.75)
    joint = t.m("MULTIPLY", t.ramp(t.n("ShaderNodeAmbientOcclusion", _samples=16, _only_local=True, Distance=0.034).outputs[1], 0.86, 0.60), 1.0 if s["weld"] else 0.0)
    spat = t.n("ShaderNodeTexNoise", Vector=pos, Scale=15.0, Detail=8.0, Roughness=0.68).outputs[0]
    low = t.ramp(at.outputs[2], ground + 0.62, ground - 0.05)
    mud = t.m("MULTIPLY", t.ramp(t.m("ADD", t.m("MULTIPLY", low, 0.40), t.m("ADD", t.m("MULTIPLY", spat, 0.62), t.m("MULTIPLY", big, 0.22))), 0.64, 0.84), 0.0 if s["wheel"] else min(1.0, s["caked"] or s["dust"] * 1.5), clamp=True)
    grain = t.m("MULTIPLY_ADD", fine, 0.7, 0.62)
    dust = t.m("MULTIPLY", t.m("MULTIPLY", t.m("ADD", lay, crevice), grain), s["dust"] * dirt, clamp=True)
    tone = t.m("MULTIPLY_ADD", big, 0.34, 0.83)
    base = t.n("ShaderNodeVectorMath", _operation="SCALE", i0=s["color"], i3=tone).outputs[0]

    if s.get("camo"):
        patch = t.ramp(t.n("ShaderNodeTexNoise", Vector=pos, Scale=2.3, Detail=2.0, Roughness=0.5).outputs[0], 0.50, 0.53)
        other = t.ramp(t.n("ShaderNodeTexNoise", Vector=t.n("ShaderNodeMapping", Vector=pos, Location=(7, 3, 5)).outputs[0], Scale=2.6, Detail=2.0, Roughness=0.5).outputs[0], 0.56, 0.59)
        base = t.mix(other, t.mix(patch, base, t.n("ShaderNodeVectorMath", _operation="SCALE", i0=s["camo"][0], i3=tone).outputs[0]), t.n("ShaderNodeVectorMath", _operation="SCALE", i0=s["camo"][1], i3=tone).outputs[0])

    if s["heat"]:
        base = t.mix(t.ramp(big, 0.42, 0.62), (0.62, 0.52, 0.40), t.mix(t.ramp(streak, 0.4, 0.6), (0.26, 0.24, 0.42), (0.50, 0.30, 0.17)))

    color = t.mix(worn, base, s["wearc"])
    earth = t.mix(t.ramp(big, 0.3, 0.7), tuple(c * 0.82 for c in DUST), tuple(min(1, c * 1.1) for c in DUST))
    bead = t.n("ShaderNodeTexNoise", Vector=pos, Scale=190.0, Detail=1.0).outputs[0]
    color = t.mix(t.m("MULTIPLY", joint, 0.62), color, t.mix(t.ramp(bead, 0.4, 0.6), (0.20, 0.17, 0.16), (0.46, 0.42, 0.39)))
    color = t.mix(dust, color, earth)
    color = t.mix(t.m("MULTIPLY", mud, 0.88), color, t.mix(t.ramp(spat, 0.35, 0.7), *s["soil"]))
    shade = t.m("MULTIPLY_ADD", t.ramp(cav, 0.15, 0.95), 0.42, 0.58)
    color = t.n("ShaderNodeVectorMath", _operation="SCALE", i0=color, i3=shade).outputs[0]
    scratch = t.m("MULTIPLY", t.m("SUBTRACT", fine, 0.5), 0.16)
    rough = t.lerp(dust, t.lerp(worn, t.m("ADD", s["rough"], t.m("MULTIPLY", scratch, 0.35 if s["rough"] < 0.16 else 1)), 0.38), 0.93)
    rough = t.lerp(mud, rough, 0.9)
    metal = t.m("MULTIPLY", t.lerp(worn, float(s["metal"]), 1.0 if s["wear"] and s["wearc"][0] > 0.28 else 0.0), t.m("MULTIPLY", t.m("SUBTRACT", 1.0, dust), t.m("SUBTRACT", 1.0, mud)))
    pack = t.n("ShaderNodeCombineColor", i0=rough, i1=metal, i2=wide)
    height = t.m("MULTIPLY", fine, 0.12)
    depth = 0.0012

    if s["bump"] == "weave":
        a = t.n("ShaderNodeTexWave", Vector=pos, Scale=95.0, _bands_direction="X").outputs[1]
        b = t.n("ShaderNodeTexWave", Vector=pos, Scale=95.0, _bands_direction="Z").outputs[1]
        c = t.n("ShaderNodeTexWave", Vector=pos, Scale=95.0, _bands_direction="Y").outputs[1]
        height = t.m("ADD", t.m("MULTIPLY", t.m("MULTIPLY", a, b), 0.6), t.m("MULTIPLY", c, 0.4))
        depth = 0.0022
    elif s["bump"] == "tread":
        height = t.ramp(t.n("ShaderNodeTexVoronoi", Vector=pos, Scale=34.0, _distance="MANHATTAN").outputs[0], 0.62, 0.3)
        depth = 0.004
    elif s["bump"] == "perf":
        height = t.ramp(t.n("ShaderNodeTexVoronoi", Vector=pos, Scale=48.0, Randomness=0.0).outputs[0], 0.26, 0.36)
        color = t.n("ShaderNodeVectorMath", _operation="SCALE", i0=color, i3=t.m("MULTIPLY_ADD", height, 0.85, 0.15)).outputs[0]
        depth = 0.006
    elif s["bump"] == "cast":
        height = t.n("ShaderNodeTexNoise", Vector=pos, Scale=220.0, Detail=2.0).outputs[0]
        depth = 0.0018
    elif s["bump"] == "lens":
        height = t.n("ShaderNodeTexWave", Vector=pos, Scale=36.0, _bands_direction="X").outputs[1]
        depth = 0.003
    elif s["bump"] == "rubber":
        height = t.n("ShaderNodeTexNoise", Vector=pos, Scale=160.0, Detail=3.0).outputs[0]
        depth = 0.002

        obj = t.n("ShaderNodeSeparateXYZ", i0=t.n("ShaderNodeTexCoord").outputs["Object"])
        turn = t.m("ARCTAN2", obj.outputs[1], obj.outputs[2])
        far = t.m("SQRT", t.m("ADD", t.m("MULTIPLY", obj.outputs[1], obj.outputs[1]), t.m("MULTIPLY", obj.outputs[2], obj.outputs[2])))
        flank = t.ramp(t.m("ABSOLUTE", sep.outputs[0]), 0.35, 0.75)
        ribs = t.m("MULTIPLY", t.ramp(t.m("SINE", t.m("MULTIPLY", turn, 64.0)), 0.0, 0.5), t.ramp(t.m("SINE", t.m("MULTIPLY", far, 78.0)), -0.1, 0.2))
        height = t.m("ADD", t.m("MULTIPLY", height, 0.5), t.m("MULTIPLY", flank, ribs))
        depth = 0.0035

    height = t.m("SUBTRACT", t.m("ADD", height, t.m("MULTIPLY", dust, 0.35)), t.m("MULTIPLY", worn, 0.25))
    height = t.m("ADD", height, t.m("ADD", t.m("MULTIPLY", mud, t.m("ADD", spat, 0.6)), t.m("MULTIPLY", joint, t.m("MULTIPLY_ADD", bead, 1.6, 0.4))))
    bump = t.n("ShaderNodeBump", Strength=0.75, Distance=depth, Height=height, Normal=t.n("ShaderNodeBevel", _samples=8, Radius=0.004).outputs[0])
    emit = t.n("ShaderNodeEmission", Color=color)
    bsdf = t.n("ShaderNodeBsdfPrincipled", Base_Color=color, Roughness=rough, Metallic=metal, Normal=bump.outputs[0])
    out = t.n("ShaderNodeOutputMaterial", Surface=bsdf.outputs[0])
    tex = t.n("ShaderNodeTexImage", _image=image)
    t.t.nodes.active = tex
    tex.select = True

    return dict(tree=t.t, color=color, pack=pack.outputs[0], emit=emit, bsdf=bsdf, out=out, tex=tex)


def route(nodes, kind, image):
    for n in nodes.values():
        links = n["tree"].links
        n["tex"].image = image
        n["tree"].nodes.active = n["tex"]

        if kind == "beauty":
            links.new(n["bsdf"].outputs[0], n["out"].inputs[0])
        elif kind == "normal":
            links.new(n["bsdf"].outputs[0], n["out"].inputs[0])
        else:
            links.new(n[kind], n["emit"].inputs[0])
            links.new(n["emit"].outputs[0], n["out"].inputs[0])
