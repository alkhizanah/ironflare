const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const world = @import("world.zig");
const props = @import("props.zig");
const registry = @import("maps/registry.zig");
const api = @import("maps/api.zig");

const Vec3 = math.Vec3;

const Rock = struct { min: Vec3, cell: f32, step: f32, nx: usize, nz: usize, top: []const u8, low: []const u8 };

const rock_files = [_][2][]const u8{
    .{ "frontier_ph/slab.glb", "" },
    .{ "frontier_ph/shelf.glb", "frontier_ph/shelf.lod1.glb" },
    .{ "frontier_ph/escarpment.lod1.glb", "" },
    .{ "frontier_ph/spire.glb", "" },
    .{ "frontier_study/strata.glb", "" },
    .{ "frontier_study/ledge.glb", "" },
    .{ "frontier_study/boulder_01.glb", "" },
    .{ "frontier_study/fallen_block.glb", "" },
    .{ "frontier_bend/bend_cliff.glb", "frontier_bend/bend_cliff.lod1.glb" },
    .{ "frontier_sections/cut.glb", "" },
};

const rock_data = @embedFile("race_rocks.bin");
const rock_head = 22;
const rock_cells = blk: {
    var sum: usize = 0;

    for (0..rock_files.len) |i| sum += @as(usize, rock_data[i * rock_head + 20]) * rock_data[i * rock_head + 21] * 2;

    break :blk sum;
};

var rocks: [rock_files.len]Rock = undefined;
var rock_heights: [rock_cells]u8 = undefined;
var rocks_ready = false;

const Nibbles = struct {
    at: usize = rock_files.len * rock_head * 2,

    fn next(n: *Nibbles) u8 {
        const byte = rock_data[n.at / 2];
        const out = if (n.at % 2 == 0) byte >> 4 else byte & 15;

        n.at += 1;

        return out;
    }

    fn pair(n: *Nibbles) u8 {
        const high = n.next();

        return high << 4 | n.next();
    }
};

fn unpackRocks() void {
    if (rocks_ready) return;

    var stream: Nibbles = .{};
    var from: usize = 0;

    for (&rocks, 0..) |*rock, i| {
        const head = rock_data[i * rock_head ..][0..rock_head];
        var v: [5]f32 = undefined;

        for (&v, 0..) |*to, k| to.* = @bitCast(std.mem.readInt(u32, head[k * 4 ..][0..4], .little));

        const size = @as(usize, head[20]) * head[21];

        rock.* = .{
            .min = .{ .x = v[0], .y = v[1], .z = v[2] },
            .cell = v[3],
            .step = v[4],
            .nx = head[20],
            .nz = head[21],
            .top = rock_heights[from..][0..size],
            .low = rock_heights[from + size ..][0..size],
        };
        unpack(&stream, rock_heights[from..][0..size]);
        unpack(&stream, rock_heights[from + size ..][0..size]);
        from += size * 2;
    }

    rocks_ready = true;
}

fn unpack(stream: *Nibbles, out: []u8) void {
    var at: usize = 0;
    var value: i32 = 0;

    while (at < out.len) {
        const code = stream.next();
        const run: usize = switch (code) {
            14 => @as(usize, stream.next()) + 3,
            15 => @as(usize, stream.pair()) + 3,
            else => 1,
        };

        if (code < 13) value += @as(i32, code) - 6;
        if (code == 13) value += @as(i32, stream.pair()) - 32;

        @memset(out[at..][0..run], @intCast(value));
        at += run;
    }
}

const Trunk = struct { file: []const u8, radius: f32, at: [2]f32 = .{ 0, 0 }, tall: f32, least: f32 = 0.4, grove: bool = false };

const trunks = [_]Trunk{
    .{ .file = "desert_race_road/mesquite.glb", .radius = 0.2, .at = .{ 0.17, -0.05 }, .tall = 2.4 },
    .{ .file = "forest_race_road/fir.glb", .radius = 0.42, .tall = 18 },
    .{ .file = "forest_race_road/scotch.glb", .radius = 0.38, .tall = 18 },
    .{ .file = "forest_race_road/stand.glb", .radius = 0.4, .tall = 18, .grove = true },
};

const grove_feet = [_][2]f32{
    .{ -6.7, -5.2 }, .{ -3.2, -2.2 }, .{ 0.2, 2.4 }, .{ 3.4, 5.0 },   .{ 6.75, 0.5 },
    .{ -4.7, 0.5 },  .{ -1.6, -0.6 }, .{ 1.9, 0.1 }, .{ 4.1, -5.25 }, .{ 7.9, 0.1 },
};

const Shape = union(enum) {
    rock: struct { kind: u8, scale: f32 },
    post: struct { radius: f32, tall: f32 },
    slab: struct { hx: f32, hz: f32, tall: f32 },
};

const Item = struct { shape: Shape, pos: Vec3, c: f32 = 1, s: f32 = 0, reach: f32 };

pub const Fence = struct { ax: f32, az: f32, bx: f32, bz: f32, top: f32 };

const max_items = 12000;
const max_fences = 1024;
const max_links = 65535;
const cell: f32 = 16;
const side_cells = 88;
const margin: f32 = 3;
const near_road: f32 = 72;
const clearance: f32 = 0.5;
const fence_half: f32 = 0.12;
const fence_tall: f32 = 1.15;

var items: [max_items]Item = undefined;
var item_count: usize = 0;
var fences: [max_fences]Fence = undefined;
var fence_count: usize = 0;
var starts: [side_cells * side_cells + 1]u32 = @splat(0);
var links: [max_links]u16 = undefined;
var fence_starts: [side_cells * side_cells + 1]u16 = @splat(0);
var fence_links: [max_fences * 8]u16 = undefined;
var built_map: ?terrain.Map = null;
var built_from: [2][2]usize = @splat(@splat(0));

fn stamp() [2][2]usize {
    return .{ .{ @intFromPtr(world.placements.ptr), world.placements.len }, .{ @intFromPtr(world.scenery.ptr), world.scenery.len } };
}

pub fn current() void {
    const key = stamp();

    if (built_map != null and built_map.? == terrain.current and std.meta.eql(key, built_from)) return;

    load();
}

pub fn load() void {
    unpackRocks();
    built_map = terrain.current;
    built_from = stamp();
    item_count = 0;
    fence_count = 0;

    if (terrain.current == .desert_race or terrain.current == .forest_race) {
        for ([_][]const world.Placement{ world.placements, world.scenery }) |set| {
            for (set) |p| place(p);
        }

        if (registry.current()) |d| {
            if (d.route) |r| {
                if (terrain.current == .desert_race) frontier(r) else camps(r);
            }
        }
    }

    index();
}

fn add(item: Item) void {
    if (item_count == max_items) return;

    items[item_count] = item;
    item_count += 1;
}

fn place(p: world.Placement) void {
    if (terrain.roadDistance(p.pos.x, p.pos.z) > near_road) return;

    const info = props.info(p.kind);

    if (info.collide != .none) return;

    const c = @cos(p.yaw);
    const s = @sin(p.yaw);

    for (rock_files, 0..) |pair, k| {
        if (!std.mem.eql(u8, pair[0], info.file) and !std.mem.eql(u8, pair[1], info.file)) continue;

        const rock = &rocks[k];
        const far_x = @max(-rock.min.x, rock.min.x + rock.cell * @as(f32, @floatFromInt(rock.nx)));
        const far_z = @max(-rock.min.z, rock.min.z + rock.cell * @as(f32, @floatFromInt(rock.nz)));

        return add(.{ .shape = .{ .rock = .{ .kind = @intCast(k), .scale = p.scale } }, .pos = p.pos, .c = c, .s = s, .reach = @sqrt(far_x * far_x + far_z * far_z) * p.scale });
    }

    for (trunks) |t| {
        if (!std.mem.eql(u8, t.file, info.file)) continue;
        if (p.scale < t.least) return;

        const feet: []const [2]f32 = if (t.grove) &grove_feet else &.{t.at};

        for (feet) |foot| {
            const x = foot[0] * p.scale;
            const z = foot[1] * p.scale;
            const at = Vec3{ .x = p.pos.x + x * c + z * s, .y = p.pos.y - 2, .z = p.pos.z + z * c - x * s };

            post(at, t.radius * p.scale, t.tall * p.scale + 2);
        }

        return;
    }
}

fn post(at: Vec3, radius: f32, tall: f32) void {
    add(.{ .shape = .{ .post = .{ .radius = radius, .tall = tall } }, .pos = at, .reach = radius });
}

const Frame = struct {
    x: f32,
    z: f32,
    fx: f32,
    fz: f32,
    half: f32,

    fn of(route: *const api.Route, i: usize) Frame {
        const n = route.samples.len;
        const here = route.samples[i % n];
        const prev = route.samples[(i + n - 1) % n];
        const next = route.samples[(i + 1) % n];
        const f = (Vec3{ .x = next.x - prev.x, .z = next.z - prev.z }).normalize();

        return .{ .x = here.x, .z = here.z, .fx = f.x, .fz = f.z, .half = @min(here.left, here.right) };
    }

    fn ground(f: Frame, across: f32, along: f32) Vec3 {
        const x = f.x + f.fz * across + f.fx * along;
        const z = f.z - f.fx * across + f.fz * along;

        return .{ .x = x, .y = terrain.height(x, z), .z = z };
    }

    fn slab(f: Frame, across: f32, along: f32, hx: f32, hz: f32, tall: f32) void {
        var at = f.ground(across, along);

        at.y -= 1;
        add(.{ .shape = .{ .slab = .{ .hx = hx, .hz = hz, .tall = tall + 1 } }, .pos = at, .c = f.fz, .s = f.fx, .reach = @sqrt(hx * hx + hz * hz) });
    }
};

fn frontier(route: *const api.Route) void {
    const site = registry.desert_roadside;
    const n = route.samples.len;

    for (0..site.pole_count) |k| {
        const i = site.poleSample(n, k);
        const f = Frame.of(route, i);

        post(f.ground(site.poleSide(i) * (f.half + site.poleOffset(i)), 0), 0.17, site.pole_height);
    }

    for (site.lamps) |run| {
        var i = run.first;

        while (i <= run.last) : (i += run.every) {
            const f = Frame.of(route, i);

            for ([_]f32{ -1, 1 }) |side| {
                if (side == lampSide(route, i, run.side)) post(f.ground(side * (f.half + 2.5), 0), 0.14, 8.2);
            }
        }
    }

    for (site.billboards) |sign| {
        const f = Frame.of(route, sign.sample);
        const foot = f.ground(sign.side * (f.half + sign.offset), 0);
        const facing = (Vec3{ .x = -f.fx - f.fz * sign.side * 0.34, .z = -f.fz + f.fx * sign.side * 0.34 }).normalize();

        for ([_]f32{ -0.78, 0, 0.78 }) |x| {
            const at = foot.add(.{ .x = facing.z * x * sign.half_width - facing.x * 0.42, .z = -facing.x * x * sign.half_width - facing.z * 0.42 });

            post(.{ .x = at.x, .y = terrain.height(at.x, at.z), .z = at.z }, 0.18, 6);
        }
    }

    const over = Frame.of(route, site.overpass.sample);

    for ([_]f32{ -1, 1 }) |side| {
        for ([_]f32{ -0.6, 0.6 }) |z| post(over.ground(side * site.overpass.pier, z * site.overpass.half_width), 0.52, site.overpass.deck - 2);

        over.slab(side * (site.overpass.half_span - 1.2), 0, 1.4, site.overpass.half_width + 0.5, site.overpass.deck);
    }

    for (site.fences) |run| {
        const step: usize = if (run.kind == .wire) 5 else 2;
        var i = run.first;

        while (i + step <= run.last) : (i += step) {
            const f = Frame.of(route, i);
            const g = Frame.of(route, i + step);

            fence(f.ground(run.side * (f.half + run.offset), 0), g.ground(run.side * (g.half + run.offset), 0));
        }
    }
}

fn lampSide(route: *const api.Route, i: usize, side: f32) f32 {
    const distance = @as(f32, @floatFromInt(i)) * route.spacing;

    for (@import("ramps.zig").spots(.desert_race)) |spot| {
        if (distance > spot.distance - 40 and distance < spot.distance + 135) return if (spot.lateral > 0) 1 else -1;
    }

    return side;
}

fn camps(route: *const api.Route) void {
    for (registry.forest_race.dress.huts) |hut| {
        const f = Frame.of(route, @as(usize, @intFromFloat(@round(hut.at / route.spacing))));

        f.slab(hut.side * (f.half + hut.gap), 0, 2.3 * hut.size, 3.3 * hut.size, 3.2 * hut.size);
    }
}

fn fence(a: Vec3, b: Vec3) void {
    if (fence_count == max_fences) return;

    fences[fence_count] = .{ .ax = a.x, .az = a.z, .bx = b.x, .bz = b.z, .top = @max(a.y, b.y) + fence_tall };
    fence_count += 1;
}

const Span = struct { x0: usize, x1: usize, z0: usize, z1: usize };

fn column(v: f32) usize {
    const half = cell * side_cells / 2;

    return @intFromFloat(std.math.clamp((v + half) / cell, 0, side_cells - 1));
}

fn span(x0: f32, x1: f32, z0: f32, z1: f32) Span {
    return .{ .x0 = column(x0 - margin), .x1 = column(x1 + margin), .z0 = column(z0 - margin), .z1 = column(z1 + margin) };
}

fn spanOf(item: Item) Span {
    return span(item.pos.x - item.reach, item.pos.x + item.reach, item.pos.z - item.reach, item.pos.z + item.reach);
}

fn spanAlong(f: Fence) Span {
    return span(@min(f.ax, f.bx), @max(f.ax, f.bx), @min(f.az, f.bz), @max(f.az, f.bz));
}

fn sort(comptime T: type, comptime Link: type, list: []const T, comptime of: fn (T) Span, first: []Link, slots: []u16) void {
    @memset(first, 0);

    for (list) |thing| {
        const box = of(thing);

        for (box.z0..box.z1 + 1) |z| {
            for (box.x0..box.x1 + 1) |x| first[z * side_cells + x + 1] += 1;
        }
    }

    for (1..first.len) |i| first[i] += first[i - 1];

    std.debug.assert(first[first.len - 1] <= slots.len);

    var i = list.len;

    while (i > 0) {
        i -= 1;

        const box = of(list[i]);

        for (box.z0..box.z1 + 1) |z| {
            for (box.x0..box.x1 + 1) |x| {
                const at = z * side_cells + x + 1;

                first[at] -= 1;
                slots[first[at]] = @intCast(i);
            }
        }
    }

    for (0..first.len - 1) |k| first[k] = first[k + 1];

    first[first.len - 1] = @intCast(total(T, list, of));
}

fn total(comptime T: type, list: []const T, comptime of: fn (T) Span) usize {
    var sum: usize = 0;

    for (list) |thing| {
        const box = of(thing);

        sum += (box.x1 - box.x0 + 1) * (box.z1 - box.z0 + 1);
    }

    return sum;
}

fn index() void {
    sort(Item, u32, items[0..item_count], spanOf, &starts, &links);
    sort(Fence, u16, fences[0..fence_count], spanAlong, &fence_starts, &fence_links);
}

fn near(p: Vec3) []const u16 {
    const at = column(p.z) * side_cells + column(p.x);

    return links[starts[at]..starts[at + 1]];
}

pub fn count() [2]usize {
    return .{ item_count, fence_count };
}

const ring = [_][2]f32{
    .{ 0, 0 },         .{ 1, 0 },          .{ -1, 0 },         .{ 0, 1 },           .{ 0, -1 },
    .{ 0.707, 0.707 }, .{ -0.707, 0.707 }, .{ 0.707, -0.707 }, .{ -0.707, -0.707 }, .{ 0.5, 0 },
    .{ -0.5, 0 },      .{ 0, 0.5 },        .{ 0, -0.5 },
};

fn rockAt(rock: *const Rock, scale: f32, x: f32, z: f32, low: f32, high: f32) bool {
    const fx = (x / scale - rock.min.x) / rock.cell;
    const fz = (z / scale - rock.min.z) / rock.cell;

    if (fx < 0 or fz < 0) return false;

    const ix: usize = @intFromFloat(fx);
    const iz: usize = @intFromFloat(fz);

    if (ix >= rock.nx or iz >= rock.nz) return false;

    const at = iz * rock.nx + ix;

    if (rock.top[at] == 0) return false;

    const base = rock.min.y * scale;
    const step = rock.step * scale;
    const top = base + step * @as(f32, @floatFromInt(rock.top[at] - 1));
    const under = base + step * @as(f32, @floatFromInt(rock.low[at]));

    return top > low and under < high;
}

pub fn overlap(p: Vec3, r: f32, tall: f32) u32 {
    current();

    if (item_count == 0) return 0;

    const low = p.y + clearance;
    const high = p.y + tall;
    var hits: u32 = 0;

    for (near(p)) |k| {
        const item = &items[k];
        const dx = p.x - item.pos.x;
        const dz = p.z - item.pos.z;
        const reach = item.reach + r;

        if (dx * dx + dz * dz > reach * reach) continue;

        switch (item.shape) {
            .post => |post_shape| {
                if (high < item.pos.y or low > item.pos.y + post_shape.tall) continue;

                hits += 1 + @as(u32, @intFromFloat((1 - @sqrt(dx * dx + dz * dz) / reach) * 12));
            },
            .slab => |slab| {
                if (high < item.pos.y or low > item.pos.y + slab.tall) continue;

                const lx = dx * item.c - dz * item.s;
                const lz = dx * item.s + dz * item.c;
                const deep = @min(slab.hx + r - @abs(lx), slab.hz + r - @abs(lz));

                if (deep > 0) hits += 1 + @as(u32, @intFromFloat(@min(deep / r, 1) * 12));
            },
            .rock => |rock| {
                const lx = dx * item.c - dz * item.s;
                const lz = dx * item.s + dz * item.c;

                for (ring) |o| {
                    if (rockAt(&rocks[rock.kind], rock.scale, lx + o[0] * r, lz + o[1] * r, low - item.pos.y, high - item.pos.y)) hits += 1;
                }
            },
        }
    }

    return hits;
}

pub fn crown(p: Vec3, reach: f32) ?f32 {
    current();

    if (item_count == 0) return null;

    var best: ?f32 = null;

    for (near(p)) |k| {
        const item = &items[k];
        const dx = p.x - item.pos.x;
        const dz = p.z - item.pos.z;

        if (dx * dx + dz * dz > item.reach * item.reach) continue;

        const lx = dx * item.c - dz * item.s;
        const lz = dx * item.s + dz * item.c;
        const y = item.pos.y + switch (item.shape) {
            .post => continue,
            .slab => |slab| if (@abs(lx) < slab.hx and @abs(lz) < slab.hz) slab.tall else continue,
            .rock => |rock| crest(&rocks[rock.kind], rock.scale, lx, lz) orelse continue,
        };

        if (y <= p.y + reach and (best == null or y > best.?)) best = y;
    }

    return best;
}

fn crest(rock: *const Rock, scale: f32, x: f32, z: f32) ?f32 {
    const fx = (x / scale - rock.min.x) / rock.cell;
    const fz = (z / scale - rock.min.z) / rock.cell;

    if (fx < 0 or fz < 0) return null;

    const ix: usize = @intFromFloat(fx);
    const iz: usize = @intFromFloat(fz);

    if (ix >= rock.nx or iz >= rock.nz) return null;

    const at = iz * rock.nx + ix;

    if (rock.top[at] == 0) return null;

    return (rock.min.y + rock.step * @as(f32, @floatFromInt(rock.top[at] - 1))) * scale;
}

pub fn crowded(from: Vec3, to: Vec3, r: f32) bool {
    current();

    const way = to.sub(from);

    for (1..5) |k| {
        const p = from.add(way.scale(@as(f32, @floatFromInt(k)) / 4.0));

        for (near(p)) |i| {
            const item = &items[i];

            if (item.shape != .post) continue;

            const dx = p.x - item.pos.x;
            const dz = p.z - item.pos.z;

            if (dx * dx + dz * dz < r * r) return true;
        }
    }

    return false;
}

pub fn escape(p: Vec3, r: f32, tall: f32) ?Vec3 {
    if (overlap(p, r, tall) == 0) return null;

    var away: f32 = 0.25;

    while (away < 4) : (away *= 1.4) {
        for (0..16) |k| {
            const angle = @as(f32, @floatFromInt(k)) * std.math.pi / 8.0;
            const out = Vec3{ .x = @cos(angle) * away, .z = @sin(angle) * away };

            if (overlap(p.add(out), r, tall) == 0) return out;
        }
    }

    return null;
}

pub fn blocked(from: Vec3, to: Vec3, r: f32, tall: f32) bool {
    const there = overlap(to, r, tall);

    return there > 0 and there >= overlap(from, r, tall);
}

pub fn fencesNear(p: Vec3) []const u16 {
    current();

    if (fence_count == 0) return &.{};

    const at = column(p.z) * side_cells + column(p.x);

    return fence_links[fence_starts[at]..fence_starts[at + 1]];
}

pub const Gap = struct { room: f32, n: Vec3 };

pub fn fenceGap(k: u16, from: Vec3, p: Vec3) ?Gap {
    const f = fences[k];

    if (from.y > f.top) return null;

    const dx = f.bx - f.ax;
    const dz = f.bz - f.az;
    const len = @sqrt(dx * dx + dz * dz);

    if (len < 0.01) return null;

    const ux = dx / len;
    const uz = dz / len;
    const along = (p.x - f.ax) * ux + (p.z - f.az) * uz;

    if (along < -0.15 or along > len + 0.15) return null;

    const middle = (from.x - f.ax) * ux + (from.z - f.az) * uz;

    if (middle < -margin or middle > len + margin) return null;

    const side: f32 = if ((from.x - f.ax) * uz - (from.z - f.az) * ux < 0) -1 else 1;
    const off = ((p.x - f.ax) * uz - (p.z - f.az) * ux) * side;

    if (off < -4) return null;

    return .{ .room = off - fence_half, .n = .{ .x = uz * side, .z = -ux * side } };
}

test "packed rock grids unpack to whole columns" {
    unpackRocks();

    for (rocks) |rock| {
        var filled: usize = 0;

        for (rock.top, rock.low) |top, low| {
            try std.testing.expect(top <= 24 and low <= 24);

            if (top > 0) filled += 1;
        }

        try std.testing.expect(filled * 2 > rock.top.len);
    }
}
