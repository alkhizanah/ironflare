import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import assetdeps


def encode(data, quality, chroma):
    if len(data) < 8192:
        return data
    key = hashlib.sha256(bytes([quality, chroma]) + data).hexdigest()
    target = cache / key
    if target.is_file():
        return target.read_bytes()
    with Image.open(io.BytesIO(data)) as image:
        if image.mode not in ("RGB", "RGBA", "P") or max(image.size) > 16384:
            return data
        alpha = image.has_transparency_data
        rgb = image.convert("RGBA" if alpha else "RGB")
        output = io.BytesIO()
        rgb.save(output, "AVIF", quality=quality, speed=8, max_threads=1,
                 subsampling="4:4:4" if chroma else "4:2:0", codec="aom", autotiling=False)
        payload = (b"IFV4" if alpha else b"IFV3") + output.getvalue()
    if len(payload) >= len(data):
        return data
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
        temp.write(payload)
    os.replace(temp.name, target)
    return payload


def jpeg(data):
    with Image.open(io.BytesIO(data)) as image:
        if image.mode != "RGB" or image.format != "PNG":
            return data
        output = io.BytesIO()
        image.save(output, "JPEG", quality=92, subsampling=0, optimize=True)
        encoded = output.getvalue()
        return encoded if len(encoded) < len(data) else data


def mobile_preview(path):
    with Image.open(path) as image:
        if image.mode != "RGBA":
            return
        lut = [min(255, (v + 2) & ~3) for v in range(256)]
        result = image.point(lut * 3 + list(range(256)))
    result.save(path, compress_level=6)


def model(data, quality, phone=False):
    if data[:4] != b"glTF":
        return data
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+n])
    if not doc.get("images") or len(doc.get("buffers", [])) != 1 or "uri" in doc["buffers"][0]:
        return data
    blob = data[n+28:]
    views = doc["bufferViews"]
    images = {i["bufferView"] for i in doc["images"] if "bufferView" in i}
    channels = set()
    for mat in doc.get("materials", []):
        pbr = mat.get("pbrMetallicRoughness", {})
        maps = mat.get("extras", {}).get("ironflareMaps", [0, -1, -1])
        for index in [mat.get("normalTexture", {}).get("index", -1),
                      pbr.get("metallicRoughnessTexture", {}).get("index", -1), *maps[1:3]]:
            if index >= 0:
                tex = doc["textures"][index]
                channels.add(doc["images"][tex["source"]].get("bufferView"))
    buf = bytearray()
    start = 0
    for i, view in sorted(enumerate(views), key=lambda x: x[1].get("byteOffset", 0)):
        off = view.get("byteOffset", 0)
        end = off + view["byteLength"]
        if off < start or end > len(blob):
            return data
        if i not in images:
            view["byteOffset"] = len(buf) + off - start
            continue
        buf.extend(blob[start:off])
        image = blob[off:end]
        if phone:
            compressed = jpeg(image)
            if compressed != image:
                for entry in doc["images"]:
                    if entry.get("bufferView") == i:
                        entry["mimeType"] = "image/jpeg"
        else:
            compressed = encode(image, quality + (3 if i in channels else 0), i in channels)
        view.update(byteOffset=len(buf), byteLength=len(compressed))
        buf.extend(compressed)
        buf.extend(bytes((end - off - len(compressed)) % 4))
        start = end
    if not start or len(buf) == start:
        return data
    buf.extend(blob[start:])
    doc["buffers"][0]["byteLength"] -= len(blob) - len(buf)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(buf), len(meta), b"JSON") +
            meta + struct.pack("<I4s", len(buf), b"BIN\0") + buf)


def process(path):
    relative = path.relative_to(root)
    folder = relative.parts[0]
    if mobile:
        if folder == "ui" and path.suffix == ".png" and relative.parts[1] in ("vehicles", "drones", "jets", "ships"):
            mobile_preview(path)
        elif folder == "cars" and path.suffix == ".glb" and relative.parts[1] in ("battle_tank", "strela", "launcher"):
            data = path.read_bytes()
            result = model(data, 0, phone=True)
            if result != data:
                path.write_bytes(result)
        return
    if relative.as_posix() == "props/islands/quay.hd.glb" or relative.parent.as_posix() == "textures/matlib":
        return
    if folder in ("tracks", "sky") or path.suffix not in (".glb", ".png", ".jpg"):
        return
    data = path.read_bytes()
    quality = 50 if folder in ("props", "cars", "guns") else 55
    if relative.parent.as_posix() == "textures/terrain" or folder == "flora":
        quality = 60
    if path.suffix == ".glb":
        result = model(data, quality)
    elif path.name == "finish.png" or path.name.endswith(".mask.png"):
        # Independent ORM channels and character dye masks need full chroma
        # resolution. Subsampling spreads metal and tint across UV seams.
        result = encode(data, 75, True)
    else:
        packed = any(k in path.name for k in ("_n.", ".n", ".k", "_normal", "relief", ".mat"))
        if folder == "textures" and path.suffix == ".png":
            return
        result = encode(data, quality + (3 if packed else 0), packed)
    if result != data:
        path.write_bytes(result)


if __name__ == "__main__":
    mobile = sys.argv[2] == "android"
    assetdeps.ensure(pinned=not mobile)
    from PIL import Image
    root = Path(sys.argv[1])
    if not mobile:
        libs = Path(Image.__file__).resolve().parents[1]
        decoder, = (libs / "pillow.libs").glob("libavif-*.so.16.*")
        license_file, = libs.glob("pillow-*.dist-info/licenses/LICENSE")
        shutil.copyfile(decoder, root / "libavif.so.16")
        shutil.copyfile(license_file, root / "libavif.LICENSE")
        version = hashlib.sha256(b"avif-v1" + assetdeps.REQUIREMENTS.read_bytes()).hexdigest()[:16]
        cache = Path(os.environ.get("ZIG_LOCAL_CACHE_DIR", ".zig-cache")) / "compact" / version
        cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        list(pool.map(process, root.rglob("*")))
