import json
import sys

HEAD = '''const shared = @import("shared");

const Vec3 = shared.math.Vec3;

pub const Link = struct { part: u8, a: Vec3, b: Vec3, rest: f32, steer: bool = false };
pub const Shock = struct { link: ?u8 = null, at: f32 = 0, lift: f32 = 0, hub: Vec3 = .{}, top: Vec3, rest: f32, seat: [2]f32, parts: [3]u8 };
pub const Shaft = struct { part: u8, from: Vec3, to: Vec3, rest: f32 };
pub const Axle = struct { hub: Vec3, drop: f32, bump: f32, steer: bool, knuckle: u8, links: []const Link, shock: Shock, beam: ?u8 = null, shaft: ?Shaft = null, tie: ?u8 = null };
pub const Rig = struct { parts: []const [:0]const u8, axles: [2]Axle, wheel: u8, wheel_at: Vec3, wheel_tilt: f32, seat: Vec3, whips: []const Vec3 = &.{}, whip: u8 = 0, whip_len: f32 = 0 };

'''


def v(p):
    return ".{ " + ", ".join(f".{k} = {round(x, 4)}" for k, x in zip("xyz", p) if x) + " }" if any(p) else ".{}"


def length(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def add(a, b):
    return [x + y for x, y in zip(a, b)]


out = HEAD + "pub const rigs = [_]Rig{\n"

for path in sys.argv[2:]:
    d = json.load(open(path))
    names = []

    def part(n):
        if n not in names:
            names.append(n)

        return names.index(n)

    axles = []

    for i, a in enumerate(d["axles"]):
        tag = "FR"[i]
        own = d["name"] == "dune"
        links = [f'.{{ .part = {part(l["mesh"])}, .a = {v(l["a"])}, .b = {v(l["b"])}, .rest = {round(length(l["a"], add(a["hub"], l["b"])), 4)}{", .steer = true" if l.get("steer") else ""} }}' for l in a["links"]]
        s = a["shock"]
        t = tag if own else "F"
        kind = f'.link = {s["link"]}, .at = {s["at"]}, .lift = {s["lift"]}' if "link" in s else f'.hub = {v(s["hub"])}'
        shock = f'.{{ {kind}, .top = {v(s["top"])}, .rest = {round(s["rest"], 4)}, .seat = .{{ {s["seat"][0]}, {s["seat"][1]} }}, .parts = .{{ {part("shock" + t)}, {part("rod" + t)}, {part("spring" + t)} }} }}'
        extra = ""

        if a.get("beam"):
            pin = a["pinion"]
            to = [pin[0] if i == 0 else -0.16, pin[1], pin[2]]
            rest = length(a["prop"], [to[0], a["hub"][1] + to[1], a["hub"][2] + to[2]])
            extra = f', .beam = {part("beam")}, .shaft = .{{ .part = {part("prop")}, .from = {v(a["prop"])}, .to = {v(to)}, .rest = {round(rest, 4)} }}'

            if a["steer"]:
                extra += f', .tie = {part("tie")}'

        axles.append(f'''            .{{
                .hub = {v(a["hub"])},
                .drop = {a["drop"]},
                .bump = {a["bump"]},
                .steer = {"true" if a["steer"] else "false"},
                .knuckle = {part("hub" + t if own else "hubF")},
                .links = &.{{
''' + "".join(f"                    {l},\n" for l in links) + f'''                }},
                .shock = {shock}{extra},
            }},
''')

    whips = ""

    if d.get("whips"):
        whips = f'''        .whips = &.{{ {", ".join(v(w) for w in d["whips"])} }},
        .whip = {part("whip")},
        .whip_len = {d["whip_len"]},
'''

    wheel = part("hand")
    out += f'''    .{{
        .parts = &.{{ {", ".join(f'"rig_{n}"' for n in names)} }},
        .axles = .{{
{"".join(axles)}        }},
        .wheel = {wheel},
        .wheel_at = {v(d["wheel_at"])},
        .wheel_tilt = {d["wheel_tilt"]},
        .seat = {v(d["seat"])},
{whips}    }},
'''

open(sys.argv[1], "w").write(out + "};\n")
