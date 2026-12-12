import math
import os

import bmesh
import bpy
import numpy as np

GLASS, LIGHT, RUBBER, TRIM, INSIDE = 1, 2, 3, 4, 5
INSIDE_KEYS = ("interior", "seat", "Banco", "Painel", "console", "steering", "armrest", "Interior", "CPIT", "internal")


def lin(c):
    c = np.asarray(c, np.float32)

    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)

    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def match(matname, keys):
    return any(k == matname or k in matname for k in keys)


def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 1274126177 + seed * 912367) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)

    return (h & 0xFFFF).astype(np.float32) / 65535.0


def vnoise(p, seed):
    i = np.floor(p).astype(np.int64)
    f = p - i
    u = f * f * (3 - 2 * f)
    out = 0

    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (u[..., 0] if dx else 1 - u[..., 0]) * (u[..., 1] if dy else 1 - u[..., 1]) * (u[..., 2] if dz else 1 - u[..., 2])
                out = out + w * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)

    return out


def fbm(p, freq, octaves=3, seed=1, stretch=(1, 1, 1)):
    q = p * np.array(stretch, np.float32) * freq
    total, amp, norm = 0, 1.0, 0

    for o in range(octaves):
        total = total + vnoise(q, seed + o * 31) * amp
        norm += amp
        amp *= 0.5
        q = q * 2.03

    return total / norm


def category(m, cfg):
    n = m.name

    if match(n, cfg.get("glass", [])):
        return GLASS

    if match(n, cfg.get("lights", [])):
        return LIGHT

    if match(n, cfg.get("rubber", [])):
        return RUBBER

    if any(k in n for k in INSIDE_KEYS):
        return INSIDE

    return 0


def clean_image(img):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    rgb = a[..., :3]
    ref = np.median(rgb.reshape(-1, 3), 0)
    d = np.abs(rgb - ref).max(-1)
    m = d > 0.1

    def shift_all(x, op):
        r = x.copy()

        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                r = op(r, np.roll(np.roll(x, dy, 0), dx, 1))

        return r

    k = max(1, w // 512)
    blob = m

    for _ in range(k):
        blob = shift_all(blob, np.logical_and)

    for _ in range(3 * k):
        blob = shift_all(blob, np.logical_or)

    blob &= m | shift_all(m, np.logical_or)
    r = max(5, w // 200)
    pad = np.pad(m.astype(np.float32), r + 1)
    c = pad.cumsum(0).cumsum(1)
    n = 2 * r + 1
    density = (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n])[: h, : w] / (n * n)
    text = m & (density > 0.24)

    for _ in range(2):
        text = shift_all(text, np.logical_or)

    blob |= text & (shift_all(m, np.logical_or) | (density > 0.15))
    grain = np.random.default_rng(7).normal(0, 0.006, rgb.shape).astype(np.float32)
    rgb[blob] = ref + grain[blob]
    a[..., :3] = rgb
    img.pixels.foreach_set(a.ravel())
    img.update()
    print("CLEAN", img.name, int(blob.sum()))


cleaned = set()
dark_uv = [0.5, 0.5]
GLOSS = {}


def source_of(nt, sock):
    if sock.links:
        return sock.links[0].from_socket

    v = sock.default_value

    return float(v) if not hasattr(v, "__len__") else float(sum(v[:3]) / 3)


def prepare_materials(ob, cfg):
    for i, slot in enumerate(ob.material_slots):
        if slot.material is None:
            m = bpy.data.materials.new(f"empty{i}")
            m.use_nodes = True
            slot.material = m

    if not ob.material_slots:
        m = bpy.data.materials.new("empty")
        m.use_nodes = True
        ob.data.materials.append(m)

    orig_uv = ob.data.uv_layers[0].name if ob.data.uv_layers else None

    for m in ob.data.materials:
        if not m.use_nodes:
            m.use_nodes = True

        nt = m.node_tree

        for n in list(nt.nodes):
            if n.type == "BSDF_PRINCIPLED" and m.name not in GLOSS:
                GLOSS[m.name] = {
                    "metal": source_of(nt, n.inputs["Metallic"]),
                    "rough": source_of(nt, n.inputs["Roughness"]),
                    "coat": source_of(nt, n.inputs["Coat Weight"]) if "Coat Weight" in n.inputs else 0.0,
                }

            if n.type == "BSDF_PRINCIPLED":
                for key, val in (("Metallic", 0.0), ("Transmission Weight", 0.0), ("Coat Weight", 0.0), ("Alpha", 1.0)):
                    if key in n.inputs:
                        for l in list(n.inputs[key].links):
                            nt.links.remove(l)

                        n.inputs[key].default_value = val

            if n.type == "TEX_IMAGE" and orig_uv and not n.inputs["Vector"].links:
                uvn = nt.nodes.new("ShaderNodeUVMap")
                uvn.uv_map = orig_uv
                nt.links.new(uvn.outputs["UV"], n.inputs["Vector"])

            if n.type == "TEX_IMAGE" and n.image and match(m.name, cfg.get("clean", [])) and n.image.name not in cleaned:
                links = [l.to_socket.name for l in n.outputs["Color"].links]

                if "Base Color" in links:
                    cleaned.add(n.image.name)
                    clean_image(n.image)

        if not [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]:
            outn = nt.nodes.new("ShaderNodeOutputMaterial")
            bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bs.outputs[0], outn.inputs["Surface"])


def output_of(m):
    outs = [n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL"]

    for n in outs:
        if n.is_active_output:
            return n

    return outs[0]


def degenerate_faces(ob):
    me = ob.data
    uv = me.uv_layers.active.data
    out = []

    for p in me.polygons:
        us = [uv[i].uv for i in p.loop_indices]
        area = 0.5 * abs(sum(us[i].x * us[i - 1].y - us[i - 1].x * us[i].y for i in range(len(us))))

        if area < 1e-9 or p.area < 1e-9:
            out.append(p.index)

    return out


def shrink_islands(ob, cfg, factor):
    me = ob.data
    mats = list(me.materials)
    inside = {i for i, m in enumerate(mats) if m is not None and category(m, cfg) == INSIDE}

    if not inside:
        return

    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv["Atlas"]
    loops = [l for f in bm.faces if f.material_index in inside for l in f.loops]

    if loops:
        c = sum((l[uv].uv for l in loops), loops[0][uv].uv * 0) / len(loops)

        for l in loops:
            l[uv].uv = c + (l[uv].uv - c) * factor

    bm.to_mesh(me)
    bm.free()


def back_faces(bm):
    seen = {}
    backs = []

    for f in bm.faces:
        key = tuple(sorted(tuple(round(c, 4) for c in v.co) for v in f.verts))
        f.normal_update()

        if any(f.normal.dot(n) < 0 for n in seen.get(key, [])):
            backs.append(f)
        else:
            seen.setdefault(key, []).append(f.normal.copy())

    return backs


def weld(ob):
    me = ob.data
    n = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", n)
    attr = me.attributes.new("keepn", "FLOAT_VECTOR", "CORNER")
    attr.data.foreach_set("vector", n)
    before = len(me.vertices)
    bm = bmesh.new()
    bm.from_mesh(me)
    backs = set(back_faces(bm))
    behind = [v for v in bm.verts if v.link_faces and all(f in backs for f in v.link_faces)]
    apart = set(behind)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v not in apart], dist=1e-5)
    bmesh.ops.remove_doubles(bm, verts=[v for v in behind if v.is_valid], dist=1e-5)
    bm.to_mesh(me)
    bm.free()
    attr = me.attributes["keepn"]
    n = np.empty(len(me.loops) * 3, np.float32)
    attr.data.foreach_get("vector", n)
    me.attributes.remove(attr)
    n = n.reshape(-1, 3).astype(np.float64)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    me.normals_split_custom_set(n.tolist())
    print("WELD", ob.name, before, "->", len(me.vertices))


def atlas_uv(ob, margin, cfg=None):
    me = ob.data
    weld(ob)

    if os.environ.get("ATLAS", "smart") == "smart":
        uv = me.uv_layers.new(name="Atlas", do_init=False)
        me.uv_layers.active = uv
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(float(os.environ.get("ATLAS_ANGLE", "66"))), island_margin=margin, area_weight=0.0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")

        if cfg is not None:
            shrink_islands(ob, cfg, 0.35)

        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")

        try:
            bpy.ops.uv.pack_islands(rotate=True, margin=margin, shape_method="CONCAVE")
        except TypeError:
            bpy.ops.uv.pack_islands(rotate=True, margin=margin)

        bpy.ops.object.mode_set(mode="OBJECT")
        print("ATLAS", ob.name, "smart")

        return uv

    keep = bool(me.uv_layers)

    if keep:
        me.uv_layers.active = me.uv_layers[0]

    uv = me.uv_layers.new(name="Atlas", do_init=keep)
    me.uv_layers.active = uv
    bad = set(degenerate_faces(ob)) if keep else set(range(len(me.polygons)))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    if bad:
        for p in me.polygons:
            p.select = p.index in bad

        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=margin, area_weight=0.0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")

    if cfg is not None:
        shrink_islands(ob, cfg, 0.35)

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")

    try:
        bpy.ops.uv.pack_islands(rotate=True, margin=margin, shape_method="CONCAVE")
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=margin)

    bpy.ops.object.mode_set(mode="OBJECT")
    print("ATLAS", ob.name, "kept" if keep else "fresh", "reprojected", len(bad), "of", len(me.polygons))

    return uv


def mark_glass(ob, cfg):
    mats = list(ob.data.materials)
    glassy = [1 if m is not None and category(m, cfg) == GLASS else 0 for m in mats]
    attr = ob.data.attributes.get("glassy") or ob.data.attributes.new("glassy", "INT", "FACE")
    vals = [glassy[p.material_index] if p.material_index < len(glassy) else 0 for p in ob.data.polygons]
    attr.data.foreach_set("value", vals)


def bake_and_paint(scene, ob, cfg, label, size, air, hero):
    prepare_materials(ob, cfg)

    if label == "body":
        mark_glass(ob, cfg)
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    lo, hi = co.min(0), co.max(0)
    span = float((hi - lo).max()) * 1.02
    atlas_uv(ob, 0.002 if size >= 1024 else 0.004, cfg)

    for uvl in ob.data.uv_layers:
        uvl.active_render = uvl.name != "Atlas"

    if len(ob.data.uv_layers) == 1:
        ob.data.uv_layers[0].active_render = True

    world = bpy.data.worlds.get("bakeworld") or bpy.data.worlds.new("bakeworld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (1, 1, 1, 1)
    bg.inputs[1].default_value = 1.0
    world.light_settings.distance = 2.5 if air else (0.25 if label.startswith("wheel") else 0.7)

    mats = list(ob.data.materials)
    surface = {}

    for m in mats:
        o = output_of(m)
        surface[m.name] = o.inputs["Surface"].links[0].from_socket if o.inputs["Surface"].links else None

    targets = {}

    def target(key):
        img = bpy.data.images.new(f"{ob.name}_{key}", size, size, alpha=True, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"

        for m in mats:
            nt = m.node_tree
            node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
            node.name = "bake_target"
            node.image = img
            node.interpolation = "Closest"
            nt.nodes.active = node

        targets[key] = img

        return img

    def emit(builder):
        for i, m in enumerate(mats):
            nt = m.node_tree
            em = nt.nodes.new("ShaderNodeEmission")
            em.name = "bake_emit"
            builder(nt, em, i)
            nt.links.new(em.outputs[0], output_of(m).inputs["Surface"])

    def restore():
        for m in mats:
            nt = m.node_tree

            for n in list(nt.nodes):
                if n.name.startswith("bake_") and n.name != "bake_target":
                    nt.nodes.remove(n)

            src = surface[m.name]
            o = output_of(m)

            for l in list(o.inputs["Surface"].links):
                nt.links.remove(l)

            if src is not None:
                nt.links.new(src, o.inputs["Surface"])

    def run(key, btype, samples, **kw):
        img = target(key)
        scene.cycles.samples = samples
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type=btype, margin=8, margin_type="EXTEND", use_clear=True, **kw)
        px = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(px)
        print("BAKED", ob.name, key, flush=True)

        return px.reshape(size, size, 4)

    base = run("base", "DIFFUSE", 4, pass_filter={"COLOR"})[..., :3]
    ao = run("ao", "AO", 96)[..., 0]

    def id_pass(nt, em, i):
        em.inputs["Color"].default_value = ((i + 1) / 255.0, 0, 0, 1)

    emit(id_pass)
    ids = run("id", "EMIT", 1)
    restore()

    def pos_pass(nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.name = "bake_vm"
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = (1 / span,) * 3
        vm.inputs[2].default_value = tuple(float(-lo[k] / span) for k in range(3))
        nt.links.new(g.outputs["Position"], vm.inputs[0])
        nt.links.new(vm.outputs[0], em.inputs["Color"])

    emit(pos_pass)
    pos = run("pos", "EMIT", 1)[..., :3] * span + lo
    restore()

    def nrm_pass(nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.name = "bake_vm"
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = (0.5,) * 3
        vm.inputs[2].default_value = (0.5,) * 3
        nt.links.new(g.outputs["Normal"], vm.inputs[0])
        nt.links.new(vm.outputs[0], em.inputs["Color"])

    emit(nrm_pass)
    nrm = run("nrm", "EMIT", 1)[..., :3] * 2 - 1
    restore()

    def gloss_pass(nt, em, i):
        g = GLOSS.get(mats[i].name, {})
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        comb.name = "bake_comb"

        for idx, key in enumerate(("metal", "rough", "coat")):
            src = g.get(key, 1.0 if key == "rough" else 0.0)

            if isinstance(src, float):
                comb.inputs[idx].default_value = 1.0 - src if key == "rough" else src
            elif key == "rough":
                inv = nt.nodes.new("ShaderNodeMath")
                inv.name = "bake_inv"
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                nt.links.new(src, inv.inputs[1])
                nt.links.new(inv.outputs[0], comb.inputs[idx])
            else:
                nt.links.new(src, comb.inputs[idx])

        nt.links.new(comb.outputs[0], em.inputs["Color"])

    emit(gloss_pass)
    gloss = np.clip(run("gloss", "EMIT", 1)[..., :3], 0, 1)
    restore()

    radius = 0.08 if air else (0.012 if label.startswith("wheel") else 0.03)

    def edge_pass(nt, em, i):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        g.name = "bake_geo"
        bv = nt.nodes.new("ShaderNodeBevel")
        bv.name = "bake_bevel"
        bv.samples = 12
        bv.inputs["Radius"].default_value = radius
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.name = "bake_dot"
        dot.operation = "DOT_PRODUCT"
        nt.links.new(bv.outputs["Normal"], dot.inputs[0])
        nt.links.new(g.outputs["Normal"], dot.inputs[1])
        nt.links.new(dot.outputs["Value"], em.inputs["Color"])

    emit(edge_pass)
    edge = run("edge", "EMIT", 16)[..., 0]
    restore()

    for m in mats:
        node = m.node_tree.nodes.get("bake_target")

        if node:
            m.node_tree.nodes.remove(node)

    mat_index = np.rint(ids[..., 0] * 255).astype(np.int32) - 1
    cats = np.array([category(m, cfg) for m in mats] + [0], np.int32)
    mask = mat_index >= 0
    mat_index = np.clip(mat_index, 0, len(mats) - 1)
    cat = cats[mat_index]
    rgb = paint(base, cat, mat_index, mats, ao, edge, pos, nrm, mask, cfg, label, air, hero, lo, hi, gloss)

    if label == "body":
        lum = rgb @ np.array([0.3, 0.59, 0.11], np.float32)
        lum = np.where(mask, lum, 9)
        k = int(np.argmin(lum))
        y, x = divmod(k, size)
        dark_uv[:] = [(x + 0.5) / size, (y + 0.5) / size]

    if os.environ.get("DEBUG_ID"):
        rng = np.random.default_rng(5)
        pal = rng.uniform(0.05, 1, (len(mats), 3)).astype(np.float32)
        rgb = lin(pal[mat_index]) * (0.4 + 0.6 * ao[..., None])

        for i, m in enumerate(mats):
            n = int(((mat_index == i) & mask).sum())

            if n:
                print("IDMAP", label, m.name, [int(c * 255) for c in pal[i]], n)

    for img in targets.values():
        bpy.data.images.remove(img)

    out = bpy.data.images.new(f"{cfg.get('name', ob.name)}_{label}_tex", size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = srgb(rgb)
    out.pixels.foreach_set(px.ravel())
    out.file_format = "JPEG"
    out.pack()

    return out


def paint(base, cat, mi, mats, ao, edge, pos, nrm, mask, cfg, label, air, hero, lo, hi, gloss=None):
    col = base.copy()
    names = [m.name for m in mats]
    body_key = cfg.get("body_mat")
    body_ids = [i for i, n in enumerate(names) if body_key and (n == body_key or body_key in n)]
    body_sel = np.isin(mi, body_ids) & mask

    if body_sel.any():
        body = np.median(col[body_sel], 0)
    else:
        body = lin((0.55, 0.55, 0.53))

    if cfg.get("body_color") is not None and body_sel.any() and not label.startswith("wheel"):
        want = lin(cfg["body_color"])
        lum = col[body_sel] @ np.array([0.3, 0.59, 0.11], np.float32)
        ref = max(float(np.median(lum)), 1e-3)
        col[body_sel] = want * np.clip(lum / ref, 0.4, 1.6)[:, None]
        body = want

    rp = cfg.get("repaint")

    if rp and not label.startswith("wheel"):
        srgb_col = srgb(col)
        mx = srgb_col.max(-1)
        mn = srgb_col.min(-1)
        sat = (mx - mn) / np.maximum(mx, 1e-4)
        r, g, b = srgb_col[..., 0], srgb_col[..., 1], srgb_col[..., 2]
        d = np.maximum(mx - mn, 1e-5)
        hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6
        dh = np.abs(((hue - rp["hue"]) + 0.5) % 1 - 0.5)
        k = smooth(rp["width"] * 1.6, rp["width"], dh) * smooth(rp["sat"] * 0.7, rp["sat"], sat) * mask
        lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
        sel = k > 0.5
        ref = max(float(np.median(lum[sel])), 1e-3) if sel.any() else 1.0
        want = lin(rp["color"]) * np.clip(lum / ref, 0.25, 1.8)[..., None]
        col = col + (want - col) * k[..., None]
        print("REPAINT", int(sel.sum()))

    for rule in cfg.get("erase", []):
        lo_box, hi_box, bright = rule[:3]
        grey = rule[3] if len(rule) > 3 else 9.0
        p3 = pos
        inbox = mask & np.all(p3 >= np.array(lo_box), -1) & np.all(p3 <= np.array(hi_box), -1)
        lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
        sat = (col.max(-1) - col.min(-1)) / np.maximum(col.max(-1), 1e-4)
        hot = inbox & (lum > bright) & (sat < grey)
        rest = inbox & ~hot

        if hot.any():
            col[hot] = np.median(col[rest], 0) if rest.any() else col[hot] * 0.2
            print("ERASE", int(hot.sum()))

    for key, val in cfg.get("paint", {}).items():
        ids = [i for i, n in enumerate(names) if n == key or key in n]
        sel = np.isin(mi, ids) & mask

        if not sel.any():
            continue

        col[sel] = body if isinstance(val, str) else lin(val)

    if cfg.get("kind") == "existing":
        lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
        sat = col.max(-1) - col.min(-1)
        bluish = (((lum < 0.08) & (col[..., 2] > col[..., 0] * 1.12)) | ((lum > 0.45) & (col[..., 2] >= col[..., 0]) & (sat < 0.12))) & mask
        cat = np.where(bluish, GLASS, cat)

    if label.startswith("wheel"):
        return wheel(col, cat, ao, edge, pos, nrm, mask, gloss, cfg)

    p = pos.astype(np.float32)
    height = float(hi[2] - lo[2])
    big = fbm(p, 0.55, 3, 11) - 0.5
    w = float(cfg.get("weather", 1.0))
    panel = fbm(p, 0.28, 1, 101) - 0.5
    fine = fbm(p, 7.0, 2, 23) - 0.5
    occ = np.clip(ao, 0, 1)

    if not air:
        occ = np.where(cat == 0, occ + (1 - occ) * 0.6 * smooth(0.3, 0.65, occ), occ)

    e = smooth(0.997, 0.95, edge)
    convex = e * smooth(0.5, 0.82, occ)
    crev = smooth(0.8, 0.35, occ)
    up = np.clip(nrm[..., 2], -1, 1)
    polish = bool(cfg.get("polish"))
    out = col * (1 + 0.11 * w * big + (0 if polish else 0.05 * w) * fine + 0.2 * (w - 1) * panel)[..., None]
    out *= (0.5 + 0.5 * occ ** 1.1)[..., None]
    out *= (1 - 0.22 * crev)[..., None]
    lum = out @ np.array([0.3, 0.59, 0.11], np.float32)
    chip = convex * smooth(0.5, 0.7, fbm(p, 11.0, 2, 41))
    worn = np.where((lum < 0.18)[..., None], out * 0.45 + lin((0.34, 0.33, 0.31)) * 0.55, out * 1.25 + 0.02)
    out = out + (worn - out) * np.clip((chip * 0.45 * w + convex * 0.12 * w) * (0 if polish else 1), 0, 1)[..., None]
    dust = lin((0.47, 0.43, 0.37))

    if air:
        flow = fbm(p, 1.0, 3, 57, stretch=(2.5, 0.12, 2.5)) - 0.5
        out *= (1 + 0.09 * flow)[..., None]

        if cfg.get("panels"):
            across, along = cfg["panels"]
            u = p[..., 0] / across
            v = p[..., 1] / along + 0.37 * np.floor(u)
            tone = _hash(np.floor(u).astype(np.int64), np.floor(v).astype(np.int64), np.zeros(u.shape, np.int64), 7) - 0.5
            du = (u - np.round(u)) * across
            dv = (v - np.round(v)) * along
            seam = np.maximum(smooth(0.045, 0.012, np.abs(du)), smooth(0.045, 0.012, np.abs(dv)))
            lip = np.maximum(smooth(0.04, 0.01, np.abs(du - 0.05)), smooth(0.04, 0.01, np.abs(dv - 0.05)))
            skin = (cat == 0) & mask
            out = np.where(skin[..., None], out * (1 + 0.14 * tone - 0.3 * seam + 0.14 * lip * (1 - seam))[..., None], out)
        under = smooth(0.1, -0.6, up)
        out = out + (dust * 0.55 - out) * (under * 0.18)[..., None]
        hot = smooth(hi[1] - (hi[1] - lo[1]) * 0.12, hi[1], p[..., 1])
        out *= (1 - 0.35 * hot * (0.6 + 0.8 * (fbm(p, 3.0, 2, 77) - 0.5)))[..., None]
    else:
        low = smooth(height * 0.42, 0.04, p[..., 2])
        well = np.zeros_like(low)

        if hero:
            r = hero["wheel"]

            for wx, wz, wy in (hero["front"], hero["rear"]):
                d = np.sqrt((p[..., 1] + wy) ** 2 + (p[..., 2] - wz) ** 2)
                well = np.maximum(well, smooth(r * 2.1, r * 1.05, d))

        mottle = 0.55 + 0.9 * (fbm(p, 1.7, 3, 63) - 0.5)
        grime = np.clip(low * 0.6 + well * 0.55 + smooth(-0.2, -0.8, up) * 0.35, 0, 1) * mottle
        streak = (fbm(p, 1.0, 3, 91, stretch=(6, 6, 0.35)) - 0.5) * smooth(0.6, 0.2, np.abs(up))
        out *= (1 + (0 if polish else 0.1 * w) * streak)[..., None]
        out = out + (dust * (0.75 + 0.5 * fine)[..., None] - out) * (np.clip(grime * (0.75 + 0.25 * w), 0, 1) * min(0.38 * w, 0.62))[..., None]
        top = smooth(0.65, 0.95, up) * smooth(0.45, 0.7, fbm(p, 2.2, 3, 99))
        out = out + (dust * 1.15 - out) * (top * 0.08 * w)[..., None]

    paintish = (cat == 0) & mask
    zmid = lo[2] + height * (0.42 if not air else 0.5)
    k = smooth(-0.12, 0.12, (p[..., 2] - zmid) / max(height, 1e-3))
    side = smooth(0.75, 0.3, np.abs(up))
    horizon = np.exp(-(((p[..., 2] - zmid) / max(height * 0.025, 0.01)) ** 2))
    shoulder = np.exp(-(((p[..., 2] - lo[2] - height * (0.6 if not air else 0.7)) / max(height * 0.03, 0.012)) ** 2))
    coat = 1 + side * (k - 0.5) * 2 * np.where(k > 0.5, 0.07, 0.022)
    sky_tint = lin((0.78, 0.84, 0.95))
    top = smooth(0.35, 0.95, up)
    shiny = np.ones_like(up)
    metal = np.zeros_like(up)

    if gloss is not None:
        metal = gloss[..., 0]
        shiny = np.clip(np.maximum(np.maximum(metal * 0.9, gloss[..., 1] ** 1.5), gloss[..., 2]), 0, 1)

    if not cfg.get("matte"):
        k2 = 0.15 + 1.25 * shiny
        out = np.where(paintish[..., None], out * (1 + (coat - 1) * k2)[..., None], out)
        glow = np.clip((top * 0.2 + side * horizon * 0.28) * k2, 0, 0.5)[..., None]
        out = np.where(paintish[..., None], out * (1 + glow * 0.55) + sky_tint * glow * 0.1, out)
        crease = smooth(0.995, 0.93, edge) * smooth(0.45, 0.8, occ)
        line = (crease * shiny * (0.12 if polish else 0.55))[..., None]
        out = np.where(paintish[..., None], out + (0.05 + out * 0.65) * line, out)
        band = (side * shoulder * np.clip(k2, 0, 1) * smooth(0.45, 0.8, occ) * (0.4 if polish else 0.8))[..., None]
        out = np.where(paintish[..., None], out * (1 + band * 0.5) + sky_tint * band * 0.07, out)
    glass = cat == GLASS
    t = np.clip((p[..., 2] - lo[2] - height * 0.35) / max(height * 0.65, 1e-3), 0, 1)
    sky = smooth(-0.35, 0.85, up) * 0.7 + t * 0.3
    sheen = smooth(0.8, 0.97, np.sin((p[..., 0] * 0.6 + p[..., 1] * 0.45 + p[..., 2] * 1.3) * 3.1) * 0.5 + 0.5)
    g = lin((0.035, 0.04, 0.05)) + lin((0.36, 0.43, 0.52)) * (sky * 0.55 + sheen * 0.22)[..., None]
    g *= (0.6 + 0.4 * occ)[..., None]
    out = np.where(glass[..., None], g, out)
    light = cat == LIGHT
    lit = np.clip(col * 1.7 + 0.06, 0, 1)
    lit *= (0.82 + 0.18 * occ)[..., None]
    out = np.where(light[..., None], lit, out)
    rubber = cat == RUBBER
    rb = lin((0.075, 0.075, 0.08)) * (1 + 0.25 * fine)[..., None] * (0.45 + 0.55 * occ)[..., None]
    out = np.where(rubber[..., None], rb, out)
    inside = cat == INSIDE
    out = np.where(inside[..., None], out * 0.78, out)

    for lo_box, hi_box in cfg.get("slats", []):
        lum = out @ np.array([0.3, 0.59, 0.11], np.float32)
        box = mask & (nrm[..., 1] < -0.2) & (lum < 0.03) & np.all(p >= np.array(lo_box, np.float32), -1) & np.all(p <= np.array(hi_box, np.float32), -1)
        row = p[..., 2] / 0.036
        dash = (p[..., 0] / 0.07 + np.floor(row) * 0.5) % 1
        bar = box & (row % 1 < 0.34) & (dash < 0.78)
        out[bar] = lin((0.24, 0.25, 0.27))

    for lo_box, hi_box, color in cfg.get("scrub", []):
        lo_a, hi_a = np.array(lo_box, np.float32), np.array(hi_box, np.float32)
        mid = (lo_a + hi_a) / 2
        outward = np.array((0, np.sign(mid[1]), 0) if abs(mid[1]) > 1.4 else (np.sign(mid[0]), 0, 0), np.float32)
        facing = nrm @ outward > -0.3
        box = mask & facing & np.all(p >= lo_a, -1) & np.all(p <= hi_a, -1)

        if not box.any():
            continue

        if color is None:
            depth = p @ outward
            front = float(np.percentile(depth[box], 80))
            ring = mask & ~box & (nrm @ outward > 0.35) & (cat == 0) & (np.abs(depth - front) < 0.07) & np.all(p >= lo_a - 0.06, -1) & np.all(p <= hi_a + 0.06, -1)

            axes = [0, 2] if outward[1] != 0 else [1, 2]
            area = mask & np.all(p[..., axes] >= lo_a[axes] - 0.08, -1) & np.all(p[..., axes] <= hi_a[axes] + 0.08, -1) & (np.abs(depth - front) < 0.25)
            cells = np.floor((p[area][:, axes] - (lo_a[axes] - 0.08)) / 0.008).astype(np.int64)
            key = cells[:, 0] * 4096 + cells[:, 1]
            best = np.full(int(key.max()) + 1, -1e9)
            np.maximum.at(best, key, depth[area])
            seen = np.zeros_like(mask)
            seen[area] = depth[area] > best[key] - 0.012
            ring &= seen

            if not ring.any():
                ring = seen & ~box

            lum = out @ np.array([0.3, 0.59, 0.11], np.float32)
            middle = float(np.median(lum[ring]))
            ring &= np.abs(lum - middle) < 0.2 * middle + 0.02
            tone = np.median(out[ring], 0)
            ring &= np.abs(out - tone).sum(-1) < 0.35 * tone.sum() + 0.05
            src_at = p[ring][:, axes]
            src_col = out[ring]
            pick = np.random.default_rng(3).permutation(len(src_at))[:600]
            src_at, src_col = src_at[pick], src_col[pick]
            at = p[box][:, axes]
            fill = np.empty((len(at), 3), np.float32)

            for k in range(0, len(at), 4000):
                d = ((at[k : k + 4000, None, :] - src_at[None, :, :]) ** 2).sum(-1)
                weight = 1.0 / (d + 1e-4) ** 2
                fill[k : k + 4000] = (weight @ src_col) / weight.sum(1, keepdims=True)

            out[box] = fill
        else:
            out[box] = lin(color)

        grown = box

        for _ in range(4):
            near = grown.copy()

            for axis in (0, 1):
                for step in (-1, 1):
                    near |= np.roll(grown, step, axis)

            spill = near & ~grown & ~mask

            if not spill.any():
                break

            for axis in (0, 1):
                for step in (-1, 1):
                    take = spill & np.roll(grown, step, axis)
                    out[take] = np.roll(out, step, axis)[take]

            grown = grown | spill

        print("SCRUB", int(box.sum()))

    return np.clip(out, 0, 1)


def wheel(col, cat, ao, edge, pos, nrm, mask, gloss=None, cfg={}):
    rim_color = cfg.get("rim_color")
    p = pos
    r = np.sqrt(p[..., 1] ** 2 + p[..., 2] ** 2)
    rr = float(np.percentile(r[mask], 99.5)) if mask.any() else 1
    hw = float(np.percentile(np.abs(p[..., 0][mask]), 99)) if mask.any() else 0.1
    lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
    tyre = ((cat == RUBBER) | ((lum < 0.07) & (r > rr * 0.6)) | (r > rr * cfg.get("tyre_from", 9.0))) & mask
    ang = np.arctan2(p[..., 2], p[..., 1])

    if rim_color is not None:
        metal = ~tyre & mask

        if metal.any():
            ref = max(float(np.median(lum[metal])), 1e-3)
            col = np.where(metal[..., None], lin(rim_color) * np.clip(lum / ref, 0.45, 1.7)[..., None], col)
            gloss = None if gloss is None else np.where(metal[..., None], np.array([0.85, 0.75, 0.5], np.float32), gloss)

    occ = np.clip(ao, 0, 1)
    fine = fbm(p, 30.0, 2, 5) - 0.5
    side = np.abs(nrm[..., 0]) > 0.55
    rn = r / rr
    rub = 0.032 + 0.008 * fine
    ring = (np.abs(rn - 0.8) < 0.006) | (np.abs(rn - 0.955) < 0.005)
    block = (rn > 0.845) & (rn < 0.9) & ((ang * 36 / (2 * np.pi)) % 1 < 0.55)
    sidewall = rub + ring * 0.03 + block * 0.014
    u = ang * rr
    zig = ((u + np.abs(p[..., 0]) * 0.6) / 0.05) % 1
    groove = (zig < 0.2) | (np.abs(np.abs(p[..., 0]) - hw * 0.35) < hw * 0.06)
    tread = (rub * np.where(groove, 0.55, 1.0)) + 0.012
    t = np.where(side, sidewall, tread)
    tcol = np.stack([t, t, t * 1.04], -1) * (0.5 + 0.5 * occ)[..., None]
    dust = lin((0.45, 0.39, 0.31))
    tdust = smooth(0.5, 0.9, fbm(p, 6.0, 3, 17)) * 0.22 + (~side) * 0.06
    tcol = tcol + (dust * 0.5 - tcol) * tdust[..., None]
    depth = 1 - 0.6 * smooth(-hw * 0.2, hw * 0.9, p[..., 0])
    e = smooth(0.997, 0.95, edge) * smooth(0.5, 0.85, occ)
    rim = col * (depth * (0.35 + 0.65 * occ ** 1.3))[..., None]
    rim = rim * (1 + 0.3 * e)[..., None] + 0.02 * e[..., None]
    brake = smooth(0.45, 0.75, fbm(p, 9.0, 3, 29)) * 0.35
    rim = rim + (lin((0.16, 0.12, 0.09)) - rim) * brake[..., None]
    if gloss is not None:
        shine = np.clip(np.maximum(gloss[..., 0] * 0.9, gloss[..., 1] ** 1.5), 0, 1) * (~tyre)
        up = nrm[..., 2]
        mirror = lin((0.1, 0.1, 0.1)) + (lin((0.82, 0.85, 0.9)) - lin((0.1, 0.1, 0.1))) * smooth(-0.1, 0.15, up)[..., None]
        rim = rim + (mirror * (0.5 + 0.5 * occ)[..., None] - rim) * (np.clip(gloss[..., 0] - 0.4, 0, 0.6) / 0.6 * shine * 0.7)[..., None]
        rim = rim + lin((0.9, 0.92, 0.95)) * (smooth(0.995, 0.95, edge) * shine * 0.25)[..., None]

    out = np.where(tyre[..., None], tcol, rim)
    hub = cfg.get("hub_scrub")

    if hub:
        cap = mask & ~tyre & (r < hub)
        ring = mask & ~tyre & (r >= hub) & (r < hub * 1.6)

        if cap.any() and ring.any():
            out[cap] = np.median(out[ring], 0)

    return np.clip(out, 0, 1)


def finish(ob, img, label):
    me = ob.data

    for uvl in list(me.uv_layers):
        if uvl.name != "Atlas":
            me.uv_layers.remove(uvl)

    me.uv_layers["Atlas"].name = "UVMap"

    for ca in list(me.color_attributes):
        me.color_attributes.remove(ca)

    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color", np.ones(len(ca.data) * 4, np.float32))
    me.color_attributes.active_color = ca
    m = bpy.data.materials.new(f"{ob.name}_mat")
    m.use_nodes = True
    nt = m.node_tree
    bs = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.85
    bs.inputs["Metallic"].default_value = 0.0
    me.materials.clear()
    me.materials.append(m)

    for p in me.polygons:
        p.material_index = 0

    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(me)
    bm.free()


def decimate_copy(ob, ratio, label):
    import msimp

    low = ob.copy()
    low.data = ob.data.copy()
    low.name = label
    bpy.context.scene.collection.objects.link(low)
    target = max(64, int(len(ob.data.polygons) * ratio))
    msimp.reduce(low, [{"name": label, "mats": None, "tris": target, "error": 1.0, "options": msimp.PRUNE | msimp.PERMISSIVE, "protect": ratio > 0.2}])

    if len(low.data.polygons) > target * 1.5:
        msimp.reduce(low, [{"name": label, "mats": None, "tris": target, "error": 1.0, "options": msimp.PRUNE | msimp.PERMISSIVE, "protect": False}])

    me = low.data
    me.uv_layers.active = me.uv_layers[0]

    if not me.color_attributes:
        ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        ca.data.foreach_set("color", np.ones(len(ca.data) * 4, np.float32))

    me.color_attributes.active_color = me.color_attributes[0]

    return low


def export(ob, path, images):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    kw = dict(
        filepath=path,
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT" if images else "PLACEHOLDER",
        export_image_format="JPEG",
        export_jpeg_quality=88,
    )

    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
    except TypeError:
        bpy.ops.export_scene.gltf(**kw, export_colors=True)
