import json
import struct
import sys

for path in sys.argv[1:]:
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20 : 20 + n])
    rest = b[20 + n :]

    for m in j.get("materials", []):
        m["doubleSided"] = False

        if m.get("alphaMode") == "BLEND":
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = 0.5

    s = json.dumps(j, separators=(",", ":")).encode()
    s += b" " * ((4 - len(s) % 4) % 4)
    total = 12 + 8 + len(s) + len(rest)
    open(path, "wb").write(b[:8] + struct.pack("<I", total) + struct.pack("<I", len(s)) + b"JSON" + s + rest)
    print("fixed", path)
