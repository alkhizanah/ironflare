"""Read the existing Zig kits and their shipped prop data."""

import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAPS = ROOT / "src/shared/maps"
PROPS = ROOT / "src/client/assets/props"
THEMES = {
    "alpine": ((171, 184, 196), (174, 188, 200), (130, 147, 153)),
    "construction": ((199, 159, 91), (147, 127, 102), (131, 122, 108)),
    "desert": ((208, 162, 98), (160, 124, 81), (150, 110, 73)),
    "forest": ((124, 159, 100), (112, 124, 82), (132, 113, 88)),
    "islands": ((121, 182, 183), (153, 144, 107), (163, 148, 116)),
    "japan": ((180, 151, 125), (134, 143, 108), (124, 128, 120)),
}


class ForgeError(ValueError):
    """A recipe, asset, or output path requires attention."""


@dataclass(frozen=True)
class Asset:
    kit: str
    name: str
    index: int
    path: Path
    scale: float
    collide: str
    group: str
    low: tuple
    high: tuple
    footprint: str = ""
    # Local x0, z0, x1, z1, y0, y1, with an optional ramp direction.
    blocks: tuple = field(default_factory=tuple)
    width: float = 0
    depth: float = 0

    @property
    def key(self):
        return f"{self.kit}/{self.name}"


def table_body(source, pattern):
    match = re.search(pattern + r"\s*\{(.*?)^};", source, re.S | re.M)
    return match[1] if match else ""


def vectors(source):
    return tuple(
        tuple(float(number.strip()) for number in match.split(","))
        for match in re.findall(r"\.\{([^{}]+)\}", source)
        if match.strip()
    )


@cache
def read_kit(kit):
    source = (MAPS / f"{kit}_kit.zig").read_text()
    names = re.findall(r"^\s*(\w+),\s*$", table_body(source, r"pub const K = enum"), re.M)
    entries = re.findall(
        r'\.file = "([^"]+)", \.scale = ([\d.]+), \.collide = \.(\w+), \.group = \.(\w+),'
        r"[^\n]*?\.min = \.\{([^}]+)\},\s*\.max = \.\{([^}]+)\}",
        table_body(source, r"pub const table = \[_\]api.Info"),
    )
    if not names or len(names) != len(entries):
        raise ForgeError(f"{kit} kit format changed. Check {kit}_kit.zig and Mapforge's catalog reader.")

    buildings = {}
    building_rows = table_body(source, r"pub const buildings = \[_\]api.Building")
    for index, match in enumerate(re.finditer(
        r"\.kind = kit.of\(\.(\w+)\), \.w = ([\d.]+), \.d = ([\d.]+), \.blocks = (&.*)\},",
        building_rows,
    )):
        name, width, depth, raw = match.groups()
        blocks = tuple((*row[:4], -0.9, row[4] + 0.1) for row in vectors(raw))
        buildings[name] = (f"buildings[{index}]", blocks, float(width), float(depth))

    if kit == "desert":
        for name, raw in re.findall(r"^\s*\.(\w+) => (&.*),$", source, re.M):
            blocks = tuple((*row[:4], -0.9, row[4] + 0.1) for row in vectors(raw))
            buildings[name] = (f"blocks(.{name})", blocks, 0, 0)

    if kit == "construction":
        for name, raw in re.findall(r"pub const (\w+) = \[_\]\[7\]f32\{(.*?)^    };", source, re.S | re.M):
            blocks = tuple((q[1], q[3], q[4], q[6], q[2], q[5], int(q[0])) for q in vectors(raw))
            buildings[name] = (f"solids.{name}", blocks, 0, 0)

    if kit == "japan":
        rows = table_body(source, r"pub const solids = \[_\]\[\]const \[6\]f32")
        for index, (name, line) in enumerate(zip(names, rows.strip().splitlines())):
            buildings[name] = (f"solids[{index}]", vectors(line), 0, 0)

    result = {}
    for index, (name, row) in enumerate(zip(names, entries, strict=True)):
        path, scale, collide, group, low, high = row
        low, high = (tuple(float(value) for value in coords.split(",")) for coords in (low, high))
        ref, blocks, width, depth = buildings.get(name, ("", (), 0, 0))
        result[name] = Asset(kit, name, index, PROPS / path, float(scale), collide, group, low, high,
                             ref if blocks else "", blocks, width, depth)
    return result


@cache
def triangles(path):
    with path.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ForgeError(f"{path}: truncated GLB header")
        magic, version, size, chunk_size, chunk = struct.unpack("<4sIII4s", header)
        if magic != b"glTF" or version != 2 or chunk != b"JSON" or chunk_size > size - 20:
            raise ForgeError(f"{path}: expected a GLB 2 JSON chunk")
        if size != path.stat().st_size:
            raise ForgeError(f"{path}: GLB size differs from its header")
        try:
            gltf = json.loads(stream.read(chunk_size))
            counts = []
            for mesh in gltf.get("meshes", []):
                count = 0
                for primitive in mesh["primitives"]:
                    index = primitive.get("indices", primitive["attributes"].get("POSITION"))
                    vertices = gltf["accessors"][index]["count"]
                    mode = primitive.get("mode", 4)
                    if mode == 4:
                        count += vertices // 3
                    elif mode in (5, 6):
                        count += max(0, vertices - 2)
                    else:
                        raise ForgeError(f"{path}: unsupported GLB primitive mode {mode}")
                counts.append(count)

            # Follow the default scene so repeated mesh nodes count as repeated geometry.
            nodes = gltf.get("nodes", [])

            def visit(index, ancestors):
                if index in ancestors:
                    raise ForgeError(f"{path}: GLB scene contains a node cycle")
                node = nodes[index]
                own = counts[node["mesh"]] if "mesh" in node else 0
                return own + sum(visit(child, ancestors | {index}) for child in node.get("children", []))

            scenes = gltf.get("scenes")
            if scenes:
                return sum(visit(root, set()) for root in scenes[gltf.get("scene", 0)].get("nodes", []))
            if nodes:
                children = {child for node in nodes for child in node.get("children", [])}
                return sum(visit(index, set()) for index in range(len(nodes)) if index not in children)
            return sum(counts)
        except (KeyError, IndexError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ForgeError(f"{path}: cannot read GLB triangle counts ({exc})") from exc


@cache
def companions(path):
    return tuple(
        file for file in sorted(path.parent.glob(f"{path.stem}.*"))
        if file.is_file() and file.suffix in {".glb", ".ao", ".etc", ".lods"}
    )


def selected_bytes(files):
    """Include ETC2 companions that the Android build generates on a clean checkout."""
    total = sum(path.stat().st_size for path in files)
    assets = PROPS.parent
    hashes = {}
    counted = set(files)
    for entry in json.loads((ROOT / "tools/etcgen.json").read_text())["entries"]:
        source = assets / entry["src"][0]
        target = assets / entry["p"]
        if source not in files or target in counted:
            continue
        if source not in hashes:
            hashes[source] = hashlib.sha256(source.read_bytes()).hexdigest()
        if hashes[source] != entry["s"]:
            continue
        counted.add(target)
        # DFE2 header, followed by a byte count and 4x4 blocks for each mip.
        total += 10
        w, h = entry["w"], entry["h"]
        for _ in range(entry["n"]):
            total += 4 + ((w + 3) // 4) * ((h + 3) // 4) * (16 if entry["rgba"] else 8)
            w, h = max(1, w // 2), max(1, h // 2)
    return total


def list_catalog(kit):
    assets = read_kit(kit)
    print(f"{'PROP':<33} {'GROUP':<9} {'COLLISION':<12} {'LOD0 TRIS':>9}  ASSET")
    for name, asset in assets.items():
        collision = "footprint" if asset.footprint else asset.collide
        count = str(triangles(asset.path)) if asset.path.is_file() else "missing"
        print(f"{name:<33} {asset.group:<9} {collision:<12} {count:>9}  {asset.path.relative_to(PROPS)}")
