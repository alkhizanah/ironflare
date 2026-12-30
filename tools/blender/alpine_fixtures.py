"""Rebuild the Alpine street-prop HD series including its texture-sharing LODs.

python3 tools/blender/alpine_fixtures.py ~/ssd/ironflare/rebuild323/round-alpine-20261230 OUTPUT
Pass --check to verify OUTPUT byte for byte. Requires Python, Pillow and NumPy.
The input digest protects the component and UV assumptions, including which
surfaces are snow caps. Vertex order is stable so the AO sidecars stay aligned.
"""

import argparse
import hashlib
import io
from pathlib import Path

import numpy as np
from alpine_frontier_relief import buf, decode, encode, get, put, texture, unit
from PIL import Image, ImageFilter

SOURCE = "9dc63cfd60d6cea97b29a7e731e6c1d4efdcb028787a93567ba0dd97d2e10b01"
NAMES = ("cone", "kitbox", "lantern", "poles", "post", "rails", "shed", "stool")
TIERS = ("", ".lod", ".lod1", ".lod2")
# Vertex material tags from finish.zig. Keep unpacked color and snow intact.
WOOD, ENAMEL, GLASS = 250, 252, 248


def components(pos, idx):
    # UV seams and hard edges duplicate vertices at the same location.
    inv = np.unique(pos.round(5), axis=0, return_inverse=True)[1].ravel()
    links = list(range(len(pos)))

    def root(i):
        while i != links[i]:
            i = links[i]
        return i

    for a, b, c in inv[idx]:
        links[root(a)] = links[root(b)] = root(c)
    groups = {}
    for i, k in enumerate(inv):
        groups.setdefault(root(k), []).append(i)
    return [np.array(ids) for ids in groups.values()]


def planar(p, n):
    # Each flat face of these boxes has its own normal and four UV vertices.
    axis = abs(n).argmax(1)
    q = (p - p.min(0)) / np.maximum(np.ptp(p, axis=0), 0.001)
    return np.where(axis == 0, q[:, 2], q[:, 0]), 1 - np.where(axis == 1, q[:, 2], q[:, 1])


def remap(name, pos, nrm, uv, col, idx):
    flips = 0
    if name == "shed":
        # The roof underside is an intentional single-sided surface. Only
        # soften the facets of the eight chamfered posts and cross-beams.
        for g in components(pos, idx):
            p = pos[g]
            size = np.ptp(p, axis=0)
            if size[1] > 3.5 and size[0] < 0.24 and p[:, 2].min() > 1.6:
                # The facade uprights get their own metal shoes and straps
                # in the unused masonry strip. The original roof is separate.
                face = g[nrm[g, 2] > 0.91]
                centre = 0.5 * (p[:, 0].max() + p[:, 0].min())
                uv[face, 0] = (48 + (2.72 - pos[face, 1]) * 515) / 2048
                uv[face, 1] = (652 + (pos[face, 0] - centre) * 585) / 2048
            if len(g) != 48 or size.max() < 2.5:
                continue
            axis = np.ptp(p, axis=0).argmax()
            diff = (p - (p.max(0) + p.min(0)) * 0.5) / np.maximum(np.ptp(p, axis=0), 0.001)
            diff[:, axis] = 0
            side = abs(nrm[g, axis]) < 0.2
            nrm[g[side]] = unit(nrm[g[side]] + 0.22 * diff[side])
        col[:, 3] = WOOD
        return flips
    for g in components(pos, idx):
        p = pos[g]
        size = np.ptp(p, axis=0)
        local = uv[g] * 512
        if local[:, 1].mean() > 256:
            # The original cone snow cut right through the rubber base.
            # Bank it against the boot and keep the base on the ground.
            if name == "cone":
                pos[g, 1] *= 0.69
                pos[g, 2] += 0.012 * (1 - (p[:, 2] / 0.275) ** 2)
            continue  # Snow has its own UV quadrant.
        if name == "kitbox":
            u, v = planar(p, nrm[g])
            if size[1] > 0.5:
                uv[g] = np.column_stack((10 + 222 * u, 10 + 232 * v)) / 512
                sides = g[abs(nrm[g, 2]) < 0.9]
                us, vs = planar(pos[sides], nrm[sides])
                uv[sides] = np.column_stack((271 + 210 * us, 83 + 157 * vs)) / 512
                # Pressed steel tapers to a slightly recessed foot.
                foot = g[p[:, 1] < 0]
                pos[foot, 0] *= 0.97
                pos[foot, 2] *= 0.96
            else:
                uv[g] = np.column_stack((272 + 220 * u, 16 + 36 * v)) / 512
                rim = g[p[:, 1] > 0.65]
                pos[rim, 0] *= 0.985
                pos[rim, 2] *= 0.98
            col[g, 3] = ENAMEL
            continue
        if name == "lantern" and size.max() < 0.34:
            u, v = planar(p, nrm[g])
            if local[:, 1].mean() < 60:
                uv[g] = np.column_stack((394 + 106 * u, 326 + 174 * v)) / 512
                col[g, 3] = GLASS
            else:
                uv[g] = np.column_stack((404 + 92 * u, 273 + 35 * v)) / 512
                col[g, 3] = ENAMEL
            continue
        # Cone boot and shell, round timbers and the lantern's bracket were
        # authored inside out. Treat by part, never by negative volume alone:
        # a flat LOD or the shed soffit would give ambiguous signs.
        mask = np.isin(idx[:, 0], g)
        idx[mask] = idx[mask][:, [0, 2, 1]]
        nrm[g] *= -1
        flips += int(mask.sum())
        if name == "cone":
            if size[1] > 0.1:
                # Use height, not the old 20px swatch, for uninterrupted tape.
                uv[g, 0] = (0.5 + p[:, 0] * 1.7) * 0.4
                uv[g, 1] = (10 + 232 * (0.86 - p[:, 1]) / 0.83) / 512
                col[g, 3] = ENAMEL
            else:
                uv[g, 0] = (381 + 420 * p[:, 0]) / 512
                uv[g, 1] = (32 + 1500 * (0.035 - p[:, 1])) / 512
            continue
        if name == "lantern" and size.max() < 0.5:
            u, v = planar(p, nrm[g])
            uv[g] = np.column_stack((404 + 92 * u, 273 + 35 * v)) / 512
            col[g, 3] = ENAMEL
            continue
        col[g, 3] = WOOD
        axis = int(size.argmax())
        # The end-grain discs are already unwrapped. Reuse them on every
        # level. Orient the fiber with the timber, removing wrap reversals.
        end = (local[:, 0] > 256) & (local[:, 0] < 384) & (local[:, 1] > 128)
        uv[g[end], 1] += 128 / 512
        side = g[~end]
        extent = (pos[side, axis] - p[:, axis].min()) / size[axis]
        # Match the polar coordinate along the length. The old UVs reset
        # independently on every ring, kinking longitudinal checks.
        transverse = 0 if axis == 1 else 1
        ring = pos[side]
        ends = [ring[extent < 0.035], ring[extent > 0.965]]
        if all(len(end) for end in ends):
            lo, hi = [(end.min(0) + end.max(0)) / 2 for end in ends]
            delta = ring - (lo + (hi - lo) * extent[:, None])
            delta[:, axis] = 0
            across = np.arccos(np.clip(unit(delta)[:, transverse], -1, 1)) / np.pi
        else:
            across = np.arccos(np.clip(nrm[side, transverse], -1, 1)) / np.pi
        u = 8 + 496 * extent
        if name == "rails" and axis == 1:
            u = 52 + 388 * extent
        if name == "stool":
            u = 143 + 315 * extent
        uv[side] = np.stack((u, 6 + 244 * across), axis=1) / 512
    return flips


def profile(d, w=1.4):
    a = np.clip(0.5 - d / (2 * w), 0, 1)
    return a * a * (3 - 2 * a)


def bead(d, w=1.75):
    return np.sqrt(np.maximum(0, 1 - (d / w) ** 2))


def rect(x, y, l, t, r, b, rad):
    a, bx = abs(x - (l + r) * 0.5) - (r - l) * 0.5 + rad, abs(y - (t + b) * 0.5) - (b - t) * 0.5 + rad
    return np.hypot(np.maximum(a, 0), np.maximum(bx, 0)) + np.minimum(np.maximum(a, bx), 0) - rad


def blend(base, mask, color):
    base += (np.asarray(color) - base) * np.asarray(mask)[..., None]


def carved(im):
    pic = im.convert("L")
    a = np.asarray(pic, dtype="f")
    return np.clip((a - np.asarray(pic.filter(ImageFilter.GaussianBlur(3)), dtype="f")) / 47, -1, 1)


def small(name, original, timber):
    # The old shared page reserved half its area for unused stone and swatches.
    # Repack within 512px, keeping the lower-left snow quadrant unmoved.
    c = np.full((512, 512, 3), 65, dtype="f")
    c[256:, :256] = np.asarray(original)[256:, :256]
    z = np.zeros(c.shape[:2], dtype="f")
    x, y = np.meshgrid(np.arange(512, dtype="f") + 0.5, np.arange(512, dtype="f") + 0.5)
    if name == "cone":
        face = c[:256, :240]
        h = z[:256, :240]
        v = y[:256, :240]
        face[:] = [225, 146, 26]
        for t, b in ((62, 87), (137, 172)):
            d = abs(v - (t + b) * 0.5) - (b - t) * 0.5
            blend(face, profile(d), [227, 224, 205])
            h += 0.7 * profile(d) + 0.23 * bead(d - 1.6)
        blend(face, profile(v - 16), [64, 60, 51])
        h += 0.78 * bead(v - 18, 2.1) + 0.85 * bead(v - 233, 3)
        blend(face, np.clip((v - 189) / 63, 0, 1) ** 2 * 0.65, [108, 70, 38])
        c[:256, 256:] = [58, 56, 55]
        z[:256, 256:] = 0.83 * bead(y[:256, 256:] - 45, 3) + 0.8 * bead(y[:256, 256:] - 96, 3)
    elif name == "kitbox":
        face = c[:256, :256]
        h = z[:256, :256]
        u, v = x[:256, :256], y[:256, :256]
        face[:] = [70, 81, 82]
        d = rect(u, v, 26, 32, 216, 211, 10)
        h += -1.45 * profile(d, 3) + 0.72 * bead(d - 4, 2)
        blend(face, profile(d), [60, 71, 73])
        for yy in (91, 113, 135, 157):
            d = rect(u, v, 49, yy, 193, yy + 9, 4)
            h += 1.25 * profile(d, 2) - 0.63 * bead(d - 2)
            blend(face, profile(d, 2), [80, 91, 91])
        for xx in (49, 193):
            d = rect(u, v, xx - 9, 12, xx + 9, 53, 2)
            h += 1.86 * profile(d) + 0.55 * bead(v - 28) * profile(d)
            blend(face, profile(d), [146, 135, 108])
            for yy in (20, 46):
                a = np.hypot(u - xx, v - yy)
                blend(face, profile(a - 3), [52, 57, 55])
                h += 0.72 * bead(a - 2)
        for yy in (69, 193):
            for xx in (36, 206):
                a = np.hypot(u - xx, v - yy)
                h += 0.91 * profile(a - 3)
                blend(face, profile(a - 3), [125, 130, 126])
        d = rect(x[72:256, 256:], y[72:256, 256:], 291, 96, 461, 222, 10)
        c[72:256, 256:] = [70, 81, 82]
        z[72:256, 256:] = -1.24 * profile(d, 2) + 0.46 * bead(d - 3, 1.5)
        grip = rect(x[72:256, 256:], y[72:256, 256:], 329, 117, 423, 134, 6)
        blend(c[72:256, 256:], profile(grip), [40, 47, 49])
        z[72:256, 256:] += 0.84 * bead(grip - 2, 1.8) - 1.22 * profile(grip)
        c[:72, 256:] = [94, 100, 98]
        z[:72, 256:] = 0.9 * bead(y[:72, 256:] - 45, 2)
    else:
        # Source the actual cracked Alpine boards and a sawn end from the shed.
        board = timber.crop((8, 1664, 1555, 1908)).resize((512, 256), Image.Resampling.LANCZOS)
        end = timber.crop((0, 1910, 136, 2046)).resize((128, 128), Image.Resampling.LANCZOS)
        rgb = np.asarray(board, dtype="f")
        grey = rgb.mean(2, keepdims=True)
        c[:256] = (rgb * 0.62 + grey * 0.38) * 1.12 + 7
        z[:256] = carved(board) * 0.9
        c[256:384, 256:384] = np.asarray(end, dtype="f")
        z[256:384, 256:384] = carved(end) * 0.73
        if name in ("rails", "post", "lantern", "poles"):
            # Forged bands, or a pair of contrasting guide marks on snow poles.
            spans = {"rails": (36, 475), "post": (444,), "lantern": (452,), "poles": (426, 456)}
            for at in spans[name]:
                d = abs(x[:256] - at) - (10 if name == "poles" else 6)
                h = profile(d, 1.4)
                color = (
                    ([186, 79, 36] if at == 426 else [217, 204, 168]) if name == "poles" else [65, 67, 65]
                )
                blend(c[:256], h, color)
                z[:256] += 1.2 * h + 0.39 * bead(d + 2, 1.2)
                if name != "poles":
                    for cy in range(22, 255, 56):
                        a = np.hypot(x[:256] - at, y[:256] - cy)
                        blend(c[:256], profile(a - 3), [141, 136, 121])
                        z[:256] += 0.97 * profile(a - 3)
        if name == "lantern":
            u = x[318:, 386:]
            v = y[318:, 386:]
            d = rect(u, v, 397, 330, 497, 496, 4)
            glass = c[318:, 386:]
            glass[:] = [76, 66, 53]
            light = np.exp(-(((u - 447) / 64) ** 2 + ((v - 405) / 96) ** 2))
            blend(glass, profile(d), np.array([181, 144, 87]) + light[..., None] * [72, 84, 93])
            z[318:, 386:] = 0.19 * np.cos(u * 0.77) * profile(d) + 1.21 * bead(d, 2)
            for yy in (359, 469):
                blend(glass, profile(abs(v - yy) - 2.3), [65, 61, 53])
                z[318:, 386:] += 1.12 * bead(v - yy, 3)
            c[256:318, 386:] = [58, 60, 61]
            z[256:318, 386:] = 0.76 * bead(y[256:318, 386:] - 279, 2) + 0.76 * bead(
                y[256:318, 386:] - 303, 2
            )
    return c, z


def jpeg(array, q):
    stream = io.BytesIO()
    Image.fromarray(array.clip(0, 255).astype("uint8")).save(
        stream, format="JPEG", quality=q, optimize=True, subsampling=0
    )
    return stream.getvalue()


def maps(name, timber, j, b, parts):
    if name == "shed":
        # Incise the checks and plank reveals on the original 2k unwrap.
        # The unused strip at y=510..795 holds the front post face only.
        z = carved(timber) * 0.73
        color = np.array(timber, dtype="f")
        patch = timber.crop((16, 1749, 2016, 1826)).resize((2048, 250), Image.Resampling.LANCZOS)
        bit = color[528:778]
        bit[:] = np.asarray(patch)
        z[528:778] = carved(patch) * 1.27
        u, v = np.meshgrid(np.arange(2048, dtype="f") + 0.5, np.arange(528, 778, dtype="f") + 0.5)
        # Recess the washer into the bracket and lift the hexagonal head.
        for x0 in (130, 1328):
            d = abs(u - x0) - 42
            blend(bit, profile(d), [68, 71, 71])
            z[528:778] += profile(d, 3) * 2.21 + 0.72 * bead(d + 6, 2)
            radius = np.hypot(u - x0, v - 652)
            head = np.maximum(abs(u - x0), abs(u - x0) * 0.5 + abs(v - 652) * 0.866) - 11
            blend(bit, profile(radius - 19), [116, 119, 113])
            blend(bit, profile(head), [151, 152, 140])
            z[528:778] += 0.88 * bead(radius - 17, 2.4) + 1.92 * profile(head, 2)
        parts[j["images"][0]["bufferView"]] = jpeg(color + 0.5, 89)
        a = np.asarray(timber.convert("L"))
        z[810:1658, :1830] -= 0.53 * profile(a[810:1658, :1830].astype("f") - 42, 12)
    else:
        color, z = small(name, texture(j, b, 0), timber)
        parts[j["images"][0]["bufferView"]] = jpeg(color + 0.5, 92)
    dy, dx = np.gradient(z)
    nr = np.stack((-dx, -dy, np.ones_like(dx)), axis=2)
    if name == "shed":
        nr = nr.reshape(1024, 2, 1024, 2, 3).mean((1, 3))
    normal = jpeg(unit(nr) * 127.5 + 128, 89)
    j["materials"][0]["normalTexture"] = {"index": len(j["textures"])}
    j["textures"].append({"source": len(j["images"])})
    j["images"].append({"bufferView": len(parts), "mimeType": "image/jpeg"})
    j["bufferViews"].append({"buffer": 0})
    parts.append(normal)


def bake(src, timber):
    name = src.name.split(".")[0]
    j, b = decode(src.read_bytes())
    parts = [buf(k, j, b) for k in range(len(j["bufferViews"]))]
    m = j["meshes"][0]["primitives"][0]
    keys = [m["attributes"][key] for key in ["POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"]] + [
        m["indices"]
    ]
    p, n, uv, col, indices = [get(k, j, b) for k in keys]
    orig_tri = np.sort(indices.reshape(-1, 3), axis=1)
    bounds = np.array([p.min(0), p.max(0)])
    flips = remap(name, p, n, uv, col, indices.reshape(-1, 3))
    if not np.array_equal(orig_tri, np.sort(indices.reshape(-1, 3), axis=1)):
        raise ValueError(f"Unexpected topology change in {src.name}")
    if not np.allclose(bounds, [p.min(0), p.max(0)], atol=0.001):
        raise ValueError(f"Unexpected change to bounds in {src.name}")
    if not np.allclose(np.linalg.norm(n, axis=1), 1, atol=0.001):
        raise ValueError(f"Non-unit normal in {src.name}")
    assert np.isfinite(n).all() and np.min(uv) >= 0 and np.max(uv) <= 1
    for key, value in zip(keys, [p, n, uv, col, indices]):
        put(j, parts, key, value)
    if j.get("images"):
        maps(name, timber, j, b, parts)
    return encode(j, parts), flips


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = sorted(args.source / (name + ".hd" + tier + ".glb") for name in NAMES for tier in TIERS)
    if (
        args.output.resolve() == args.source.resolve()
        or hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest() != SOURCE
    ):
        raise SystemExit("Use the original 32 HD files as the separate source.")
    shed = texture(*decode((args.source / "shed.hd.glb").read_bytes()), 0).convert("RGB")
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for f in files:
        result, reversed_faces = bake(f, shed)
        dest = args.output / f.name
        if args.check:
            if dest.read_bytes() != result:
                raise SystemExit(f"Different output for {f.name}")
        else:
            dest.write_bytes(result)
        print(f.name, reversed_faces, len(result) - f.stat().st_size)
