"""Check exported lift chairs and the roller position for all five game spans.

Run after fit_lift.py with --fit to check the actual span and bank surfaces.
Without --fit only the canonical datum and jaw checks run. The transforms come from
src/client/alpinelift.zig and src/shared/maps/alpine.zig.
"""

import json
import struct
from pathlib import Path

import numpy as np

ROOT = Path.home() / "ssd/ironflare/rebuild323"
WIDTH = 1.82 * 1.3
ROLLER = 9.115 * 1.3
STATIONS = [
    0.344585 + 10.08,
    0.163422 + ROLLER,
    1.449454 + ROLLER,
    3.106811 + ROLLER,
    4.492760 + ROLLER,
    5.387988 + 10.81,
]
CHAIRS = [7.021407, 8.656439, 10.128132, 11.649786, 12.172598]


def positions(path, name=None):
    raw = path.read_bytes()
    (length,) = struct.unpack_from("<I", raw, 12)
    doc = json.loads(raw[20 : 20 + length])
    data = []
    for primitive in doc["meshes"][0]["primitives"]:
        if name and doc["materials"][primitive["material"]]["name"] != name:
            continue
        access = doc["accessors"][primitive["attributes"]["POSITION"]]
        view = doc["bufferViews"][access["bufferView"]]
        assert access["componentType"] == 5126 and access["type"] == "VEC3"
        start = 28 + length + view.get("byteOffset", 0) + access.get("byteOffset", 0)
        data.append(
            np.ndarray(
                (access["count"], 3),
                dtype="<f4",
                buffer=raw,
                offset=start,
                strides=(view.get("byteStride", 12), 4),
            )
        )
    return np.concatenate(data).astype(float)


def check(tier):
    tube = positions(ROOT / "mif" / f"010{tier}.glb", "Carrier | Hawser")
    # Unique circumferential vertices prevent UV seam duplicates adding weight.
    center = np.unique(tube, axis=0).mean(axis=0)
    tower = positions(ROOT / "mif" / f"029{tier}.glb")
    contacts = [
        (x, 9.115 - 0.04466 / 1.3, z) for x in (-1.82, 1.82) for z in (-0.72, -0.25, 0.25, 0.72)
    ]
    errors = [np.linalg.norm(tower - p, axis=1).min() for p in contacts]
    assert max(errors) < 0.0001, errors
    offsets = []
    for i, chair in enumerate(CHAIRS):
        sign = -1 if i % 4 == 0 else 1
        mean = (STATIONS[i] + STATIONS[i + 1]) * 0.5
        scale_y = (mean - (chair + 3.84)) / 0.4
        cable = np.array([sign * WIDTH, mean - 0.4 * scale_y])
        grip = np.array([sign * (1.9 + center[0]), chair + center[1]])
        offsets.append(np.linalg.norm(cable - grip))
    print(
        tier or "-low",
        "max roller datum error mm",
        round(1000 * max(errors), 4),
        "max sleeve offset from midspan mm",
        round(1000 * max(offsets), 4),
    )
    assert max(offsets) < 0.0002, offsets


TIERS = ("", "-medium", "-high")
Z = np.array([-9.0, 2.0, 18.0, 34.0, 50.0, 58.0])
LINE_X = -18.0
BANK = np.array([-0.72, -0.25, 0.25, 0.72]) * 1.3
FIT = ROOT / "lift-fit"


class Mesh:
    """One static indexed primitive. Keep the original packed image and index bytes."""

    def __init__(self, path):
        raw = path.read_bytes()
        magic, version, size, n, tag = struct.unpack_from("<4sIII4s", raw)
        assert (magic, version, size, tag) == (b"glTF", 2, len(raw), b"JSON")
        self.doc = json.loads(raw[20 : 20 + n])
        self.bin = bytearray(raw[28 + n :])
        (node,) = self.doc["nodes"]
        assert not {"matrix", "translation", "scale", "rotation"}.intersection(node)
        (primitive,) = self.doc["meshes"][node["mesh"]]["primitives"]
        self.attrs = primitive["attributes"]
        self.xyz = self.array(self.attrs["POSITION"])
        self.normals = self.array(self.attrs["NORMAL"])
        self.uv = self.array(self.attrs["TEXCOORD_0"])
        self.faces = self.array(primitive["indices"]).reshape(-1, 3)

    def array(self, index):
        acc = self.doc["accessors"][index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[acc["componentType"]])
        stride = dtype.itemsize
        cols = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[acc["type"]]
        return np.ndarray(
            (acc["count"], cols),
            dtype,
            buffer=self.bin,
            offset=view.get("byteOffset", 0) + acc.get("byteOffset", 0),
            strides=(view.get("byteStride", stride * cols), stride),
        )

    def save(self, path):
        for semantic, data in [
            ("POSITION", self.xyz),
            ("NORMAL", self.normals),
            ("TEXCOORD_0", self.uv),
        ]:
            acc = self.doc["accessors"][self.attrs[semantic]]
            for field, fn in [("min", np.min), ("max", np.max)]:
                if field in acc:
                    acc[field] = fn(data, axis=0).tolist()
        j = json.dumps(self.doc, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(j) + len(self.bin), len(j), b"JSON")
        path.write_bytes(header + j + struct.pack("<I4s", len(self.bin), b"BIN\0") + self.bin)


def transform(i):
    """Exact affine map for the existing world placement, with the summit-side yaw."""
    a, b = STATIONS[i : i + 2]
    direction = -1 if i == 4 else 1
    mean = (a + b) * 0.5
    scale = (mean - CHAIRS[i] - 3.84) / 0.4
    return np.array(
        [
            [direction * WIDTH / 1.799, 0, 0, LINE_X],
            [0, scale, direction * (b - a) / 12, mean],
            [0, 0, direction * (Z[i + 1] - Z[i]) / 12, Z[i : i + 2].mean()],
            [0, 0, 0, 1],
        ],
        float,
    )


def path_for(i, tier):
    return FIT / f"span-{i + 1:02d}{tier}.glb"


def cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def surface_gap(lower, upper):
    """Smallest vertical separation over the overlap of two triangulated surfaces.

    For each pair, height difference is affine on the projected overlap polygon.
    Its extrema occur at an original corner or at an edge/edge crossing.
    """
    low = lower[:, :, [0, 2]]
    high = upper[:, :, [0, 2]]
    overlap = (low.max(1)[:, None] >= high.min(1) - 1e-10) & (
        low.min(1)[:, None] <= high.max(1) + 1e-10
    )
    i, j = np.nonzero(overlap.all(2))
    if not len(i):
        return float("inf")
    l, h = low[i], high[j]
    la, hb = lower[i, :, 1], upper[j, :, 1]

    def corners(p, q, v, w):
        u = q[:, 1] - q[:, 0]
        t = q[:, 2] - q[:, 0]
        d = p - q[:, 0:1]
        den = cross(u, t)
        valid = abs(den) > 1e-13
        inv = np.divide(1.0, den, out=np.zeros_like(den), where=valid)[:, None]
        a = cross(d, t[:, None]) * inv
        b = cross(u[:, None], d) * inv
        inside = valid[:, None] & (a >= -1e-8) & (b >= -1e-8) & (a + b <= 1 + 1e-8)
        return (w[:, 0:1] * (1 - a - b) + w[:, 1:2] * a + w[:, 2:3] * b - v)[inside]

    # Vertical boundaries are included through their corners and segment crossings.
    da = np.roll(l, -1, axis=1) - l
    db = np.roll(h, -1, axis=1) - h
    d = h[:, None] - l[:, :, None]
    det = cross(da[:, :, None], db[:, None])
    valid = abs(det) > 1.0e-13
    inv = np.divide(1.0, det, out=np.zeros_like(det), where=valid)
    a = cross(d, db[:, None]) * inv
    b = cross(d, da[:, :, None]) * inv
    ok = valid & (a >= -1.0e-8) & (b >= -1.0e-8) & (a <= 1 + 1.0e-8) & (b <= 1 + 1.0e-8)
    diff = (
        hb[:, None]
        + b * (np.roll(hb, -1, axis=1) - hb)[:, None]
        - la[:, :, None]
        - a * (np.roll(la, -1, axis=1) - la)[:, :, None]
    )
    gaps = np.concatenate([corners(l, h, la, hb), -corners(h, l, hb, la), diff[ok]])
    return float(gaps.min(initial=np.inf))


def load_spans(tier):
    source = Mesh(ROOT / "mif" / f"032{tier}.glb")
    before = []
    after = []
    jaw_errors = []
    jaw = np.unique(positions(ROOT / "mif" / f"010{tier}.glb", "Carrier | Hawser"), axis=0)
    for i, chair in enumerate(CHAIRS):
        mat = transform(i)
        p = source.xyz.astype(float) @ mat[:3, :3].T + mat[:3, 3]
        before.append(p[source.faces])
        mesh = Mesh(path_for(i, tier))
        assert mesh.xyz.shape == source.xyz.shape and np.array_equal(mesh.faces, source.faces)
        assert np.unique(mesh.xyz, axis=0).shape == np.unique(source.xyz, axis=0).shape
        # Index list, winding, albedo and the UV atlas stay in the source layout.
        assert mesh.doc["materials"] == source.doc["materials"]
        for im in source.doc["images"]:
            view = source.doc["bufferViews"][im["bufferView"]]
            k = view.get("byteOffset", 0)
            tex = slice(k, k + view["byteLength"])
            assert mesh.bin[tex] == source.bin[tex]
        assert np.isfinite(mesh.xyz).all() and np.isfinite(mesh.uv).all()
        assert np.allclose(np.linalg.norm(mesh.normals, axis=1), 1.0, atol=1e-5)
        pts = mesh.xyz.astype(float)
        triangles = pts[mesh.faces]
        a, b, c = triangles.transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        assert np.min(np.linalg.norm(normals, axis=1)) > 1.0e-9
        assert np.min((normals[:, None] * mesh.normals[mesh.faces]).sum(2)) > 0
        after.append(triangles)
        # Sample the two jaw ends and the actual center. The carrier contains
        # a solid short cylinder, so the haul rope must run inside its profile.
        sign = -1 if i in (0, 4) else 1
        mid = Z[i : i + 2].mean()
        grip = jaw * [sign, 1, sign] + [LINE_X + sign * 1.9, chair, mid]
        center = grip.mean(0)
        for side in (-1, 1):
            knot = pts[(abs(pts[:, 2] - mid) < 1e-5) & ((pts[:, 0] - LINE_X) * side > 0)]
            assert len(knot)
            axis = (knot.min(0) + knot.max(0)) * 0.5
            assert (
                abs(axis[1] - chair - 3.84) < 3.0e-6 and abs(axis[0] - LINE_X - side * WIDTH) < 3.0e-6
            )
            if side == sign:
                profile = pts[(abs(pts[:, 2] - mid) < 0.26) & ((pts[:, 0] - LINE_X) * side > 0)]
                assert profile[:, 2].min() < grip[:, 2].min() and profile[:, 2].max() > grip[:, 2].max()
                jaw_errors.append(np.linalg.norm(axis[:2] - center[:2]))
                assert jaw_errors[-1] < 3.0e-6
                radius = np.linalg.norm(profile[:, :2] - center[:2], axis=1).max()
                assert radius < 0.064 * np.cos(np.pi / (len(grip) // 2))
        for station in (i, i + 1):
            if station in (0, 5):
                # The pilot and return fairlead retain their authored endpoint overlap.
                q = (p[:, 2] < Z[0]) if station == 0 else (p[:, 2] > Z[-1])
                assert np.allclose(pts[q], p[q], atol=3.0e-6, rtol=0)
        if i:

            def ends(tris):
                a = tris.reshape(-1, 3)
                return np.unique(a[np.abs(a[:, 2] - Z[i]) < 1e-5], axis=0)

            assert len(ends(after[-1])) and np.allclose(
                ends(after[-2]), ends(after[-1]), atol=3.0e-6, rtol=0
            )
    assert len(jaw_errors) == 5
    print(tier or "-low", "max fitted jaw center error mm", round(1000 * max(jaw_errors), 5))
    return source, before, after


def check_fit(tier):
    source, before, after = load_spans(tier)
    pylon = Mesh(ROOT / "mif" / f"029{tier}.glb")
    rows = []
    for station in range(1, 5):
        crown = STATIONS[station]
        tower = pylon.xyz.astype(float)[pylon.faces] * 1.3 + [LINE_X, crown - ROLLER, Z[station]]
        for side in (-1, 1):
            cx = LINE_X + side * WIDTH
            # Include all nearby tower steel, even the crossbeam and axles.
            near = (tower[:, :, 0].min(1) < cx + 0.10) & (tower[:, :, 0].max(1) > cx - 0.10)
            gear = tower[near & (tower[:, :, 1].max(1) > crown - 0.55)]
            below = gear[gear[:, :, 1].max(1) < crown]
            above = gear[gear[:, :, 1].min(1) > crown]
            assert len(below) + len(above) == len(gear), "Steel crosses the running corridor"
            wire = np.concatenate(after[station - 1 : station + 1])
            wire = wire[abs(wire[:, 0, 0] - cx) < 0.1]
            headroom = surface_gap(wire, above)
            assert np.isfinite(headroom) and headroom > 0.025
            assert surface_gap(below, wire) > -5.0e-6
            for dz in BANK:
                z = Z[station] + dz
                # The actual tread is at most 273 mm from the wheel axle in Z.
                tread = below[
                    (abs(below[:, :, 2] - z).max(1) < 0.28) & (abs(below[:, :, 0] - cx).max(1) < 0.15)
                ]
                assert len(tread)
                span = station - (dz < 0)
                old, new = [surface_gap(tread, parts[span]) for parts in (before, after)]
                assert np.isfinite(old) and abs(new) < 5.0e-6, (tier, station, side, dz, old, new)
                rows.append(
                    dict(
                        tier=tier.lstrip("-") or "low",
                        station=station,
                        side=side,
                        z_m=float(z),
                        before_mm=1000 * old,
                        after_mm=1000 * new,
                        bank_overhead_clearance_mm=1000 * headroom,
                    )
                )
    assert len(rows) == 32
    old = [r["before_mm"] for r in rows]
    print(
        tier or "-low",
        len(source.xyz),
        "vertices",
        len(source.faces),
        "triangles per span",
        "32 tread gaps (mm) before",
        round(min(old), 3),
        round(max(old), 3),
        "after max abs",
        round(max(abs(r["after_mm"]) for r in rows), 5),
    )
    return rows


if __name__ == "__main__":
    import sys

    for suffix in TIERS:
        check(suffix)
    if "--fit" in sys.argv:
        report = [row for suffix in TIERS for row in check_fit(suffix)]
        (FIT / "contacts.json").write_text(json.dumps(report, indent=2) + "\n")
