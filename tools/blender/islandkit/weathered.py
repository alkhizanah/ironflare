"""Final weathering pass for the island kit.

Run once on a frozen kit and its atlas:
    weathered.py --input KIT --atlas islands_harbour.jpg --output STAGE
"""

import argparse
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import weathered_atlas as charts
import weathered_growth as growth
from harbour import etc_mips
from weathered_mesh import Model

HOUSES = ("cube1", "cube1b", "cube1c", "cube1p", "cube2", "cube2b", "cube2c", "cube3", "dome1", "dome2", "cave1", "arch")
RECEIVER = (1024, 768, 256, 256)
WALL = (512, 0, 512, 512)
DADO = (0, 512, 512, 512)
LIME = (512, 512, 512, 512)
WHITE = (2000, 976, 48, 48)
TRIM = (1536, 512, 512, 145)
LANE = (1797, 1029, 246, 246)
SMOOTH = (524, 780, 488, 236)
RENDER = (524, 396, 488, 108)
CRAG = (773, 1029, 246, 246)
CLAY = (1029, 1029, 246, 246)
SAIL = (1285, 1029, 246, 246)
CLOTH = (1285, 773, 246, 246)
STONE = (1030, 60, 498, 340)
STOREY = 3.3
MEANS = {}


def seeded(*key):
    return zlib.crc32(repr(key).encode())


def plaster_uv(chart, u, v):
    x, y, w, h = chart
    return np.stack((x + 6.5 + np.clip(u, 0, 1) * (w - 13), y + 6.5 + np.clip(v, 0, 1) * (h - 13)), -1)


def house_walls(m, name):
    normal, area = m.geometry()
    ground, band, upper, receiver = (m.within(*c) for c in (WALL, DADO, LIME, RECEIVER))
    lime = ground | band | upper | receiver
    top = m.box[1][1]
    floors = {"cube3": 3, "dome2": 2}.get(name, 2 if name.startswith("cube2") else 1)
    upright = np.abs(normal[:, 1]) < 0.74
    low, high = m.p[:, :, 1].min(1), m.p[:, :, 1].max(1)
    floor = np.clip(np.floor((m.p[:, :, 1].mean(1) + 0.02) / STOREY), 0, floors - 1).astype(int)
    axis = np.where(np.abs(normal[:, 0]) > np.abs(normal[:, 2]) - 0.06, 0, 2)
    for i in np.flatnonzero(lime & upright):
        if receiver[i]:
            continue
        a, s = axis[i], floor[i]
        side = m.p[i, :, 2 - a]
        y = m.p[i, :, 1] - STOREY * s
        if s == floors - 1 and high[i] > STOREY * s + 3.75 and low[i] > STOREY * s + 1.2:
            v = 0.32 + (top - m.p[i, :, 1]) / 3.75
            chart = LIME
        elif (low[i] < STOREY * s - 0.06 or high[i] > STOREY * s + 3.75) and low[i] > 1.2:
            v = 0.30 + 0.68 * (high[i] - m.p[i, :, 1]) / max(2.55, high[i] - low[i])
            chart = LIME
        elif low[i] < STOREY * s - 0.06 or high[i] > STOREY * s + 3.75:
            v = 1 - m.p[i, :, 1] / max(3.75, top)
            chart = WALL
        elif s:
            v = (3.62 - y) / 3.75 if s == floors - 1 else 0.17 + (3.31 - y) / 4.0
            chart = LIME
        else:
            v = 1 - y / 3.75
            chart = DADO if band[i] else WALL
        u = side / 4.5 + 0.5
        if seeded(name, int(a), normal[i, a] > 0, int(s)) % 2:
            u = 1 - u
        m.uv[i] = plaster_uv(chart, u, v)
    roof = (normal[:, 1] > 0.9) & m.within(*TRIM) & (area > 0.02) & (np.abs(m.p[:, :, [0, 2]]).max((1, 2)) < 2.0)
    m.uv[roof] = plaster_uv(LIME, m.p[roof][:, :, 0] / 4.5 + 0.5, m.p[roof][:, :, 2] / 4.5 + 0.5)
    even_planes(m, lime, normal, area)
    if name == "arch":
        m.rgb[lime] *= 0.88
    else:
        m.rgb[roof] = m.rgb[roof] * [1.0, 0.94, 0.86]
    if name in ("cave1", "arch"):
        reach = np.take_along_axis(np.abs(m.p.mean(1)), axis[:, None], 1)[:, 0]
        proud = (lime | m.within(*TRIM)) & upright & (reach > 2.152) & (m.p[:, :, 1].max(1) > 0.62)
        for piece in m.groups(proud):
            for rows in split_faces(m, piece):
                wrap(m, rows, SMOOTH, 3.6, seed=(name, int(rows[0])))
                m.rgb[rows] = [255, 253, 248]
                m.ao[rows] = np.maximum(m.ao[rows], 208)


def even_planes(m, mask, normal, area, least=1.2):
    keys = {}
    for i in np.flatnonzero(mask):
        k = int(np.abs(normal[i]).argmax())
        if abs(normal[i, k]) > 0.97:
            key = (k, normal[i, k] > 0, round(float(m.p[i, :, k].mean()) * 50))
            keys.setdefault(key, []).append(i)
    for rows in keys.values():
        rows = np.array(rows)
        total = area[rows].sum()
        if total < least:
            continue
        shade = np.average(m.rgb[rows].mean((1, 2)), weights=area[rows])
        m.rgb[rows] = np.clip(max(shade, 222) + 18, 0, 252)
        m.ao[rows] = min(14, int(round(np.average((m.ao[rows] >> 4).mean(1), weights=area[rows])))) << 4
    grey = m.rgb[mask].mean(2, keepdims=True)
    m.rgb[mask] = grey + (m.rgb[mask] - grey) * 0.25


def chart_means(sheet):
    data = np.asarray(sheet, float)
    boxes = (TRIM, LANE, CLAY, SAIL, CLOTH, LIME, charts.METAL, charts.PAINTWOOD, charts.BURLAP, charts.CRATE_SIDE, charts.CRATE_LID, growth.LEAVES, charts.ROPE, charts.STRAW, RENDER, STONE)
    return {c: data[c[1] : c[1] + c[3], c[0] : c[0] + c[2]].mean((0, 1)) / 255 for c in boxes}


def keep_colour(m, rows, chart, strength=1.0):
    ratio = MEANS[chart] ** strength
    m.rgb[rows] = np.clip(m.rgb[rows] / ratio, 0, 255)


def frame(m, rows, grain):
    normal, area = m.geometry()
    k = int(np.abs(normal[rows] * area[rows, None]).sum(0).argmax())
    a, b = ((2, 1), (0, 2), (0, 1))[k]
    q = m.p[rows]
    s, t = q[:, :, a], q[:, :, b]
    if grain and (np.ptp(s) > np.ptp(t)) == (grain == "v"):
        s, t = t, s
    return s, t


def wrap(m, rows, chart, metres, *, seed=0, grain=None, inset=3, full=False):
    x, y, w, h = chart
    rng = np.random.default_rng(seeded(seed))
    s, t = frame(m, rows, grain)
    high = metres * (h - 2 * inset) / (w - 2 * inset)
    if full:
        metres, high = max(np.ptp(s), 1e-4), max(np.ptp(t), 1e-4)
    u = (s - s.min()) / max(metres, np.ptp(s))
    v = (t.max() - t) / max(high, np.ptp(t))
    if not full:
        u = u + rng.uniform(0, max(0, 1 - u.max()))
        v = v + rng.uniform(0, max(0, 1 - v.max()))
    m.uv[rows] = np.stack((x + inset + u * (w - 2 * inset), y + inset + v * (h - 2 * inset)), -1)


def split_faces(m, rows):
    normal, _ = m.geometry()
    k = np.abs(normal[rows]).argmax(1)
    sign = normal[rows, k] > 0
    for a in range(3):
        for s in (False, True):
            part = rows[(k == a) & (sign == s)]
            if len(part):
                yield part


def pigment_parts(m, name, *, where=None, cloth=False):
    flat = m.within(*WHITE)
    if where is not None:
        flat &= where
    for piece in m.groups(flat):
        for rows in split_faces(m, piece):
            r, g, b = m.rgb[rows].mean((0, 1))
            seed = (name, int(rows[0]))
            top, low = max(r, g, b), min(r, g, b)
            if top > 214 and r > b * 1.12 and np.ptp(m.p[piece], axis=(0, 1)).max() < 0.5:
                continue
            if g > r * 1.08 and g > b * 1.12 and name in ("rock", "outcrop"):
                wrap(m, rows, growth.LEAVES, 0.5, seed=seed)
                keep_colour(m, rows, growth.LEAVES, 0.9)
            elif cloth and b > r * 1.12:
                wrap(m, rows, CLOTH, 1.1, seed=seed)
                keep_colour(m, rows, CLOTH)
            elif low > 100 and top - low < 78 and r >= b and name not in ("tank", "ac", "pipes", "wire"):
                wrap(m, rows, TRIM, 2.2, seed=seed)
                keep_colour(m, rows, TRIM, 0.8)
            elif r > b * 1.25 and r > g * 1.02:
                wrap(m, rows, LANE, 1.3, seed=seed, grain="v")
                keep_colour(m, rows, LANE)
            elif top - low < 40:
                wrap(m, rows, charts.METAL, 1.3, seed=seed)
                keep_colour(m, rows, charts.METAL)
            else:
                wrap(m, rows, charts.PAINTWOOD, 1.0, seed=seed, grain="u")
                keep_colour(m, rows, charts.PAINTWOOD)


def soften(m, rows, crease):
    normal, area = m.geometry()
    limit = np.cos(np.radians(crease))
    corners = np.rint(m.p[rows].reshape(-1, 3) / 0.002).astype(int)
    _, inverse = np.unique(corners, axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    order = np.argsort(inverse, kind="stable")
    face = np.repeat(rows, 3)
    slot = np.tile(np.arange(3), len(rows))
    for block in np.split(order, np.flatnonzero(np.diff(inverse[order])) + 1):
        near = normal[face[block]]
        weight = (near @ near.T > limit) * area[face[block]][None]
        m.n[face[block], slot[block]] = growth.unit(weight @ near)


def variation(at, seed, scale):
    rng = np.random.default_rng(seeded(seed))
    total = np.zeros(at.shape[:-1])
    for k in range(5):
        wave = rng.normal(0, 1, 3) * scale * (1 + k * 0.7)
        total += np.sin(at @ wave + rng.uniform(0, 6.28)) / (1 + 0.5 * k)
    return total / 2.2


def grounded(m, rows, reach, depth):
    lo = m.box[0][1]
    t = np.clip((m.p[rows][:, :, 1] - lo) / reach, 0, 1)
    m.rgb[rows] *= (1 - depth * (1 - t) ** 1.5)[:, :, None]


def sacks(m, name):
    rows = np.arange(len(m.p))
    middle = (m.box[0] + m.box[1]) / 2
    q = m.p - middle
    angle = np.arctan2(q[:, :, 2], q[:, :, 0]) / (2 * np.pi) + 0.5
    wide = np.ptp(angle, axis=1) > 0.5
    angle[wide] = np.where(angle[wide] < 0.5, angle[wide] + 1, angle[wide])
    x, y, w, h = charts.BURLAP
    turn = np.abs((angle * 2) % 2 - 1)
    v = (m.box[1][1] - m.p[:, :, 1]) / (m.box[1][1] - m.box[0][1])
    m.uv = np.stack((x + 3 + turn * (w - 6), y + 3 + v * (h - 6)), -1)
    grey = m.rgb.mean(2, keepdims=True)
    m.rgb = np.clip(150 + (grey - grey.mean()) * 0.8 + 88, 120, 255) * np.array([1.0, 0.99, 0.96])
    soften(m, rows, 75)
    neck = np.abs(m.p[:, :, 1] - (m.box[0][1] + 0.80 * (m.box[1][1] - m.box[0][1]))) < 0.035
    m.rgb[neck] *= 0.62
    grounded(m, rows, 0.16, 0.45)


def crates(m, name):
    lane = m.within(1792, 1024, 256, 256)
    for piece in m.groups(lane):
        mean = m.rgb[piece].mean((0, 1))
        grey = mean.mean()
        tint = grey + (mean - grey) * 0.72
        for rows in split_faces(m, piece):
            shade = m.rgb[rows].mean() / grey
            m.rgb[rows] = np.clip(tint * 1.16 * np.clip(shade, 0.72, 1.18), 0, 255)
            s, t = frame(m, rows, "u")
            normal, _ = m.geometry()
            if np.ptp(t) > 0.13:
                chart = charts.CRATE_LID if abs(normal[rows[0], 1]) > 0.7 else charts.CRATE_SIDE
                wrap(m, rows, chart, 1.0, grain="u", inset=1, full=True)
            else:
                wrap(m, rows, LANE, 0.8, seed=(name, int(rows[0])), grain="v")
    grounded(m, np.arange(len(m.p)), 0.25, 0.30)




def dry_stones(m, name):
    mask = m.within(1024, 0, 512, 512) | m.within(*TRIM)
    for piece in m.groups(mask):
        rng = np.random.default_rng(seeded(name, *np.rint(m.p[piece].mean((0, 1)) * 20).astype(int).tolist()))
        tone = rng.uniform(0.80, 1.06) * np.array([1.0, rng.uniform(1.0, 1.04), rng.uniform(1.06, 1.2)])
        pale = rng.uniform() < 0.3
        dry = np.zeros(len(m.p), bool)
        for rows in split_faces(m, piece):
            top = m.geometry()[0][rows[0], 1] > 0.6
            wrap(m, rows, RENDER if pale or top else CRAG, 1.5 if pale or top else 0.95, seed=(name, int(rows[0])))
            if pale or top:
                dry[rows] = True
        shade = np.clip(m.rgb[piece].mean(2, keepdims=True) / 185, 0.72, 1.12)
        m.rgb[piece] = np.clip(250 * shade * tone, 0, 255)
        m.rgb[dry] = m.rgb[dry] * [1.0, 0.90, 0.74] * 0.96
        soften(m, piece, 50)
    grounded(m, np.arange(len(m.p)), 0.35, 0.30)


COURSES = ((1030, 268, 498, 50), (1030, 60, 498, 60), (1030, 334, 498, 68))


def masonry(m, name):
    stone = m.within(1024, 0, 512, 512)
    for piece in m.groups(stone):
        for rows in split_faces(m, piece):
            normal, _ = m.geometry()
            q = m.p[rows]
            tall = np.ptp(q[:, :, 1])
            if abs(normal[rows[0], 1]) > 0.9:
                continue
            columns = {}
            for i in rows:
                key = (round(float(m.p[i, :, 1].min()), 2), round(float(m.p[i, :, 1].max()), 2))
                columns.setdefault(key, []).append(i)
            for (low, high), part in columns.items():
                if high - low < 0.62 and tall < 0.62:
                    x, y, w, h = COURSES[seeded(name, low) % len(COURSES)]
                    part = np.array(part)
                    along = np.where(np.abs(normal[part, 0]) > np.abs(normal[part, 2]), 2, 0)
                    across = 2 - along
                    s = np.take_along_axis(m.p[part], along[:, None, None], 2)[:, :, 0]
                    d = np.abs(np.take_along_axis(m.p[part], across[:, None, None], 2)[:, :, 0])
                    u = np.clip((s + 2.3) / 4.6, 0, 1)
                    v = np.clip((high - m.p[part][:, :, 1] + d.max() - d) / max(high - low, 0.3), 0, 1)
                    m.uv[part] = np.stack((x + u * w, y + v * h), -1)
    grey = m.rgb[stone].mean(2, keepdims=True)
    m.rgb[stone] = np.clip((grey + (m.rgb[stone] - grey) * 0.15) * [1.18, 1.22, 1.28], 0, 255)


def furniture(m, name):
    tone = 1 + 0.07 * variation(m.p, name, 6)
    m.rgb = np.clip(m.rgb * tone[:, :, None], 0, 255)
    grounded(m, np.arange(len(m.p)), 0.22, 0.30)


def rocks(m, name):
    rows = np.flatnonzero(m.within(768, 1024, 256, 256))
    soften(m, rows, 38)
    tone = 1 + 0.10 * variation(m.p[rows], name, 1.4)
    grey = m.rgb[rows].mean(2, keepdims=True)
    m.rgb[rows] = np.clip(grey * tone[:, :, None] * [0.92, 0.96, 1.02], 0, 255)
    pigment_parts(m, name.split(".")[0])
    grounded(m, rows, 0.45, 0.35)


def pottery(m, name):
    clay = m.within(1024, 1024, 256, 256)
    rows = np.flatnonzero(clay)
    soften(m, rows, 42)
    grey = m.rgb[rows].mean(2, keepdims=True)
    m.rgb[rows] = grey + (m.rgb[rows] - grey) * 0.3
    white = m.within(*WHITE)
    for piece in m.groups(white):
        r, g, b = m.rgb[piece].mean((0, 1))
        chart, metres = (LANE, 0.7) if max(r, g, b) < 40 else (charts.PAINTWOOD, 0.5) if b > r or g > r * 0.80 else (CLAY, 0.8)
        for part in split_faces(m, piece):
            wrap(m, part, chart, metres, seed=(name, int(part[0])))
        if chart is CLAY:
            m.rgb[piece] = np.clip(m.rgb[piece] / np.array([0.74, 0.62, 0.56]) * 0.92, 0, 255)
    grounded(m, np.arange(len(m.p)), 0.14, 0.35)


def barrels(m, name):
    hoops = m.within(*WHITE)
    for piece in m.groups(hoops):
        for rows in split_faces(m, piece):
            wrap(m, rows, charts.METAL, 0.9, seed=(name, int(rows[0])))
    m.rgb[hoops] = np.clip(m.rgb[hoops] * [1.10, 1.0, 0.92], 0, 255)
    grounded(m, np.arange(len(m.p)), 0.16, 0.35)


def tanks(m, name):
    pigment_parts(m, name.split(".")[0])
    soften(m, np.arange(len(m.p)), 48)


def tile(m, rows, chart, metres, s, t, pitch=(1.0, 1.0)):
    x, y, w, h = chart
    high = metres * h / w
    out = []
    for value, size, period in ((s, metres, pitch[0] * metres), (t, high, pitch[1] * high)):
        low = value.min(1, keepdims=True)
        wide = np.ptp(value, axis=1, keepdims=True)
        room = np.maximum(size - wide, 0)
        start = np.minimum(low % period, room)
        out.append((start + (value - low) * np.minimum(1, size / np.maximum(wide, 1e-6))) / size)
    m.uv[rows] = np.stack((x + 0.5 + out[0] * (w - 1), y + 0.5 + out[1] * (h - 1)), -1)


def around(m, rows, centre=(0.0, 0.0)):
    q = m.p[rows]
    x, z = q[:, :, 0] - centre[0], q[:, :, 2] - centre[1]
    angle = np.arctan2(z, x)
    wide = np.ptp(angle, axis=1) > np.pi
    angle[wide] = np.where(angle[wide] < 0, angle[wide] + 2 * np.pi, angle[wide])
    return angle, np.hypot(x, z)


def facewise(m, rows):
    normal, _ = m.geometry()
    k = np.abs(normal[rows]).argmax(1)
    s, t = np.array([2, 0, 0])[k], np.array([1, 2, 1])[k]
    q = m.p[rows]
    return np.take_along_axis(q, s[:, None, None], 2)[:, :, 0], np.take_along_axis(q, t[:, None, None], 2)[:, :, 0]


def coil(m, rows, centre=(0.0, 0.0)):
    if not len(rows):
        return
    normal, _ = m.geometry()
    angle, radius = around(m, rows, centre)
    y = m.p[rows][:, :, 1]
    level = np.abs(normal[rows, 1]) > 0.8
    across = np.where(level[:, None], radius, y)
    low = across.min(1, keepdims=True)
    span = np.maximum(np.ptp(across, axis=1, keepdims=True), 1e-3)
    along = angle * radius.mean()
    cx, cy, w, h = charts.ROPE
    tile(m, rows, charts.ROPE, 0.52, along, y, (0.125, 1.0))
    m.uv[rows, :, 1] = cy + 1 + (across - low) / span * (h - 2)
    keep_colour(m, rows, charts.ROPE)


def bare(m):
    m.alpha[:] = 255


def straw(m, name):
    rows = np.arange(len(m.p))
    soften(m, rows, 60)
    colour = m.rgb.mean(1)
    strap = (colour[:, 0] > colour[:, 1] * 1.36) if name.startswith("hay.") or name == "hay" else np.zeros(len(rows), bool)
    body = np.flatnonzero(~strap)
    if name.startswith("haystack"):
        angle, radius = around(m, body)
        top = m.box[1][1]
        tile(m, body, charts.STRAW, 1.35, angle * 1.05, top - m.p[body][:, :, 1], (0.5, 1.0))
    else:
        s, t = facewise(m, body)
        tile(m, body, charts.STRAW, 0.95, t, s - m.box[0][0], (0.5, 0.01))
    tone = 1 + 0.08 * variation(m.p, name, 2.6)
    light = np.clip(m.rgb[body].mean(2, keepdims=True) / m.rgb[body].mean(), 0.45, 1.45)
    m.rgb[body] = np.clip(light * tone[body][:, :, None] * [226, 222, 212], 0, 255)
    if strap.any():
        belt = np.flatnonzero(strap)
        for part in split_faces(m, belt):
            wrap(m, part, charts.BURLAP, 0.9, seed=(name, int(part[0])))
        keep_colour(m, belt, charts.BURLAP)
    grounded(m, rows, 0.5, 0.38)
    bare(m)


def cordage(m, name):
    rows = np.arange(len(m.p))
    roped = name.startswith("rope")
    soften(m, rows, 80)
    if roped:
        coil(m, rows)
    tone = 1 + 0.10 * variation(m.p, name, 7)
    m.rgb = np.clip(m.rgb * tone[:, :, None] * ([0.94, 0.95, 0.97] if roped else [0.88, 0.90, 0.95]), 0, 255)
    grounded(m, rows, 0.10, 0.45)
    if roped:
        bare(m)


def ironwork(m, name):
    kind = name.split(".")[0]
    rows = np.arange(len(m.p))
    soften(m, rows, 44)
    mean = m.rgb.mean(1)
    r, g, b = mean.T
    iron = b > r * 1.05
    middle = m.p.mean(1)
    if kind == "bollard":
        cord = (r > b * 1.35) & (middle[:, 1] > 0.11) & (np.hypot(middle[:, 0], middle[:, 2]) < 0.22)
        stone = ~iron & ~cord | (middle[:, 1] < 0.112)
        sets = ((stone, RENDER, 1.4), (iron & ~stone & ~cord, charts.METAL, 0.9))
        coil(m, np.flatnonzero(cord & ~stone))
    elif kind == "lamp":
        glass = (middle[:, 1] > 2.4) & ~iron
        stone = (middle[:, 1] < 0.565) & ~glass
        sets = ((stone, RENDER, 1.3), (~stone & ~glass, charts.METAL, 1.2), (glass, LIME, 3.0))
    elif kind == "solar":
        cells = b > r * 1.5
        x, y, w, h = charts.CELLS
        q = m.p[cells]
        u, v = q[:, :, 0], q[:, :, 1]
        m.uv[cells] = np.stack((x + 1 + (u - u.min()) / np.ptp(u) * (w - 2), y + 1 + (v.max() - v) / np.ptp(v) * (h - 2)), -1)
        m.rgb[cells] = 236 * (0.9 + 0.1 * m.rgb[cells].mean(2, keepdims=True) / m.rgb[cells].mean())
        sets = ((~cells, charts.METAL, 1.6),)
    else:
        sets = lighthouse(m, r, g, b, middle)
    for mask, chart, metres in sets:
        for part in split_faces(m, np.flatnonzero(mask)):
            wrap(m, part, chart, metres, seed=(name, int(part[0])))
        keep_colour(m, np.flatnonzero(mask), chart, 0.8 if chart is RENDER else 1.0)
    tone = 1 + 0.08 * variation(m.p, name, 5)
    m.rgb = np.clip(m.rgb * tone[:, :, None], 0, 255)
    grounded(m, rows, 0.18, 0.30)
    bare(m)


def lighthouse(m, r, g, b, middle):
    blue = b > r * 1.4
    drum = np.hypot(middle[:, 0], middle[:, 2]) < 1.45
    normal, _ = m.geometry()
    quay = ~drum & (middle[:, 1] < 0.3)
    dark = ~blue & (np.maximum(r, g) < 100) & ~quay & (np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b) < 60)
    tower = drum & ~blue & ~dark & (np.abs(normal[:, 1]) < 0.7) & (middle[:, 1] > 0.2)
    angle, _ = around(m, np.flatnonzero(tower))
    y = m.p[tower][:, :, 1]
    cx, cy, w, h = LIME
    turn = np.abs((angle / np.pi) % 2 - 1)
    m.uv[tower] = np.stack((cx + 8 + turn * (w - 16), cy + 8 + np.clip((m.box[1][1] - y) / m.box[1][1], 0, 1) * (h - 16)), -1)
    keep_colour(m, np.flatnonzero(tower), LIME, 0.7)
    rest = ~(blue | dark | tower | quay)
    return (blue, charts.PAINTWOOD, 1.3), (dark, charts.METAL, 1.6), (quay, STONE, 5.2), (rest, RENDER, 3.0)


def linens(m, name):
    rows = np.arange(len(m.p))
    soften(m, rows, 70)
    mean = m.rgb.mean(1)
    middle = m.p.mean(1)
    post = (np.abs(middle[:, 0]) > 1.85) & (mean[:, 0] < 150)
    for part in split_faces(m, np.flatnonzero(post)):
        wrap(m, part, LANE, 1.2, seed=(name, int(part[0])), grain="u")
    cloth = np.flatnonzero(~post)
    s, t = m.p[cloth][:, :, 0], m.p[cloth][:, :, 1]
    x, y, w, h = CLOTH
    tile(m, cloth, (x + 4, y + 4, w - 8, h - 8), 1.2, s + 3, m.box[1][1] - t, (0.01, 1.0))
    keep_colour(m, np.flatnonzero(post), LANE)
    keep_colour(m, cloth, CLOTH)
    bare(m)


def receiver_shade(m):
    leaf = m.leaves
    rng = np.random.default_rng(7)
    spots = np.sqrt(rng.uniform(size=(1200, 1))), rng.uniform(size=(1200, 1))
    weight = np.concatenate((1 - spots[0], spots[0] * (1 - spots[1]), spots[0] * spots[1]), 1)
    p = np.einsum("kv,tvc->tkc", weight, leaf["p"]).reshape(-1, 3)
    uv = np.einsum("kv,tvc->tkc", weight, leaf["uv"]).reshape(-1, 2)
    sheet = growth.sheet()
    solid = sheet[(uv[:, 1] * sheet.shape[0]).astype(int), (uv[:, 0] * sheet.shape[1]).astype(int), 3] > 114
    p = p[solid]
    light = np.array([-0.61, 0.69, -0.39])
    depth = np.maximum(0, -p[:, 2] - 2.14)
    layers = []
    for offset, soft in ((0.12, 5.4), (0.86, 2.0)):
        projected = p[:, :2] + offset * depth[:, None] * light[:2] / light[2]
        xy = np.floor((projected * (1 / 4.5, -1 / 3.75) + [0.5, 1]) * 492).astype(int)
        xy = xy[((xy >= 0) & (xy < 492)).all(1)]
        fine = np.zeros((492, 492))
        fine[xy[:, 1], xy[:, 0]] = 1
        small = fine.reshape(246, 2, 246, 2).mean((1, 3))
        padded = np.pad(small, 40, mode="edge")
        layers.append(charts.blur(padded, soft / 2)[40:-40, 40:-40])
    shade = 0.20 * layers[0] + 0.24 * layers[1]
    return 1 - np.clip(shade, 0, 1)[:, :, None] * [1.0, 0.96, 0.90]


def climbers(m, name, level):
    kind = name.split(".")[0]
    seed = seeded(name)
    if kind == "cube1p":
        growth.vine(m, seed, size=[0.42, 0.66, 0.68][level], flowers=0.55)
    if kind == "cube2c":
        growth.vine(m, seed, size=[0.40, 0.75, 0.80][level], flowers=0.55)
    if kind == "bougain":
        growth.vine(m, seed, size=[0.36, 0.58, 0.76][level], flowers=0.74, outward=(0, 0.1, 1))
    if kind == "lemon":
        growth.crown(m, seed, size=[0.50, 0.86, 0.96][level])
    if kind in ("basil", "geranium"):
        growth.potted(m, seed, bloom=kind == "geranium")


TREATMENTS = {
    "chair": furniture,
    "sack": sacks, "crates": crates, "swall": dry_stones, "rock": rocks, "outcrop": rocks, "pot": pottery, "jar": pottery,
    "basil": pottery, "geranium": pottery, "barrel": barrels, "tank": tanks, "hay": straw, "haystack": straw, "rope": cordage, "nets": cordage,
    "bollard": ironwork, "lamp": ironwork, "light": ironwork, "laundry": linens, "solar": ironwork,
}
PIGMENTED = ("quay", "stair", "block", "boathouse", "windmill", "parasol", "kafe", "taverna", "ac", "awning", "pipes", "wire", "parapet")


def finish(m, name):
    kind, *rest = name.split(".")
    level = int(rest[0][3:]) if rest else 0
    climbers(m, name, level)
    if kind in HOUSES:
        house_walls(m, kind)
        pigment_parts(m, kind)
    elif kind in PIGMENTED:
        if kind in ("boathouse", "parapet"):
            normal, area = m.geometry()
            if kind == "parapet":
                rows = np.flatnonzero(m.within(*WALL) & (np.abs(normal[:, 1]) < 0.74))
                side = np.where(np.abs(normal[rows, 0]) > 0.7, 2, 0)
                u = np.take_along_axis(m.p[rows], side[:, None, None], 2)[:, :, 0] / 4.5 + 0.5
                m.uv[rows] = plaster_uv(LIME, u, 0.01 + (m.box[1][1] - m.p[rows][:, :, 1]) / 3.75)
            even_planes(m, m.within(*WALL) | m.within(*DADO) | m.within(*LIME), normal, area, 0.6)
        if kind in ("quay", "block", "stair"):
            masonry(m, kind)
        pigment_parts(m, kind, cloth=kind == "taverna")
    elif kind in TREATMENTS:
        TREATMENTS[kind](m, name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--atlas", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        raise SystemExit("input and output must differ")
    args.output.mkdir(parents=True, exist_ok=True)
    kinds = HOUSES + ("bougain", "lemon") + PIGMENTED + tuple(TREATMENTS)
    shade = None
    MEANS.update(chart_means(charts.build(args.atlas)))
    for kind in kinds:
        if args.only and kind not in args.only:
            continue
        for path in sorted(args.input.glob(f"{kind}.glb")) + sorted(args.input.glob(f"{kind}.lod?.glb")):
            m = Model(path)
            finish(m, path.stem)
            if path.stem == "cube1p":
                shade = receiver_shade(m)
            m.save(args.output / path.name)
    if args.sheet:
        sheet = charts.build(args.atlas, shade)
        sheet.save(args.output / "islands_harbour.jpg", quality=93, subsampling=0, optimize=True)
        etc_mips(args.output / "islands_harbour.etc", sheet)


if __name__ == "__main__":
    main()
