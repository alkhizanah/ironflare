const std = @import("std");
const api = @import("api.zig");
const woodland = @import("woodland.zig");
const forest = @import("forest_kit.zig").kit;

pub const Prop = enum { fir, scotch, stand, wall, scrub };

pub const props = [_]api.Info{
    .{ .file = "forest_race_road/fir.glb", .scale = 1, .collide = .none, .group = .tree, .foliage = false, .impostor_pixels = 345, .min = .{ -3.867, 0, -3.599 }, .max = .{ 3.368, 25.268, 4.245 } },
    .{ .file = "forest_race_road/scotch.glb", .scale = 1, .collide = .none, .group = .tree, .foliage = false, .impostor_pixels = 345, .min = .{ -3.553, 0, -3.807 }, .max = .{ 3.608, 23.247, 4.385 } },
    .{ .file = "forest_race_road/stand.glb", .scale = 1, .collide = .none, .group = .tree, .foliage = false, .min = .{ -8.982, -1.152, -7.479 }, .max = .{ 8.946, 24.515, 6.662 } },
    .{ .file = "forest_race_road/wall.glb", .scale = 1, .collide = .none, .group = .street, .foliage = false, .min = .{ -3.000, -0.350, -0.320 }, .max = .{ 3.000, 0.947, 0.320 } },
    .{ .file = "forest_race_road/scrub.glb", .scale = 1, .collide = .none, .group = .bush, .foliage = false, .min = .{ -1.204, -0.040, -1.190 }, .max = .{ 2.254, 1.187, 1.634 } },
};

const Mood = enum { woods, pass, shore, camp, bare };

const Stretch = struct { to: f32, left: Mood, right: Mood, wall: i8 = 0 };

const lap = [_]Stretch{
    .{ .to = 60, .left = .camp, .right = .woods },
    .{ .to = 205, .left = .woods, .right = .camp, .wall = 1 },
    .{ .to = 392, .left = .bare, .right = .bare },
    .{ .to = 610, .left = .woods, .right = .woods, .wall = -1 },
    .{ .to = 740, .left = .camp, .right = .woods },
    .{ .to = 930, .left = .woods, .right = .camp, .wall = 1 },
    .{ .to = 1130, .left = .woods, .right = .woods, .wall = -1 },
    .{ .to = 1420, .left = .pass, .right = .pass },
    .{ .to = 1560, .left = .pass, .right = .pass, .wall = 1 },
    .{ .to = 1860, .left = .pass, .right = .pass },
    .{ .to = 2060, .left = .woods, .right = .pass, .wall = -1 },
    .{ .to = 2222, .left = .pass, .right = .woods },
    .{ .to = 2380, .left = .pass, .right = .bare },
    .{ .to = 2600, .left = .woods, .right = .woods, .wall = 1 },
    .{ .to = 2735, .left = .woods, .right = .woods, .wall = -1 },
    .{ .to = 2900, .left = .woods, .right = .shore },
    .{ .to = 3090, .left = .woods, .right = .shore },
    .{ .to = 3270, .left = .camp, .right = .shore, .wall = -1 },
    .{ .to = 3500, .left = .woods, .right = .woods },
};

const Keep = struct { x: f32, z: f32, r: f32 };

const Site = struct { at: f32, side: f32, gap: f32, turn: f32 = 0, scale: f32 = 1, kind: api.Kind };

const sites = [_]Site{
    .{ .at = 2026, .side = 1, .gap = 18, .kind = forest.of(.lookout), .scale = 1.2 },
    .{ .at = 2850, .side = -1, .gap = 31, .kind = forest.of(.dock), .scale = 1.4 },
    .{ .at = 2985, .side = -1, .gap = 33, .kind = forest.of(.dock), .scale = 1.3 },
};

const buried = @embedFile("circuits/forest_race_buried.bin");

fn hidden(x: f32, z: f32) bool {
    const a: u32 = @as(u16, @bitCast(@as(i16, @intFromFloat(@floor(x * 4)))));
    const b: u32 = @as(u16, @bitCast(@as(i16, @intFromFloat(@floor(z * 4)))));
    const key = a << 16 | b;
    var low: usize = 0;
    var high: usize = buried.len / 4;

    while (low < high) {
        const middle = (low + high) / 2;
        const found = std.mem.readInt(u32, buried[middle * 4 ..][0..4], .little);

        if (found == key) return true;
        if (found < key) low = middle + 1 else high = middle;
    }

    return false;
}

const Dresser = struct {
    b: *api.Builder,
    route: *const api.Route,
    half: f32,
    water: f32,
    base: usize,
    keep: [96]Keep = undefined,
    kept: usize = 0,

    fn own(d: *const Dresser, prop: Prop) api.Kind {
        return api.kind(d.base + @backingInt(prop));
    }

    fn frame(d: *const Dresser, at: f32) struct { p: [2]f32, along: [2]f32 } {
        const samples = d.route.samples;
        const n = samples.len;
        const t = @mod(at / d.route.spacing, @as(f32, @floatFromInt(n)));
        const i = @min(@as(usize, @intFromFloat(t)), n - 1);
        const f = t - @floor(t);
        const a = samples[i];
        const c = samples[(i + 1) % n];
        const before = samples[(i + n - 1) % n];
        const after = samples[(i + 2) % n];
        const along = api.vec(after.x - before.x, 0, after.z - before.z).normalize();
        return .{ .p = .{ a.x + (c.x - a.x) * f, a.z + (c.z - a.z) * f }, .along = .{ along.x, along.z } };
    }

    fn spot(d: *const Dresser, at: f32, side: f32, gap: f32) [2]f32 {
        const f = d.frame(at);
        const off = side * (d.route.samples[0].left + gap);
        return .{ f.p[0] + f.along[1] * off, f.p[1] - f.along[0] * off };
    }

    fn clear(d: *const Dresser, x: f32, z: f32, gap: f32, steep: f32) bool {
        if (@abs(x) > d.half - 6 or @abs(z) > d.half - 6) return false;
        if (api.terrain.roadDistance(x, z) < gap) return false;
        if (api.terrain.height(x, z) < d.water + 0.8) return false;
        if (api.terrain.normal(x, z).y < steep) return false;
        for (d.keep[0..d.kept]) |k| {
            const dx = x - k.x;
            const dz = z - k.z;
            if (dx * dx + dz * dz < k.r * k.r) return false;
        }
        return true;
    }

    fn put(d: *Dresser, kind: api.Kind, x: f32, z: f32, yaw: f32, scale: f32, sink: f32) void {
        if (hidden(x, z)) return;

        const y = woodland.rootY(x, z, d.half, 1) - sink;
        d.b.scenery.append(d.b.gpa, .{ .kind = kind, .pos = api.vec(x, y, z), .yaw = yaw, .scale = scale * api.props.info(kind).scale }) catch return;
    }

    fn reserve(d: *Dresser, at: f32, side: f32, gap: f32, r: f32) void {
        if (d.kept == d.keep.len) return;
        const p = d.spot(at, side, gap);
        d.keep[d.kept] = .{ .x = p[0], .z = p[1], .r = r };
        d.kept += 1;
    }

    fn furniture(d: *Dresser) void {
        const samples = d.route.samples;
        const n = samples.len;
        const step = d.route.spacing;
        d.reserve(9 * step, 1, 34.5 - samples[0].left, 14);
        d.reserve(@as(f32, @floatFromInt(n - 14)) * step, 1, 9, 5.5);
        for (samples, 0..) |sample, i| {
            if (sample.zone != .yard) continue;
            const at = @as(f32, @floatFromInt(i)) * step;
            if (i % 11 == 3) d.reserve(at, 1, 8.5, 5.4);
            if (i % 11 == 8) d.reserve(at, -1, 9.5, 5.4);
        }
    }

    fn settle(d: *Dresser) void {
        for (sites) |s| {
            const f = d.frame(s.at);
            const p = d.spot(s.at, s.side, s.gap);
            const info = api.props.info(s.kind);
            const r = @max(info.max[0] - info.min[0], info.max[2] - info.min[2]) * s.scale * 0.5;
            const dock = s.kind == forest.of(.dock);
            if (api.terrain.roadDistance(p[0], p[1]) < r + 2.4) continue;
            if (!dock and api.terrain.height(p[0], p[1]) < d.water + 1.2) continue;

            var low = api.terrain.height(p[0], p[1]);
            var high = low;
            for ([_][2]f32{ .{ r, 0 }, .{ -r, 0 }, .{ 0, r }, .{ 0, -r } }) |o| {
                const h = api.terrain.height(p[0] + o[0] * 0.8, p[1] + o[1] * 0.8);
                low = @min(low, h);
                high = @max(high, h);
            }
            if (!dock and high - low > 2.6) continue;

            const facing = std.math.atan2(f.along[0], f.along[1]) + (if (s.side < 0) -api.half_pi else api.half_pi);
            const y = if (dock) @max(low, d.water - 0.3) else @min(low + 0.9 * s.scale, (low + high) / 2);
            d.b.scenery.append(d.b.gpa, .{ .kind = s.kind, .pos = api.vec(p[0], y, p[1]), .yaw = facing + s.turn, .scale = s.scale }) catch return;
            d.reserve(s.at, s.side, s.gap, r + 1.5);
        }
    }

    fn walls(d: *Dresser) void {
        var from: f32 = 0;
        for (lap) |s| {
            defer from = s.to;
            if (s.wall == 0) continue;
            const side: f32 = @floatFromInt(s.wall);
            var at = from + 4;
            while (at < s.to - 4) {
                const a = d.spot(at, side, 3.2);
                const c = d.spot(at + 6, side, 3.2);
                const dx = c[0] - a[0];
                const dz = c[1] - a[1];
                const run = @sqrt(dx * dx + dz * dz);
                at += 6 * 6 / @max(run, 3);
                const x = (a[0] + c[0]) / 2;
                const z = (a[1] + c[1]) / 2;
                if (!d.clear(x, z, 2.2, 0.6)) continue;
                const y = @min(api.terrain.height(a[0], a[1]), api.terrain.height(c[0], c[1]));
                if (@abs(api.terrain.height(a[0], a[1]) - api.terrain.height(c[0], c[1])) > 0.7) continue;
                d.b.scenery.append(d.b.gpa, .{ .kind = d.own(.wall), .pos = api.vec(x, y - 0.02, z), .yaw = std.math.atan2(-dz, dx), .scale = 1.02 }) catch return;
            }
        }
    }

    fn mood(at: f32, side: f32) Mood {
        for (lap) |s| if (at < s.to) return if (side > 0) s.left else s.right;
        return .woods;
    }

    fn shaft(x: f32, z: f32) f32 {
        const pitch: f32 = 41;
        const s = x * 0.945 - z * 0.325;
        const cell = @floor(s / pitch);
        const draw = api.terrain.fbm(cell * 3.71 + 2.3, cell * 1.93 - 7.1);
        const middle = (cell + 0.32 + 0.36 * draw) * pitch;
        return @abs(s - middle) - (3.6 + 5.0 * draw);
    }

    fn verge(d: *Dresser) void {
        var rng: api.Rng = .{ .state = 0x7665_7267_65 };
        const length = @as(f32, @floatFromInt(d.route.samples.len)) * d.route.spacing;
        for ([_]f32{ -1, 1 }) |side| {
            var at: f32 = 0;
            while (at < length) : (at += rng.range(1.3, 3.0)) {
                const m = mood(at, side);
                if (m == .bare) continue;
                const patch = api.terrain.fbm(at * 0.045 + side * 9, 3.7);
                const gap = 3.0 + rng.next() * rng.next() * 9;
                const p = d.spot(at, side, gap);
                const roll = rng.next();
                const yaw = rng.range(0, std.math.tau);
                const size = rng.range(0.75, 1.45);
                if (!d.clear(p[0], p[1], 2.9, 0.80)) continue;
                if (roll > (if (m == .pass) @as(f32, 0.42) else 0.62) * (0.5 + patch)) continue;
                d.put(d.own(.scrub), p[0], p[1], yaw, size, 0.03 + (1 - api.terrain.normal(p[0], p[1]).y) * 1.4);
            }
        }
    }

    fn timber(d: *Dresser) void {
        var rng: api.Rng = .{ .state = 0x7469_6d62_6572 };
        const length = @as(f32, @floatFromInt(d.route.samples.len)) * d.route.spacing;
        for ([_]f32{ -1, 1 }) |side| {
            var at: f32 = 0;
            while (at < length) : (at += 5.6) {
                const m = mood(at, side);
                if (m == .bare) continue;
                var gap: f32 = 4.4;
                while (gap < 16) : (gap += 4.9 + gap * 0.05) {
                    const along = at + rng.range(-2.4, 2.4);
                    const out = gap + rng.range(-1.2, 2.6);
                    const roll = rng.next();
                    const pick = rng.next();
                    const size = rng.next();
                    const yaw = rng.range(0, std.math.tau);
                    const p = d.spot(along, side, out);
                    if (shaft(p[0], p[1]) < 0) continue;
                    if (along > 2214 and along < 2384 and out < 11) continue;
                    if (side > 0 and out < 8.6 and @abs(@mod(along + 23, 46) - 23) < 2.6) continue;
                    const group = api.terrain.fbm(p[0] * 0.043 + 5, p[1] * 0.041 - 11);
                    const cover = switch (m) {
                        .woods => api.terrain.smooth(0.24, 0.50, group) * 0.86,
                        .pass => api.terrain.smooth(0.47, 0.66, group) * 0.55,
                        .shore => api.terrain.smooth(0.46, 0.58, group) * 0.42,
                        .camp => api.terrain.smooth(0.34, 0.58, group) * (if (out < 12) @as(f32, 0.22) else 0.7),
                        .bare => 0,
                    };
                    if (roll > (if (along < 260) cover * 0.72 else cover)) continue;
                    if (!d.clear(p[0], p[1], 3.9, 0.52)) continue;
                    const edge = cover < 0.36 or out < 6.4;
                    const young = edge and pick < 0.40;
                    const kind: Prop = if (young) .fir else if (pick < (if (m == .woods) @as(f32, 0.56) else 0.42)) .fir else .scotch;
                    const scale = if (young) 0.15 + size * 0.24 else 0.58 + size * size * 0.62 + group * 0.22;
                    d.put(d.own(kind), p[0], p[1], yaw, scale, 0.1);
                }
            }
        }
    }

    fn curtain(d: *Dresser) void {
        var rng: api.Rng = .{ .state = 0x6375_7274 };
        const length = @as(f32, @floatFromInt(d.route.samples.len)) * d.route.spacing;
        for ([_]f32{ -1, 1 }) |side| {
            for ([_]f32{ 21, 33 }) |row| {
                var at: f32 = 0;
                while (at < length) : (at += rng.range(12, 17)) {
                    const m = mood(at, side);
                    const roll = rng.next();
                    const size = rng.range(0.7, 1.05);
                    const p = d.spot(at, side, row + rng.range(-2.5, 3.5));
                    if (m == .bare or m == .shore or shaft(p[0], p[1]) < 3) continue;
                    const group = api.terrain.fbm(p[0] * 0.043 + 5, p[1] * 0.041 - 11);
                    const cover = switch (m) {
                        .woods => api.terrain.smooth(0.18, 0.36, group),
                        .camp => api.terrain.smooth(0.24, 0.44, group),
                        else => api.terrain.smooth(0.42, 0.58, group) * 0.7,
                    };
                    if (roll > cover or !d.clear(p[0], p[1], 13, 0.5)) continue;
                    const f = d.frame(at);
                    const yaw = std.math.atan2(-f.along[1], f.along[0]) + (if (roll * 7 - @floor(roll * 7) < 0.5) api.half_pi * 2 else 0);
                    d.put(d.own(.stand), p[0], p[1], yaw, size, 0.4);
                }
            }
        }
    }

    fn backdrop(d: *Dresser) void {
        var rng: api.Rng = .{ .state = 0x636f_7073_65 };
        const pitch: f32 = 18.7;
        var x = -d.half;
        while (x < d.half) : (x += pitch) {
            var z = -d.half;
            while (z < d.half) : (z += pitch) {
                const px = x + pitch * rng.range(0.05, 0.95);
                const pz = z + pitch * rng.range(0.05, 0.95);
                const roll = rng.next();
                const size = rng.range(0.66, 1.02);
                const yaw = rng.range(0, std.math.tau);
                const gap = api.terrain.roadDistance(px, pz);
                if (gap < 44) continue;
                const h = api.terrain.height(px, pz);
                const group = api.terrain.fbm(px * 0.017 + h * 0.03, pz * 0.016 + 21);
                const line = 1 - api.terrain.smooth(46, 78, h);
                if (roll > api.terrain.smooth(0.30, 0.52, group) * line * 0.95) continue;
                if (!d.clear(px, pz, 44, 0.54)) continue;
                d.put(d.own(.stand), px, pz, yaw, size, 0.4);
            }
        }
    }
};

pub fn litter(x: f32, z: f32) f32 {
    const t = api.terrain;
    const edge = t.roadDistance(x, z);
    const near = t.smooth(0.20, 0.42, t.fbm(x * 0.043 + 5, z * 0.041 - 11));
    const far = t.smooth(0.26, 0.48, t.fbm(x * 0.017 + t.height(x, z) * 0.03, z * 0.016 + 21));
    const inner = 1 - t.smooth(40, 58, edge);
    return t.smooth(1.4, 6, edge) * (near * inner + far * (1 - inner)) * 0.82;
}

pub fn build(b: *api.Builder, route: *const api.Route, half: f32, water: f32, base: usize) void {
    var d: Dresser = .{ .b = b, .route = route, .half = half, .water = water, .base = base };
    d.furniture();
    d.settle();
    d.walls();
    d.timber();
    d.curtain();
    d.verge();
    d.backdrop();
}
