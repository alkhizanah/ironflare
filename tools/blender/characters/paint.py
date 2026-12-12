import bpy


def node(nt, kind, **kw):
    n = nt.nodes.new(kind)

    for key, v in kw.items():
        setattr(n, key, v)

    return n


def math_node(nt, op, a, b=None, **kw):
    n = node(nt, "ShaderNodeMath", operation=op, **kw)

    for i, v in enumerate((a, b)):
        if v is None:
            continue

        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])

    return n.outputs[0]


def noise(nt, vec, scale, detail=2.0):
    n = node(nt, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    nt.links.new(vec, n.inputs["Vector"])

    return math_node(nt, "SUBTRACT", n.outputs["Fac"], 0.5)


def wave(nt, vec, direction, scale):
    n = node(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction=direction)
    n.inputs["Scale"].default_value = scale
    n.inputs["Distortion"].default_value = 0.0
    nt.links.new(vec, n.inputs["Vector"])

    return n.outputs["Fac"]


def painted(attr_name):
    mat = bpy.data.materials.new("painted_" + attr_name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.82
    vc = node(nt, "ShaderNodeVertexColor", layer_name=attr_name)
    uv = node(nt, "ShaderNodeUVMap", uv_map="UV").outputs["UV"]
    gam = node(nt, "ShaderNodeGamma")
    gam.inputs[1].default_value = 2.2
    nt.links.new(vc.outputs["Color"], gam.inputs[0])
    layer = math_node(nt, "MULTIPLY", vc.outputs["Alpha"], 32.0)
    lit = math_node(nt, "LESS_THAN", layer, 31.5)

    def mask(i):
        n = node(nt, "ShaderNodeMath", operation="COMPARE")
        nt.links.new(layer, n.inputs[0])
        n.inputs[1].default_value = i
        n.inputs[2].default_value = 0.5

        return n.outputs[0]

    mottle = noise(nt, uv, 2.5, 3.0)
    grain = noise(nt, uv, 45.0, 2.0)
    weave = math_node(nt, "SUBTRACT", math_node(nt, "MULTIPLY", wave(nt, uv, "X", 55.0), wave(nt, uv, "Y", 55.0)), 0.25)
    crease = noise(nt, uv, 7.0, 4.0)
    chip_n = node(nt, "ShaderNodeTexNoise")
    chip_n.inputs["Scale"].default_value = 14.0
    chip_n.inputs["Detail"].default_value = 5.0
    nt.links.new(uv, chip_n.inputs["Vector"])
    chips = math_node(nt, "GREATER_THAN", chip_n.outputs["Fac"], 0.66)
    terms = [
        math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", mottle, 0.32), lit),
        math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", grain, 0.16), lit),
        math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", weave, 0.3), mask(7)),
        math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", crease, 0.3), mask(23)),
        math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", chips, 0.2), mask(15)),
        math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", crease, 0.22), mask(3)),
    ]
    total = terms[0]

    for t in terms[1:]:
        total = math_node(nt, "ADD", total, t)

    mult = math_node(nt, "ADD", total, 1.0)
    sc = node(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(gam.outputs[0], sc.inputs[0])
    nt.links.new(mult, sc.inputs["Scale"])
    nt.links.new(sc.outputs[0], bsdf.inputs["Base Color"])

    return mat
