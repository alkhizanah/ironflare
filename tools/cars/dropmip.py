import struct
import sys

path, most = sys.argv[1], int(sys.argv[2])
data = open(path, "rb").read()
assert data[:4] == b"DFE2"
width, height = struct.unpack("<HH", data[4:8])
mips, at = data[8], 10

while max(width, height) > most and mips > 1:
    at += 4 + struct.unpack("<I", data[at:at + 4])[0]
    width, height, mips = width // 2, height // 2, mips - 1

open(path, "wb").write(b"DFE2" + struct.pack("<HH", width, height) + bytes([mips, data[9]]) + data[at:])
print(path, width, height, mips)
