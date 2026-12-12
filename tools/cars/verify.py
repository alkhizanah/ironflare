import json
import os
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../.."))
FAST = os.path.expanduser("~/ssd/fast")
SHOTS = os.path.join(FAST, "verify-shots")
COMPONENT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def glb_positions(data):
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    blob = data[20 + n + 8 :]
    pts, tris = [], 0

    for prim in doc["meshes"][0]["primitives"]:
        acc = doc["accessors"][prim["attributes"]["POSITION"]]
        view = doc["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        pts.append(np.frombuffer(blob, np.float32, acc["count"] * 3, start).reshape(-1, 3))
        tris += doc["accessors"][prim["indices"]]["count"] // 3

    return np.concatenate(pts), tris


def old_file(name, part):
    return subprocess.run(["git", "-C", REPO, "show", f"origin/main:src/client/assets/cars/{name}/{part}"], capture_output=True).stdout


def new_file(name, part):
    return open(f"{REPO}/src/client/assets/cars/{name}/{part}", "rb").read()


def voxels(pos, size=0.06):
    return set(map(tuple, np.floor(pos / size).astype(np.int64)))


def kinds():
    fleet = open(f"{REPO}/src/client/fleet.zig").read()
    veh = open(f"{REPO}/src/shared/vehicle.zig").read()
    block = veh[veh.index("pub const specs") : veh.index("pub const count")]
    wheels = re.findall(r"^    \.\{ \.name = \"[^\"]+\"[^\n]*\.wheel = ([\d.]+)", block, re.M)
    spins = dict(re.findall(r'\.dir = "([a-z0-9_]+)"[^\n]*\.rear_spin = ([\d.]+)', fleet))
    out = {}

    for k, name in re.findall(r'\.kind = (\d+), \.dir = "([a-z0-9_]+)"', fleet):
        w = float(wheels[int(k)])
        out[name] = (int(k), w, w / float(spins.get(name, 1)))

    return out


def geometry(name, spec):
    notes = []
    old_pos, old_tris = glb_positions(old_file(name, "body.glb"))
    new_pos, new_tris = glb_positions(new_file(name, "body.glb"))

    if os.path.exists(f"{REPO}/src/client/assets/cars/{name}/wheelF.glb"):
        fleet = open(f"{REPO}/src/client/fleet.zig").read()
        veh = open(f"{REPO}/src/shared/vehicle.zig").read()
        rows = re.findall(r"\.\{ \.\{ \.x = ([-\d.]+), \.y = ([-\d.]+), \.z = ([-\d.]+) \}, \.\{ \.x = ([-\d.]+), \.y = ([-\d.]+), \.z = ([-\d.]+) \} \}", veh[veh.index("pub const axles"):])
        r = [float(v) for v in rows[spec[0]]]
        hm = re.search(r"\.kind = " + str(spec[0]) + r",[^\n]*\.head = vec\(([-\d.]+), ([-\d.]+), ([-\d.]+)\)", fleet)
        head = np.array([float(v) for v in hm.groups()]) if hm else np.zeros(3)
        offs = {"fork.glb": head, "wheelF.glb": np.array(r[:3]), "wheelR.glb": np.array(r[3:])}

        def assemble(get, base):
            pts = [base]

            for part, off in offs.items():
                data = get(name, part)

                if data:
                    pts.append(glb_positions(data)[0] + off)

            return np.concatenate(pts)

        old_pos = assemble(old_file, old_pos)
        new_pos = assemble(lambda n, p: new_file(n, p) if os.path.exists(f"{REPO}/src/client/assets/cars/{n}/{p}") else b"", new_pos)
    olo, ohi = old_pos.min(0), old_pos.max(0)
    nlo, nhi = new_pos.min(0), new_pos.max(0)
    size_err = np.abs((nhi - nlo) - (ohi - olo))
    centre_err = np.abs((nhi + nlo) / 2 - (ohi + olo) / 2)

    if size_err[2] > 0.06 or size_err[0] > 0.06:
        notes.append(f"body size differs from old by {size_err.round(3).tolist()} m")

    if centre_err[0] > 0.05 or centre_err[2] > 0.06:
        notes.append(f"body centre off by {centre_err.round(3).tolist()} m")

    a, b = voxels(new_pos), voxels(old_pos)
    iou = len(a & b) / max(1, len(a | b))
    flipped = voxels(new_pos * np.array([-1, 1, -1]))
    iou_flip = len(flipped & b) / max(1, len(flipped | b))

    if iou_flip > iou:
        notes.append(f"orientation: matches old better turned 180 ({iou_flip:.2f} vs {iou:.2f})")

    wheel_tris = 0

    bike = os.path.exists(f"{REPO}/src/client/assets/cars/{name}/wheelF.glb")
    wheel_parts = (("wheelF.glb", spec[1]), ("wheelR.glb", spec[2])) if bike else (("wheel.glb", spec[1]), ("wheelR.glb", spec[2]))

    if bike and os.path.exists(f"{REPO}/src/client/assets/cars/{name}/fork.glb"):
        wheel_tris += glb_positions(new_file(name, "fork.glb"))[1]

    for part, want in wheel_parts:
        pos, tris = glb_positions(new_file(name, part))
        wheel_tris += tris if bike else 2 * tris
        ext = pos.max(0) - pos.min(0)
        centre = (pos.max(0) + pos.min(0)) / 2
        r = (ext[1] + ext[2]) / 4

        if not (ext[0] < ext[1] * 0.8 and abs(ext[1] - ext[2]) < 0.04 * max(ext[1], ext[2]) + 0.01):
            notes.append(f"{part} not round about the x axis (extent {ext.round(3).tolist()})")

        if abs(r - want) > 0.02:
            notes.append(f"{part} radius {r:.3f} vs spec {want:.3f}")

        if np.abs(centre[1:]).max() > 0.02:
            notes.append(f"{part} not centred on its hub ({centre.round(3).tolist()})")

    glass = 0

    if os.path.exists(f"{REPO}/src/client/assets/cars/{name}/glass.glb"):
        glass = glb_positions(new_file(name, "glass.glb"))[1]

    total = new_tris + wheel_tris + glass

    if total > 30000:
        notes.append(f"over budget: {total}")

    return {"iou": round(iou, 3), "tris": total, "notes": notes}


def shoot(tag, prefix, kind):
    out = f"{SHOTS}/{tag}.png"

    if os.path.exists(out):
        return out

    env = dict(os.environ, HOME=f"{FAST}/hq-home5", DISPLAY=":1", DRI_PRIME="1", DF_HIDDEN="1", DF_TEST="1", DF_MUTE="1", DF_WIN="1280x720", DF_NOHUD="1", DF_MAP="frostline", DF_RACE_AUTO="1", DF_RACE_CAR=str(kind), DF_RACE_NOBOTS="1", DF_SHOTSIM="2", DF_NORIDER="1", DF_SHOT=out)
    log = open(f"{SHOTS}/{tag}.log", "w")
    subprocess.run(["timeout", "300", "nice", "-n", "19", f"{REPO}/tools/gamelock.sh", "./ironflare"], cwd=f"{FAST}/{prefix}/bin", env=env, stdout=log, stderr=subprocess.STDOUT)

    return out


def crop(path):
    im = Image.open(path).convert("RGB")

    return im.crop((440, 330, 840, 590))


def paint(im, ref):
    a = np.asarray(im).astype(np.float32) / 255
    b = np.asarray(ref).astype(np.float32) / 255
    diff = np.abs(a - b).sum(2) > 0.08
    lum = (a @ [0.2126, 0.7152, 0.0722])[diff] if diff.mean() > 0.02 else (a @ [0.2126, 0.7152, 0.0722]).ravel()

    return float(lum.mean()), float((lum > 0.97).mean()), float((lum < 0.04).mean())


def main():
    names = sys.argv[1:]
    table = kinds()
    os.makedirs(SHOTS, exist_ok=True)
    jobs = []

    with ThreadPoolExecutor(3) as pool:
        for n in names:
            k = table[n][0]
            jobs.append((n, pool.submit(shoot, f"old_{n}", "cars-old", k), pool.submit(shoot, f"new_{n}", "cars-faithful-out", k)))

    rows = []
    tiles = []

    for n, fo, fn in jobs:
        res = geometry(n, table[n])
        po, pn = fo.result(), fn.result()

        if not (os.path.exists(po) and os.path.exists(pn)):
            res["notes"].append("no screenshot")
            rows.append((n, res))
            continue

        old_c, new_c = crop(po), crop(pn)
        lo, wo, bo = paint(old_c, new_c)
        ln, wn, bn = paint(new_c, old_c)
        res["lum"] = (round(lo, 2), round(ln, 2))

        if wn > 0.35:
            res["notes"].append(f"blown white: {wn:.0%} of car pixels")

        if bn > 0.45:
            res["notes"].append(f"black: {bn:.0%} of car pixels")

        rows.append((n, res))
        tile = Image.new("RGB", (800, 290), (17, 17, 17))
        tile.paste(old_c, (0, 30))
        tile.paste(new_c, (400, 30))
        d = ImageDraw.Draw(tile)
        verdict = "FAIL: " + "; ".join(res["notes"]) if res["notes"] else "ok"
        d.text((6, 4), f"{n}  OLD | FAITHFUL {res['tris']} tris  iou {res['iou']}  {verdict}"[:130], fill=(255, 80, 80) if res["notes"] else (230, 230, 230))
        tiles.append(tile)

    if tiles:
        cols = 2
        sheet = Image.new("RGB", (800 * cols, 290 * ((len(tiles) + cols - 1) // cols)), (17, 17, 17))

        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % cols) * 800, (i // cols) * 290))

        sheet.save(os.environ.get("SHEET", "/home/siduck/review/436-faithful-cars.png"))

    for n, res in rows:
        print(json.dumps({"car": n, **res}))


main()
