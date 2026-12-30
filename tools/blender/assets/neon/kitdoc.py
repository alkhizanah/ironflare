import json
import os
import re

WORK = os.path.expanduser(os.environ.get("WORK", "~/ssd/tmp/neon/kit"))
DOC = os.path.expanduser("~/ssd/tmp/neon/KIT.md")
rows = json.load(open(f"{WORK}/kit.json"))
base = open(f"{WORK}/head.md").read()
old = open(DOC).read() if os.path.exists(DOC) else ""
tail = old[old.index("## requests") :] if "## requests" in old else "## requests\n(both helpers write here, newest last)\n"
out = [base, "\n## Pieces\nSizes are lowest to highest corner in metres. Solids are boxes (lowest corner, highest corner); `ramp` means a slope filling that box.\n"]
last = None

for r in rows:
    if r["name"].endswith(("_plum", "_brown", "_green")):
        continue

    if r["group"] != last:
        last = r["group"]
        out.append(f"\n### {last}\n| name | lowest | highest | tris PC / phone / far | note |\n|---|---|---|---|---|\n")

    more = " (also _plum, _brown, _green)" if any(o["name"] == r["name"] + "_plum" for o in rows) else ""
    out.append(f"| {r['name']}{more} | {r['lo']} | {r['hi']} | {r['hd']} / {r['phone']} / {r.get('far', '-')} | {r['note']} |\n")

out.append("\n## Solids\n")

for r in rows:
    if r["name"].endswith(("_plum", "_brown", "_green")) or not r["solids"]:
        continue

    out.append(f"- {r['name']}: " + "; ".join(f"{'ramp ' if s[0] == 'ramp' else ''}({s[1]}, {s[2]}, {s[3]}) to ({s[4]}, {s[5]}, {s[6]})" for s in r["solids"]) + "\n")

out.append("\n## What lights its surroundings\nposition in the model, colour, width x height, strength\n")

for r in rows:
    if r["name"].endswith(("_plum", "_brown", "_green")) or not r["lights"]:
        continue

    out.append(f"- {r['name']}: " + "; ".join(f"glow ({p[0]}, {p[1]}, {p[2]}) {c} {w:g} x {h:g}, {s:g}" for p, c, w, h, s in r["lights"]) + "\n")

out.append(f"\nMachine readable copy of all of this: {WORK}/kit.json\n\n")
open(DOC, "w").write("".join(out) + tail)
print(DOC, len(rows))
