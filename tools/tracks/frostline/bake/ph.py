import json
import sys
import urllib.request
from pathlib import Path

UA = {"User-Agent": "asset-fetch"}
ROOT = Path.home() / "ssd/frostline/dl"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def save(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(get(url))


def model(name, res):
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    g = files["gltf"][res]["gltf"]
    base = ROOT / "models" / name
    save(g["url"], base / Path(g["url"]).name)

    for rel, info in g["include"].items():
        save(info["url"], base / rel)


def texture(name, res):
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    base = ROOT / "tex" / name

    for key in ("Diffuse", "nor_gl", "Rough", "AO", "Displacement", "arm"):
        if key in files and res in files[key]:
            fmt = files[key][res]
            pick = fmt.get("jpg") or fmt.get("png")
            save(pick["url"], base / Path(pick["url"]).name)


def hdri(name, res):
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    pick = files["hdri"][res]["hdr"]
    save(pick["url"], ROOT / "hdri" / Path(pick["url"]).name)


kind, res = sys.argv[1], sys.argv[2]

for n in sys.argv[3:]:
    try:
        {"model": model, "tex": texture, "hdri": hdri}[kind](n, res)
        print("ok", n, flush=True)
    except Exception as e:
        print("fail", n, e, flush=True)
