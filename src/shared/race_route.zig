const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const api = @import("maps/api.zig");
const registry = @import("maps/registry.zig");
const oval = @import("maps/oval_route.zig");

const Vec3 = math.Vec3;

pub const max_samples = 4096;
pub const max_gates = 24;

pub const Sample = struct {
    pos: Vec3,
    tangent: Vec3,
    right: Vec3,
    left: f32,
    width_right: f32,
    distance: f32,
    curve: f32,
    wall_left: f32 = 0,
    wall_right: f32 = 0,
    reach_left: f32 = 0,
    reach_right: f32 = 0,
    crest_left: f32 = 0,
    crest_right: f32 = 0,
    line_left: f32 = 0,
    line_right: f32 = 0,
};

pub const Projection = struct {
    index: u16,
    distance: f32,
    lateral: f32,
    gap: f32,
};

pub const Gate = struct {
    index: u16,
    pos: Vec3,
    tangent: Vec3,
    distance: f32,
    half_width: f32,
};

pub const Track = struct {
    samples: [max_samples]Sample = undefined,
    count: usize = 0,
    spacing: f32 = 2,
    length: f32 = 0,
    grid: [11]api.GridSlot = undefined,
    gates: [max_gates]Gate = undefined,
    gate_count: usize = 0,

    pub fn at(t: *const Track, i: usize) *const Sample {
        return &t.samples[i % t.count];
    }

    pub fn wrap(t: *const Track, i: isize) usize {
        const n: isize = @intCast(t.count);

        return @intCast(@mod(i, n));
    }

    pub fn indexAt(t: *const Track, distance: f32) usize {
        const d = @mod(distance, t.length);

        return @min(t.count - 1, @as(usize, @intFromFloat(d / t.spacing)));
    }

    pub fn point(t: *const Track, distance: f32, lateral: f32) Vec3 {
        const d = @mod(distance, t.length);
        const fi = d / t.spacing;
        const i = @min(t.count - 1, @as(usize, @intFromFloat(fi)));
        const k = fi - @as(f32, @floatFromInt(i));
        const a = t.samples[i];
        const b = t.samples[(i + 1) % t.count];
        const centre = a.pos.lerp(b.pos, k);
        const right = a.right.lerp(b.right, k);

        return centre.add(right.scale(lateral));
    }

    pub fn project(t: *const Track, pos: Vec3, hint: usize, window: usize) Projection {
        var best: Projection = .{ .index = 0, .distance = 0, .lateral = 0, .gap = std.math.inf(f32) };
        const start: isize = @as(isize, @intCast(hint)) - @as(isize, @intCast(window));
        var k: usize = 0;

        while (k <= window * 2) : (k += 1) {
            consider(t, pos, t.wrap(start + @as(isize, @intCast(k))), &best);
        }

        return best;
    }

    pub fn locate(t: *const Track, pos: Vec3) Projection {
        var best_i: usize = 0;
        var best_d: f32 = std.math.inf(f32);
        var i: usize = 0;

        while (i < t.count) : (i += 4) {
            const d = t.samples[i].pos.sub(pos).flatLength();

            if (d < best_d) {
                best_d = d;
                best_i = i;
            }
        }

        return t.project(pos, best_i, 6);
    }

    fn consider(t: *const Track, pos: Vec3, i: usize, best: *Projection) void {
        const a = t.samples[i];
        const b = t.samples[(i + 1) % t.count];
        const seg = b.pos.sub(a.pos);
        const len2 = seg.x * seg.x + seg.z * seg.z;
        const rel = pos.sub(a.pos);
        const k = if (len2 > 1e-4) std.math.clamp((rel.x * seg.x + rel.z * seg.z) / len2, 0, 1) else 0;
        const on = a.pos.add(seg.scale(k));
        const off = pos.sub(on);
        const gap = off.x * off.x + off.z * off.z;

        if (gap >= best.gap) return;

        best.* = .{
            .index = @intCast(i),
            .distance = a.distance + t.spacing * k,
            .lateral = off.dot(a.right),
            .gap = gap,
        };
    }

    pub fn yawAt(t: *const Track, i: usize) f32 {
        const tan = t.at(i).tangent;

        return std.math.atan2(tan.x, tan.z);
    }
};

pub var track: Track = .{};

var oval_samples: [512]api.RouteSample = undefined;
var oval_route: api.Route = undefined;

pub fn ovalRoute() *const api.Route {
    const spacing: f32 = 2;
    const total = oval.length();
    const n: usize = @intFromFloat(@round(total / spacing));
    const step = total / @as(f32, @floatFromInt(n));
    const start = oval.hx - oval.corner;

    for (oval_samples[0..n], 0..) |*s, i| {
        const p = oval.point(start + step * @as(f32, @floatFromInt(i)));

        s.* = .{ .x = p[0], .z = p[1], .left = 7, .right = 7 };
    }

    for (&oval_route.grid, 0..) |*slot, i| {
        const row: f32 = @floatFromInt(i / 2);
        const side: f32 = if (i % 2 == 0) -3.5 else 3.5;

        slot.* = .{ .x = -8 - row * 7, .z = -oval.hz + side, .yaw = std.math.pi / 2.0 };
    }

    oval_route.samples = oval_samples[0..n];
    oval_route.spacing = step;
    oval_route.gates = &.{};

    return &oval_route;
}

pub fn current() *const api.Route {
    if (registry.current()) |d| {
        if (d.route) |r| return r;
    }

    return ovalRoute();
}

pub fn load(route: *const api.Route) void {
    const t = &track;
    const n = @min(route.samples.len, max_samples);

    t.count = n;
    t.spacing = route.spacing;
    t.length = route.spacing * @as(f32, @floatFromInt(n));
    t.grid = route.grid;

    for (route.samples[0..n], 0..) |src, i| {
        t.samples[i] = .{
            .pos = .{ .x = src.x, .y = terrain.height(src.x, src.z), .z = src.z },
            .tangent = .{},
            .right = .{},
            .left = src.left,
            .width_right = src.right,
            .distance = route.spacing * @as(f32, @floatFromInt(i)),
            .curve = 0,
        };
    }

    for (t.samples[0..n], 0..) |*s, i| {
        const prev = t.samples[(i + n - 1) % n].pos;
        const next = t.samples[(i + 1) % n].pos;
        const d = next.sub(prev);
        const len = @max(@sqrt(d.x * d.x + d.z * d.z), 1e-4);

        s.tangent = .{ .x = d.x / len, .z = d.z / len };
        s.right = s.tangent.cross(math.up);
    }

    for (t.samples[0..n], 0..) |*s, i| {
        const a = t.samples[(i + n - 2) % n].tangent;
        const b = t.samples[(i + 2) % n].tangent;
        const turn = std.math.atan2(a.x * b.z - a.z * b.x, a.x * b.x + a.z * b.z);

        s.curve = turn / (4 * route.spacing);
    }

    findWalls(t);
    findCrests(t, route);

    t.gate_count = 0;

    if (route.gates.len > 0) {
        for (route.gates) |g| {
            if (g == 0 or g >= n or t.gate_count + 1 >= max_gates) continue;

            addGate(g);
        }
    } else {
        const even: usize = @max(4, @min(max_gates - 1, @as(usize, @intFromFloat(t.length / 60))));

        for (1..even) |k| addGate(@intCast(n * k / even));
    }

    addGate(0);
    t.gates[t.gate_count - 1].distance = t.length;
}

const wall_reach: f32 = 60;
const wall_probe: f32 = 0.2;

fn wallAlong(s: Sample, sign: f32) f32 {
    var e: f32 = 0;

    while (e < wall_reach) : (e += wall_probe) {
        const p = s.pos.add(s.right.scale(sign * e));
        const sd = terrain.rail(p.x, p.z);

        if (sd <= 0) return e;
    }

    return 0;
}

fn findWalls(t: *Track) void {
    const n = t.count;

    for (t.samples[0..n]) |*s| {
        s.wall_left = wallAlong(s.*, -1);
        s.wall_right = wallAlong(s.*, 1);
    }

    var standing: [max_samples][2]bool = undefined;

    for (t.samples[0..n], 0..) |s, i| standing[i] = .{ s.wall_left > 0, s.wall_right > 0 };

    for (0..2) |side| {
        for (t.samples[0..n], 0..) |*s, i| {
            const own = if (side == 0) s.wall_left else s.wall_right;

            if (own > 0) continue;

            var k: usize = 1;

            while (k < 30) : (k += 1) {
                const a = t.samples[(i + k) % n];
                const b = t.samples[(i + n - k % n) % n];
                const wa = if (side == 0) a.wall_left else a.wall_right;
                const wb = if (side == 0) b.wall_left else b.wall_right;
                const got = @max(wa, wb);

                if (got > 0) {
                    if (side == 0) s.wall_left = -got else s.wall_right = -got;

                    break;
                }
            }
        }

        for (t.samples[0..n]) |*s| {
            if (side == 0) s.wall_left = @abs(s.wall_left) else s.wall_right = @abs(s.wall_right);
        }
    }

    var raw: [max_samples][2]f32 = undefined;

    for (t.samples[0..n], 0..) |s, i| raw[i] = .{ s.wall_left, s.wall_right };

    for (t.samples[0..n], 0..) |*s, i| {
        for (0..2) |side| {
            var window: [wall_window * 2 + 1]f32 = undefined;

            for (&window, 0..) |*w, k| w.* = raw[(i + n + k - wall_window) % n][side];

            std.mem.sort(f32, &window, {}, std.sort.asc(f32));

            const mid = window[wall_window];

            if (side == 0) s.wall_left = @min(s.wall_left, mid) else s.wall_right = @min(s.wall_right, mid);
        }
    }

    for (t.samples[0..n], 0..) |*s, i| {
        var far_left: f32 = 0;
        var far_right: f32 = 0;
        var bend_left: f32 = 0;
        var bend_right: f32 = 0;

        for (0..reach_window * 2 + 1) |k| {
            const j = (i + n + k - reach_window) % n;
            const c = t.samples[j].curve;

            far_left = @max(far_left, raw[j][0]);
            far_right = @max(far_right, raw[j][1]);

            if (k + bend_window >= reach_window and k <= reach_window + bend_window) {
                bend_left = @max(bend_left, -c);
                bend_right = @max(bend_right, c);
            }
        }

        s.reach_left = if (raw[i][0] > 0) far_left else 0;
        s.reach_right = if (raw[i][1] > 0) far_right else 0;

        if (s.wall_left * bend_left > wall_bend) s.wall_left = 0;
        if (s.wall_right * bend_right > wall_bend) s.wall_right = 0;

        if (!standing[i][0]) {
            s.wall_left = 0;
            s.reach_left = 0;
        }

        if (!standing[i][1]) {
            s.wall_right = 0;
            s.reach_right = 0;
        }
    }
}

pub const rail_margin: f32 = 0.1;

const rail_out: f32 = 1.55;
const steel_top: f32 = 0.79;
const gallery_top: f32 = 6.4;
const gallery_reach: usize = 8;
const truss_top: f32 = 6.1;
const truss_drop: f32 = 2.6;

fn galleried(samples: []const api.RouteSample, i: usize) bool {
    const n = samples.len;

    if (samples[i].zone != .cut) return false;

    for (1..gallery_reach) |k| {
        if (samples[(i + k) % n].zone != .cut or samples[(i + n - k) % n].zone != .cut) return false;
    }

    return true;
}

fn barrierTop(s: *const Sample, samples: []const api.RouteSample, i: usize, side: f32, width: f32) f32 {
    const zone = samples[i].zone;

    if (terrain.current == .desert_race) {
        const kind = @import("maps/desert_race_roadside.zig").barrier(zone) orelse return steel_top;

        return switch (kind) {
            .cast => 0.92,
            .masonry => 0.80,
        };
    }

    if (terrain.current != .forest_race) return steel_top;

    if (galleried(samples, i)) return gallery_top;

    if (zone != .open) return steel_top;

    const deck = s.pos.add(s.right.scale(side * (width + 1.75)));
    const below = s.pos.add(s.right.scale(side * (width + 7)));

    return if (terrain.height(deck.x, deck.z) - terrain.height(below.x, below.z) < truss_drop) steel_top else truss_top;
}

fn findCrests(t: *Track, route: *const api.Route) void {
    const samples = route.samples[0..t.count];

    for (t.samples[0..t.count], 0..) |*s, i| {
        const decked = terrain.current == .forest_race and samples[i].zone == .open;

        for ([_]f32{ -1, 1 }) |side| {
            const width = if (side < 0) s.left else s.width_right;
            const foot = s.pos.add(s.right.scale(side * (width + rail_out)));
            const base = if (decked) s.pos.y else terrain.height(foot.x, foot.z);
            const crest = base + barrierTop(s, samples, i, side, width) + rail_margin;

            const line = lineAlong(s.*, side, width);

            if (side < 0) {
                s.crest_left = crest;
                s.line_left = line;
            } else {
                s.crest_right = crest;
                s.line_right = line;
            }
        }
    }
}

fn lineAlong(s: Sample, side: f32, width: f32) f32 {
    var e = width;

    while (e < width + rail_out + 2) : (e += wall_probe) {
        const p = s.pos.add(s.right.scale(side * e));
        const gap = terrain.rail(p.x, p.z);

        if (gap <= 0) return e + gap;
    }

    return 0;
}

pub const Rail = struct { crest: f32, past: f32, out: Vec3 };

pub fn railBeside(t: *const Track, pos: Vec3) ?Rail {
    return if (t.count == 0) null else railAt(t, t.locate(pos));
}

pub fn railAt(t: *const Track, p: Projection) ?Rail {
    const a = t.at(p.index);
    const b = t.at(p.index + 1);
    const left = p.lateral < 0;
    const near = if (left) a.line_left else a.line_right;
    const far = if (left) b.line_left else b.line_right;

    if (near <= 0 and far <= 0) return null;

    const k = std.math.clamp((p.distance - a.distance) / t.spacing, 0, 1);
    const line = if (near <= 0) far else if (far <= 0) near else near + (far - near) * k;

    return .{
        .crest = if (left) @max(a.crest_left, b.crest_left) else @max(a.crest_right, b.crest_right),
        .past = @abs(p.lateral) - line,
        .out = a.right.lerp(b.right, k).normalize().scale(if (left) -1 else 1),
    };
}

const reach_window = 8;
const bend_window = 4;
const wall_bend = 0.7;

pub fn reachAt(t: *const Track, p: Projection) f32 {
    const s = t.at(p.index);

    return if (p.lateral < 0) s.reach_left else s.reach_right;
}

const wall_window = 3;

pub fn wallAt(t: *const Track, p: Projection) f32 {
    const a = t.at(p.index);
    const b = t.at(p.index + 1);
    const k = std.math.clamp((p.distance - a.distance) / t.spacing, 0, 1);
    const wa = if (p.lateral < 0) a.wall_left else a.wall_right;
    const wb = if (p.lateral < 0) b.wall_left else b.wall_right;

    if (wa <= 0 or wb <= 0) return 0;

    return wa + (wb - wa) * k;
}

fn addGate(i: u16) void {
    const t = &track;
    const s = t.samples[i];

    t.gates[t.gate_count] = .{
        .index = i,
        .pos = s.pos,
        .tangent = s.tangent,
        .distance = s.distance,
        .half_width = @max(s.left, s.width_right) + 3,
    };
    t.gate_count += 1;
}

test "open roadsides never count as past a wall" {
    const before = terrain.current;

    defer terrain.current = before;

    for ([_]terrain.Map{ .desert_race, .forest_race }) |m| {
        terrain.current = m;
        load(current());

        for (track.samples[0..track.count]) |s| {
            if (wallAlong(s, -1) > 0 or wallAlong(s, 1) > 0) continue;

            try std.testing.expect(s.wall_left > 0 or s.reach_left == 0);
            try std.testing.expect(s.wall_right > 0 or s.reach_right == 0);
        }
    }
}

test "oval route loads and projects" {
    terrain.current = .courtyard;
    load(ovalRoute());

    const t = &track;

    try std.testing.expect(t.count > 150);
    try std.testing.expect(t.gate_count >= 5);
    try std.testing.expect(@abs(t.length - oval.length()) < 1);

    const p = t.point(40, 0);
    const pr = t.locate(p.add(t.at(t.indexAt(40)).right.scale(2)));

    try std.testing.expect(@abs(pr.distance - 40) < 1.5);
    try std.testing.expect(@abs(pr.lateral - 2) < 0.2);
}

test "a race wall only stands where the map has one" {
    const before = terrain.current;

    defer {
        terrain.current = before;
        load(current());
    }

    for ([_]terrain.Map{ .desert_race, .forest_race }) |kind| {
        terrain.current = kind;
        load(current());

        for (track.samples[0..track.count]) |s| {
            if (s.wall_left > 0 or s.reach_left > 0) try std.testing.expect(wallAlong(s, -1) > 0);
            if (s.wall_right > 0 or s.reach_right > 0) try std.testing.expect(wallAlong(s, 1) > 0);
        }
    }
}
