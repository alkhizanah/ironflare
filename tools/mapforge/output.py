"""Generate staged Zig source and a top-down engineering preview."""

import math
from html import escape

from .catalog import THEMES
from .recipe import GENERATED_HEADER, bounds, lane_segments, prop_collision, visual_bounds


def fmt(value):
    return f"{value:.8f}".rstrip("0").rstrip(".") if value else "0"


def zig_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def args(*values):
    return ", ".join(map(fmt, values))


def xyz(x, y, z):
    return f"api.vec({fmt(x)}, {y}, {fmt(z)})"


def ground_y(x, z, offset=0):
    height = f"t.height({args(x, z)})"
    return f"{height} + ({fmt(offset)})" if offset else height


def generate_zig(layout):
    assets = {prop.asset.key: prop.asset for prop in layout.placements}
    indexes = {key: index for index, key in enumerate(sorted(assets))}
    kits = sorted({asset.kit for asset in assets.values()})
    tint, ground, track = THEMES[layout.kit]
    spots = "spots" if layout.spots else "api.autoSpots"
    height = "api.rollingGround" if layout.shape == "rolling" else "api.flatGround"
    lines = [
        GENERATED_HEADER,
        'const api = @import("api.zig");',
        f'const style = @import("{layout.kit}.zig");',
        *[f'const k_{kit} = @import("{kit}_kit.zig");' for kit in kits],
        'const t = api.terrain;',
        *(['const std = @import("std");'] if layout.spots else []),
        "",
        "pub const def: api.Def = .{",
        f"    .name = {zig_string(layout.name)},",
        f"    .note = {zig_string(layout.note)},",
        f"    .tint = .{{ {args(*tint)} }},",
        "    .ready = false,",
        f"    .play = {fmt(layout.play)},",
        f"    .half = {fmt(layout.half)},",
        f"    .facet = {fmt(layout.facet)},",
        f"    .height = {height},",
        "    .ground = ground,",
        "    .layers = true,",
        "    .build = build,",
        f"    .spots = {spots},",
        "    .props = &prop_table,",
        "    .palette = style.def.palette,",
        "    .backdrop = style.def.backdrop,",
        "    .floor_y = -1.5,",
        "};",
        "",
        "const prop_table = [_]api.Info{",
    ]
    for key in indexes:
        asset = assets[key]
        lines.append(f"    k_{asset.kit}.table[@backingInt(k_{asset.kit}.K.{asset.name})],")
    lines += ["};", ""]

    segments = list(lane_segments(layout))
    if segments:
        lines += ["const Lane = struct { x: f32, z: f32, dx: f32, dz: f32, inv_len_sq: f32, half_width: f32 };",
                  "const lanes = [_]Lane{"]
        for _, width, (x0, z0), (x1, z1) in segments:
            dx, dz = x1 - x0, z1 - z0
            lines.append(f"    .{{ .x = {fmt(x0)}, .z = {fmt(z0)}, .dx = {fmt(dx)}, .dz = {fmt(dz)},"
                         f" .inv_len_sq = {1 / (dx * dx + dz * dz):.12g}, .half_width = {fmt(width / 2)} }},")
        lines += [
            "};", "",
            "fn laneEdge(x: f32, z: f32) f32 {",
            "    var edge: f32 = 1000;",
            "    for (lanes) |lane| {",
            "        const px = x - lane.x;",
            "        const pz = z - lane.z;",
            "        const u = @max(0, @min(1, (px * lane.dx + pz * lane.dz) * lane.inv_len_sq));",
            "        const dx = px - u * lane.dx;",
            "        const dz = pz - u * lane.dz;",
            "        edge = @min(edge, @sqrt(dx * dx + dz * dz) - lane.half_width);",
            "    }",
            "    return edge;",
            "}", "",
        ]
    lines += [
        "fn ground(x: f32, z: f32) api.Rgb {",
        "    const patch = t.fbm(x * 0.036 + 7, z * 0.036 - 11);",
        f"    const earth: [3]f32 = .{{ {args(*ground)} }};",
        "    const worn = api.mix3(earth, .{ earth[0] * 0.72, earth[1] * 0.76, earth[2] * 0.8 }, patch * 0.7);",
    ]
    if segments:
        lines += [
            f"    const track: [3]f32 = .{{ {args(*track)} }};",
            "    const path_blend = 1 - t.smooth(-0.8, 2, laneEdge(x, z) + (patch - 0.45) * 2.2);",
            "    return api.shade(api.mix3(worn, track, path_blend), api.light(x, z));",
        ]
    else:
        lines.append("    return api.shade(worn, api.light(x, z));")
    lines += ["}", "", "fn build(b: *api.Builder) void {"]
    for prop in layout.placements:
        asset = prop.asset
        heading = fmt(math.radians(prop.yaw))
        scale = fmt(prop.scale)
        kind = f"api.kind({indexes[asset.key]})"
        footprint = prop.collision == "footprint"
        if footprint and (asset.width or asset.kit == "desert"):
            if asset.width:
                width, depth = fmt(asset.width), fmt(asset.depth)
                blocks = f"k_{asset.kit}.{asset.footprint}.blocks"
            else:
                width = fmt(asset.high[0] - asset.low[0])
                depth = fmt(asset.high[2] - asset.low[2])
                blocks = f"k_{asset.kit}.{asset.footprint}"
            lines.append(f"    _ = api.building(b, .{{ .kind = {kind}, .w = {width}, .d = {depth}, .blocks = {blocks} }},"
                         f" {args(prop.x, prop.z)}, {heading});")
            continue
        if prop.offset:
            pos = xyz(prop.x, ground_y(prop.x, prop.z, prop.offset), prop.z)
            lines.append(f"    b.putAt({kind}, {pos}, {heading}, {scale});")
        else:
            lines.append(f"    b.put({kind}, {args(prop.x, prop.z)}, {heading}, {scale});")
        if footprint or (prop.collision == "box" and asset.collide == "none"):
            for index, (x0, z0, x1, z1, y0, y1) in enumerate(prop_collision(prop)):
                # Collision follows the ground under the model origin.
                low = ground_y(prop.x, prop.z, y0)
                high = ground_y(prop.x, prop.z, y1)
                ramp = asset.blocks[index][-1] if footprint and asset.kit == "construction" else 0
                if ramp:
                    direction = ("pos_x", "neg_z", "neg_x", "pos_z") if ramp <= 2 else ("pos_z", "pos_x", "neg_z", "neg_x")
                    direction = direction[(round(prop.yaw / 90) + (2 if ramp in (2, 4) else 0)) % 4]
                    lines.append(f"    b.solid(.{{ .ramp = .{{ .min = {xyz(x0, low, z0)},"
                                 f" .max = {xyz(x1, high, z1)}, .rise = .{direction} }} }});")
                else:
                    lines.append(f"    api.box(b, {fmt(x0)}, {low}, {fmt(z0)}, {fmt(x1)}, {high}, {fmt(z1)});")
    for (x0, y0, z0), (x1, y1, z1) in layout.boxes:
        lines.append(f"    api.box(b, {args(x0, y0, z0, x1, y1, z1)});")
    lines.extend(["}", ""])

    if layout.spots:
        lines += [
            "fn replace(comptime T: type, gpa: std.mem.Allocator, slot: *[]T, values: []const T) void {",
            "    const owned = gpa.dupe(T, values) catch return;",
            "    gpa.free(slot.*);",
            "    slot.* = owned;",
            "}", "",
            "fn spots(gpa: std.mem.Allocator) void {",
            "    api.autoSpots(gpa);",
        ]
        for category, names in {
            "spawns": ("spawns", "api.Vec3"), "loot": ("weapon_spots", "api.Vec3"),
            "drones": ("drone_anchors", "api.Vec3"), "vehicles": ("vehicle_spots", "api.world.Spot"),
        }.items():
            if category not in layout.spots:
                continue
            name, item_type = names
            lines.append(f"    replace({item_type}, gpa, &api.world.{name}, &.{{")
            for x, z, offset, heading in layout.spots[category]:
                pos = xyz(x, ground_y(x, z, offset), z)
                if category == "vehicles":
                    pos = f".{{ .pos = {pos}, .yaw = {fmt(math.radians(heading))} }}"
                lines.append(f"        {pos},")
            lines.append("    });")
            if category == "spawns":
                headings = args(*(math.radians(mark[3]) for mark in layout.spots[category]))
                lines.append(f"    replace(f32, gpa, &api.world.spawn_yaws, &.{{ {headings} }});")
        if "vehicles" in layout.spots:
            lines.append("    api.world.parkClear(gpa);")
        lines.extend(["}", ""])
    return "\n".join(lines)


def preview_svg(layout, report):
    groups = {
        "building": "#e4bb7a", "tree": "#7db991", "rock": "#a0a8aa", "bush": "#a5c777",
        "street": "#b5a6cf", "ground": "#96a89b", "road": "#b3a98b", "car": "#d296a0",
    }
    spots = {
        "spawns": ("#70d7ac", "Player spawn", "S"), "loot": ("#f9d68f", "Weapon pickup", "L"),
        "drones": ("#8fc8f0", "Drone anchor", "D"), "vehicles": ("#e4a6d2", "Vehicle slot", "V"),
    }
    span = 2 * layout.half
    size, x0, y0 = 730, 32, 105
    scale = size / span

    def screen(x, z):
        return x0 + (x + layout.half) * scale, y0 + (layout.half - z) * scale

    def points(coords):
        return " ".join(f"{x:.2f},{y:.2f}" for x, y in (screen(x, z) for x, z in coords))

    def rect(xmin, zmin, xmax, zmax, style):
        px, py = screen(xmin, zmax)
        return (f'<rect x="{px:.2f}" y="{py:.2f}" width="{(xmax - xmin) * scale:.2f}" '
                f'height="{(zmax - zmin) * scale:.2f}" {style}/>')

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="895" viewBox="0 0 1050 895"',
        '    role="img" aria-labelledby="title description">',
        f'<title id="title">{escape(layout.name)} layout</title>',
        '<desc id="description">Top-down map showing prop bounds, paths, collision and authored gameplay spots.</desc>',
        '<style>text{font-family:system-ui,sans-serif;fill:#e5e8e1}.sub{fill:#aab6ad;font-size:13px}'
        '.small{font-size:12px}.bold{font-weight:650}.mono{font-family:monospace}'
        '.model:hover{stroke:#fff;stroke-width:2}</style>',
        '<rect width="1050" height="895" fill="#17221e"/>',
        f'<text x="32" y="49" font-size="30" class="bold">{escape(layout.name)}</text>',
        f'<text x="33" y="75" class="sub">{escape(layout.kit.title())} · {layout.shape.title()} terrain'
        f' · {2 * layout.play:g} m playable width</text>',
        rect(-layout.half, -layout.half, layout.half, layout.half, 'fill="#28352e" stroke="#566c5f"'),
        rect(-layout.play, -layout.play, layout.play, layout.play, 'fill="#33463b"'),
    ]
    grid = range(math.ceil(-layout.half / 25) * 25, math.floor(layout.half / 25) * 25 + 1, 25)
    for edge in grid:
        stroke = "#627767" if edge == 0 else "#43574a"
        for start, end in [((edge, -layout.half), (edge, layout.half)), ((-layout.half, edge), (layout.half, edge))]:
            svg.append(f'<polyline points="{points([start, end])}" fill="none" stroke="{stroke}" stroke-width="0.75"/>')
    svg.append(rect(-layout.play, -layout.play, layout.play, layout.play,
                    'fill="none" stroke="#b1c2a8" stroke-width="1.2" stroke-dasharray="7 5"'))
    for name, width, path in layout.lanes:
        shape = points(path)
        svg.append(f'<polyline points="{shape}" fill="none" stroke="#a9926f" stroke-opacity=".54"'
                   f' stroke-width="{width * scale:.2f}" stroke-linecap="round" stroke-linejoin="round">'
                   f'<title>{escape(name)} · {width:g} m wide</title></polyline>')
        svg.append(f'<polyline points="{shape}" fill="none" stroke="#e3d2ad" stroke-opacity=".68"'
                   ' stroke-dasharray="4 6" stroke-width="1" pointer-events="none"/>')
        x, y = screen(*path[len(path) // 2])
        svg.append(f'<text x="{x + 6:.2f}" y="{y - 7:.2f}" class="small" opacity=".87">{escape(name)}</text>')

    for prop in sorted(layout.placements, key=lambda placement: placement.asset.group == "building"):
        asset = prop.asset
        model = visual_bounds(prop)
        fill = groups.get(asset.group, "#c0c8ab")
        svg.append(f'<polygon points="{points(model)}" fill="{fill}" stroke="#202c25" stroke-width=".8"'
                   f' class="model"><title>{escape(asset.key)} · {prop.x:g}, {prop.z:g} m · collision '
                   f'{prop.collision}</title></polygon>')
        if prop.collision == "footprint":
            for xmin, zmin, xmax, zmax, low, high in prop_collision(prop):
                if low <= 1.8 <= high:
                    svg.append(rect(xmin, zmin, xmax, zmax, 'fill="#6e4226" opacity=".52" pointer-events="none"'))
        if asset.group == "building" and max(abs(prop.x), abs(prop.z)) < layout.play:
            xmin, zmin, xmax, _ = bounds(model)
            if xmax - xmin >= 6:
                x, y = screen((xmin + xmax) / 2, zmin)
                label = escape(asset.name.replace("_", " "))
                svg.append(f'<text x="{x:.2f}" y="{y + 12:.2f}" text-anchor="middle" class="small">{label}</text>')

    for index, (low, high) in enumerate(layout.boxes, 1):
        svg.append(rect(low[0], low[2], high[0], high[2], 'fill="#ea9b80" fill-opacity=".25" stroke="#f6a78c"'))
        x, y = screen(low[0], high[2])
        svg.append(f'<text x="{x + 2:.2f}" y="{y - 3:.2f}" class="small">Collision {index}</text>')
    for category, marks in layout.spots.items():
        color, label, symbol = spots[category]
        for index, (x, z, offset, heading) in enumerate(marks, 1):
            px, py = screen(x, z)
            if category in ("spawns", "vehicles"):
                angle = math.radians(heading)
                dx, dy = 12 * math.sin(angle), -12 * math.cos(angle)
                svg.append(f'<path d="M {px:.2f},{py:.2f} l {dx:.2f},{dy:.2f}" stroke="{color}" stroke-width="2"/>')
            svg.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="5" fill="#1b2922" stroke="{color}" stroke-width="2">'
                       f'<title>{label} {index} · {x:g}, {z:g} m · {offset:g} m above terrain</title></circle>')
            svg.append(f'<text x="{px + 7:.2f}" y="{py - 7:.2f}" class="small">{symbol}{index}</text>')

    svg.extend([
        '<path d="M799 111 v25 m-5-17 l5-8 5 8" fill="none" stroke="#e5e8e1" stroke-width="1.5"/>',
        '<text x="814" y="129" class="small">+Z</text>',
        '<text x="797" y="182" font-size="17" class="bold">Layout key</text>',
    ])
    legend = [("#e4bb7a", "Building bounds"), ("#7db991", "Trees"), ("#a0a8aa", "Rock"),
              ("#b5a6cf", "Street props"), ("#a5c777", "Vegetation"), ("#a9926f", "Travel lane"),
              ("#f6a78c", "Authored collision"), ("#b1c2a8", "Playable bounds")]
    legend.extend((color, label) for key, (color, label, _) in spots.items() if key in layout.spots)
    for index, (color, label) in enumerate(legend):
        y = 203 + index * 23
        svg.append(f'<rect x="798" y="{y}" width="12" height="12" rx="2" fill="{color}"/>')
        svg.append(f'<text x="821" y="{y + 11}" class="small">{label}</text>')
    start = 237 + 23 * len(legend)
    svg.append(f'<text x="797" y="{start}" font-size="17" class="bold">Selected props</text>')
    for index, (key, label) in enumerate([("placements", "Placements"), ("kinds", "Kinds"),
                                         ("unique_lod0_triangles", "Unique LOD0 triangles")]):
        y = start + 26 + index * 23
        svg.append(f'<text x="798" y="{y}" class="sub">{label}</text>')
        svg.append(f'<text x="1016" y="{y}" text-anchor="end" class="small mono">{report["totals"][key]:,}</text>')
    auto = [name for name, value in report["spots"].items() if value == "auto"]
    if auto:
        svg.append(f'<text x="797" y="{start + 104}" class="sub">Auto spots generated in game</text>')
    length = 25 * scale
    svg.append(f'<path d="M 32 856 h {length:.2f} m {-length:.2f} -4 v 8 m {length:.2f} -8 v 8"'
               ' fill="none" stroke="#e5e8e1" stroke-width="1.2"/>')
    svg.append(f'<text x="{32 + length + 10:.2f}" y="860" class="small">25 m</text>')
    svg.append('<text x="761" y="860" text-anchor="end" class="sub">Top-down footprint study · +X right</text>')
    svg.append('</svg>')
    return "\n".join(svg) + "\n"
