import bpy

import realkit as rk


class NB:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.bsdf = self.nt.nodes["Principled BSDF"]
        self.bsdf.inputs["Roughness"].default_value = 0.9
        tc = self.nt.nodes.new("ShaderNodeTexCoord")
        self.obj = tc.outputs["Object"]
        geo = self.nt.nodes.new("ShaderNodeNewGeometry")
        self.normal = geo.outputs["Normal"]
        self.point = geo.outputs["Pointiness"]
        self.pos = geo.outputs["Position"]

    def node(self, kind, **kw):
        n = self.nt.nodes.new(kind)

        for k, v in kw.items():
            setattr(n, k, v)

        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)

        for i, v in enumerate((a, b)):
            if v is None:
                continue

            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])

        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.5, vec=None, dims="3D", w=0.0):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dims)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        self.link(vec or self.obj, n.inputs["Vector"])

        return n.outputs["Fac"]

    def voronoi(self, scale, vec=None, feature="F1"):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        n.inputs["Scale"].default_value = scale
        self.link(vec or self.obj, n.inputs["Vector"])

        return n.outputs["Distance"]

    def wave(self, scale, axis="X", kind="BANDS", distort=0.0, vec=None, profile="SIN"):
        n = self.node("ShaderNodeTexWave", wave_type=kind, bands_direction=axis, wave_profile=profile)
        n.inputs["Scale"].default_value = scale
        n.inputs["Distortion"].default_value = distort
        self.link(vec or self.obj, n.inputs["Vector"])

        return n.outputs["Fac"]

    def scale_vec(self, sx, sy, sz, vec=None):
        n = self.node("ShaderNodeVectorMath", operation="MULTIPLY")
        self.link(vec or self.obj, n.inputs[0])
        n.inputs[1].default_value = (sx, sy, sz)

        return n.outputs[0]

    def sep(self, vec=None):
        n = self.node("ShaderNodeSeparateXYZ")
        self.link(vec or self.pos, n.inputs[0])

        return n.outputs

    def ramp(self, fac, a, b, lo=0.0, hi=1.0):
        n = self.node("ShaderNodeMapRange", clamp=True)
        self.link(fac, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = a
        n.inputs["To Max"].default_value = b

        return n.outputs["Result"]

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX", clamp_factor=True)

        if isinstance(fac, (int, float)):
            n.inputs["Factor"].default_value = fac
        else:
            self.link(fac, n.inputs["Factor"])

        for slot, v in ((6, a), (7, b)):
            if isinstance(v, tuple):
                n.inputs[slot].default_value = (*v, 1.0)
            else:
                self.link(v, n.inputs[slot])

        return n.outputs[2]

    def mul(self, col, fac):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY", clamp_factor=False)
        n.inputs["Factor"].default_value = 1.0
        self.link(col, n.inputs[6])
        c = self.node("ShaderNodeCombineColor")

        for i in range(3):
            if isinstance(fac, (int, float)):
                c.inputs[i].default_value = fac
            else:
                self.link(fac, c.inputs[i])

        self.link(c.outputs[0], n.inputs[7])

        return n.outputs[2]

    def out(self, col):
        self.link(col, self.bsdf.inputs["Base Color"])

        return self.mat


def col(h):
    return rk.rgb(h)


def shade(nb, base, mottle=0.12, grain=0.07, grain_scale=320.0, mottle_scale=3.5):
    m = nb.ramp(nb.noise(mottle_scale, 4.0, 0.55), 1 - mottle, 1 + mottle, 0.3, 0.7)
    gr = nb.ramp(nb.noise(grain_scale, 2.0, 0.6), 1 - grain, 1 + grain, 0.3, 0.7)
    c = nb.mix(0.0, base, base)
    c = nb.mul(c, m)

    return nb.mul(c, gr)


def edge_wear(nb, c, tint, amount=0.5, lo=0.52, hi=0.62):
    e = nb.ramp(nb.point, 0.0, 1.0, lo, hi)
    n = nb.ramp(nb.noise(18.0, 3.0), 0.3, 1.0, 0.35, 0.65)
    f = nb.math("MULTIPLY", nb.math("MULTIPLY", e, n), amount)

    return nb.mix(f, c, tint)


def dust_low(nb, c, tint, z0, z1, amount):
    z = nb.sep()[2]
    f = nb.ramp(z, amount, 0.0, z0, z1)
    n = nb.ramp(nb.noise(6.0, 4.0), 0.4, 1.2, 0.3, 0.7)

    return nb.mix(nb.math("MULTIPLY", f, n), c, tint)


def uniform(name="uniform", base_hex="#2a2e36", wear_hex="#4a505a", dust_hex="#5b5447"):
    nb = NB(name)
    base = col(base_hex)
    c = shade(nb, base, 0.13, 0.06)
    rs = nb.math("MAXIMUM", nb.wave(95.0, "X", profile="SAW"), nb.wave(95.0, "Z", profile="SAW"))
    rip = nb.ramp(rs, 1.0, 1.1, 0.93, 1.0)
    c = nb.mul(c, rip)
    c = edge_wear(nb, c, col(wear_hex), 0.55, 0.5, 0.58)
    crease = nb.ramp(nb.point, 0.82, 1.0, 0.38, 0.5)
    c = nb.mul(c, crease)
    c = dust_low(nb, c, col(dust_hex), 0.06, 0.5, 0.42)

    return nb.out(c)


def nylon(name="nylon", base_hex="#282a2e", wear_hex="#4b4d50"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.11, 0.09, 420.0)
    weave = nb.ramp(nb.math("MULTIPLY", nb.wave(120.0, "X"), nb.wave(120.0, "Z")), 0.96, 1.05)
    c = nb.mul(c, weave)
    c = edge_wear(nb, c, col(wear_hex), 0.7, 0.51, 0.6)
    scuff = nb.ramp(nb.noise(9.0, 6.0, 0.7), 0.0, 0.25, 0.62, 0.72)
    c = nb.mix(scuff, c, col("#55524b"))
    c = dust_low(nb, c, col("#5b5447"), 0.85, 1.1, 0.18)

    return nb.out(c)


def webbing(name="webbing", base_hex="#2f3135", wear_hex="#505255"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.08, 300.0)
    tw = nb.ramp(nb.wave(150.0, "X", distort=0.4), 0.9, 1.1)
    c = nb.mul(c, tw)
    c = edge_wear(nb, c, col(wear_hex), 0.6, 0.5, 0.58)

    return nb.out(c)


def flat_noise(name, h, mot=0.1, gr=0.08, gs=500.0):
    nb = NB(name)

    return nb.out(shade(nb, col(h), mot, gr, gs))


def velcro():
    nb = NB("velcro")
    c = shade(nb, col("#2b2c2f"), 0.1, 0.25, 900.0)

    return nb.out(c)


def patch(name="patch", base_hex="#565a5f"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.1, 700.0)
    c = edge_wear(nb, c, col("#6c7075"), 0.5)

    return nb.out(c)


def polymer(name="polymer", base_hex="#232528"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.05, 600.0)
    c = edge_wear(nb, c, col("#4d5054"), 0.8, 0.51, 0.58)

    return nb.out(c)


def hardplastic(name="hardplastic", base_hex="#303338"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.1, 0.05, 500.0)
    scr = nb.ramp(nb.noise(14.0, 2.0, 0.5, nb.scale_vec(1.0, 1.0, 22.0)), 0.0, 0.5, 0.68, 0.74)
    c = nb.mix(scr, c, col("#5d6066"))
    c = edge_wear(nb, c, col("#585b60"), 0.75, 0.51, 0.58)

    return nb.out(c)


def helmet(name="helmet", base_hex="#25282d"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.1, 0.06, 800.0)
    chips = nb.ramp(nb.noise(22.0, 5.0, 0.7), 0.0, 1.0, 0.66, 0.7)
    e = nb.ramp(nb.point, 0.3, 1.0, 0.5, 0.56)
    c = nb.mix(nb.math("MULTIPLY", chips, e), c, col("#4f5258"))
    scr = nb.ramp(nb.noise(10.0, 2.0, 0.5, nb.scale_vec(1.0, 30.0, 1.0)), 0.0, 0.4, 0.7, 0.75)
    c = nb.mix(scr, c, col("#44474c"))

    return nb.out(c)


def visor():
    nb = NB("visor")
    z = nb.sep()[2]
    sky = nb.ramp(z, 0.0, 1.0, 1.63, 1.75)
    c = nb.mix(sky, col("#151b22"), col("#4f5d6b"))
    sx = nb.sep()[0]
    band = nb.math("ADD", sx, nb.math("MULTIPLY", z, 0.6))
    streak = nb.ramp(nb.math("SINE", nb.math("MULTIPLY", band, 14.0)), 0.0, 0.12, 0.55, 1.0)
    c = nb.mix(streak, c, col("#7a8794"))
    low = nb.ramp(z, 0.25, 0.0, 1.555, 1.6)
    c = nb.mix(low, c, col("#262a2d"))
    sm = nb.ramp(nb.noise(30.0, 3.0), 0.96, 1.04, 0.3, 0.7)
    c = nb.mul(c, sm)
    hz = nb.ramp(nb.noise(5.0, 3.0), 0.0, 0.18, 0.55, 0.75)
    c = nb.mix(hz, c, col("#3a4148"))

    return nb.out(c)


def knit(name="knit", base_hex="#1f2124"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.1, 600.0)
    rib = nb.ramp(nb.wave(150.0, "X"), 0.9, 1.08)
    c = nb.mul(c, rib)

    return nb.out(c)


def glove(name="glove", base_hex="#1f2022", palm_hex="#3a3835"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.08, 0.08, 500.0)
    nz = nb.sep(nb.normal)[2]
    palm = nb.ramp(nz, 1.0, 0.0, -0.75, -0.3)
    suede = shade(nb, col(palm_hex), 0.12, 0.12, 700.0)
    c = nb.mix(palm, c, suede)
    c = edge_wear(nb, c, col("#45474a"), 0.5, 0.51, 0.6)

    return nb.out(c)


def leather(name="leather", base_hex="#1c1b1b"):
    nb = NB(name)
    c = shade(nb, col(base_hex), 0.1, 0.06, 300.0)
    cr = nb.ramp(nb.noise(40.0, 6.0, 0.7), 0.85, 1.12, 0.35, 0.65)
    c = nb.mul(c, cr)
    y = nb.sep()[1]
    toe = nb.ramp(y, 0.0, 1.0, -0.14, -0.2)
    sc = nb.ramp(nb.noise(25.0, 4.0), 0.0, 0.6, 0.45, 0.7)
    c = nb.mix(nb.math("MULTIPLY", toe, sc), c, col("#3d3934"))
    c = edge_wear(nb, c, col("#45403a"), 0.5)
    c = dust_low(nb, c, col("#4d473f"), 0.03, 0.1, 0.3)

    return nb.out(c)


def sole():
    nb = NB("sole")
    c = shade(nb, col("#18181a"), 0.08, 0.1, 400.0)
    c = dust_low(nb, c, col("#5f5749"), 0.0, 0.035, 0.6)

    return nb.out(c)


def metal():
    nb = NB("metal")
    c = shade(nb, col("#474a4f"), 0.1, 0.08, 600.0)
    c = edge_wear(nb, c, col("#8a8d91"), 0.8, 0.51, 0.58)

    return nb.out(c)


ROLES = {
    "uniform": uniform,
    "nylon": nylon,
    "webbing": webbing,
    "thread": lambda: flat_noise("thread", "#45474b", 0.06, 0.12, 900.0),
    "velcro": velcro,
    "patch": patch,
    "polymer": polymer,
    "hardplastic": hardplastic,
    "helmet": helmet,
    "visor": visor,
    "rubber": lambda: flat_noise("rubber", "#1c1d1f", 0.08, 0.06, 500.0),
    "plastic": lambda: nylon("plastic", "#2a2c30", "#53565a"),
    "metal": metal,
    "knit": knit,
    "glove": glove,
    "leather": leather,
    "sole": sole,
    "lace": lambda: flat_noise("lace", "#2b2b2d", 0.1, 0.1, 900.0),
}


def materials(over=None):
    roles = dict(ROLES)
    roles.update(over or {})

    return {k: f() for k, f in roles.items()}
