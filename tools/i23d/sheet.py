import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = {
    "apc": {"ref": [42, 24], "side": [90, 4], "back": [220, 22]},
    "revuelto": {"ref": [-38, 8], "side": [-90, 3], "back": [145, 18]},
    "f1": {"ref": [36, 20], "side": [90, 3], "back": [215, 20]},
    "bike": {"ref": [60, 8], "side": [90, 3], "back": [235, 18]},
}
W, H = 400, 300


def blender(jobs, tmp):
    path = os.path.join(tmp, "jobs.json")
    json.dump(jobs, open(path, "w"))
    cmd = [os.path.expanduser("~/projects/ironflare/tools/blenderlock.sh"), "env", "PATH=/usr/bin:/bin", "blender", "-b", "--factory-startup", "--python", os.path.join(HERE, "render.py"), "--", path]

    while True:
        r = subprocess.run(cmd, capture_output=True, text=True)

        if r.returncode != 75:
            break

        print("blenderlock: RAM tight, waiting", flush=True)
        time.sleep(30)

    print("\n".join(l for l in r.stdout.splitlines() if l.startswith(("DONE", "FAIL"))), flush=True)


def tile(path, label, out):
    src = path if path and os.path.exists(path) else None
    text = (label if src or not label else label + " (n/a)").replace(":", "\\:").replace("'", "") or " "
    draw = f"drawtext=text='{text}':x=8:y=8:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=4"

    if src:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x0d0d0e,{draw}"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vf", vf, "-pix_fmt", "rgb24", "-frames:v", "1", out])
    else:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0d0d0e:s={W}x{H}", "-vf", draw, "-pix_fmt", "rgb24", "-frames:v", "1", out])

    return out


def grid(rows, out):
    lines = []

    for i, row in enumerate(rows):
        ins = sum([["-i", p] for p in row], [])
        line = f"{out}.row{i}.png"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", f"hstack={len(row)}", "-frames:v", "1", line])
        lines.append(line)

    ins = sum([["-i", p] for p in lines], [])
    flt = f"vstack={len(lines)}" if len(lines) > 1 else "null"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", flt, "-q:v", "3", "-pix_fmt", "rgb24", "-frames:v", "1", out])

    for p in lines:
        os.remove(p)


def main():
    cfg = json.load(open(sys.argv[1]))
    tmp = cfg["tmp"]
    os.makedirs(tmp, exist_ok=True)
    jobs = []

    for img, rows in cfg["images"].items():
        v = VIEWS[img]

        for r in rows:
            key = f"{tmp}/{img}_{r['label'].replace(' ', '_').replace('/', '-')}"
            r["key"] = key

            if r.get("geo"):
                jobs.append({"glb": r["geo"], "out": key + "_geo", "mode": "geo", "views": v, "rot": r.get("rot", (0, 0, 0))})

            if r.get("wire"):
                jobs.append({"glb": r["wire"], "out": key + "_wire", "mode": "wire", "views": {"ref": v["ref"]}, "rot": r.get("rot", (0, 0, 0))})

            if r.get("tex"):
                jobs.append({"glb": r["tex"], "out": key + "_tex", "mode": "tex", "views": {"ref": v["ref"], "back": v["back"]}})

    blender(jobs, tmp)

    for img, rows in cfg["images"].items():
        lines = []

        for r in rows:
            k = r["key"]
            n = r.get("note", "")
            cells = [
                tile(cfg["refs"][img], f"{r['label']}  {n}", k + "_t0.png"),
                tile(k + "_geo_ref.png", "geometry ref view", k + "_t1.png"),
                tile(k + "_geo_side.png", "geometry side", k + "_t2.png"),
                tile(k + "_geo_back.png", "geometry rear 3/4", k + "_t3.png"),
                tile(k + "_wire_ref.png", "16k decimated wire", k + "_t4.png"),
                tile(k + "_tex_ref.png", "textured ref view", k + "_t5.png"),
                tile(k + "_tex_back.png", "textured rear 3/4", k + "_t6.png"),
            ]
            lines.append(cells)

        out = os.path.join(cfg["out"], f"{cfg['name']}_{img}.jpg")
        grid(lines, out)
        print("SHEET", out, flush=True)

    if not cfg.get("keep"):
        for f in os.listdir(tmp):
            os.remove(os.path.join(tmp, f))


if __name__ == "__main__":
    main()
