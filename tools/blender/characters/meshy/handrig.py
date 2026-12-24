import glob, json, os, struct, sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from huemask import raw, read

FINGERS = ("index", "middle", "ring", "pinky")
KNUCKLE, MIDDLE, LAST = 0.5, 0.71, 0.86


def unit(v):
    return v / np.linalg.norm(v)


def smooth(t):
    t = np.clip(t, 0, 1)

    return t * t * (3 - 2 * t)


def frame(along, side):
    x = unit(along)
    z = unit(side - x * (side @ x))

    return np.stack((x, np.cross(z, x), z), 1)


def rigid(rotation, scale, source, target):
    m = np.eye(4)
    m[:3, :3] = rotation * scale
    m[:3, 3] = target - m[:3, :3] @ source

    return m


def between(a, b):
    a, b = unit(a), unit(b)
    v = np.cross(a, b)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])

    return np.eye(3) + k + k @ k / (1 + a @ b)


def write(path, d, b, joints, weights):
    at = d["meshes"][0]["primitives"][0]["attributes"]
    b = bytearray(b)

    for key, data in (("JOINTS_0", joints), ("WEIGHTS_0", weights)):
        a = d["accessors"][at[key]]
        kind = {5121: "u1", 5123: "<u2", 5126: "<f4"}[a["componentType"]]

        if kind != "<f4" and key == "WEIGHTS_0":
            top = np.iinfo(kind).max
            data = np.floor(data * top + 0.5)
            data[:, 0] += top - data.sum(1)

        data = data.astype(kind)
        while len(b) % 4:
            b.append(0)

        d["bufferViews"].append({"buffer": 0, "byteOffset": len(b), "byteLength": data.nbytes, "target": 34962})
        a["bufferView"], a["byteOffset"] = len(d["bufferViews"]) - 1, 0
        b.extend(data.tobytes())

    used = sorted({a["bufferView"] for a in d["accessors"] if "bufferView" in a} | {i["bufferView"] for i in d.get("images", []) if "bufferView" in i})
    out, views = bytearray(), []

    for i in used:
        v = d["bufferViews"][i]
        while len(out) % 4:
            out.append(0)

        start = v.get("byteOffset", 0)
        views.append({**v, "byteOffset": len(out)})
        out.extend(b[start : start + v["byteLength"]])

    slot = {i: k for k, i in enumerate(used)}

    for item in d["accessors"] + d.get("images", []):
        if "bufferView" in item:
            item["bufferView"] = slot[item["bufferView"]]

    out.extend(b"\0" * (-len(out) % 4))
    d["bufferViews"], d["buffers"] = views, [{"byteLength": len(out)}]
    text = json.dumps(d, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(out)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out)


def landmarks(P, tri, arm, wrist, elbow):
    Q, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True)
    inv = inv.ravel()
    held = np.zeros(len(Q))
    np.maximum.at(held, inv, arm)
    T = inv[tri]
    down = unit(wrist - elbow)
    far = (Q - wrist) @ down
    inside = (held > 0.5) & (far > -0.12) & (np.linalg.norm(Q - wrist, axis=1) < 0.27)
    T = T[inside[T].all(1)]
    E = np.concatenate((T[:, :2], T[:, 1:], T[:, [2, 0]]))
    E = E[E[:, 0] != E[:, 1]]
    L = np.maximum(np.linalg.norm(Q[E[:, 0]] - Q[E[:, 1]], axis=1), 1e-5)
    n = len(Q)
    graph = coo_matrix((np.r_[L, L], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n)).tocsr()
    _, part = connected_components(graph)
    low = np.flatnonzero(inside & (far > far[inside].max() - 0.03))
    keep = (part == np.bincount(part[low]).argmax()) & inside

    for level in np.arange(-0.05, 0.15, 0.002):
        idx = np.flatnonzero(keep & (far > level))
        _, p = connected_components(graph[idx][:, idx])
        size = np.array([np.ptp(far[idx[p == k]]) if (p == k).sum() > 4 else 0 for k in range(p.max() + 1)])
        big = np.argsort(-size)

        if len(big) > 1 and size[big[1]] > 0.022:
            return Q, inv, T, graph, keep, down, far, level, idx[p == big[1]], idx[p == big[0]]

    raise SystemExit("no thumb found")


def solve(P, tri, arm, bind, tag, wrist, elbow):
    Q, inv, T, graph, keep, down, far, crotch, thumb, fingers = landmarks(P, tri, arm, wrist, elbow)
    top = crotch - 0.62 * (far[fingers].max() - crotch)
    far, crotch = far - top, crotch - top
    b = lambda name: bind[f"DEF-{name}{tag}"]
    centre = lambda idx: (Q[idx].min(0) + Q[idx].max(0)) / 2
    length = far[fingers].max()
    levels = np.linspace(0, length, 25)
    corners = Q[T]
    depth = far[T]
    mask = np.isin(T, thumb).any(1)

    def section(level, faces):
        points = []

        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, c = depth[faces, i], depth[faces, j]
            hit = (a - level) * (c - level) < 0
            t = ((level - a[hit]) / (c[hit] - a[hit]))[:, None]
            points.append(corners[faces][hit, i] * (1 - t) + corners[faces][hit, j] * t)

        return np.concatenate(points)

    flat = section(length * 0.72, ~mask)
    middle = flat - flat.mean(0)
    middle -= np.outer(middle @ down, down)
    across = np.linalg.svd(middle, full_matrices=False)[2][0]
    across *= np.sign((centre(thumb) - centre(fingers)) @ across)
    cuff = section(0, np.ones(len(T), bool))
    base = (cuff.min(0) + cuff.max(0)) / 2
    line = [base]
    wide = {}

    for level in levels[1:-1]:
        if level < crotch + 0.006:
            continue

        s = section(level, ~mask)

        if len(s) < 4:
            continue

        u = s @ across
        n = np.cross(down, across)
        v = s @ n
        q = s @ down
        line.append(across * (u.min() + u.max()) / 2 + n * (v.min() + v.max()) / 2 + down * q.mean())
        wide[level] = u.min(), u.max()

    end = Q[fingers[far[fingers] > length - 0.008]].mean(0)
    line = np.array(line + [end])

    for _ in range(3):
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4

    walked = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    total = walked[-1]
    at = lambda f: np.array([np.interp(f * total, walked, line[:, k]) for k in range(3)])
    knuckle, joint, last = at(KNUCKLE), at(MIDDLE), at(LAST)
    low, high = zip(*[wide[k] for k in wide if length * 0.55 < k < length * 0.8])
    low, high = np.median(low), np.median(high)
    slot = lambda k: high - (high - low) * (k + 0.5) / 4
    size = np.linalg.norm(b("f_middle.01") - b("hand")) / np.linalg.norm(knuckle - base)
    size = float(np.clip(size, 0.95, 1.1))
    side = b("f_index.01") - b("f_pinky.01")
    hand = rigid(frame(b("f_middle.01") - b("hand"), side) @ frame(knuckle - base, across).T, size, knuckle, b("f_middle.01"))
    move = {f"DEF-hand{tag}": hand}

    for k, name in enumerate(FINGERS):
        shift = across * (slot(k) - knuckle @ across)
        marks = [knuckle + shift, joint + shift, last + shift, at(1) + shift]
        rest = [b(f"f_{name}.0{i}") for i in (1, 2, 3)]
        rest.append(rest[2] + (rest[2] - rest[1]) * 0.9)

        for i in range(3):
            r = frame(rest[i + 1] - rest[i], side) @ frame(marks[i + 1] - marks[i], across).T
            move[f"DEF-f_{name}.0{i + 1}{tag}"] = rigid(r, size, marks[i], rest[i])

    root = Q[thumb[far[thumb] < crotch + 0.014]].mean(0)
    reach = np.linalg.norm(Q[thumb] - root, axis=1)
    point = Q[thumb[reach > reach.max() - 0.012]].mean(0)
    bend = (root + point) / 2
    marks = [root, bend, point]
    rest = [b("thumb.02"), b("thumb.03")]
    rest.append(rest[1] + (rest[1] - rest[0]) * 0.8)

    for i in range(2):
        r = frame(rest[i + 1] - rest[i], side) @ frame(marks[i + 1] - marks[i], across).T
        move[f"DEF-thumb.0{i + 2}{tag}"] = rigid(r, size, marks[i], rest[i])

    seat = (np.linalg.inv(hand) @ np.r_[b("thumb.01"), 1])[:3]
    turned = hand[:3, :3] / size
    r = between(turned @ (root - seat), b("thumb.02") - b("thumb.01")) @ turned
    move[f"DEF-thumb.01{tag}"] = rigid(r, size, seat, b("thumb.01"))
    names = [f"DEF-hand{tag}"] + [f"DEF-f_{f}.0{i}{tag}" for f in FINGERS for i in (1, 2, 3)] + [f"DEF-thumb.0{i}{tag}" for i in (1, 2, 3)]
    W = np.zeros((len(Q), len(names)))
    is_thumb = np.zeros(len(Q))
    is_thumb[thumb] = 1
    u = Q @ across
    lane = (high - u) / (high - low) * 4 - 0.5
    lanes = np.stack([np.clip(1 - np.abs(np.clip(lane, 0, 3) - k), 0, 1) for k in range(4)], 1)
    lanes = smooth((lanes - 0.5) / 0.5 + 0.5)
    lanes /= lanes.sum(1, keepdims=True)

    def progress(a, m, c, half):
        way = unit(unit(m - a) + unit(c - m))

        return smooth(((Q - m) @ way + half) / (2 * half))

    g1, g2, g3 = progress(base, knuckle, joint, 0.014), progress(knuckle, joint, last, 0.009), progress(joint, last, at(1), 0.007)
    g2, g3 = g2 * g1, g3 * g2 * g1
    own = 1 - is_thumb
    W[:, 0] += own * (1 - g1)

    for k in range(4):
        W[:, 1 + 3 * k] += own * lanes[:, k] * (g1 - g2)
        W[:, 2 + 3 * k] += own * lanes[:, k] * (g2 - g3)
        W[:, 3 + 3 * k] += own * lanes[:, k] * g3

    axis = unit(point - root)
    run = (Q - root) @ axis
    t2 = smooth((run + 0.014) / 0.022)
    t3 = smooth((run - np.linalg.norm(bend - root) + 0.008) / 0.016)
    W[:, 14] += is_thumb * t2 * (1 - t3)
    W[:, 15] += is_thumb * t2 * t3
    W[:, 13] += is_thumb * (1 - t2)
    hub = own * (1 - g1) * smooth((0.036 - np.linalg.norm(Q - root - axis * np.clip(run, -0.05, 0)[:, None], axis=1)) / 0.022)
    W[:, 13] += hub
    W[:, 0] -= hub
    graph.data[:] = 1
    degree = np.maximum(np.asarray(graph.sum(1)).ravel(), 1)[:, None]

    for _ in range(2):
        W = 0.6 * W + 0.4 * (graph @ W) / degree

    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    print(tag, "wrist up", round(float((wrist - base) @ down), 3), "size", round(size, 3), "length", round(total, 3), "crotch", round(float(crotch), 3), "width", round(high - low, 3), "thumb", round(float(np.linalg.norm(point - root)), 3))

    joint_at = (hand @ np.r_[base, 1])[:3]

    return names, W[inv], move, base, joint_at


def stretch(rotation, a, b, c, d):
    way = rotation @ (b - a)
    turned = between(way, d - c) @ rotation
    along = unit(b - a)
    grow = np.eye(3) + np.outer(along, along) * (np.linalg.norm(d - c) / np.linalg.norm(b - a) - 1)
    m = np.eye(4)
    m[:3, :3] = turned @ grow
    m[:3, 3] = c - m[:3, :3] @ a

    return m


def pure(m):
    u, _, v = np.linalg.svd(m[:3, :3])

    return u @ v


def main():
    folder, name, target = sys.argv[1:4]
    os.makedirs(target, exist_ok=True)
    d, b = read(f"{folder}/{name}.glb")
    joints = [d["nodes"][i]["name"] for i in d["skins"][0]["joints"]]
    col = {n: i for i, n in enumerate(joints)}
    inverse = raw(d, b, d["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64)
    bind = {n: np.linalg.inv(m)[:3, 3] for n, m in zip(joints, inverse)}
    fit = np.fromfile(f"{folder}/{name}.fit", "<f4").reshape(-1, 3, 4).astype(np.float64)
    full = lambda n: np.vstack((fit[col[n]], [0, 0, 0, 1]))
    rest = lambda bone, at: (np.linalg.inv(full(bone)) @ np.r_[bind[at], 1])[:3]
    get = lambda d, b, k: raw(d, b, d["meshes"][0]["primitives"][0]["attributes"][k])

    def dense(d, b):
        j, v = get(d, b, "JOINTS_0").astype(int), get(d, b, "WEIGHTS_0").astype(np.float64)
        v /= {5121: 255, 5123: 65535, 5126: 1}[d["accessors"][d["meshes"][0]["primitives"][0]["attributes"]["WEIGHTS_0"]]["componentType"]]
        out = np.zeros((len(j), len(joints)))
        np.add.at(out, (np.arange(len(j))[:, None], j), v)

        return get(d, b, "POSITION").astype(np.float64), out

    P, full_weights = dense(d, b)
    tri = raw(d, b, d["meshes"][0]["primitives"][0]["indices"]).astype(int).reshape(-1, 3)
    sides = []

    for tag in (".L", ".R"):
        group = [i for n, i in col.items() if n.endswith(tag) and any(w in n for w in ("DEF-upper_arm", "DEF-forearm", "DEF-hand", "DEF-f_", "DEF-thumb"))]
        arm = full_weights[:, group].sum(1)
        upper, fore = f"DEF-upper_arm{tag}", f"DEF-forearm{tag}"
        shoulder, elbow, wrist = rest(upper, upper), rest(fore, fore), rest(fore, "DEF-hand" + tag)
        names, W, move, base, goal = solve(P, tri, arm, bind, tag, wrist, elbow)
        ratio = np.linalg.norm(elbow - shoulder) / (np.linalg.norm(elbow - shoulder) + np.linalg.norm(wrist - elbow))
        line = base - shoulder
        height = (P - shoulder) @ unit(line)
        ring = P[(arm > 0.9) & (np.abs(height - ratio * np.linalg.norm(line)) < 0.02)]
        bent = (ring.min(0) + ring.max(0)) / 2
        bent += unit(line) * (ratio * np.linalg.norm(line) - (bent - shoulder) @ unit(line))
        print(tag, "elbow moved", (bent - elbow).round(3), "upper x", round(np.linalg.norm(bind[fore] - bind[upper]) / np.linalg.norm(bent - shoulder), 3), "fore x", round(np.linalg.norm(goal - bind[fore]) / np.linalg.norm(base - bent), 3))
        fit[col[upper]] = stretch(pure(fit[col[upper]]), shoulder, bent, bind[upper], bind[fore])[:3]
        fit[col[fore]] = stretch(pure(fit[col[fore]]), bent, base, bind[fore], goal)[:3]
        near = np.linalg.norm(P - base, axis=1) < 0.27
        own = np.flatnonzero((arm > 0.3) & near & ((P - base) @ unit(base - bent) > -0.04))
        sides.append((group, col[upper], col[fore], [col[n] for n in names], W, cKDTree(P[own]), own, bent, base, unit(unit(bent - shoulder) + unit(base - bent)), unit(base - bent)))

        for n, m in move.items():
            fit[col[n]] = m[:3]

    fit.astype("<f4").tofile(f"{target}/{name}.fit")

    for path in sorted(glob.glob(f"{folder}/{name}.glb") + glob.glob(f"{folder}/{name}.lod?.glb") + glob.glob(f"{folder}/{name}.phone*.glb")):
        d, b = read(path)
        p, out = dense(d, b)

        for group, upper, fore, cols, W, tree, own, bent, base, fold, way in sides:
            share = out[:, group].sum(1)
            out[:, group] = 0
            t1 = smooth(((p - bent) @ fold + 0.055) / 0.11)
            t2 = smooth(((p - base) @ way + 0.028) / 0.056) * t1
            gap, near = tree.query(p, k=3)
            pull = 1 / (gap + 1e-5) ** 2
            w = (W[own[near]] * pull[..., None]).sum(1)
            out[:, upper] += share * (1 - t1)
            out[:, fore] += share * (t1 - t2)
            out[:, cols] += w / np.maximum(w.sum(1, keepdims=True), 1e-9) * (share * t2)[:, None]

        order = np.argsort(-out, 1)[:, :4]
        top = np.take_along_axis(out, order, 1)
        top[top < 0.004] = 0
        write(f"{target}/{os.path.basename(path)}", d, b, order, top / top.sum(1, keepdims=True))


main()
