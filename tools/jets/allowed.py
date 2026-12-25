import json
import re
import sys

m = json.load(open(sys.argv[1]))
license = (m.get("license") or {}).get("label", "")
text = " ".join([m["name"], m.get("description") or "", " ".join(t["name"] for t in m.get("tags", []))])
author = m["user"]["username"] + " " + m["user"]["displayName"]
faults = []

if license not in ("CC Attribution", "CC0 Public Domain"):
    faults.append(f"license {license}")

if m["faceCount"] < 30000:
    faults.append(f"{m['faceCount']} triangles")

if re.search(r"ripped|extracted from|war ?thunder|ace combat|gta|battlefield|call of duty|project wingman|dcs world|roblox|from the game", text, re.I):
    faults.append("may come from a game: " + re.search(r"ripped|extracted from|war ?thunder|ace combat|gta|battlefield|call of duty|project wingman|dcs world|roblox|from the game", text, re.I).group(0))

if re.search(r"42manako|全斗焕|nazidefenseforceofficial", author, re.I):
    faults.append("author not wanted")

if any(t["name"].lower() == "noai" for t in m.get("tags", [])):
    faults.append("NoAI tag")

print(f"{m['name']} by {author}, {license}, {m['faceCount']} triangles")

if faults:
    sys.exit("not usable: " + ", ".join(faults))
