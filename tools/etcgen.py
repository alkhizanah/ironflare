import hashlib
import io
import json
import os
import struct
import sys
from multiprocessing import Pool

if __name__ == "__main__":
    import assetdeps
    assetdeps.ensure()
elif os.environ.get("PYLIB"):
    sys.path.insert(0, os.environ["PYLIB"])

import numpy as np
import etcpak
from PIL import Image, ImageFilter

MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "etcgen.json")
REPO_ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src/client/assets")
COVERAGE_CUT = 0.45
FILTERS = {"L": Image.LANCZOS, "B": Image.BOX, "C": Image.BICUBIC, "R": Image.BILINEAR, "N": Image.NEAREST, "H": Image.HAMMING}


def located(root, rel):
    staged = os.path.join(root, rel)

    return staged if os.path.exists(staged) else os.path.join(REPO_ASSETS, rel)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_glb(path):
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]

    return json.loads(data[20 : 20 + n]), data[20 + n + 8 :]


def glb_image(path, index):
    doc, blob = read_glb(path)
    view = doc["bufferViews"][doc["images"][index]["bufferView"]]
    start = view.get("byteOffset", 0)

    return Image.open(io.BytesIO(blob[start : start + view["byteLength"]]))


def dilate(rgba):
    a = np.asarray(rgba, np.float32) / 255
    alpha = a[:, :, 3:4]
    keep = alpha > 0.02
    rgb = a[:, :, :3] * keep
    weight = keep.astype(np.float32)
    filled = rgb.copy()
    known = weight[:, :, 0] > 0
    acc_rgb, acc_w = rgb, weight

    for radius in (2, 4, 8, 16, 32, 64):
        im = Image.fromarray(np.uint8(np.clip(acc_rgb * 255, 0, 255)))
        wm = Image.fromarray(np.uint8(np.clip(acc_w[:, :, 0] * 255, 0, 255)))
        blurred = np.asarray(im.filter(ImageFilter.BoxBlur(radius)), np.float32) / 255
        bw = np.asarray(wm.filter(ImageFilter.BoxBlur(radius)), np.float32)[:, :, None] / 255
        fill = blurred / np.maximum(bw, 1e-4)
        todo = (~known) & (bw[:, :, 0] > 0.001)
        filled[todo] = fill[todo]
        known |= todo
        acc_rgb = filled * known[:, :, None]
        acc_w = known[:, :, None].astype(np.float32)

    mean = rgb.sum((0, 1)) / max(weight.sum(), 1)
    filled[~known] = mean
    out = np.concatenate([filled, alpha], axis=2)

    return Image.fromarray(np.uint8(np.clip(out * 255 + 0.5, 0, 255)), "RGBA")


def coverage_chain(image, count):
    chain = [image]
    target = (np.asarray(image, np.float32)[:, :, 3] > COVERAGE_CUT * 255).mean()

    while len(chain) < count:
        w, h = chain[-1].size
        arr = np.asarray(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.BOX), np.float32).copy()
        a = arr[:, :, 3]
        lo, hi = 0.25, 8.0

        for _ in range(24):
            s = (lo + hi) / 2
            cover = (np.clip(a * s, 0, 255) > COVERAGE_CUT * 255).mean()

            if cover < target:
                lo = s
            else:
                hi = s

        arr[:, :, 3] = np.clip(a * hi, 0, 255)
        chain.append(Image.fromarray(np.uint8(arr + 0.5), "RGBA"))

    return chain


def float_chain(image, count):
    level = np.asarray(image.convert("RGB")).astype(np.float32) / 255
    levels = [level]

    while len(levels) < count:
        h, w = levels[-1].shape[:2]
        levels.append(levels[-1].reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3)))

    out = []

    for level in levels:
        h, w = level.shape[:2]
        rgba = np.concatenate([np.clip(level * 255 + 0.5, 0, 255).astype(np.uint8), np.full((h, w, 1), 255, np.uint8)], -1)
        out.append(Image.fromarray(rgba, "RGBA"))

    return out


def split_reduce(image):
    return Image.merge(image.mode, [channel.reduce(2) for channel in image.split()])


def mip_chain(image, count, mode):
    if mode == "J":
        from blender.suburb.ground import road_chain
        return road_chain(image, count)

    if mode == "P":
        return float_chain(image, count)

    if mode == "F":
        return coverage_chain(image, count)

    if mode == "S":
        out = [image]

        while len(out) < count:
            out.append(split_reduce(out[-1]))

        return out

    if mode == "D":
        out = [image]

        while len(out) < count:
            out.append(out[-1].reduce(2))

        return out

    out = [image]

    while len(out) < count:
        w, h = out[-1].size
        out.append(out[-1].resize((max(4, w // 2), max(4, h // 2)), FILTERS[mode]))

    return out


def encode(entry, root):
    source = entry["src"]
    path = located(root, source[0])

    if len(source) == 2:
        image = glb_image(path, source[1])
    else:
        image = Image.open(path)

    image = image.convert("RGBA")
    w, h = entry["w"], entry["h"]

    if "alpha" in entry:
        image.putalpha(Image.open(located(root, entry["alpha"])).convert("L"))

    if entry["rf"] == "S":
        while image.size[0] > w:
            image = split_reduce(image)

    if image.size != (w, h):
        image = image.resize((w, h), FILTERS[entry["rf"]])

    chain = mip_chain(image, entry["n"], entry["mf"])
    return encode_chain(chain, entry["rgba"], entry["flag"])


def encode_chain(chain, rgba, flag):
    out = bytearray(b"DFE2") + struct.pack("<HHBB", *chain[0].size, len(chain), flag)

    for level in chain:
        if rgba:
            data = etcpak.compress_etc2_rgba(level.tobytes(), *level.size)
        else:
            data = etcpak.compress_etc2_rgb(level.tobytes(), *level.size)

        out += struct.pack("<I", len(data)) + data

    return bytes(out)


def work(job):
    root, out_root, entry, strict = job
    data = encode(entry, root)
    matches = sha(data) == entry["o"]

    if matches or not (strict or entry.get("required")):
        target = os.path.join(out_root, entry["p"])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        open(target, "wb").write(data)

    return entry["p"], matches


def plan(root, entries):
    cache = {}
    jobs = {}
    candidates = set()

    for entry in entries:
        # Imported sidecars can predate a texture or a change in its mip chain.
        # A matching, pinned recipe takes precedence over stale local copies.
        existing = os.path.join(root, entry["p"])
        if os.path.exists(existing):
            if not entry.get("required") or sha(open(existing, "rb").read()) == entry["o"]:
                continue

        src = located(root, entry["src"][0])

        if not os.path.exists(src):
            continue

        candidates.add(entry["p"])

        if src not in cache:
            cache[src] = sha(open(src, "rb").read())

        if cache[src] == entry["s"] and (not entry.get("alpha") or sha(open(located(root, entry["alpha"]), "rb").read()) == entry["a"]):
            jobs[entry["p"]] = entry

    return list(jobs.values()), sorted(candidates - set(jobs))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]

    if len(args) != 2:
        sys.exit("usage: etcgen.py <assets dir> <out dir> [--strict]")

    root, out_root = args
    strict = "--strict" in flags
    manifest = json.load(open(MANIFEST))
    jobs, stale = plan(root, manifest["entries"])
    workers = int(os.environ.get("ETCGEN_JOBS", os.cpu_count() or 1))
    required = {entry["p"] for entry in manifest["entries"] if entry.get("required")}
    needed = {entry["p"] for entry in jobs}
    missing = sorted(path for path in required - needed if not os.path.isfile(os.path.join(root, path)))

    if missing:
        sys.exit("etcgen: required textures have missing or changed sources: " + ", ".join(missing))

    bad = []

    with Pool(workers) as pool:
        for path, ok in pool.imap_unordered(work, [(root, out_root, e, strict) for e in jobs], chunksize=1):
            if not ok:
                bad.append(path)

    print(f"etcgen: {len(jobs)} generated, {len(bad)} differ from the recorded checksum, {len(stale)} sources changed since the recipe was recorded")

    for path in stale[:10]:
        print(f"etcgen: stale recipe {path}")

    for path in sorted(bad):
        print(f"etcgen: checksum mismatch {path}")

    if bad and (strict or required.intersection(bad)):
        sys.exit(1)


if __name__ == "__main__":
    main()
