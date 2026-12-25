#!/usr/bin/env python3
import json, re, struct, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
AIR = ROOT / "src/client/air.zig"
OUT = ROOT / "src/shared/jetshapes.zig"
MODELS = ROOT / "src/client/assets/air"
KIND = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
HINT = {}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def triangles(path):
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + size])
    data = raw[28 + size:]

    def read(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        t = np.dtype(KIND[a["componentType"]])
        n = WIDE[a["type"]]
        step = v.get("byteStride", t.itemsize * n)
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        rows = np.ndarray((a["count"], n), t, data, at, (step, t.itemsize))
        out = rows.astype(np.float64)

        if a.get("normalized"):
            out /= np.iinfo(t).max

        return out

    def local(node):
        if "matrix" in node:
            return np.array(node["matrix"], float).reshape(4, 4).T

        m = np.eye(4)
        x, y, z, w = node.get("rotation", [0, 0, 0, 1])
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * node.get("scale", [1, 1, 1])
        m[:3, 3] = node.get("translation", [0, 0, 0])

        return m

    found = []

    def walk(i, above):
        node = doc["nodes"][i]
        m = above @ local(node)

        if "mesh" in node:
            for p in doc["meshes"][node["mesh"]]["primitives"]:
                at = read(p["attributes"]["POSITION"])
                at = at @ m[:3, :3].T + m[:3, 3]
                order = read(p["indices"]).astype(int).ravel() if "indices" in p else np.arange(len(at))
                found.append(at[order].reshape(-1, 3, 3))

        for c in node.get("children", []):
            walk(c, m)

    for i in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(i, np.eye(4))

    return np.concatenate(found)


def paint(tris, a, b, depth, low, cell, shape):
    grid = np.full(shape, np.inf)

    for t in tris:
        p = (t[:, [a, b]] - low) / cell
        lo = np.maximum(np.floor(p.min(0) - 0.5).astype(int), 0)
        hi = np.minimum(np.ceil(p.max(0) + 0.5).astype(int), np.array(shape) - 1)
        e1, e2 = p[1] - p[0], p[2] - p[0]
        area = e1[0] * e2[1] - e1[1] * e2[0]

        if abs(area) < 1e-9 or (hi < lo).any():
            continue

        gx, gy = np.mgrid[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1]
        dx, dy = gx + 0.5 - p[0][0], gy + 0.5 - p[0][1]
        u = (dx * e2[1] - dy * e2[0]) / area
        v = (dy * e1[0] - dx * e1[1]) / area
        z = t[0][depth] + u * (t[1][depth] - t[0][depth]) + v * (t[2][depth] - t[0][depth])
        z = np.where((u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6), z, np.inf)
        part = grid[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1]
        np.minimum(part, z, out=part)

    return grid


def pipes(tris, box, near=None):
    half = box[1][0] * 0.42
    cell = 0.04 * max(1, half / 4)
    low = np.array([-half, box[0][1]])
    shape = (int(2 * half / cell), int((box[1][1] - box[0][1]) / cell))
    rear = paint(tris, 0, 1, 2, low, cell, shape)
    long = box[1][2] - box[0][2]
    middle = box[0][2] + long * 0.5
    ring = [(np.cos(q), np.sin(q)) for q in np.linspace(0, 2 * np.pi, 16, endpoint=False)]
    best = []

    for r in np.arange(long * 0.014, long * 0.05, 0.03):
        n = r / cell
        k = int(np.ceil(n)) + 1

        if shape[1] <= 2 * k + 2:
            continue

        core = rear[k:-k, k:-k]
        rims = np.stack([rear[k + round(c * n):shape[0] - k + round(c * n), k + round(s * n):shape[1] - k + round(s * n)] for c, s in ring])
        inner = np.stack([rear[k + round(c * n * 0.55):shape[0] - k + round(c * n * 0.55), k + round(s * n * 0.55):shape[1] - k + round(s * n * 0.55)] for c, s in ring[::2]])
        ordered = np.sort(np.where(np.isfinite(rims), rims, 1e3), 0)
        rim = np.median(ordered, 0)
        flat = ordered[12] - ordered[3]
        deep = np.median(np.where(np.isfinite(inner), inner, rim + r), 0) - rim
        level = (np.abs(rims - rim) < r * 0.5).mean(0)
        score = np.clip(deep / r, 0, 2) + level * 2 - np.clip(flat / r, 0, 4) + r / long * 14
        score = np.where((rim < middle) & (deep > r * 0.2), score, -9)
        x = low[0] + (np.arange(core.shape[0]) + k + 0.5) * cell
        mirrored = score + score[::-1]
        alone = 2 * score - np.abs(x)[:, None] * 40 / r * 0.1

        for table, single in ((mirrored, False), (alone, True)):
            if near and single != (near[0] == 0):
                continue

            usable = np.where((np.abs(x) > r * 0.9)[:, None], table, -99) if not single else table

            if near:
                y = low[1] + (np.arange(core.shape[1]) + k + 0.5) * cell
                usable = np.where((np.abs(np.abs(x) - near[0]) < 0.12)[:, None] & (np.abs(y - near[1]) < 0.12), usable, -999)

            i, j = np.unravel_index(np.argmax(usable), usable.shape)
            best.append((usable[i, j], 0 if single else abs(x[i]), low[1] + (j + k + 0.5) * cell, rim[i, j], r))

    return max(best), rear, low, cell


def thin(points, slack):
    if len(points) < 3:
        return points

    a, b = np.array(points[0]), np.array(points[-1])
    d = b - a
    size = np.hypot(*d) or 1
    off = [abs(d[0] * (p[1] - a[1]) - d[1] * (p[0] - a[0])) / size for p in points]
    i = int(np.argmax(off))

    if off[i] < slack:
        return [points[0], points[-1]]

    return thin(points[:i + 1], slack)[:-1] + thin(points[i:], slack)


def measure(path, scale, near=None):
    tris = triangles(path)
    flat = tris.reshape(-1, 3)
    box = flat.min(0), flat.max(0)
    span = box[1][0]
    long = box[1][2] - box[0][2]
    cell = long / 220
    low = np.array([0, box[0][2]])
    shape = (int(span / cell) + 2, int(long / cell) + 1)
    roof = -paint(tris * [1, -1, 1], 0, 2, 1, low, cell, shape)
    top = np.isfinite(roof)
    wide = np.array([(np.nonzero(top[:, j])[0].max() + 1) * cell if top[:, j].any() else 0 for j in range(shape[1])])
    zs = box[0][2] + (np.arange(shape[1]) + 0.5) * cell
    line = [(0.0, box[1][2])] + [(float(w), float(z)) for w, z in zip(wide[::-1], zs[::-1])] + [(0.0, box[0][2])]
    slack = long * 0.008
    outline = thin(line, slack)

    while len(outline) > 16:
        slack *= 1.2
        outline = thin(line, slack)

    edge = flat[flat[:, 0] > span * 0.96]

    def chord(x):
        row = top[min(int(x / cell), shape[0] - 1)]
        runs = np.split(np.nonzero(row)[0], np.nonzero(np.diff(np.nonzero(row)[0]) > 2)[0] + 1)
        run = max(runs, key=len)

        return box[0][2] + (run[-1] + 1) * cell, box[0][2] + run[0] * cell

    (score, px, py, pz, pr), rear, corner, grain = pipes(tris, box, near if near and len(near) == 2 else None)

    if near and len(near) == 4:
        px, py, pz, pr = near
    root = span * 0.27
    near_tip, middle = chord(span * 0.93), chord(span * 0.66)
    back = (root / span - 0.93) / (0.66 - 0.93)
    at_root = [near_tip[n] + (middle[n] - near_tip[n]) * back for n in (0, 1)]
    deck = roof[int(span * 0.4 / cell)]
    j0, j1 = (int((z - box[0][2]) / cell) for z in (at_root[1] * 0.7 + at_root[0] * 0.3, at_root[1] * 0.3 + at_root[0] * 0.7))
    deck = deck[max(j0, 0):j1 + 1]
    wing_y = float(np.median(deck[np.isfinite(deck)])) if np.isfinite(deck).any() else float(np.median(edge[:, 1]))

    return dict(scale=scale, pipe=(px, py, pz, pr), tip=(span, float(np.median(edge[:, 1])), float(edge[:, 2].min())), root=root, wing_y=wing_y, lead=(at_root[0], near_tip[0]), trail=(at_root[1], near_tip[1]), nose=box[1][2], tail=box[0][2], low=box[0][1], high=box[1][1], outline=outline, score=score, count=len(tris), rear=(rear, corner, grain))


def row(s):
    n = lambda v: f"{v:.2f}".rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < 0.005 else f"{v:.2f}".rstrip("0").rstrip(".")
    few = lambda vs: ", ".join(n(v) for v in vs)
    line = ", ".join(f".{{ {few(p)} }}" for p in s["outline"])

    return f"    .{{ .scale = {n(s['scale'])}, .pipe = .{{ {few(s['pipe'])} }}, .tip = .{{ {few(s['tip'])} }}, .root = {n(s['root'])}, .wing_y = {n(s['wing_y'])}, .lead = .{{ {few(s['lead'])} }}, .trail = .{{ {few(s['trail'])} }}, .nose = {n(s['nose'])}, .tail = {n(s['tail'])}, .low = {n(s['low'])}, .high = {n(s['high'])}, .outline = &.{{ {line} }} }},\n"


HEAD = """pub const Shape = struct {
    scale: f32,
    pipe: [4]f32,
    tip: [3]f32,
    root: f32,
    wing_y: f32,
    lead: [2]f32,
    trail: [2]f32,
    nose: f32,
    tail: f32,
    low: f32,
    high: f32,
    outline: []const [2]f32,

    pub fn span(s: Shape) f32 {
        return s.tip[0] * s.scale;
    }

    pub fn front(s: Shape) f32 {
        return s.nose * s.scale;
    }

    pub fn reach(s: Shape) f32 {
        return @max(s.tip[0], (s.nose - s.tail) / 2) * s.scale;
    }
};

pub const all = [_]Shape{
"""


def look(shapes, to):
    from PIL import Image, ImageDraw

    tiles = []

    for name, s in shapes:
        rear, low, cell = s["rear"]
        seen = np.isfinite(rear)
        far = np.where(seen, rear, 0)
        shade = np.where(seen, 235 - 190 * (far - s["tail"]) / (s["nose"] - s["tail"]), 12)
        im = Image.fromarray(shade.T[::-1].clip(0, 255).astype(np.uint8)).convert("RGB").resize((480, 480 * rear.shape[1] // rear.shape[0]))
        k = 480 / rear.shape[0] / cell
        pen = ImageDraw.Draw(im)
        x, y, _, r = s["pipe"]

        for side in (-1, 1):
            cx, cy, cr = (x * side - low[0]) * k, im.height - (y - low[1]) * k, r * k
            pen.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), outline=(255, 60, 40), width=2)

        tile = Image.new("RGB", (490, 560), (12, 12, 12))
        tile.paste(im, (0, 24))
        pen = ImageDraw.Draw(tile)
        pen.text((8, 6), name, fill=(255, 255, 255))
        size = 105 / max(s["nose"], s["tip"][0])

        for side in (-1, 1):
            pen.line([(245 + a * size * side, 450 - b * size) for a, b in s["outline"]], fill=(255, 210, 110), width=2)

        tiles.append(tile)

    sheet = Image.new("RGB", (490 * 5, 560 * ((len(tiles) + 4) // 5)))

    for i, t in enumerate(tiles):
        sheet.paste(t, (490 * (i % 5), 560 * (i // 5)))

    sheet.save(to)


def main():
    text = AIR.read_text()
    text = text[text.index("pub const specs"):]
    text = text[:text.index("\n};")]
    rows = []
    seen = []

    for line in text.splitlines():
        found = re.search(r'\.name = "([^"]+)", \.dir = "([^"]+)"', line)

        if not found:
            continue

        name, folder = found.groups()
        scale = re.search(r"\.scale = ([\d.]+)", line)
        path = MODELS / folder / "body.glb"

        if not path.exists():
            sys.exit(f"{folder}: no body.glb")

        s = measure(path, float(scale[1]) if scale else 1, HINT.get(folder))
        seen.append((name, s))
        rows.append(row(s))
        k = s["scale"]
        print(f"{name:10} {s['count']:6} triangles, {'one engine ' if s['pipe'][0] == 0 else 'two engines'} x {s['pipe'][0]:.2f} y {s['pipe'][1]:.2f} z {s['pipe'][2]:.2f} r {s['pipe'][3]:.2f}, tip {s['tip'][0]:.2f} {s['tip'][1]:.2f} {s['tip'][2]:.2f}, wing {s['wing_y']:.2f}, radius {max(s['nose'], -s['tail'], s['tip'][0]) * k:.2f}, height {s['high'] * k:.2f}, score {s['score']:.1f}")

    if len(sys.argv) > 1:
        look(seen, sys.argv[1])

    OUT.write_text(HEAD + "".join(rows) + "};\n")


if __name__ == "__main__":
    main()
