import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))

import etcgen

ASSETS = ROOT / "src/client/assets"
SHARED = dict(flag=0, rgba=False, mf="L", required=True)


def entries(name):
    yield dict(p=f"characters/{name}.card.etc", src=[f"characters/{name}.card.png"], w=512, h=128, n=6, rf="-", **{**SHARED, "flag": 1, "rgba": True})
    yield dict(p=f"characters/{name}.m1.etc", src=[f"characters/{name}.phone.glb", 0], w=1536, h=1536, n=8, rf="L", **SHARED)
    yield dict(p=f"characters/{name}.normal.etc", src=[f"characters/{name}.phone.normal.jpg"], w=640, h=640, n=6, rf="L", **{**SHARED, "mf": "P"})


def main():
    path = ROOT / "tools/etcgen.json"
    made = []

    for name in ("trooper", "heavy", "runner"):
        for entry in entries(name):
            data = etcgen.encode(entry, str(ASSETS))
            (ASSETS / entry["p"]).write_bytes(data)
            made.append({"p": entry["p"], "src": entry["src"], "s": etcgen.sha((ASSETS / entry["src"][0]).read_bytes()), **{k: entry[k] for k in ("w", "h", "n", "flag", "rgba", "rf", "mf")}, "o": etcgen.sha(data), "required": True})

    fresh = {entry["p"] for entry in made}
    lines = [line for line in path.read_text().splitlines() if not any(f'"p":"{p}"' in line for p in fresh)]
    assert lines[-1] == "]}"
    lines[-2] = lines[-2].rstrip(",") + ","
    rows = [json.dumps(entry, separators=(",", ":")) for entry in made]
    text = "\n".join(lines[:-1] + [",\n".join(rows), "]}"]) + ("\n" if path.read_text().endswith("\n") else "")
    json.loads(text)
    path.write_text(text)


if __name__ == "__main__":
    main()
