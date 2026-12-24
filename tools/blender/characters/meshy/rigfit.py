import io, json, os, struct, sys

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from huemask import raw, read

SWAP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], np.float64)


def smooth(t):
    t = np.clip(t, 0, 1)

    return t * t * (3 - 2 * t)


def harmonic(graph, fixed, value):
    lap = diags(np.asarray(graph.sum(1)).ravel()) - graph
    free = np.flatnonzero(~fixed)
    known = np.flatnonzero(fixed)
    out = value.copy()
    out[free] = spsolve((lap[free][:, free] + diags(np.full(len(free), 1e-9))).tocsc(), -(lap[free][:, known] @ value[known]))

    return np.clip(out, 0, 1)


def span(P, a, b):
    t = np.clip(((P - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)

    return np.linalg.norm(P - a - t[:, None] * (b - a), axis=1)


def grip(P, share, ends, tag):
    first, second = (ends[f"DEF-f_middle.0{k}{tag}"][0] for k in (1, 2))
    way = (second - first) / np.linalg.norm(second - first)
    s = (P - first) @ way
    near = lambda names: np.min([span(P, *ends[f"DEF-{name}{tag}"]) for name in names], axis=0)
    thumb = near(("thumb.02", "thumb.03"))
    rest = near([f"f_{f}.0{k}" for f in ("index", "middle", "ring", "pinky") for k in (1, 2, 3)] + ["hand"])
    t = smooth((rest - thumb + 0.004) / 0.014) * smooth((0.05 - thumb) / 0.015)
    w1 = smooth((s + 0.014) / 0.028) * (1 - t)
    w2 = w1 * smooth((s - np.linalg.norm(second - first) + 0.012) / 0.024)
    hand = share[:, 2:3]

    return np.hstack((share[:, :2], hand * np.stack((1 - w1 - t, w1 - w2, w2, t), 1))), [f"DEF-{n}{tag}" for n in ("f_middle.01", "f_middle.02", "thumb.02")]


def skirt(P, length, hem):
    band = np.flatnonzero((P[:, 2] < 1.0) & (P[:, 2] > hem - 0.02))
    _, part = connected_components(length[band][:, band])
    radius = np.hypot(P[:, 0], P[:, 1])
    out = np.zeros(len(P), bool)

    for k in np.unique(part):
        idx = band[part == k]
        out[idx] = True

    angle = np.arctan2(P[:, 1], P[:, 0])
    keep = np.zeros(len(P), bool)

    for z in np.arange(hem - 0.02, 1.0, 0.02):
        for a in np.arange(-np.pi, np.pi, np.pi / 18):
            cell = np.flatnonzero(out & (np.abs(P[:, 2] - z) < 0.025) & (np.abs(np.angle(np.exp(1j * (angle - a)))) < np.pi / 24))

            if len(cell):
                keep[cell[radius[cell] > radius[cell].max() - 0.035]] = True

    return keep


def weights(P, tri, fit):
    names = [str(n) for n in fit["names"]]
    col = {n: i for i, n in enumerate(names)}
    ends = {str(n): e for n, e in zip(fit["bones"], fit["ends"])}
    E = np.unique(np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]])), 1), axis=0)
    E = E[E[:, 0] != E[:, 1]]
    L = np.maximum(np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1), 1e-4)
    n = len(P)
    grid = lambda v: coo_matrix((np.r_[v, v], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n)).tocsr()
    length, pull = grid(L), grid(1 / L)
    _, near = cKDTree(fit["P"]).query(P)
    W = fit["W"][near].astype(np.float64)
    islands, label = connected_components(length)
    rest = W.copy()
    arms = {}

    for tag, sign in ((".L", 1), (".R", -1)):
        bones = [col["DEF-" + b + tag] for b in ("upper_arm", "forearm", "hand")]
        fingers = [i for k, i in col.items() if k.endswith(tag) and ("f_" in k or "thumb" in k)]
        W[:, bones[2]] += W[:, fingers].sum(1)
        W[:, fingers] = 0
        rest[:, bones + fingers] = 0
        shoulder, elbow = ends["DEF-upper_arm" + tag]
        wrist = ends["DEF-forearm" + tag][1]
        axis = (elbow - shoulder) / np.linalg.norm(elbow - shoulder)
        seed = np.linalg.norm(P - wrist, axis=1).argmin()
        body = np.flatnonzero((np.abs(P[:, 2] - 1.03) < 0.03) & (np.abs(P[:, 0]) < 0.1))
        pit = None

        for z in np.arange(shoulder[2] - 0.02, 0.95, -0.005):
            low = P[:, 2] < z
            idx = np.flatnonzero(low)
            _, part = connected_components(length[idx][:, idx])
            mine = np.full(n, -1)
            mine[idx] = part

            if mine[seed] >= 0 and mine[seed] not in set(mine[body]):
                pit = z
                break

        print(tag, "armpit", None if pit is None else round(float(pit), 3), "sleeve verts", 0 if pit is None else int((mine == mine[seed]).sum()), "islands", islands)
        sleeve = mine == mine[seed]
        assert pit is not None and P[sleeve, 2].min() > 0.6, f"arm {tag} is joined to the body"
        trunk = (mine >= 0) & ~sleeve
        along = (P - shoulder) @ axis
        inner = P[:, 0] * sign < abs(shoulder[0]) - 0.055
        far = length.copy()
        reach = dijkstra(far, indices=seed)
        ones = (sleeve & (P[:, 2] < pit - 0.035)) | ((along > 0.13) & sleeve) | (reach < 0.36)
        zeros = ((trunk & (P[:, 2] < pit - 0.035)) | (inner & (P[:, 2] >= pit)) | (P[:, 0] * sign < 0.05)) & ~ones
        fixed = ones | zeros
        a = harmonic(pull, fixed, ones.astype(np.float64))
        a = smooth(a)

        if tag in os.environ.get("DRAPE", ""):
            near = np.minimum(span(P, shoulder, elbow), np.minimum(span(P, elbow, wrist), span(P, wrist, wrist + (wrist - elbow) * 0.6)))
            snug = smooth((0.095 - near) / 0.03)
            snug = np.where(sleeve | (along > 0.13), snug, 0)
            hung = a
            spread = diags(1 / np.maximum(np.asarray(pull.sum(1)).ravel(), 1e-9)) @ pull

            for _ in range(120):
                hung = a * snug + (1 - snug) * (spread @ hung)

            a = hung

        lower = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        fold = axis + lower
        fold /= np.linalg.norm(fold)
        t1 = smooth(((P - elbow) @ fold + 0.055) / 0.11)
        t2 = smooth(((P - wrist) @ lower + 0.03) / 0.05)
        share = np.stack(((1 - t1), t1 * (1 - t2), t1 * t2), 1)

        if os.environ.get("FINGERS"):
            share, more = grip(P, share, ends, tag)
            bones += [col[name] for name in more]

        arms[tag] = a[:, None] * share, bones, a

    step = diags(1 / np.maximum(np.asarray(pull.sum(1)).ravel(), 1e-9)) @ pull
    lost = rest.sum(1) < 0.02
    rest /= np.maximum(rest.sum(1, keepdims=True), 1e-9)

    for _ in range(300):
        if not lost.any():
            break

        mix = step @ (rest * ~lost[:, None])
        got = lost & (mix.sum(1) > 1e-6)
        rest[got] = mix[got] / mix[got].sum(1, keepdims=True)
        lost &= ~got

    head = rest[:, col["DEF-head"]] > 0.98

    for _ in range(4):
        rest = np.where(head[:, None], rest, 0.5 * rest + 0.5 * (step @ rest))

    hem = float(os.environ.get("HEM", "0"))

    if hem:
        loose = skirt(P, length, hem)
        hips = col["DEF-hips"]
        legs = [i for k, i in col.items() if k.startswith(("DEF-thigh", "DEF-shin", "DEF-foot", "DEF-toe"))]
        left = [i for i in legs if names[i].endswith(".L")]
        thigh = {".L": col["DEF-thigh.L"], ".R": col["DEF-thigh.R"]}
        drop = smooth((ends["DEF-thigh.L"][0][2] - P[:, 2] + 0.03) / 0.16)
        side = smooth(P[:, 0] / 0.2 + 0.5)
        cloth = np.zeros_like(rest)
        cloth[:, hips] = 1 - 0.97 * drop
        cloth[:, thigh[".L"]] = 0.97 * drop * side
        cloth[:, thigh[".R"]] = 0.97 * drop * (1 - side)
        amount = loose.astype(np.float64)

        for _ in range(3):
            amount = np.maximum(loose * 0.6, 0.5 * amount + 0.5 * (step @ amount))

        amount = (amount * smooth((ends["DEF-thigh.L"][0][2] + 0.12 - P[:, 2]) / 0.12))[:, None]
        rest = rest * (1 - amount) + cloth * amount
        print("skirt verts", int(loose.sum()))

    out = rest * (1 - sum(v[2] for v in arms.values()))[:, None]

    for v, bones, _ in arms.values():
        out[:, bones] += v

    bare = ~(out.sum(1) > 0.02)

    if bare.any():
        _, j = cKDTree(P[~bare]).query(P[bare])
        out[bare] = out[~bare][j]
        print("loose verts attached", int(bare.sum()))

    order = np.argsort(-out, 1)[:, :4]
    top = np.take_along_axis(out, order, 1)
    top[top < 0.004] = 0

    return names, order, top / top.sum(1, keepdims=True)


def main():
    src, fitted, template, target, size = sys.argv[1:6]
    fit = np.load(fitted)
    d, b = read(src)
    p = d["meshes"][0]["primitives"][0]
    pos, nrm, uv = (raw(d, b, p["attributes"][k]).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    tri = raw(d, b, p["indices"]).astype(int).reshape(-1, 3)
    B = pos @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], np.float64)
    ref = fit["P"].astype(np.float64)
    scale = np.ptp(ref[:, 2]) / np.ptp(B[:, 2])
    B = B * scale
    B += (ref.min(0) + ref.max(0) - B.min(0) - B.max(0)) / 2
    gap = cKDTree(ref).query(B)[0]
    print("scale", round(scale, 4), "gap to fit max", gap.max().round(5), "mean", gap.mean().round(5))
    Q, inv = np.unique(np.round(B, 5), axis=0, return_inverse=True)
    inv = inv.ravel()
    names, J, W = weights(Q, inv[tri], fit)
    t, _ = read(template)
    joints = [t["nodes"][i]["name"] for i in t["skins"][0]["joints"]]
    slot = np.array([joints.index(n) if n in joints else 0 for n in names])
    Y = B @ np.linalg.inv(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], np.float64))
    v = d["bufferViews"][d["images"][d["textures"][d["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]]["bufferView"]]
    im = Image.open(io.BytesIO(b[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB")
    im = im.resize((int(size),) * 2, Image.LANCZOS) if im.width > int(size) else im
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92, subsampling=0, optimize=True)
    inverse = raw(t, read(template)[1], t["skins"][0]["inverseBindMatrices"])
    blob = bytearray()
    views, accs = [], []

    def put(data, comp=None, kind=None, target_=None, bounds=False):
        while len(blob) % 4:
            blob.append(0)

        raw_ = data if isinstance(data, bytes) else data.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw_), **({"target": target_} if target_ else {})})
        blob.extend(raw_)

        if comp:
            accs.append({"bufferView": len(views) - 1, "componentType": comp, "count": len(data) if kind != "SCALAR" else data.size, "type": kind, **({"min": data.min(0).tolist(), "max": data.max(0).tolist()} if bounds else {})})

        return len(accs) - 1

    at = {
        "POSITION": put(Y.astype("<f4"), 5126, "VEC3", 34962, True),
        "NORMAL": put((nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)).astype("<f4"), 5126, "VEC3", 34962),
        "TEXCOORD_0": put(uv.astype("<f4"), 5126, "VEC2", 34962),
        "COLOR_0": put(np.full((len(Y), 4), 65535, "<u2"), 5123, "VEC4", 34962),
        "JOINTS_0": put(slot[J][inv].astype("u1"), 5121, "VEC4", 34962),
        "WEIGHTS_0": put(W[inv].astype("<f4"), 5126, "VEC4", 34962),
    }
    accs[at["COLOR_0"]]["normalized"] = True
    idx = put(tri.astype("<u2").reshape(-1), 5123, "SCALAR", 34963)
    ibm = put(inverse.astype("<f4"), 5126, "MAT4")
    put(buf.getvalue())
    t["skins"][0]["inverseBindMatrices"] = ibm
    t["images"] = [{"bufferView": len(views) - 1, "mimeType": "image/jpeg", "name": "body"}]
    old = t["meshes"][0]["primitives"][0]
    t["meshes"][0]["primitives"] = [{"attributes": at, "indices": idx, "material": old.get("material", 0)}]
    t["accessors"], t["bufferViews"] = accs, views
    t["buffers"] = [{"byteLength": len(blob)}]
    text = json.dumps(t, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    open(target, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)
    change = np.eye(4)
    change[:3, :3] = SWAP
    move = {str(n): change @ m @ np.linalg.inv(change) for n, m in zip(fit["bones"], fit["move"])}
    table = np.stack([move.get(n, np.eye(4))[:3] for n in joints])
    open(os.path.join(os.path.dirname(target), os.path.basename(target).split(".")[0] + ".fit"), "wb").write(table.astype("<f4").tobytes())
    print("wrote", target, len(tri), "tris", len(pos), "verts", "joints", len(joints))


main()
