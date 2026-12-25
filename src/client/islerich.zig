const std = @import("std");
const shared = @import("shared");
const matlib = @import("matlib.zig");
const town = @import("isletown.zig");

const Vec3 = shared.math.Vec3;
const battle = shared.maps.battle;
const parts = shared.maps.battle_parts;
const Part = parts.Part;

const smooth = shared.terrain.smooth;
const fbm = shared.terrain.fbm;

const full = 64000;

const stone_layer = 14;
const smooth_layer = 30;
const grain_layer = 11;
const upright_layer = 2;
const pane_layer = 10;
const paint_layer = 15;
const clay_layer = 1;
const cast_layer = 13;
const cloth_layer = 7;
const end_layer = 12;

threadlocal var part: Part = undefined;
threadlocal var ink: [3]f32 = .{ 255, 255, 255 };
threadlocal var lay: u8 = 0;
threadlocal var lit: bool = true;
threadlocal var sealed: *const fn () void = undefined;

pub threadlocal var coarse: bool = false;

pub const Kind = enum(u8) { outer, inner, glass };

pub fn begin(seal: *const fn () void) void {
    sealed = seal;
}

pub fn kindOf(p: Part) Kind {
    if (p.inside) return .inner;

    return if (p.mat == .glass) .glass else .outer;
}

fn v3(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn arr(v: Vec3) [3]f32 {
    return .{ v.x, v.y, v.z };
}

fn vecOf(a: [3]f32) Vec3 {
    return v3(a[0], a[1], a[2]);
}

fn mix(a: f32, b: f32, t: f32) f32 {
    return a + (b - a) * t;
}

fn blend(a: Vec3, b: Vec3, t: f32) Vec3 {
    return a.add(b.sub(a).scale(t));
}

fn hash(a: i32, b: i32, c: i32) f32 {
    var h = @as(u32, @bitCast(a)) *% 0x9e3779b1;

    h = (h ^ (h >> 15) ^ @as(u32, @bitCast(b))) *% 0x85ebca77;
    h = (h ^ (h >> 13) ^ @as(u32, @bitCast(c))) *% 0xc2b2ae3d;
    h = (h ^ (h >> 16)) *% 0x27d4eb2f;

    return @as(f32, @floatFromInt((h ^ (h >> 15)) >> 8)) / 16777216;
}

fn whole(v: f32) i32 {
    return @intFromFloat(std.math.clamp(v, -1e8, 1e8));
}

fn seedOf(v: Vec3) i32 {
    return whole(@round(v.x * 8)) *% 73856093 ^ whole(@round(v.y * 8)) *% 19349663 ^ whole(@round(v.z * 8)) *% 83492791;
}

fn whole2(v: f32) usize {
    return @intFromFloat(std.math.clamp(v, 0, 1e6));
}

fn need(n: usize) void {
    if (town.corners.items.len + n > full) sealed();
}

fn vert(at: Vec3, n: Vec3, tone: f32) u16 {
    const i: u16 = @intCast(town.corners.items.len);
    const k = if (lit) tone * town.shadeAt(at, n, part) else tone;

    town.corners.append(town.gpa, .{
        .x = at.x,
        .y = at.y,
        .z = at.z,
        .n = .{ @intFromFloat(n.x * 127), @intFromFloat(n.y * 127), @intFromFloat(n.z * 127), 0 },
        .c = .{ town.level(ink[0] * k), town.level(ink[1] * k), town.level(ink[2] * k), matlib.alpha(lay) },
    }) catch {};

    return i;
}

fn place(i: u16) Vec3 {
    const c = town.corners.items[i];

    return v3(c.x, c.y, c.z);
}

fn facing(i: u16) Vec3 {
    const n = town.corners.items[i].n;

    return v3(@floatFromInt(n[0]), @floatFromInt(n[1]), @floatFromInt(n[2]));
}

fn tri(a: u16, b: u16, c: u16) void {
    const cross = place(b).sub(place(a)).cross(place(c).sub(place(a)));

    if (cross.dot(cross) < 1e-14) return;

    const out = facing(a).add(facing(b)).add(facing(c));
    const list = if (cross.dot(out) < 0) [3]u16{ a, c, b } else [3]u16{ a, b, c };

    town.faces.appendSlice(town.gpa, &list) catch {};
}

fn flat(q: [4]Vec3, n: Vec3, tone: [4]f32) void {
    need(4);

    var id: [4]u16 = undefined;

    for (q, 0..) |c, i| id[i] = vert(c, n, tone[i]);

    tri(id[0], id[1], id[2]);
    tri(id[0], id[2], id[3]);
}

fn paint(color: [3]f32, layer: u8, k: f32) void {
    ink = town.soaked(.{ color[0] * k, color[1] * k, color[2] * k });
    lay = layer;
}

fn faceQuad(a: Vec3, b: Vec3, axis: usize, side: usize) [4]Vec3 {
    const lo = arr(a);
    const hi = arr(b);
    const j = (axis + 1) % 3;
    const k = (axis + 2) % 3;
    var out: [4]Vec3 = undefined;

    for ([4][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 1, 1 }, .{ 0, 1 } }, 0..) |s, i| {
        var p: [3]f32 = undefined;

        p[axis] = if (side == 1) hi[axis] else lo[axis];
        p[j] = if (s[0] == 1) hi[j] else lo[j];
        p[k] = if (s[1] == 1) hi[k] else lo[k];
        out[i] = vecOf(p);
    }

    return out;
}

fn normalOf(axis: usize, side: usize) Vec3 {
    var n = [3]f32{ 0, 0, 0 };

    n[axis] = if (side == 1) 1 else -1;

    return vecOf(n);
}

fn buried(p: Part) [3][2]bool {
    var out: [3][2]bool = undefined;

    for (0..3) |axis| {
        for (0..2) |side| out[axis][side] = town.hidden(faceQuad(p.min, p.max, axis, side), normalOf(axis, side), p);
    }

    return out;
}

const open: [3][2]bool = @splat(@splat(false));

fn along(axis: usize, s: [3]f32) u8 {
    const upright = if (axis == 1) s[2] > s[0] else s[1] > s[2 - axis];

    return if (upright) upright_layer else grain_layer;
}

fn blunt(a: Vec3, b: Vec3, tone: f32, shut: [3][2]bool) void {
    const wood = lay == grain_layer;

    defer if (wood) {
        lay = grain_layer;
    };

    for (0..3) |axis| {
        if (wood) lay = along(axis, arr(b.sub(a)));

        for (0..2) |side| {
            if (!shut[axis][side]) flat(faceQuad(a, b, axis, side), normalOf(axis, side), @splat(tone));
        }
    }
}

fn bevel(a: Vec3, b: Vec3, r: f32, tone: f32, shut: [3][2]bool) void {
    if (coarse) return blunt(a, b, tone, shut);

    need(24);

    const lo = arr(a);
    const hi = arr(b);
    const lim = @min(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) * 0.45;

    if (lim <= 0) return;

    const cut = @min(r, lim);
    const wood = lay == grain_layer;
    var id: [3][8]u16 = undefined;

    defer if (wood) {
        lay = grain_layer;
    };

    for (0..3) |axis| {
        if (wood) lay = along(axis, .{ hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2] });

        for (0..8) |bits| {
            const side = (bits >> @intCast(axis)) & 1;

            if (shut[axis][side]) continue;

            var p: [3]f32 = undefined;

            for (0..3) |i| {
                const s = (bits >> @intCast(i)) & 1;
                const back: f32 = if (i == axis or shut[i][s]) 0 else cut;

                p[i] = if (s == 1) hi[i] - back else lo[i] + back;
            }

            id[axis][bits] = vert(vecOf(p), normalOf(axis, side), tone);
        }
    }

    for (0..3) |axis| {
        const j = (axis + 1) % 3;
        const k = (axis + 2) % 3;
        const bj = @as(usize, 1) << @intCast(j);
        const bk = @as(usize, 1) << @intCast(k);

        for (0..2) |side| {
            const own = side << @intCast(axis);

            if (!shut[axis][side]) {
                tri(id[axis][own], id[axis][own | bj], id[axis][own | bj | bk]);
                tri(id[axis][own], id[axis][own | bj | bk], id[axis][own | bk]);
            }

            for (0..2) |other| {
                if (shut[axis][side] or shut[j][other]) continue;

                const e = own | (other << @intCast(j));

                tri(id[axis][e], id[axis][e | bk], id[j][e | bk]);
                tri(id[axis][e], id[j][e | bk], id[j][e]);
            }
        }
    }

    for (0..8) |bits| {
        if (shut[0][bits & 1] or shut[1][(bits >> 1) & 1] or shut[2][(bits >> 2) & 1]) continue;

        tri(id[0][bits], id[1][bits], id[2][bits]);
    }
}

fn fewer(n: usize, least: usize) usize {
    return if (coarse) @max(least, n / 2) else n;
}

fn rod(a: Vec3, b: Vec3, r0: f32, r1: f32, round: usize, caps: bool, tone: f32) void {
    const sides = if (coarse and r0 < 0.02) 3 else fewer(round, 4);

    need((sides + 1) * 4 + 4);

    const way = b.sub(a).normalize();
    const side = (if (@abs(way.y) > 0.9) v3(1, 0, 0) else v3(0, 1, 0)).cross(way).normalize();
    const lift = way.cross(side);
    const wood = lay == grain_layer and @abs(way.y) > 0.7;

    if (wood) lay = upright_layer;

    defer if (wood) {
        lay = grain_layer;
    };

    var last: [2]u16 = undefined;

    for (0..sides + 1) |i| {
        const t = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(sides)) * std.math.tau;
        const n = side.scale(@cos(t)).add(lift.scale(@sin(t)));
        const now = [2]u16{ vert(a.add(n.scale(r0)), n, tone), vert(b.add(n.scale(r1)), n, tone) };

        if (i > 0) {
            tri(last[0], last[1], now[1]);
            tri(last[0], now[1], now[0]);
        }

        last = now;
    }

    if (!caps) return;

    for ([_]Vec3{ a, b }, [_]f32{ r0, r1 }, [_]f32{ -1, 1 }) |c, r, k| {
        const n = way.scale(k);
        const mid = vert(c, n, tone);
        var old: u16 = 0;

        for (0..sides + 1) |i| {
            const t = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(sides)) * std.math.tau;
            const now = vert(c.add(side.scale(@cos(t) * r)).add(lift.scale(@sin(t) * r)), n, tone);

            if (i > 0) tri(mid, old, now);

            old = now;
        }
    }
}

fn lathe(foot: Vec3, rx: f32, rz: f32, profile: []const [2]f32, round: usize, tone: f32) void {
    const sides = fewer(round, 7);

    need((sides + 1) * profile.len);

    const first: u16 = @intCast(town.corners.items.len);
    const row: u16 = @intCast(sides + 1);

    for (profile, 0..) |p, k| {
        const a = profile[k -| 1];
        const b = profile[@min(k + 1, profile.len - 1)];
        const dr = b[0] - a[0];
        const dy = b[1] - a[1];

        for (0..sides + 1) |i| {
            const t = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(sides)) * std.math.tau;
            const n = v3(@cos(t) * dy, -dr * (rx + rz) / 2, @sin(t) * dy).normalize();

            _ = vert(foot.add(v3(@cos(t) * p[0] * rx, p[1], @sin(t) * p[0] * rz)), n, tone);
        }
    }

    for (0..profile.len - 1) |k| {
        for (0..sides) |i| {
            const at: u16 = first + @as(u16, @intCast(k)) * row + @as(u16, @intCast(i));

            tri(at, at + 1, at + row + 1);
            tri(at, at + row + 1, at + row);
        }
    }
}

fn torus(c: Vec3, axis: Vec3, r: f32, thick: f32, turns: usize, wedge: usize, tone: f32) void {
    const round = fewer(turns, 8);
    const sides = fewer(wedge, 4);

    need((round + 1) * (sides + 1));

    const side = (if (@abs(axis.y) > 0.9) v3(1, 0, 0) else v3(0, 1, 0)).cross(axis).normalize();
    const lift = axis.cross(side);
    const first: u16 = @intCast(town.corners.items.len);
    const row: u16 = @intCast(sides + 1);

    for (0..round + 1) |i| {
        const a = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(round)) * std.math.tau;
        const out = side.scale(@cos(a)).add(lift.scale(@sin(a)));

        for (0..sides + 1) |j| {
            const b = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(sides)) * std.math.tau;
            const n = out.scale(@cos(b)).add(axis.scale(@sin(b)));

            _ = vert(c.add(out.scale(r)).add(n.scale(thick)), n, tone);
        }
    }

    for (0..round) |i| {
        for (0..sides) |j| {
            const at = first + @as(u16, @intCast(i)) * row + @as(u16, @intCast(j));

            tri(at, at + 1, at + row + 1);
            tri(at, at + row + 1, at + row);
        }
    }
}

fn slab(a: Vec3, b: Vec3, r: f32, tone: f32) void {
    bevel(a, b, r, tone, open);
}

pub fn emit(p: Part) void {
    part = p;
    lit = true;
    paint(p.color, town.layer(p.mat), 1);

    switch (p.shape) {
        .box => box(p),
        .slope => slope(p),
        .steps => steps(p),
        else => town.emit(p),
    }
}

fn room(at: Vec3) bool {
    for (town.rooms) |m| {
        if (town.within(at, m.min, m.max, 0.05)) return true;
    }

    return false;
}

fn box(p: Part) void {
    const s = arr(p.max.sub(p.min));
    const thin: usize = if (s[0] <= s[1] and s[0] <= s[2]) 0 else if (s[1] <= s[2]) 1 else 2;
    const long: usize = if (s[0] >= s[1] and s[0] >= s[2]) 0 else if (s[1] >= s[2]) 1 else 2;
    const mid = 3 - thin - long;
    const over = p.max.y - battle.current().?.height((p.min.x + p.max.x) / 2, (p.min.z + p.max.z) / 2);

    if (thin == 1 and p.min.y < -90) return town.emit(p);
    if (thin == long or s[thin] <= 0) return plain(p, s);
    if (over < 0.085 and thin == 1) return town.emit(p);

    switch (p.mat) {
        .wood => if (!p.solid and s[1] > 3 and @max(s[0], s[2]) < 0.45 and p.min.y < 0) return fender(p, s),
        .shutter => if (p.fine and thin != 1 and s[1] > 0.4) return shutter(p, s, thin),
        .stone, .paving => return masonry(p, s),
        .plaster, .stucco => return wall(p),
        .planks => return planks(p, s, thin, long),
        .corrugated => return sheet(p, s),
        .sandbag => return bags(p, s),
        .log => return logs(p, s, thin, long),
        .tile => if (long != 1) return ridge(p, long),
        .metal => return metal(p, s, thin, mid, long),
        .dark => if (p.solid and @max(s[0], s[1], s[2]) < 0.75) return bollard(p, s) else if (p.fine and thin == 1 and s[0] < 0.8 and s[2] < 0.8) return cap(p, s),
        .trim => return trim(p, s, thin),
        else => {},
    }

    plain(p, s);
}

fn plain(p: Part, s: [3]f32) void {
    const wide = @min(s[0], s[1], s[2]);

    switch (p.mat) {
        .concrete => lay = cast_layer,
        .wood => lay = grain_layer,
        else => {},
    }

    const r: f32 = switch (p.mat) {
        .concrete => 0.03,
        .canvas => 0.05,
        .wood => 0.014,
        else => 0.012,
    };

    if (p.inside and p.mat != .wood) return town.emit(p);

    bevel(p.min, p.max, @min(r, wide * 0.28), 0.95 + 0.1 * hash(seedOf(p.min), 3, 1), buried(p));
}

fn trim(p: Part, s: [3]f32, thin: usize) void {
    if (p.fine and closed(blend(p.min, p.max, 0.5), 0.035)) return;

    const shut = buried(p);
    const tone = 0.96 + 0.07 * hash(seedOf(p.min), 7, 2);
    const long = @max(s[0], s[2]);

    if (coarse or s[1] < 0.09 or s[1] > 0.6 or long < 1.6 or thin == 1 and @min(s[0], s[2]) > 0.9) return bevel(p.min, p.max, @min(0.018, @min(s[0], s[1], s[2]) * 0.3), tone, shut);

    const steps_n = 3;
    const back = @min(0.05, @min(s[0], s[2]) * 0.2);

    for (0..steps_n) |i| {
        const t0 = @as(f32, @floatFromInt(i)) / steps_n;
        const t1 = @as(f32, @floatFromInt(i + 1)) / steps_n;
        const in = back * (1 - @as(f32, @floatFromInt(i)) / (steps_n - 1));
        var a = arr(p.min);
        var b = arr(p.max);

        a[1] = p.min.y + s[1] * t0;
        b[1] = p.min.y + s[1] * t1;

        for ([_]usize{ 0, 2 }) |k| {
            if (!shut[k][0]) a[k] += in;
            if (!shut[k][1]) b[k] -= in;
        }

        var hide = shut;

        if (i > 0) hide[1][0] = false;
        if (i + 1 < steps_n) hide[1][1] = true;

        bevel(vecOf(a), vecOf(b), 0.013, tone, hide);
    }
}

fn shutter(p: Part, s: [3]f32, thin: usize) void {
    if (coarse) return town.emit(p);

    const wide = 2 - thin;
    const lo = arr(p.min);
    const hi = arr(p.max);
    const rim = @min(0.065, s[wide] * 0.2);
    const seed = seedOf(p.min);
    const tone = 0.92 + 0.14 * hash(seed, 11, 0);

    lay = grain_layer;

    const Box = struct {
        fn put(th: usize, wi: usize, ua: f32, ub: f32, y0: f32, y1: f32, t0: f32, t1: f32, k: f32) void {
            var a: [3]f32 = undefined;
            var b: [3]f32 = undefined;

            a[th] = t0;
            b[th] = t1;
            a[wi] = ua;
            b[wi] = ub;
            a[1] = y0;
            b[1] = y1;
            slab(vecOf(a), vecOf(b), 0.006, k);
        }
    };

    const mid_y = lo[1] + s[1] * 0.46;

    Box.put(thin, wide, lo[wide], lo[wide] + rim, lo[1], hi[1], lo[thin], hi[thin], tone);
    Box.put(thin, wide, hi[wide] - rim, hi[wide], lo[1], hi[1], lo[thin], hi[thin], tone * 0.98);
    Box.put(thin, wide, lo[wide] + rim, hi[wide] - rim, lo[1], lo[1] + rim * 1.5, lo[thin], hi[thin], tone * 0.96);
    Box.put(thin, wide, lo[wide] + rim, hi[wide] - rim, hi[1] - rim * 1.2, hi[1], lo[thin], hi[thin], tone);
    Box.put(thin, wide, lo[wide] + rim, hi[wide] - rim, mid_y, mid_y + rim * 1.1, lo[thin], hi[thin], tone * 0.98);

    const centre = (lo[thin] + hi[thin]) / 2;
    const half = s[thin] / 2;

    for ([_][2]f32{ .{ lo[1] + rim * 1.5, mid_y }, .{ mid_y + rim * 1.1, hi[1] - rim * 1.2 } }) |span| {
        const n: usize = @intFromFloat(@max(1, @round((span[1] - span[0]) / 0.052)));
        const pitch = (span[1] - span[0]) / @as(f32, @floatFromInt(n));

        for (0..n) |i| {
            const y = span[0] + pitch * @as(f32, @floatFromInt(i));
            const k = tone * (0.94 + 0.1 * hash(seed, @intCast(i), 5));

            for ([_]f32{ -1, 1 }) |way| {
                var q: [4][3]f32 = undefined;

                for (&q, 0..) |*c, j| {
                    c[wide] = if (j == 0 or j == 3) lo[wide] + rim else hi[wide] - rim;
                    c[1] = if (j < 2) y + pitch * 0.12 else y + pitch * 1.05;
                    c[thin] = centre + way * half * @as(f32, if (j < 2) 0.82 else 0.1);
                }

                var n3 = [3]f32{ 0, 0.62, 0 };

                n3[thin] = way * 0.78;
                flat(.{ vecOf(q[0]), vecOf(q[1]), vecOf(q[2]), vecOf(q[3]) }, vecOf(n3), .{ k, k, k * 0.42, k * 0.42 });
            }
        }
    }
}

pub fn window(p: Part, panes: bool) void {
    const s = arr(p.max.sub(p.min));
    const thin: usize = if (s[0] < s[2]) 0 else 2;
    const wide = 2 - thin;
    const lo = arr(p.min);
    const hi = arr(p.max);
    const deep = 0.075;
    const rim = 0.055;
    const seed = seedOf(p.min);
    const wood = [3]f32{ 176, 168, 150 };

    part = p;
    lit = true;
    paint(p.color, paint_layer, 1);

    if (s[thin] < 0.2) return if (panes) plain(p, s) else {};

    for (0..2) |side| {
        const out: f32 = if (side == 1) 1 else -1;
        const face = if (side == 1) hi[thin] else lo[thin];
        const n = normalOf(thin, side);
        const flush = room(blend(p.min, p.max, 0.5).add(n.scale(s[thin] / 2 + 0.25)));
        const pane = if (flush) face else face - out * deep;

        const at = struct {
            fn at(th: usize, wi: usize, t: f32, u: f32, y: f32) Vec3 {
                var c: [3]f32 = undefined;

                c[th] = t;
                c[wi] = u;
                c[1] = y;

                return vecOf(c);
            }
        }.at;

        if (panes) {
            glass(p, n, .{ at(thin, wide, pane, lo[wide], lo[1]), at(thin, wide, pane, hi[wide], lo[1]), at(thin, wide, pane, hi[wide], hi[1]), at(thin, wide, pane, lo[wide], hi[1]) });

            continue;
        }

        paint(.{ 190, 180, 160 }, clay_layer, 1);

        for (0..if (flush) 0 else 4) |e| {
            const across = e < 2;
            const far = e % 2 == 1;
            const edge = if (across) (if (far) hi[wide] else lo[wide]) else if (far) hi[1] else lo[1];
            const a = if (across) at(thin, wide, face, edge, lo[1]) else at(thin, wide, face, lo[wide], edge);
            const b = if (across) at(thin, wide, face, edge, hi[1]) else at(thin, wide, face, hi[wide], edge);
            const c = if (across) at(thin, wide, pane, edge, hi[1]) else at(thin, wide, pane, hi[wide], edge);
            const d = if (across) at(thin, wide, pane, edge, lo[1]) else at(thin, wide, pane, lo[wide], edge);

            flat(.{ a, b, c, d }, normalOf(if (across) wide else 1, if (far) 0 else 1), .{ 0.92, 0.92, 0.55, 0.55 });
        }

        const half = (lo[wide] + hi[wide]) / 2;
        const bar = lo[1] + s[1] * 0.64;
        const bars = [_][4]f32{
            .{ lo[wide], lo[wide] + rim, lo[1], hi[1] },
            .{ hi[wide] - rim, hi[wide], lo[1], hi[1] },
            .{ lo[wide] + rim, hi[wide] - rim, lo[1], lo[1] + rim * 1.3 },
            .{ lo[wide] + rim, hi[wide] - rim, hi[1] - rim, hi[1] },
            .{ half - 0.042, half + 0.042, lo[1] + rim * 1.3, hi[1] - rim },
            .{ lo[wide] + rim, half - 0.042, bar - 0.017, bar + 0.017 },
            .{ half + 0.042, hi[wide] - rim, bar - 0.017, bar + 0.017 },
        };

        paint(wood, grain_layer, 0.92 + 0.16 * hash(seed, 21, 0));

        for (bars, 0..) |b, i| {
            const proud: f32 = if (i < 5) 0.034 else 0.02;
            const a = at(thin, wide, @min(pane - out * 0.01, pane + out * proud), b[0], b[2]);
            const c = at(thin, wide, @max(pane - out * 0.01, pane + out * proud), b[1], b[3]);
            var hide = open;

            hide[thin][1 - side] = true;
            bevel(a, c, 0.007, 1, hide);
        }
    }
}

fn glass(p: Part, n: Vec3, q: [4]Vec3) void {
    const seed = seedOf(p.min);
    const luck = hash(seed, 31, 1);
    const style = hash(seed, 32, 1);
    const cols: usize = if (coarse) 6 else 16;
    const rows: usize = if (coarse) 3 else 8;
    const indoors = room(q[0].add(q[2]).scale(0.5).add(n.scale(0.25)));
    const cloth = if (hash(seed, 33, 1) < 0.6) [3]f32{ 186, 176, 156 } else [3]f32{ 150, 158, 158 };
    const side = 0.22 + 0.13 * hash(seed, 34, 1);
    const drop = 0.4 + 0.2 * hash(seed, 35, 1);

    lit = false;

    defer lit = true;

    need((cols + 1) * (rows + 1));

    const first: u16 = @intCast(town.corners.items.len);

    for (0..rows + 1) |iy| {
        const v = @as(f32, @floatFromInt(iy)) / @as(f32, @floatFromInt(rows));

        for (0..cols + 1) |ix| {
            const u = @as(f32, @floatFromInt(ix)) / @as(f32, @floatFromInt(cols));
            const at = blend(blend(q[0], q[1], u), blend(q[3], q[2], u), v);
            const fold = 0.80 + 0.2 * @sin(u * 58 + luck * 9);
            const hung: f32 = if (style < 0.4) 0 else if (style < 0.8) 1 - smooth(side - 0.03, side + 0.03, @min(u, 1 - u) + 0.05 * v) else 1 - smooth(drop - 0.05, drop + 0.05, v);
            const streak = 0.16 * smooth(0.35, 0.5, @mod(u * 0.7 + v * 0.8 + luck, 1.0)) * (1 - smooth(0.6, 0.75, @mod(u * 0.7 + v * 0.8 + luck, 1.0)));
            const sky = if (indoors) 0.9 else std.math.clamp(smooth(0.05, 1.05, v) * (0.5 + 0.35 * luck) + streak, 0, 1);
            var c: [3]f32 = undefined;

            for (&c, [3]f32{ 34, 35, 36 }, cloth, [3]f32{ 136, 160, 180 }) |*o, dark, warm, blue| {
                o.* = mix(mix(dark * (0.75 + 0.6 * v), warm * 0.62 * fold, hung), blue, sky * (1 - 0.35 * hung));
            }

            paint(c, paint_layer, 1);
            _ = vert(at, n, 1);
        }
    }

    for (0..rows) |iy| {
        for (0..cols) |ix| {
            const a = first + @as(u16, @intCast(iy * (cols + 1) + ix));
            const b = a + @as(u16, @intCast(cols + 1));

            tri(a, a + 1, b + 1);
            tri(a, b + 1, b);
        }
    }
}

fn closed(at: Vec3, e: f32) bool {
    for (town.kin) |k| {
        if (k.mat == .glass and town.within(at, k.min, k.max, e)) return true;
    }

    return false;
}

const Face = struct { o: Vec3, u: Vec3, n: Vec3, len: f32, base: f32 };

fn sideOf(p: Part, axis: usize, side: usize) Face {
    const n = normalOf(axis, side);
    const x = if (axis == 0) (if (side == 1) p.max.x else p.min.x) else p.min.x;
    const z = if (axis == 2) (if (side == 1) p.max.z else p.min.z) else p.min.z;
    const u = if (axis == 0) v3(0, 0, 1) else v3(1, 0, 0);

    return .{ .o = v3(x, 0, z), .u = u, .n = n, .len = if (axis == 0) p.max.z - p.min.z else p.max.x - p.min.x, .base = if (axis == 0) p.min.z else p.min.x };
}

fn joint(k: i32, j: i32, size: f32) f32 {
    return (@as(f32, @floatFromInt(j)) + hash(k, 0, 78) + (hash(k, j, 77) - 0.5) * 0.52) * size;
}

fn bed(k: i32, own: i32) f32 {
    return (@as(f32, @floatFromInt(k)) + (hash(k, own, 5) - 0.5) * 0.52) * 0.185;
}

fn cornered(f: Face, y: f32, far: bool) bool {
    const at = f.o.add(f.u.scale(if (far) f.len + 0.08 else -0.08)).add(f.n.scale(-0.06)).add(v3(0, y, 0));

    for (town.kin) |k| {
        if (k.solid and k.mat != .glass and town.within(at, k.min, k.max, 0)) return false;
    }

    return true;
}

fn mated(p: Part, f: Face, y: f32, far: bool) bool {
    const at = f.o.add(f.u.scale(if (far) f.len + 0.05 else -0.05)).add(f.n.scale(-0.03)).add(v3(0, y, 0));
    const out = at.add(f.n.scale(0.06));

    for (town.kin) |k| {
        if (k.solid and k.mat == p.mat and k.owner == p.owner and town.within(at, k.min, k.max, 0) and !town.within(out, k.min, k.max, 0)) return true;
    }

    return false;
}

fn tooth(row: i32, at: f32) f32 {
    return (hash(row, whole(@round(at * 20)), 88) - 0.5) * 0.3;
}

const Holes = struct {
    at: [72][4]f32 = undefined,
    n: usize = 0,

    fn band(h: *const Holes, y: f32, top: f32) f32 {
        var next = top;

        for (h.at[0..h.n]) |q| {
            for ([_]f32{ q[2], q[3] }) |e| {
                if (e > y + 0.03 and e < next - 0.03) next = e;
            }
        }

        return next;
    }

    fn spans(h: *const Holes, y: f32, len: f32, out: *[73][2]f32) [][2]f32 {
        var n: usize = 0;
        var u: f32 = 0;

        while (u < len) {
            var next = len;
            var past = len;

            for (h.at[0..h.n]) |q| {
                if (y < q[2] or y > q[3] or q[1] <= u or q[0] >= next) continue;

                next = @max(u, q[0]);
                past = q[1];
            }

            if (next - u > 0.004) {
                out[n] = .{ u, next };
                n += 1;
            }

            u = past;
            if (n == out.len) break;
        }

        return out[0..n];
    }

    fn within(h: *const Holes, u: f32, y: f32) bool {
        for (h.at[0..h.n]) |q| {
            if (u > q[0] and u < q[1] and y > q[2] and y < q[3]) return true;
        }

        return false;
    }
};

fn holesOf(p: Part, axis: usize, f: Face) Holes {
    var out: Holes = .{};
    const wide = 2 - axis;
    const face = arr(f.o)[axis];

    for (town.kin) |k| {
        if (k.mat != .glass or k.shape != .box or out.n == 24) continue;

        const lo = arr(k.min);
        const hi = arr(k.max);

        if (hi[axis] - lo[axis] > hi[wide] - lo[wide] or face < lo[axis] - 0.02 or face > hi[axis] + 0.02) continue;

        const q = [4]f32{ lo[wide] - f.base, hi[wide] - f.base, lo[1], hi[1] };

        if (q[1] <= 0.01 or q[0] >= f.len - 0.01 or q[3] <= p.min.y + 0.01 or q[2] >= p.max.y - 0.01) continue;

        out.at[out.n] = q;
        out.n += 1;
    }

    return out;
}

fn masonry(p: Part, s: [3]f32) void {
    const shut = buried(p);
    const rough = p.mat == .paving;
    const own: i32 = p.owner;
    const thick = @min(s[0], s[2]) >= 0.2;
    const land = battle.current().?;

    for ([_]usize{ 0, 2 }) |axis| {
        for (0..2) |side| {
            if (shut[axis][side]) continue;

            const f = sideOf(p, axis, side);
            const probe = f.o.add(f.u.scale(f.len / 2)).add(f.n.scale(0.25));
            const quad = faceQuad(p.min, p.max, axis, side);

            if (f.len < 0.05) continue;

            if (room(v3(probe.x, p.min.y + @min(0.4, s[1] / 2), probe.z))) {
                town.quad(quad, f.n, p, 1);

                continue;
            }

            const ends = [2]f32{ land.height(f.o.x + f.n.x * 0.3, f.o.z + f.n.z * 0.3), land.height(f.o.x + f.u.x * f.len + f.n.x * 0.3, f.o.z + f.u.z * f.len + f.n.z * 0.3) };
            const low = @max(p.min.y, @min(ends[0], ends[1], land.height(probe.x, probe.z)) - 0.25, -1.4);

            if (low >= p.max.y - 0.02) continue;

            const holes = holesOf(p, axis, f);
            const round = rough and holes.n == 0;
            const deep: f32 = if (round and thick) 0.045 else 0.018;

            lit = true;
            mortar(p, f, &holes, low, deep);

            if (round) {
                rubble(p, f, low, deep);

                continue;
            }

            coursed(p, f, &holes, low, deep, own, @intCast(axis));
        }
    }

    if (!shut[1][1]) lid(p, s, rough);
    if (!shut[1][0]) {
        lit = true;
        paint(p.color, stone_layer, 1);
        town.quad(faceQuad(p.min, p.max, 1, 0), v3(0, -1, 0), p, 1);
    }
}

fn mortar(p: Part, f: Face, holes: *const Holes, low: f32, deep: f32) void {
    const inner = f.o.add(f.n.scale(-deep));
    var store: [73][2]f32 = undefined;
    var y = low;

    while (y < p.max.y - 0.001) {
        const top = holes.band(y, p.max.y);

        for (holes.spans((y + top) / 2, f.len, &store)) |e| {
            const n: usize = @intFromFloat(@max(1, @ceil((e[1] - e[0]) / 2.4)));

            for (0..n) |i| {
                const from_u = mix(e[0], e[1], @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n)));
                const to_u = mix(e[0], e[1], @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(n)));
                const a = inner.add(f.u.scale(from_u));
                const b = inner.add(f.u.scale(to_u));
                const age = town.weathered(a.add(b).scale(0.5).add(v3(0, (y + top) / 2, 0)), p);

                paint(.{ mix(p.color[0], 176, 0.3) * age[0], mix(p.color[1], 164, 0.3) * age[1], mix(p.color[2], 142, 0.3) * age[2] }, smooth_layer, 0.74);
                flat(.{ a.add(v3(0, y, 0)), b.add(v3(0, y, 0)), b.add(v3(0, top, 0)), a.add(v3(0, top, 0)) }, f.n, .{ 1, 1, 1, 1 });
            }
        }

        y = top;
    }
}

fn coursed(p: Part, f: Face, holes: *const Holes, low: f32, deep: f32, own: i32, axis: i32) void {
    const size: f32 = 0.33;
    const reach_m: f32 = 1.7;
    const quoins = [2]bool{ cornered(f, (low + p.max.y) / 2, false), cornered(f, (low + p.max.y) / 2, true) };
    var store: [73][2]f32 = undefined;
    var pair = @divFloor(whole(@floor(low / 0.185)) - 1, 2);

    while (bed(pair * 2, own) < p.max.y - 0.02) : (pair += 1) {
        var full_holes = holes.*;
        const from_y = bed(pair * 2, own);
        const to_y = bed(pair * 2 + 2, own);

        if (from_y >= low - 0.01 and to_y <= p.max.y + 0.01) {
            var m = whole(@floor(f.base / reach_m)) - 1;

            while (@as(f32, @floatFromInt(m)) * reach_m < f.base + f.len and full_holes.n < full_holes.at.len) : (m += 1) {
                const salt = pair *% 977 +% axis *% 13 +% own *% 7;

                if (hash(salt, m, 40) > 0.46) continue;

                const a = (@as(f32, @floatFromInt(m)) + 0.08 + 0.55 * hash(salt, m, 41)) * reach_m - f.base;
                const b = a + 0.25 + 0.2 * hash(salt, m, 42);

                if (a < 0.5 or b > f.len - 0.5) continue;

                const clear = for (holes.at[0..holes.n]) |q| {
                    if (q[0] < b + 0.08 and q[1] > a - 0.08 and q[2] < to_y + 0.02 and q[3] > from_y - 0.02) break false;
                } else true;

                if (!clear) continue;

                full_holes.at[full_holes.n] = .{ a, b, from_y, to_y };
                full_holes.n += 1;
                block(p, f, a, b, from_y, to_y, deep, salt, m);
            }
        }

        for ([_]i32{ pair * 2, pair * 2 + 1 }) |k| {
            var y0 = @max(low, bed(k, own));
            const high = @min(p.max.y, bed(k + 1, own));
            const row = k *% 31 +% axis +% own *% 5;

            while (y0 < high - 0.001) {
                const y1 = holes.band(y0, high);

                defer y0 = y1;

                if (y1 - y0 < 0.035) continue;

                for (full_holes.spans((y0 + y1) / 2, f.len, &store)) |e| {
                    var a0 = e[0];
                    var b0 = e[1];
                    const long: f32 = if (@mod(k + @divTrunc(axis, 2), 2) == 0) 0.44 else 0.24;

                    if (quoins[0] and a0 < 0.001 and b0 - a0 > long + 0.2) {
                        block(p, f, a0, a0 + long, y0, y1, deep, row, 9001);
                        a0 += long;
                    }

                    if (quoins[1] and b0 > f.len - 0.001 and b0 - a0 > long + 0.2) {
                        block(p, f, b0 - long, b0, y0, y1, deep, row, 9002);
                        b0 -= long;
                    }

                    if (a0 < 0.001 and mated(p, f, (y0 + y1) / 2, false)) a0 += tooth(row, f.base);
                    if (b0 > f.len - 0.001 and mated(p, f, (y0 + y1) / 2, true)) b0 += tooth(row, f.base + f.len);

                    const from = f.base + a0;
                    const to = f.base + b0;
                    var j = whole(@floor(from / size)) - 3;
                    var a = from;

                    while (a < to - 0.001) : (j += 1) {
                        const next = joint(row, j + 1, size);

                        if (next < a + 0.1 and next < to) continue;

                        const b = if (next > to - 0.1) to else next;

                        block(p, f, a - f.base, b - f.base, y0, y1, deep, row, j);
                        a = b;
                    }
                }
            }
        }
    }
}

fn stoneInk(p: Part, at: Vec3, k: i32, j: i32) void {
    const own = hash(k, j, 2);
    const warm = hash(k, j, 3) - 0.5;
    const age = town.weathered(at, p);
    const old = 0.90 + 0.20 * own - @as(f32, if (own < 0.06) 0.08 else 0);

    paint(.{ p.color[0] * age[0] * (1 + warm * 0.08), p.color[1] * age[1], p.color[2] * age[2] * (1 - warm * 0.14) }, if (hash(k, j, 6) < 0.3) stone_layer else smooth_layer, old);
}

fn block(p: Part, f: Face, a: f32, b: f32, y0: f32, y1: f32, deep: f32, k: i32, j: i32) void {
    need(8);

    const gap: f32 = 0.0055;
    const soft = @min(0.017, (b - a) * 0.25, (y1 - y0) * 0.25);
    const proud = (hash(k, j, 1) - 0.3) * 0.022;

    lit = true;
    stoneInk(p, f.o.add(f.u.scale((a + b) / 2)).add(v3(0, (y0 + y1) / 2, 0)), k, j);

    if (coarse) {
        var id: [4]u16 = undefined;

        for (&id, 0..) |*c, i| {
            const right = i == 1 or i == 2;
            const up = i >= 2;
            const at = f.o.add(f.u.scale(if (right) b - gap * 1.8 else a + gap * 1.8)).add(v3(0, if (up) y1 - gap * 1.8 else y0 + gap * 1.8, 0));

            c.* = vert(at.add(f.n.scale(proud * 0.6)), f.n.add(f.u.scale(@as(f32, if (right) 0.16 else -0.16))).add(v3(0, if (up) 0.16 else -0.16, 0)).normalize(), if (up) 1.0 else 0.95);
        }

        tri(id[0], id[1], id[2]);
        tri(id[0], id[2], id[3]);

        return;
    }

    var rim: [4]u16 = undefined;
    var front: [4]u16 = undefined;

    for (0..4) |i| {
        const right = i == 1 or i == 2;
        const up = i >= 2;
        const su: f32 = if (right) 1 else -1;
        const sy: f32 = if (up) 1 else -1;
        const u = if (right) b - gap else a + gap;
        const y = if (up) y1 - gap else y0 + gap;
        const corner = k *% 4 +% @as(i32, @intCast(i));
        const iu = soft * (0.75 + 0.8 * hash(corner, j, 9));
        const iy = soft * (0.75 + 0.8 * hash(corner, j, 10));

        rim[i] = vert(f.o.add(f.u.scale(u)).add(v3(0, y, 0)).add(f.n.scale(-deep)), f.n.add(f.u.scale(su * 0.9)).add(v3(0, sy * 0.9, 0)).normalize(), 0.76);
        front[i] = vert(f.o.add(f.u.scale(u - su * iu)).add(v3(0, y - sy * iy, 0)).add(f.n.scale(proud)), f.n.add(f.u.scale(su * 0.22)).add(v3(0, sy * 0.22, 0)).normalize(), if (up) 1.03 else 0.97);
    }

    tri(front[0], front[1], front[2]);
    tri(front[0], front[2], front[3]);

    for (0..4) |i| {
        const n = (i + 1) % 4;

        tri(front[i], rim[i], rim[n]);
        tri(front[i], rim[n], front[n]);
    }
}

fn rubble(p: Part, f: Face, low: f32, deep: f32) void {
    const cw: f32 = 0.29;
    const ch: f32 = 0.225;
    const top = p.max.y;
    const own: i32 = @as(i32, p.owner) +% whole(f.n.x * 3 + f.n.z * 7);

    const Seeds = struct {
        fn at(i: i32, j: i32, salt: i32) [2]f32 {
            const odd: f32 = if (@mod(j, 2) == 0) 0 else 0.5;

            return .{
                (@as(f32, @floatFromInt(i)) + odd + (hash(i, j, salt +% 61) - 0.5) * 0.6) * cw,
                (@as(f32, @floatFromInt(j)) + (hash(i, j, salt +% 62) - 0.5) * 0.55) * ch,
            };
        }
    };

    const turns: usize = if (coarse) 7 else 10;
    var j = whole(@floor(low / ch)) - 1;

    while (@as(f32, @floatFromInt(j - 1)) * ch < top) : (j += 1) {
        var i = whole(@floor(f.base / cw)) - 2;

        while (@as(f32, @floatFromInt(i - 1)) * cw < f.base + f.len) : (i += 1) {
            const c = Seeds.at(i, j, own);
            const u = c[0] - f.base;

            if (u < 0.03 or u > f.len - 0.03 or c[1] < low + 0.02 or c[1] > top - 0.03) continue;

            var walls: [18][3]f32 = undefined;
            var n: usize = 0;

            for ([_]i32{ -1, 0, 1 }) |dj| {
                for ([_]i32{ -2, -1, 0, 1, 2 }) |di| {
                    if (di == 0 and dj == 0) continue;

                    const o = Seeds.at(i + di, j + dj, own);

                    if (o[0] < f.base + 0.03 or o[0] > f.base + f.len - 0.03 or o[1] < low + 0.02 or o[1] > top - 0.03) continue;

                    const dx = o[0] - c[0];
                    const dy = o[1] - c[1];
                    const away = @max(0.02, @sqrt(dx * dx + dy * dy));

                    walls[n] = .{ dx / away, dy / away, away / 2 };
                    n += 1;
                }
            }

            for ([_][3]f32{ .{ -1, 0, u }, .{ 1, 0, f.len - u }, .{ 0, -1, c[1] - low }, .{ 0, 1, top - c[1] } }) |w| {
                walls[n] = w;
                n += 1;
            }

            need(turns * 2 + 1);

            const centre = f.o.add(f.u.scale(u)).add(v3(0, c[1], 0));
            const proud = 0.008 + 0.03 * hash(i, j, own +% 63);
            const lean = [2]f32{ (hash(i, j, own +% 64) - 0.5) * 0.24, (hash(i, j, own +% 65) - 0.5) * 0.24 };
            const first: u16 = @intCast(town.corners.items.len);

            stoneInk(p, centre, i *% 7 +% own, j);
            ink = .{ ink[0] * (0.92 + 0.2 * hash(i, j, own +% 66)), ink[1] * (0.92 + 0.2 * hash(i, j, own +% 66)), ink[2] * (0.92 + 0.2 * hash(i, j, own +% 66)) };

            for (0..turns) |k| {
                const angle = (@as(f32, @floatFromInt(k)) + 0.6 * hash(i, j, own +% 67)) / @as(f32, @floatFromInt(turns)) * std.math.tau;
                const cx = @cos(angle);
                const cy = @sin(angle);
                var sum: f32 = 0;

                for (walls[0..n]) |w| {
                    const q = @max(0, cx * w[0] + cy * w[1]) / @max(0.02, w[2] - 0.006);
                    const q2 = q * q;
                    const q4 = q2 * q2;

                    sum += q4 * q4 * q4;
                }

                const far = 1 / std.math.pow(f32, @max(sum, 1e-9), 1.0 / 12.0);
                const dir = f.u.scale(cx).add(v3(0, cy, 0));

                if (coarse) {
                    _ = vert(centre.add(dir.scale(far * 0.95)).add(f.n.scale(proud * 0.4)), f.n.add(dir.scale(0.3)).normalize(), 0.97 + 0.04 * cy);

                    continue;
                }

                _ = vert(centre.add(dir.scale(far)).add(f.n.scale(-deep)), f.n.add(dir.scale(1.1)).normalize(), 0.74);
                _ = vert(centre.add(dir.scale(far - @min(0.034, far * 0.32))).add(f.n.scale(proud + (cx * lean[0] + cy * lean[1]) * far)), f.n.add(dir.scale(0.42)).normalize(), 0.98 + 0.05 * cy);
            }

            if (coarse) {
                for (1..turns - 1) |k| tri(first, first + @as(u16, @intCast(k)), first + @as(u16, @intCast(k + 1)));

                continue;
            }

            const mid = vert(centre.add(f.n.scale(proud + 0.012)), f.n, 1.04);

            for (0..turns) |k| {
                const a = first + @as(u16, @intCast(k * 2));
                const b = first + @as(u16, @intCast((k + 1) % turns * 2));

                tri(a, b, b + 1);
                tri(a, b + 1, a + 1);
                tri(mid, a + 1, b + 1);
            }
        }
    }
}

fn lid(p: Part, s: [3]f32, rough: bool) void {
    const y = p.max.y;

    if (@min(s[0], s[2]) < 0.12) return town.quad(faceQuad(p.min, p.max, 1, 1), v3(0, 1, 0), p, 1);

    const along_x = s[0] >= s[2];
    const len = if (along_x) s[0] else s[2];
    const across = if (along_x) s[2] else s[0];
    const size: f32 = if (rough) 0.42 else 0.72;
    const rows: usize = @max(1, @as(usize, @intFromFloat(@round(across / size))));

    if (len * across > 700) return town.quad(faceQuad(p.min, p.max, 1, 1), v3(0, 1, 0), p, 1);

    for (0..rows) |r| {
        const c0 = across * @as(f32, @floatFromInt(r)) / @as(f32, @floatFromInt(rows));
        const c1 = across * @as(f32, @floatFromInt(r + 1)) / @as(f32, @floatFromInt(rows));
        const n: usize = @max(1, @as(usize, @intFromFloat(@round(len / (size * 1.35)))));

        for (0..n) |i| {
            const k = seedOf(p.min) +% @as(i32, @intCast(r * 131));
            const shift = 0.5 * @as(f32, @floatFromInt(r % 2));
            const e0 = if (i == 0) 0 else (@as(f32, @floatFromInt(i)) + shift + (hash(k, @intCast(i), 4) - 0.5) * 0.3) / @as(f32, @floatFromInt(n)) * len;
            const e1 = if (i + 1 == n) len else (@as(f32, @floatFromInt(i + 1)) + shift + (hash(k, @intCast(i + 1), 4) - 0.5) * 0.3) / @as(f32, @floatFromInt(n)) * len;

            if (@min(e1, len) - e0 < 0.06) continue;

            const top = y + (hash(k, @intCast(i), 6) - 0.6) * 0.014;
            const a = if (along_x) v3(p.min.x + e0 + 0.006, y - 0.05, p.min.z + c0 + 0.006) else v3(p.min.x + c0 + 0.006, y - 0.05, p.min.z + e0 + 0.006);
            const b = if (along_x) v3(p.min.x + @min(e1, len) - 0.006, top, p.min.z + c1 - 0.006) else v3(p.min.x + c1 - 0.006, top, p.min.z + @min(e1, len) - 0.006);
            var hide = open;

            hide[1][0] = true;
            paint(p.color, stone_layer, 0.88 + 0.2 * hash(k, @intCast(i), 8));

            if (coarse) hide = .{ .{ true, true }, .{ true, false }, .{ true, true } };

            bevel(a, b, 0.018, 1, hide);
        }
    }
}

fn wall(p: Part) void {
    const shut = buried(p);

    if (!shut[1][1]) town.quad(faceQuad(p.min, p.max, 1, 1), v3(0, 1, 0), p, 1);
    if (!shut[1][0]) town.quad(faceQuad(p.min, p.max, 1, 0), v3(0, -1, 0), p, 1);

    for ([_]usize{ 0, 2 }) |axis| {
        for (0..2) |side| {
            if (shut[axis][side]) continue;

            const f = sideOf(p, axis, side);
            const tall = p.max.y - p.min.y;
            const centre = f.o.add(f.u.scale(f.len / 2)).add(v3(0, p.min.y + tall / 2, 0)).add(f.n.scale(0.25));

            if (f.len < 0.5 or tall < 0.3 or p.fine or p.inside or room(centre)) {
                town.quad(faceQuad(p.min, p.max, axis, side), f.n, p, 1);

                continue;
            }

            trowelled(p, f, tall, axis);
        }
    }
}

fn swell(f: Face, u: f32, y: f32) f32 {
    const w = f.base + u;
    const k = f.o.dot(f.n);

    return (fbm(w * 0.85 + k * 3.1, y * 0.85 + k * 1.7) - 0.5) * 0.034 + (fbm(w * 3.1 + 5, y * 3.1 + k) - 0.5) * 0.008;
}

fn linesOf(out: *[256]f32, size: f32, step: f32, edges: []const f32) []f32 {
    const whole_n: usize = @intFromFloat(std.math.clamp(@ceil(size / step), 1, 200));
    var n: usize = 0;

    for (0..whole_n + 1) |i| {
        out[n] = size * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(whole_n));
        n += 1;
    }

    for (edges) |e| {
        if (e <= 0.002 or e >= size - 0.002 or n == out.len) continue;

        out[n] = e;
        n += 1;
    }

    std.mem.sort(f32, out[0..n], {}, std.sort.asc(f32));

    return out[0..n];
}

fn trowelled(p: Part, f: Face, tall: f32, axis: usize) void {
    const holes = holesOf(p, axis, f);
    const step: f32 = if (coarse) 1.0 else 0.3;
    var store: [2][256]f32 = undefined;
    var edges: [2][48]f32 = undefined;

    for (holes.at[0..holes.n], 0..) |q, i| {
        edges[0][i * 2] = q[0];
        edges[0][i * 2 + 1] = q[1];
        edges[1][i * 2] = q[2] - p.min.y;
        edges[1][i * 2 + 1] = q[3] - p.min.y;
    }

    const us = linesOf(&store[0], f.len, step, edges[0][0 .. holes.n * 2]);
    const ys = linesOf(&store[1], tall, step, edges[1][0 .. holes.n * 2]);

    lit = true;

    for (0..ys.len - 1) |j| {
        need(us.len * 2);

        const first: u16 = @intCast(town.corners.items.len);

        for (0..2) |dj| {
            const y = p.min.y + ys[j + dj];

            for (us) |u| {
                const rim = @min(1, @min(@min(u, f.len - u), @min(y - p.min.y, p.max.y - y)) / 0.05);
                const e = 0.06;
                const du = (swell(f, u + e, y) - swell(f, u - e, y)) / (2 * e);
                const dy = (swell(f, u, y + e) - swell(f, u, y - e)) / (2 * e);
                const at = f.o.add(f.u.scale(u)).add(v3(0, y, 0));
                const age = town.weathered(at, p);

                ink = town.soaked(.{ p.color[0] * age[0], p.color[1] * age[1], p.color[2] * age[2] });
                _ = vert(at.add(f.n.scale(@min(0.012, swell(f, u, y)) * rim)), f.n.sub(f.u.scale(du)).sub(v3(0, dy, 0)).normalize(), 1);
            }
        }

        const row: u16 = @intCast(us.len);

        for (0..us.len - 1) |i| {
            if (holes.within((us[i] + us[i + 1]) / 2, p.min.y + (ys[j] + ys[j + 1]) / 2)) continue;

            const at = first + @as(u16, @intCast(i));

            tri(at, at + 1, at + row + 1);
            tri(at, at + row + 1, at + row);
        }
    }
}

fn planks(p: Part, s: [3]f32, thin: usize, long: usize) void {
    lay = grain_layer;

    if (s[thin] > 0.45) return crate(p, s);

    const mid = 3 - thin - long;
    const step: usize = if (thin == 1) long else if (s[1] > 1.6) 2 - thin else 1;
    const wide: f32 = if (thin == 1) 0.17 else 0.15;

    _ = mid;
    boards(p, s, thin, step, wide);
}

fn boards(p: Part, s: [3]f32, thin: usize, step: usize, wide: f32) void {
    const n: usize = @intFromFloat(@max(1, @round(s[step] / wide)));
    const pitch = s[step] / @as(f32, @floatFromInt(n));
    const seed = seedOf(p.min);
    const run = 3 - thin - step;

    for (0..n) |i| {
        var a = arr(p.min);
        var b = arr(p.max);
        const luck = hash(seed, @intCast(i), 1);

        a[step] += pitch * @as(f32, @floatFromInt(i)) + 0.004;
        b[step] = arr(p.min)[step] + pitch * @as(f32, @floatFromInt(i + 1)) - 0.004;
        b[thin] += (hash(seed, @intCast(i), 2) - 0.5) * 0.012;
        a[run] -= hash(seed, @intCast(i), 3) * 0.015;
        b[run] += hash(seed, @intCast(i), 4) * 0.015;
        paint(.{ p.color[0], p.color[1] * (0.98 + 0.04 * luck), p.color[2] * (0.94 + 0.1 * luck) }, grain_layer, 0.80 + 0.32 * luck);
        slab(vecOf(a), vecOf(b), 0.008, 1);
    }
}

fn crate(p: Part, s: [3]f32) void {
    const shut = buried(p);
    const lo = arr(p.min);
    const hi = arr(p.max);
    const rim = @min(0.09, s[1] * 0.14);
    const seed = seedOf(p.min);

    paint(p.color, if (coarse) town.layer(p.mat) else grain_layer, if (coarse) 0.86 else 0.5);
    bevel(p.min.add(v3(0.03, 0.03, 0.03)), p.max.sub(v3(0.03, 0.03, 0.03)), 0.005, 1, open);

    if (!coarse and s[1] > 0.95 and hash(seed, 30, 1) < 0.4) net(p, s);

    for (0..3) |axis| {
        const u: usize = if (axis == 0) 2 else 0;
        const v: usize = if (axis == 1) 2 else 1;

        for (0..2) |side| {
            if (shut[axis][side]) continue;

            const face = if (side == 1) hi[axis] else lo[axis];
            const in: f32 = if (side == 1) -1 else 1;
            const Put = struct {
                fn put(ax: usize, ua: usize, va: usize, t0: f32, t1: f32, from: f32, to: f32, v0: f32, v_1: f32) void {
                    var a: [3]f32 = undefined;
                    var b: [3]f32 = undefined;

                    a[ax] = @min(t0, t1);
                    b[ax] = @max(t0, t1);
                    a[ua] = from;
                    b[ua] = to;
                    a[va] = v0;
                    b[va] = v_1;
                    slab(vecOf(a), vecOf(b), 0.006, 1);
                }
            };
            const n: usize = if (coarse) 0 else @intFromFloat(@max(2, @round((s[v] - rim * 2) / 0.13)));
            const pitch = (s[v] - rim * 2) / @as(f32, @floatFromInt(@max(1, n)));

            for (0..n) |i| {
                const luck = hash(seed +% @as(i32, @intCast(axis * 2 + side)), @intCast(i), 3);

                paint(p.color, grain_layer, 0.78 + 0.28 * luck);
                Put.put(axis, u, v, face + in * 0.018, face + in * 0.04, lo[u] + 0.02, hi[u] - 0.02, lo[v] + rim + pitch * @as(f32, @floatFromInt(i)) + 0.004, lo[v] + rim + pitch * @as(f32, @floatFromInt(i + 1)) - 0.004);
            }

            for ([_][4]f32{
                .{ lo[u], hi[u], lo[v], lo[v] + rim },
                .{ lo[u], hi[u], hi[v] - rim, hi[v] },
                .{ lo[u], lo[u] + rim, lo[v] + rim, hi[v] - rim },
                .{ hi[u] - rim, hi[u], lo[v] + rim, hi[v] - rim },
                .{ (lo[u] + hi[u]) / 2 - rim * 0.45, (lo[u] + hi[u]) / 2 + rim * 0.45, lo[v] + rim, hi[v] - rim },
            }, 0..) |b, i| {
                paint(p.color, grain_layer, 0.98 + 0.14 * hash(seed, @intCast(i), 9));
                Put.put(axis, u, v, face, face + in * 0.03, b[0], b[1], b[2], b[3]);
            }
        }
    }
}

fn ripple(o: Vec3, u: Vec3, v: Vec3, n: Vec3, len: f32, high: f32, seed: i32, base: f32) void {
    const pitch: f32 = 0.125;
    const deep: f32 = 0.022;
    const per: f32 = if (coarse) 4 else 6;
    const lap: f32 = 0.95;
    const sheets: usize = @intFromFloat(@max(1, @round(len / lap)));
    const color = ink;
    const tiers: usize = @intFromFloat(@max(1, @round(high / 3.0)));

    for (0..tiers) |t| {
        const h0 = high * @as(f32, @floatFromInt(t)) / @as(f32, @floatFromInt(tiers));
        const h1 = high * @as(f32, @floatFromInt(t + 1)) / @as(f32, @floatFromInt(tiers)) + @as(f32, if (t + 1 == tiers) 0 else 0.08);

        for (0..sheets) |k| {
            const s0 = len * @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(sheets));
            const s1 = len * @as(f32, @floatFromInt(k + 1)) / @as(f32, @floatFromInt(sheets));
            const count: usize = @intFromFloat(@max(2, @round((s1 - s0) / pitch * per)));
            const luck = hash(seed, @intCast(k), @intCast(t));
            const rust = smooth(0.78, 0.98, hash(seed, @intCast(k + 40), @intCast(t)));

            need((count + 1) * 3);
            ink = .{ color[0] * (0.92 + 0.13 * luck) * (1 - 0.05 * rust), color[1] * (0.92 + 0.13 * luck) * (1 - 0.18 * rust), color[2] * (0.92 + 0.13 * luck) * (1 - 0.30 * rust) };

            const first: u16 = @intCast(town.corners.items.len);
            const lift = 0.003 * @as(f32, @floatFromInt(k % 2)) + 0.006 * @as(f32, @floatFromInt(tiers - t));

            for (0..count + 1) |i| {
                const w = mix(s0, s1, @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(count)));
                const a = (base + w) / pitch * std.math.tau;
                const at = o.add(u.scale(w)).add(n.scale(deep * 0.5 * (@sin(a) - 1) + lift));
                const nn = n.sub(u.scale(@cos(a) * deep * 0.5 * std.math.tau / pitch)).normalize();
                const k2 = 0.86 + 0.15 * @sin(a);

                _ = vert(at.add(v.scale(h0)), nn, k2 * 0.92);
                _ = vert(at.add(v.scale((h0 + h1) / 2)), nn, k2);
                _ = vert(at.add(v.scale(h1)), nn, k2 * 0.97);
            }

            for (0..count) |i| {
                const at = first + @as(u16, @intCast(i * 3));

                for (0..2) |r| {
                    const c = at + @as(u16, @intCast(r));

                    tri(c, c + 1, c + 4);
                    tri(c, c + 4, c + 3);
                }
            }
        }
    }

    ink = color;
}

fn sheet(p: Part, s: [3]f32) void {
    const shut = buried(p);

    lay = paint_layer;

    for ([_]usize{ 0, 2 }) |axis| {
        for (0..2) |side| {
            if (shut[axis][side]) continue;

            const f = sideOf(p, axis, side);

            paint(p.color, paint_layer, 1);

            if (f.len < 0.3) {
                flat(faceQuad(p.min, p.max, axis, side), f.n, .{ 0.8, 0.8, 0.8, 0.8 });

                continue;
            }

            ripple(f.o.add(v3(0, p.min.y, 0)), f.u, v3(0, 1, 0), f.n, f.len, s[1], seedOf(p.min) +% @as(i32, @intCast(axis * 2 + side)), f.base);
        }
    }

    paint(p.color, paint_layer, 0.95);

    for (0..2) |side| {
        if (shut[1][side]) continue;

        flat(faceQuad(p.min, p.max, 1, side), normalOf(1, side), .{ 1, 1, 1, 1 });
    }
}

fn bags(p: Part, s: [3]f32) void {
    const along_x = s[0] >= s[2];
    const len = if (along_x) s[0] else s[2];
    const deep = if (along_x) s[2] else s[0];
    const floor_y = @min(battle.current().?.height(p.min.x, p.min.z), battle.current().?.height(p.max.x, p.max.z));
    const low = @max(p.min.y, floor_y - 0.12);
    const rows: usize = @intFromFloat(@max(1, @round((p.max.y - low) / 0.17)));
    const high = (p.max.y - low) / @as(f32, @floatFromInt(rows));
    const files: usize = @intFromFloat(@max(1, @round(deep / 0.38)));
    const n: usize = @intFromFloat(@max(1, @round(len / 0.55)));

    for (0..rows) |r| {
        for (0..files) |c| {
            const shift = 0.5 * @as(f32, @floatFromInt((r + c) % 2));

            for (0..n + 1) |i| {
                const e0 = std.math.clamp((@as(f32, @floatFromInt(i)) - shift) / @as(f32, @floatFromInt(n)), 0, 1) * len;
                const e1 = std.math.clamp((@as(f32, @floatFromInt(i)) - shift + 1) / @as(f32, @floatFromInt(n)), 0, 1) * len;

                if (e1 - e0 < 0.1) continue;

                const k = seedOf(p.min) +% @as(i32, @intCast(r * 97 + c * 13));
                const w = deep / @as(f32, @floatFromInt(files));
                const mid = (e0 + e1) / 2;
                const cross = w * (@as(f32, @floatFromInt(c)) + 0.5) + (hash(k, @intCast(i), 1) - 0.5) * 0.03;
                const at = v3(if (along_x) p.min.x + mid else p.min.x + cross, low + high * (@as(f32, @floatFromInt(r)) + 0.5), if (along_x) p.min.z + cross else p.min.z + mid);

                paint(p.color, cloth_layer, 0.84 + 0.26 * hash(k, @intCast(i), 2));
                bag(at, (e1 - e0) / 2 * 1.04, high * 0.60, w / 2 * 1.08, along_x, (hash(k, @intCast(i), 3) - 0.5) * 0.12);
            }
        }
    }
}

fn bag(c: Vec3, a: f32, b: f32, d: f32, along_x: bool, turn: f32) void {
    const nu: usize = if (coarse) 8 else 14;
    const nv: usize = if (coarse) 4 else 7;

    need((nu + 1) * (nv + 1));

    const first: u16 = @intCast(town.corners.items.len);
    const pow = struct {
        fn pow(x: f32, e: f32) f32 {
            return std.math.sign(x) * std.math.pow(f32, @abs(x), e);
        }
    }.pow;

    for (0..nv + 1) |j| {
        const phi = (@as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(nv)) - 0.5) * std.math.pi;

        for (0..nu + 1) |i| {
            const th = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(nu)) * std.math.tau;
            const cu = pow(@cos(phi), 0.6) * pow(@cos(th), 0.55);
            const cw = pow(@cos(phi), 0.6) * pow(@sin(th), 0.55);
            const cy = pow(@sin(phi), 0.8);
            const pinch = 1 - 0.18 * cu * cu * cu * cu;
            const l = cu * a;
            const w = cw * d * pinch + l * turn;
            const n = v3(@cos(phi) * @cos(th) / a, @sin(phi) / b, @cos(phi) * @sin(th) / d).normalize();
            const at = if (along_x) v3(l, cy * b * pinch, w) else v3(w, cy * b * pinch, l);

            _ = vert(c.add(at), if (along_x) n else v3(n.z, n.y, n.x), 0.74 + 0.3 * (cy * 0.5 + 0.5));
        }
    }

    for (0..nv) |j| {
        for (0..nu) |i| {
            const at = first + @as(u16, @intCast(j * (nu + 1) + i));

            const row: u16 = @intCast(nu + 1);

            tri(at, at + 1, at + row + 1);
            tri(at, at + row + 1, at + row);
        }
    }
}

fn trunk(a: Vec3, b: Vec3, r: f32, color: [3]f32, seed: i32) void {
    const count: usize = if (coarse) 1 else 4;

    for (0..count) |i| {
        const t0 = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(count));
        const t1 = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(count));
        const r0 = r * (0.93 + 0.09 * hash(seed, @intCast(i), 1));
        const r1 = r * (0.93 + 0.09 * hash(seed, @intCast(i + 1), 1));

        paint(color, grain_layer, 0.9 + 0.12 * hash(seed, 5, 1));
        rod(blend(a, b, t0), blend(a, b, t1), r0, r1, 14, false, 1);
    }

    const n = b.sub(a).normalize();

    paint(.{ color[0] * 1.35 + 14, color[1] * 1.3 + 12, color[2] * 1.2 + 8 }, end_layer, 1);
    rod(a.sub(n.scale(0.003)), b.add(n.scale(0.003)), r * 0.9, r * 0.9, 14, true, 1);
}

fn logs(p: Part, s: [3]f32, thin: usize, long: usize) void {
    const mid = 3 - thin - long;
    const n: usize = @intFromFloat(@max(1, @round(s[mid] / s[thin])));
    const r = s[mid] / @as(f32, @floatFromInt(n)) / 2;

    for (0..n) |i| {
        var a = arr(p.min);
        var b = arr(p.max);

        a[thin] = (a[thin] + b[thin]) / 2;
        b[thin] = a[thin];
        a[mid] += r * @as(f32, @floatFromInt(i * 2 + 1));
        b[mid] = a[mid];
        trunk(vecOf(a), vecOf(b), r, p.color, seedOf(p.min) +% @as(i32, @intCast(i)));
    }
}

fn metal(p: Part, s: [3]f32, thin: usize, mid: usize, long: usize) void {
    const lo = arr(p.min);
    const hi = arr(p.max);
    const seed = seedOf(p.min);
    var a = lo;
    var b = hi;

    lay = paint_layer;

    for ([_]usize{ thin, mid }) |k| {
        a[k] = (lo[k] + hi[k]) / 2;
        b[k] = a[k];
    }

    if (s[mid] <= 0.15 and s[thin] > s[mid] * 0.6 and s[long] > s[mid] * 3) {
        rod(vecOf(a), vecOf(b), s[mid] / 2, s[mid] / 2, if (s[mid] < 0.05) 8 else 12, true, 1);

        if (coarse or s[mid] < 0.085 or long != 1 or s[long] < 2.4) return;

        const n: usize = @intFromFloat(@floor(s[1] / 1.9));

        for (0..n) |i| {
            const y = lo[1] + s[1] * (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

            rod(v3(a[0], y - 0.025, a[2]), v3(a[0], y + 0.025, a[2]), s[mid] * 0.66, s[mid] * 0.66, 12, true, 0.86);
        }

        return;
    }

    if (s[mid] <= 0.32 and s[long] > 1.2 and s[thin] > 0.1) return girder(p, s, thin, mid, long);
    if (s[mid] >= 0.55 and s[thin] >= 0.45 and s[long] > 3.5) return chord(p, s, long);
    if (@max(s[0], s[1], s[2]) < 1.25 and @min(s[0], s[1], s[2]) > 0.25) return unit(p, s, thin);

    bevel(p.min, p.max, @min(0.014, s[thin] * 0.3), 0.95 + 0.08 * hash(seed, 1, 1), buried(p));
}

fn strut(a: Vec3, b: Vec3, high: f32, wide: f32, tone: f32) void {
    const t = b.sub(a).normalize();
    const side = v3(0, 1, 0).cross(t).normalize();
    const up = t.cross(side);
    const w = side.scale(wide / 2);
    const h = up.scale(high / 2);

    flat(.{ a.add(w).sub(h), b.add(w).sub(h), b.add(w).add(h), a.add(w).add(h) }, side, @splat(tone * 0.92));
    flat(.{ a.sub(w).sub(h), b.sub(w).sub(h), b.sub(w).add(h), a.sub(w).add(h) }, side.neg(), @splat(tone * 0.92));
    flat(.{ a.add(w).add(h), b.add(w).add(h), b.sub(w).add(h), a.sub(w).add(h) }, up, @splat(tone));
    flat(.{ a.add(w).sub(h), b.add(w).sub(h), b.sub(w).sub(h), a.sub(w).sub(h) }, up.neg(), @splat(tone * 0.8));
}

fn truss(p: Part, s: [3]f32, long: usize) void {
    const flat_axis = 2 - long;
    const lo = arr(p.min);
    const centre = (lo[flat_axis] + arr(p.max)[flat_axis]) / 2;

    const roof = for (town.kin) |k| {
        if (k.shape != .slope or k.mat != .corrugated or @abs(k.min.y - p.max.y) > 0.4) continue;
        if (arr(k.max)[flat_axis] < centre or arr(k.min)[flat_axis] > centre) continue;
        if ((k.rise == .pos_x or k.rise == .neg_x) == (long == 0)) break k;
    } else return;

    const half = s[long] / 2;
    const over = roof.max.y - roof.min.y;
    const run = arr(roof.max)[long] - arr(roof.min)[long];
    const lift = over * half / run - 0.16;
    const peak = p.max.y + over - 0.16;

    if (lift < 0.3) return;

    const at = struct {
        fn at(ax: usize, side: f32, y: f32, u: f32) Vec3 {
            return if (ax == 0) v3(u, y, side) else v3(side, y, u);
        }
    }.at;
    const middle = lo[long] + half;
    const bays: usize = @intFromFloat(@max(2, @round(half / 2.2)));

    paint(p.color, paint_layer, 1);

    for ([_]f32{ -1, 1 }) |k| {
        strut(at(long, centre, peak - lift, middle + k * half), at(long, centre, peak, middle), 0.13, 0.12, 1);

        for (0..bays) |i| {
            const t0 = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(bays));
            const t1 = @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(bays));
            const foot = at(long, centre, p.max.y - 0.03, middle + k * half * t1);

            strut(at(long, centre, peak - lift * t0 - 0.05, middle + k * half * (t0 + 0.004)), foot, 0.06, 0.06, 0.95);

            if (i + 1 < bays) rod(foot, at(long, centre, peak - lift * t1 - 0.05, middle + k * half * t1), 0.028, 0.028, 8, false, 0.95);
        }
    }
}

fn purlins(p: Part, a: town.Axes, run: Vec3, n: Vec3) void {
    if (a.run < 4 or a.wide < 6) return;

    const count: usize = @intFromFloat(@round(a.run / 1.35));

    paint(.{ 104, 100, 94 }, paint_layer, 0.9);

    for (0..count + 1) |i| {
        const t = 0.02 + 0.96 * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(count));
        const foot = a.foot.add(run.scale(t)).sub(n.scale(0.13));

        strut(foot.add(a.side.scale(0.4)), foot.add(a.side.scale(a.wide - 0.4)), 0.12, 0.05, 0.9);
    }

    _ = p;
}

fn net(p: Part, s: [3]f32) void {
    const seed = seedOf(p.min);
    const pitch: f32 = 0.17;
    const lift: f32 = 0.022;
    const drop = s[1] * (0.45 + 0.35 * hash(seed, 31, 1));
    const top = p.max.y + lift;

    paint(.{ 74, 92, 78 }, cloth_layer, 0.9 + 0.2 * hash(seed, 32, 1));

    for ([_]usize{ 0, 2 }) |axis| {
        const other = 2 - axis;
        const n: usize = @intFromFloat(@max(2, @round(s[other] / pitch)));

        for (0..n + 1) |i| {
            const u = arr(p.min)[other] + s[other] * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n));
            const ends = [2]f32{ arr(p.min)[axis] - lift, arr(p.max)[axis] + lift };
            const from = drop * (0.86 + 0.14 * @sin(u * 2.3));
            var path: [4]Vec3 = undefined;

            for (&path, 0..) |*c, k| {
                var q: [3]f32 = undefined;

                q[axis] = ends[k / 2];
                q[other] = u;
                q[1] = if (k == 0 or k == 3) top - from else top;
                c.* = vecOf(q);
            }

            for (0..3) |k| rod(path[k], path[k + 1], 0.007, 0.007, 5, false, 1);
        }

        const rows: usize = @intFromFloat(@floor(drop * 0.86 / pitch));

        for (0..rows) |j| {
            const y = top - pitch * @as(f32, @floatFromInt(j + 1));

            for ([_]f32{ arr(p.min)[axis] - lift, arr(p.max)[axis] + lift }) |face| {
                var a: [3]f32 = undefined;
                var b: [3]f32 = undefined;

                a[axis] = face;
                b[axis] = face;
                a[other] = arr(p.min)[other] - lift;
                b[other] = arr(p.max)[other] + lift;
                a[1] = y;
                b[1] = y;
                rod(vecOf(a), vecOf(b), 0.007, 0.007, 5, false, 0.96);
            }
        }
    }
}

fn girder(p: Part, s: [3]f32, thin: usize, mid: usize, long: usize) void {
    const lo = arr(p.min);
    const hi = arr(p.max);
    const high = if (long == 1) mid else @as(usize, 1);
    const flat_axis = 3 - long - high;
    const web = @min(0.024, s[flat_axis] * 0.2);
    const flange = @min(0.028, s[high] * 0.16);

    _ = thin;

    if (p.inside and long != 1 and s[long] > 6) truss(p, s, long);

    for (0..3) |i| {
        var a = lo;
        var b = hi;

        if (i == 0) b[high] = lo[high] + flange;
        if (i == 1) a[high] = hi[high] - flange;

        if (i == 2) {
            a[high] += flange;
            b[high] -= flange;
            a[flat_axis] = (lo[flat_axis] + hi[flat_axis]) / 2 - web / 2;
            b[flat_axis] = a[flat_axis] + web;
        }

        slab(vecOf(a), vecOf(b), 0.004, if (i == 2) 0.8 else 1);
    }

    const n: usize = if (coarse) 0 else @intFromFloat(@floor(s[long] / 1.5));

    for (0..n) |i| {
        var a = lo;
        var b = hi;
        const at = lo[long] + s[long] * (@as(f32, @floatFromInt(i)) + 0.5) / @as(f32, @floatFromInt(n));

        a[long] = at - 0.006;
        b[long] = at + 0.006;
        a[high] += flange;
        b[high] -= flange;
        a[flat_axis] += 0.012;
        b[flat_axis] -= 0.012;
        slab(vecOf(a), vecOf(b), 0.003, 0.85);
    }
}

fn chord(p: Part, s: [3]f32, long: usize) void {
    const lo = arr(p.min);
    const hi = arr(p.max);
    const in: f32 = 0.035;
    const j = (long + 1) % 3;
    const k = (long + 2) % 3;
    var a = lo;
    var b = hi;

    a[j] += in;
    a[k] += in;
    b[j] -= in;
    b[k] -= in;
    bevel(vecOf(a), vecOf(b), 0.01, 0.74, open);

    for ([_][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 } }) |c| {
        var e0 = lo;
        var e1 = hi;

        if (c[0] == 0) e1[j] = lo[j] + 0.09 else e0[j] = hi[j] - 0.09;
        if (c[1] == 0) e1[k] = lo[k] + 0.09 else e0[k] = hi[k] - 0.09;

        slab(vecOf(e0), vecOf(e1), 0.008, 1.02);
    }

    const n: usize = @intFromFloat(@max(2, @floor(s[long] / 1.4)));

    for (0..n + 1) |i| {
        var e0 = lo;
        var e1 = hi;
        const at = lo[long] + s[long] * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n));

        e0[long] = @max(lo[long], at - 0.05);
        e1[long] = @min(hi[long], at + 0.05);
        e0[j] += 0.006;
        e1[j] -= 0.006;
        e0[k] += 0.006;
        e1[k] -= 0.006;
        slab(vecOf(e0), vecOf(e1), 0.006, 0.98);

        if (i == n) break;

        const next = lo[long] + s[long] * @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(n));

        lace(p, long, j, k, at, next, i % 2 == 0);
        lace(p, long, k, j, at, next, i % 2 == 1);
    }
}

fn lace(p: Part, long: usize, out: usize, cross: usize, from: f32, to: f32, up: bool) void {
    const lo = arr(p.min);
    const hi = arr(p.max);
    const half: f32 = 0.055;
    const first = if (up) lo[cross] + 0.06 else hi[cross] - 0.06;
    const second = if (up) hi[cross] - 0.06 else lo[cross] + 0.06;

    for (0..2) |side| {
        var q: [4]Vec3 = undefined;

        for ([_][3]f32{ .{ first, from, -half }, .{ first, from, half }, .{ second, to, half }, .{ second, to, -half } }, 0..) |c, i| {
            var at: [3]f32 = undefined;

            at[out] = if (side == 0) lo[out] + 0.012 else hi[out] - 0.012;
            at[cross] = c[0];
            at[long] = std.math.clamp(c[1] + c[2] * 1.4, lo[long], hi[long]);
            q[i] = vecOf(at);
        }

        flat(q, normalOf(out, side), @splat(1.03));
    }
}

fn unit(p: Part, s: [3]f32, thin: usize) void {
    bevel(p.min, p.max, 0.022, 1, buried(p));

    if (thin == 1) return;

    const lo = arr(p.min);
    const hi = arr(p.max);
    const wide = 2 - thin;
    const r = @min(s[1], s[wide]) * 0.38;

    for (0..2) |side| {
        const face = if (side == 1) hi[thin] else lo[thin];
        const out: f32 = if (side == 1) 1 else -1;
        var c: [3]f32 = undefined;
        var d: [3]f32 = undefined;

        c[thin] = face + out * 0.001;
        d[thin] = face + out * 0.006;
        c[wide] = lo[wide] + s[wide] * 0.42;
        d[wide] = c[wide];
        c[1] = (lo[1] + hi[1]) / 2;
        d[1] = c[1];
        paint(.{ 44, 44, 44 }, paint_layer, 1);
        rod(vecOf(c), vecOf(d), r, r, 24, true, 1);

        if (coarse) continue;

        paint(p.color, paint_layer, 0.9);

        for (1..6) |i| {
            const q = r * @as(f32, @floatFromInt(i)) / 5;

            ring(vecOf(d), thin, q, 0.006);
        }

        for (0..6) |i| {
            const t = @as(f32, @floatFromInt(i)) / 6 * std.math.tau;
            var e = d;

            e[wide] += @cos(t) * r;
            e[1] += @sin(t) * r;
            rod(vecOf(d), vecOf(e), 0.005, 0.005, 4, false, 1);
        }
    }
}

fn ring(c: Vec3, axis: usize, r: f32, thick: f32) void {
    const n = 24;
    const wide = 2 - axis;
    var last: Vec3 = undefined;

    for (0..n + 1) |i| {
        const t = @as(f32, @floatFromInt(i)) / n * std.math.tau;
        var e = arr(c);

        e[wide] += @cos(t) * r;
        e[1] += @sin(t) * r;

        const now = vecOf(e);

        if (i > 0) rod(last, now, thick, thick, 4, false, 1);

        last = now;
    }
}

fn bollard(p: Part, s: [3]f32) void {
    const c = v3((p.min.x + p.max.x) / 2, p.min.y, (p.min.z + p.max.z) / 2);
    const h = s[1];

    lathe(c, s[0] / 2, s[2] / 2, &.{ .{ 1.15, 0 }, .{ 1.15, h * 0.08 }, .{ 0.86, h * 0.14 }, .{ 0.72, h * 0.3 }, .{ 0.70, h * 0.62 }, .{ 0.80, h * 0.74 }, .{ 0.9, h * 0.8 } }, 20, 1);

    const seed = seedOf(p.min);

    if (hash(seed, 3, 3) < 0.25) return;

    const turns: usize = 3 + whole2(hash(seed, 4, 4) * 3);

    for (0..turns) |i| {
        const t: f32 = @floatFromInt(i);

        paint(.{ 168, 146, 108 }, cloth_layer, 0.84 + 0.2 * hash(seed, @intCast(i), 5));
        torus(c.add(v3(0.004 * t, h * 0.22 + t * 0.042, 0.006 * @sin(t * 3))), v3(0.03 * @sin(t * 2), 1, 0.03 * @cos(t * 2.4)).normalize(), s[0] * 0.36 + 0.022, 0.021, 20, 7, 1);
    }

    const way = hash(seed, 6, 6) * std.math.tau;
    const coil = c.add(v3(@cos(way) * 0.62, 0.02, @sin(way) * 0.62));

    for (0..4) |i| {
        const t: f32 = @floatFromInt(i);

        paint(.{ 168, 146, 108 }, cloth_layer, 0.8 + 0.2 * hash(seed, @intCast(i), 7));
        torus(coil.add(v3(0.01 * @sin(t * 5), 0.004 + t * 0.036, 0.012 * @cos(t * 4))), v3(0.02, 1, 0.01).normalize(), 0.24 - 0.012 * t, 0.021, 22, 6, 1);
    }
}

fn cap(p: Part, s: [3]f32) void {
    const c = v3((p.min.x + p.max.x) / 2, p.min.y, (p.min.z + p.max.z) / 2);
    const h = s[1];

    lathe(c, s[0] / 2, s[2] / 2, &.{ .{ 0.62, -h * 0.4 }, .{ 0.92, 0 }, .{ 1, h * 0.4 }, .{ 0.93, h * 0.8 }, .{ 0.66, h * 1.0 }, .{ 0.02, h * 1.08 } }, 22, 1);
}

fn fender(p: Part, s: [3]f32) void {
    plain(p, s);

    const seed = seedOf(p.min);
    const land = battle.current().?;
    const across: usize = if (s[0] < s[2]) 0 else 2;
    const centre = blend(p.min, p.max, 0.5);
    const probe = [2]f32{ land.height(centre.x - 3, centre.z), land.height(centre.x + 3, centre.z) };
    const out: f32 = if (across == 2) (if (land.height(centre.x, centre.z - 3) > land.height(centre.x, centre.z + 3)) @as(f32, 1) else -1) else if (probe[0] > probe[1]) 1 else -1;
    const axis = if (across == 0) v3(out, 0, 0) else v3(0, 0, out);
    const face = centre.add(axis.scale(s[across] / 2 + 0.11));
    const r: f32 = 0.36 + 0.05 * hash(seed, 1, 1);
    const y = p.max.y - 1.0 - 0.3 * hash(seed, 2, 1);

    paint(.{ 40, 39, 38 }, cast_layer, 0.9 + 0.3 * hash(seed, 3, 1));
    torus(v3(face.x, y, face.z), axis, r, 0.12, 26, 10, 1);
    paint(.{ 160, 140, 106 }, cloth_layer, 0.9);
    rod(v3(face.x, y + r + 0.05, face.z), v3(centre.x, p.max.y - 0.04, centre.z), 0.014, 0.014, 6, false, 1);
}

const tile_profile = [_][2]f32{ .{ 0, 0.004 }, .{ 0.16, 0.0 }, .{ 0.26, 0.022 }, .{ 0.36, 0.058 }, .{ 0.5, 0.076 }, .{ 0.64, 0.058 }, .{ 0.74, 0.022 }, .{ 0.84, 0.0 }, .{ 1, 0.004 } };

fn slope(p: Part) void {
    const a = town.axes(p);
    const up = p.max.y - p.min.y;
    const run = a.along.scale(a.run).add(v3(0, up, 0));
    const len = @sqrt(run.dot(run));
    const t = run.scale(1 / len);
    const n = a.along.scale(-up).add(v3(0, a.run, 0)).normalize();

    switch (p.mat) {
        .tile => {
            shell(p, a, run, n, true);
            tiled(p, a.foot, a.side, t, n, a.wide, len);
            gutter(a);
        },
        .corrugated => {
            shell(p, a, run, n, false);
            purlins(p, a, run, n);
            paint(p.color, paint_layer, 1);
            ripple(a.foot.add(n.scale(0.004)), a.side, t, n, a.wide, len, seedOf(p.min), 0);
            paint(p.color, paint_layer, 0.7);
            ripple(a.foot.add(n.scale(-0.05)), a.side, t, n.neg(), a.wide, len, seedOf(p.min) +% 7, 0);
        },
        .canvas => sail(p, a, t, n, len, up),
        else => town.emit(p),
    }
}

fn shell(p: Part, a: town.Axes, run: Vec3, n: Vec3, under: bool) void {
    const down = v3(0, -0.13, 0);
    const l0 = a.foot;
    const l1 = a.foot.add(a.side.scale(a.wide));
    const h0 = l0.add(run);
    const h1 = l1.add(run);
    var edge = p;

    lit = true;

    if (p.mat == .tile) {
        edge.mat = .wood;
        edge.color = .{ 126, 100, 74 };
    }

    if (under) {
        const boards_n: usize = if (coarse) 1 else @intFromFloat(@max(1, @round(a.wide / 0.19)));

        for (0..boards_n) |i| {
            const t0 = a.wide * @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(boards_n));
            const t1 = a.wide * @as(f32, @floatFromInt(i + 1)) / @as(f32, @floatFromInt(boards_n));
            const k = 0.62 + 0.2 * hash(seedOf(p.min), @intCast(i), 1);

            paint(edge.color, grain_layer, 1);
            flat(.{ l0.add(a.side.scale(t0)).add(down), l0.add(a.side.scale(t1)).add(down), h0.add(a.side.scale(t1)).add(down), h0.add(a.side.scale(t0)).add(down) }, n.neg(), .{ k, k, k * 0.8, k * 0.8 });
        }
    }

    paint(edge.color, if (under) grain_layer else paint_layer, 1);

    const drop = v3(0, @as(f32, if (under) -0.13 else -0.06), 0);

    flat(.{ l0, l1, l1.add(drop), l0.add(drop) }, a.along.neg(), .{ 0.9, 0.9, 0.7, 0.7 });
    flat(.{ l0, h0, h0.add(drop), l0.add(drop) }, a.side.neg(), .{ 0.95, 0.95, 0.75, 0.75 });
    flat(.{ l1, h1, h1.add(drop), l1.add(drop) }, a.side, .{ 0.95, 0.95, 0.75, 0.75 });
}

fn tiled(p: Part, foot: Vec3, side: Vec3, t: Vec3, n: Vec3, wide: f32, len: f32) void {
    const cols: usize = @intFromFloat(@max(1, @round(wide / 0.235)));
    const rows: usize = @intFromFloat(@max(1, @round(len / 0.34)));
    const w = wide / @as(f32, @floatFromInt(cols));
    const h = len / @as(f32, @floatFromInt(rows));
    const m = tile_profile.len;
    const seed = seedOf(p.min);

    lit = false;

    defer lit = true;

    var bend: [m]Vec3 = undefined;

    for (0..m) |k| {
        const a = tile_profile[if (k == 0) 0 else k - 1];
        const b = tile_profile[@min(m - 1, k + 1)];

        bend[k] = n.sub(side.scale((b[1] - a[1]) / ((b[0] - a[0]) * w))).normalize();
    }

    plugged(p, foot, side, t, n, w, cols, len);

    for (0..rows) |r| {
        for (0..cols) |c| {
            need(m * 4 + 8);

            const luck = hash(seed +% @as(i32, @intCast(r)), @intCast(c), 1);
            const odd = hash(seed +% @as(i32, @intCast(r)), @intCast(c), 2);
            const at = foot.add(side.scale(w * @as(f32, @floatFromInt(c)))).add(t.scale(h * @as(f32, @floatFromInt(r))));
            const moss = smooth(0.52, 0.72, fbm(at.x * 0.5 + 3, at.z * 0.5 + at.y * 0.6)) * (0.4 + 0.6 * odd);
            const pale: f32 = if (hash(seed +% @as(i32, @intCast(r)), @intCast(c), 3) < 0.1) 1 else 0;
            const tone = 1.26 + 0.32 * luck - @as(f32, if (odd < 0.09) 0.30 else 0);

            paint(.{ p.color[0] * mix(1.05, 0.88, moss), p.color[1] * mix(1.0 + 0.07 * odd + 0.09 * pale, 1.02, moss), p.color[2] * mix(0.96 + 0.08 * odd + 0.13 * pale, 0.88, moss) }, clay_layer, tone);

            if (coarse) {
                const base: u16 = @intCast(town.corners.items.len);

                for ([_][3]f32{ .{ 0.14, 0.008, -0.62 }, .{ 0.5, 0.084, 0 }, .{ 0.86, 0.008, 0.62 }, .{ 1.14, 0.008, -0.62 } }) |q| {
                    const u = at.add(side.scale(q[0] * w));
                    const nn = n.add(side.scale(q[2])).normalize();
                    const deep: f32 = if (q[1] > 0.05) 1 else 0.70;

                    _ = vert(u.add(n.scale(q[1] + 0.03)), nn, deep);
                    _ = vert(u.add(t.scale(h)).add(n.scale(q[1] + 0.004)), nn, deep * 0.80);
                }

                for (0..3) |k| {
                    const i = base + @as(u16, @intCast(k * 2));

                    tri(i, i + 2, i + 3);
                    tri(i, i + 3, i + 1);
                }

                continue;
            }

            const slip = (odd - 0.5) * 0.022;
            const tail = t.scale(@as(f32, if (r == 0) -0.03 else -0.012) + slip);
            const head = t.scale(@min(h + 0.05, h * 1.4));
            const lift = 0.030 + 0.007 * luck;
            const first: u16 = @intCast(town.corners.items.len);

            for (tile_profile, 0..) |q, k| {
                const u = at.add(side.scale(q[0] * w));
                const deep = 0.60 + 0.42 * smooth(0, 0.05, q[1]);
                const low = u.add(tail).add(n.scale(q[1] + lift));
                const lip = bend[k].scale(0.35).sub(t).normalize();

                _ = vert(low, bend[k], deep);
                _ = vert(u.add(head).add(n.scale(q[1] + 0.004)), bend[k], deep * 0.72);
                _ = vert(low, lip, deep * 0.92);
                _ = vert(u.add(tail).add(n.scale(@max(0, q[1] - 0.012 + @as(f32, if (r == 0) 0 else 0.004)))), lip, 0.34);
            }

            for (0..m - 1) |k| {
                const i = first + @as(u16, @intCast(k * 4));

                tri(i, i + 4, i + 5);
                tri(i, i + 5, i + 1);
                tri(i + 2, i + 6, i + 7);
                tri(i + 2, i + 7, i + 3);
            }
        }
    }
}

fn plugged(p: Part, foot: Vec3, side: Vec3, t: Vec3, n: Vec3, w: f32, cols: usize, len: f32) void {
    const wide = w * @as(f32, @floatFromInt(cols));
    const step: usize = if (coarse) 2 else 1;

    paint(.{ p.color[0] * 0.72, p.color[1] * 0.74, p.color[2] * 0.78 }, clay_layer, 1);

    for ([_]f32{ 0.02, len - 0.02 }, [_]Vec3{ t.neg(), t }) |along_t, face| {
        const row = foot.add(t.scale(along_t));

        for (0..cols) |c| {
            const at = row.add(side.scale(w * @as(f32, @floatFromInt(c))));
            var k: usize = 0;

            while (k + 1 < tile_profile.len) {
                const e = @min(tile_profile.len - 1, k + step);
                const a = tile_profile[k];
                const b = tile_profile[e];
                const a0 = at.add(side.scale(a[0] * w));
                const b0 = at.add(side.scale(b[0] * w));

                flat(.{ a0, b0, b0.add(n.scale(b[1] + 0.012)), a0.add(n.scale(a[1] + 0.012)) }, face, .{ 0.7, 0.7, 0.55, 0.55 });
                k = e;
            }
        }
    }

    for ([_]f32{ 0.004, wide - 0.004 }, [_]Vec3{ side.neg(), side }) |across_w, face| {
        const a = foot.add(side.scale(across_w));
        const b = a.add(t.scale(len));

        flat(.{ a, b, b.add(n.scale(0.034)), a.add(n.scale(0.034)) }, face, .{ 0.7, 0.7, 0.85, 0.85 });
    }
}

fn gutter(a: town.Axes) void {
    if (a.wide < 3) return;

    const r: f32 = 0.066;
    const n: usize = if (coarse) 4 else 7;
    const c = a.foot.sub(a.along.scale(r + 0.012)).add(v3(0, -0.035, 0));

    lit = true;
    paint(.{ 122, 116, 106 }, paint_layer, 1);

    for ([_]f32{ 1, -1 }) |way| {
        need((n + 1) * 2);

        const first: u16 = @intCast(town.corners.items.len);
        const q = if (way > 0) r else r * 0.93;

        for (0..n + 1) |i| {
            const t = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(n)) * std.math.pi;
            const out = a.along.scale(-@cos(t)).add(v3(0, -@sin(t), 0));
            const tone: f32 = if (way > 0) 1 else 0.55;

            _ = vert(c.add(out.scale(q)), out.scale(way), tone);
            _ = vert(c.add(a.side.scale(a.wide)).add(out.scale(q)), out.scale(way), tone);
        }

        for (0..n) |i| {
            const at = first + @as(u16, @intCast(i * 2));

            tri(at, at + 1, at + 3);
            tri(at, at + 3, at + 2);
        }
    }

    rod(c.sub(a.along.scale(r)), c.sub(a.along.scale(r)).add(a.side.scale(a.wide)), 0.009, 0.009, 6, false, 1);
}

fn ridge(p: Part, long: usize) void {
    const lo = arr(p.min);
    const len = arr(p.max)[long] - lo[long];
    const n: usize = @intFromFloat(@max(1, @round(len / 0.38)));
    const pitch = len / @as(f32, @floatFromInt(n));
    const seed = seedOf(p.min);
    const cross = 2 - long;
    const mid = (lo[cross] + arr(p.max)[cross]) / 2;
    const sides: usize = if (coarse) 5 else 10;

    for (0..n) |i| {
        const luck = hash(seed, @intCast(i), 1);

        need((sides + 1) * 4);
        paint(p.color, clay_layer, 0.82 + 0.32 * luck);

        const first: u16 = @intCast(town.corners.items.len);

        for (0..sides + 1) |k| {
            const t = @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(sides)) * std.math.pi;
            var n3 = [3]f32{ 0, @sin(t), 0 };

            n3[cross] = @cos(t);

            for ([_]f32{ 0, 1 }) |e| {
                const r = @as(f32, if (e == 0) 0.172 else 0.142);
                var at = [3]f32{ 0, p.min.y - 0.03 + @sin(t) * r * 1.05, 0 };

                at[cross] = mid + @cos(t) * r;
                at[long] = lo[long] + pitch * (@as(f32, @floatFromInt(i)) + e * 1.12);
                _ = vert(vecOf(at), vecOf(n3), if (e == 0) 1 else 0.8);
            }

            for ([_]f32{ 0.172, 0.12 }) |r| {
                var at = [3]f32{ 0, p.min.y - 0.03 + @sin(t) * r * 1.05, 0 };
                var front = [3]f32{ 0, 0, 0 };

                at[cross] = mid + @cos(t) * r;
                at[long] = lo[long] + pitch * @as(f32, @floatFromInt(i));
                front[long] = -1;
                _ = vert(vecOf(at), vecOf(front), if (r > 0.15) 0.9 else 0.4);
            }
        }

        for (0..sides) |k| {
            const at = first + @as(u16, @intCast(k * 4));

            tri(at, at + 4, at + 5);
            tri(at, at + 5, at + 1);
            tri(at + 2, at + 6, at + 7);
            tri(at + 2, at + 7, at + 3);
        }
    }
}

fn sail(p: Part, a: town.Axes, t: Vec3, n: Vec3, len: f32, up: f32) void {
    const small = a.wide < 4.4 and up < 0.8;
    const nu: usize = @intFromFloat(@max(6, @round(a.wide / @as(f32, if (coarse) 0.4 else 0.18))));
    const nv: usize = if (coarse) 4 else 8;
    const bays = @max(1, @round(a.wide / @as(f32, if (small) 1.0 else 2.0)));
    const sag: f32 = if (small) 0.05 else 0.09;

    lit = true;
    lay = cloth_layer;

    for ([_]f32{ 1, -1 }) |way| {
        for (0..nv) |j| {
            need((nu + 1) * 2);

            const first: u16 = @intCast(town.corners.items.len);

            for (0..2) |dj| {
                const v = @as(f32, @floatFromInt(j + dj)) / @as(f32, @floatFromInt(nv));

                for (0..nu + 1) |i| {
                    const u = @as(f32, @floatFromInt(i)) / @as(f32, @floatFromInt(nu));
                    const w = @abs(@sin(u * bays * std.math.pi));
                    const dip = sag * w * @sin(v * std.math.pi) + 0.012 * @sin(u * 37 + v * 9);
                    const slant = @cos(u * bays * std.math.pi) * std.math.sign(@sin(u * bays * std.math.pi)) * sag * @sin(v * std.math.pi) * bays * std.math.pi / a.wide;
                    const nn = n.add(a.side.scale(slant)).add(t.scale(sag * w * @cos(v * std.math.pi) * std.math.pi / len)).normalize();

                    _ = vert(a.foot.add(a.side.scale(u * a.wide)).add(t.scale(v * len)).sub(n.scale(dip - way * 0.004)), nn.scale(way), (if (way > 0) @as(f32, 1) else 0.72) * (0.86 + 0.14 * (1 - w * 0.6)));
                }
            }

            const row: u16 = @intCast(nu + 1);

            for (0..nu) |i| {
                const at = first + @as(u16, @intCast(i));

                tri(at, at + 1, at + row + 1);
                tri(at, at + row + 1, at + row);
            }
        }
    }

    if (!small) return;

    const flaps: usize = @intFromFloat(@max(2, @round(a.wide / 0.24)));

    for ([_]f32{ 1, -1 }) |way| {
        for (0..flaps) |k| {
            need(12);

            const first: u16 = @intCast(town.corners.items.len);

            for (0..6) |i| {
                const e = @as(f32, @floatFromInt(i)) / 5;
                const at = a.foot.add(a.side.scale((@as(f32, @floatFromInt(k)) + e) / @as(f32, @floatFromInt(flaps)) * a.wide)).sub(a.along.scale(way * 0.004));
                const drop = 0.1 + 0.09 * @sin(e * std.math.pi);

                _ = vert(at, a.along.scale(-way), 0.95);
                _ = vert(at.add(v3(0, -drop, 0)), a.along.scale(-way), 0.84);
            }

            for (0..5) |i| {
                const at = first + @as(u16, @intCast(i * 2));

                tri(at, at + 1, at + 3);
                tri(at, at + 3, at + 2);
            }
        }
    }

    _ = p;
}

fn steps(p: Part) void {
    const a = town.axes(p);
    const up = p.max.y - p.min.y;
    const n: usize = @max(1, @as(usize, @intFromFloat(@round(up / 0.2))));
    const rise = up / @as(f32, @floatFromInt(n));
    const run = a.run / @as(f32, @floatFromInt(n));
    const seed = seedOf(p.min);
    const cuts: usize = if (p.mat == .stone) @intFromFloat(@max(1, @round(a.wide / 0.9))) else 1;

    lay = switch (p.mat) {
        .stone => stone_layer,
        .wood => grain_layer,
        .concrete => cast_layer,
        else => paint_layer,
    };

    const layer = lay;

    for (0..n) |i| {
        const t: f32 = @floatFromInt(i);

        for (0..cuts) |c| {
            const w0 = a.wide * @as(f32, @floatFromInt(c)) / @as(f32, @floatFromInt(cuts));
            const w1 = a.wide * @as(f32, @floatFromInt(c + 1)) / @as(f32, @floatFromInt(cuts));
            const joined: f32 = if (cuts > 1) 0.004 else 0;
            const lo = if (p.inside) p.min.y + @max(0, rise * (t - 1)) else p.min.y;
            const back = a.foot.add(a.along.scale(run * t)).add(a.side.scale(w0 + joined));
            const far = a.foot.add(a.along.scale(run * (t + 1))).add(a.side.scale(w1 - joined));
            const nose = a.along.scale(-0.022);
            const top = p.min.y + rise * (t + 1);
            const luck = hash(seed +% @as(i32, @intCast(c)), @intCast(i), 1);
            const b = v3(@min(back.x, far.x), lo, @min(back.z, far.z));
            const d = v3(@max(back.x, far.x), top - 0.045, @max(back.z, far.z));

            if (coarse) {
                paint(p.color, layer, 0.92 + 0.16 * luck);
                blunt(b, v3(d.x, top, d.z), 1, open);

                continue;
            }

            paint(p.color, layer, 0.86 + 0.1 * luck);
            bevel(b, d, 0.004, 0.94, .{ .{ false, false }, .{ !p.inside, true }, .{ false, false } });

            const e = back.add(nose);

            paint(p.color, layer, 0.92 + 0.16 * luck);
            slab(v3(@min(e.x, far.x), top - 0.045, @min(e.z, far.z)), v3(@max(e.x, far.x), top, @max(e.z, far.z)), if (p.mat == .stone) 0.014 else 0.006, 1);
        }
    }
}

pub fn opening(p: Part) void {
    const s = arr(p.max.sub(p.min));
    const thin: usize = if (s[0] < s[2]) 0 else 2;
    const wide = 2 - thin;
    const lo = arr(p.min);
    const hi = arr(p.max);

    if (s[thin] > 0.08 or s[wide] > 1.7 or s[1] > 2.6 or s[1] < 0.6) return;

    if (closed(blend(p.min, p.max, 0.5), 0.12)) return;

    const centre = (lo[thin] + hi[thin]) / 2;
    var probe = [3]f32{ (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2 };

    probe[thin] = centre + 0.5;

    const in: f32 = if (room(vecOf(probe))) 1 else -1;

    probe[thin] = centre + in * 0.5;

    if (!room(vecOf(probe))) return;

    part = p;
    part.far = false;
    part.fine = true;
    lit = true;
    paint(.{ 158, 142, 116 }, grain_layer, 0.9 + 0.16 * hash(seedOf(p.min), 2, 2));

    const from = centre + in * 0.13;
    const to = centre + in * 0.21;
    const door = s[1] > 2;
    const rim: f32 = 0.05;

    for ([_][4]f32{
        .{ lo[wide], lo[wide] + rim, lo[1], hi[1] },
        .{ hi[wide] - rim, hi[wide], lo[1], hi[1] },
        .{ lo[wide] + rim, hi[wide] - rim, hi[1] - rim, hi[1] },
        .{ lo[wide] + rim, hi[wide] - rim, lo[1], lo[1] + @as(f32, if (door) 0.02 else rim) },
    }) |b| {
        var a: [3]f32 = undefined;
        var c: [3]f32 = undefined;

        a[thin] = @min(from, to);
        c[thin] = @max(from, to);
        a[wide] = b[0];
        c[wide] = b[1];
        a[1] = b[2];
        c[1] = b[3];
        slab(vecOf(a), vecOf(c), 0.008, 1);
    }

    if (!door) return leaves(thin, wide, lo, hi, to, in, seedOf(p.min));
    if (hash(seedOf(p.min), 8, 8) < 0.35) return;

    lamp(thin, wide, lo, hi, -in);
}

fn leaves(thin: usize, wide: usize, lo: [3]f32, hi: [3]f32, from: f32, in: f32, seed: i32) void {
    const half = (hi[wide] - lo[wide]) / 2 - 0.05;
    const y0 = lo[1] + 0.055;
    const y1 = hi[1] - 0.055;
    const rail: f32 = 0.05;

    if (half < 0.2 or half > 0.75) return;

    for ([_]f32{ 1, -1 }, 0..) |hand, which| {
        const hinge = if (hand > 0) lo[wide] + 0.05 else hi[wide] - 0.05;
        const swing = 1.25 + 0.55 * hash(seed, @intCast(which), 12);
        const du = @cos(swing) * hand;
        const dn = @sin(swing) * in;
        const cu = -@sin(swing) * hand;
        const cn = @cos(swing) * in;

        const at = struct {
            fn at(th: usize, wi: usize, t: f32, u: f32, y: f32) Vec3 {
                var c: [3]f32 = undefined;

                c[th] = t;
                c[wi] = u;
                c[1] = y;

                return vecOf(c);
            }
        }.at;

        const bars = [_][4]f32{
            .{ 0, rail, y0, y1 },
            .{ half - rail, half, y0, y1 },
            .{ rail, half - rail, y0, y0 + rail * 1.3 },
            .{ rail, half - rail, y1 - rail, y1 },
            .{ rail, half - rail, mix(y0, y1, 0.64) - 0.015, mix(y0, y1, 0.64) + 0.015 },
        };

        for (bars) |b| {
            for ([_]f32{ 1, -1 }) |way| {
                const n = at(thin, wide, cn * way, cu * way, 0);
                const t0 = from + dn * b[0] + cn * 0.018 * way;
                const t1 = from + dn * b[1] + cn * 0.018 * way;
                const s0 = hinge + du * b[0] + cu * 0.018 * way;
                const s1 = hinge + du * b[1] + cu * 0.018 * way;

                flat(.{ at(thin, wide, t0, s0, b[2]), at(thin, wide, t1, s1, b[2]), at(thin, wide, t1, s1, b[3]), at(thin, wide, t0, s0, b[3]) }, n, .{ 0.9, 0.9, 1, 1 });
            }
        }
    }
}

fn lamp(thin: usize, wide: usize, lo: [3]f32, hi: [3]f32, out: f32) void {
    var c: [3]f32 = undefined;

    c[thin] = if (out > 0) lo[thin] else hi[thin];
    c[wide] = hi[wide] + 0.42;
    c[1] = lo[1] + 2.05;

    const face = vecOf(c);
    const n = normalOf(thin, if (out > 0) 1 else 0);
    const tip = face.add(n.scale(0.22)).add(v3(0, 0.1, 0));

    paint(.{ 52, 50, 48 }, paint_layer, 1);
    rod(face, face.add(n.scale(0.018)), 0.06, 0.06, 12, true, 1);
    rod(face, face.add(n.scale(0.13)).add(v3(0, 0.12, 0)), 0.011, 0.011, 7, false, 1);
    rod(face.add(n.scale(0.13)).add(v3(0, 0.12, 0)), tip, 0.011, 0.011, 7, false, 1);
    lathe(tip.add(v3(0, -0.2, 0)), 0.085, 0.085, &.{ .{ 0.3, 0 }, .{ 0.62, 0.012 }, .{ 0.66, 0.02 } }, 12, 1);
    lathe(tip.add(v3(0, -0.03, 0)), 0.1, 0.1, &.{ .{ 1, 0 }, .{ 0.92, 0.014 }, .{ 0.34, 0.052 }, .{ 0.12, 0.07 }, .{ 0.02, 0.084 } }, 12, 1);

    for (0..6) |i| {
        const t = @as(f32, @floatFromInt(i)) / 6 * std.math.tau;

        rod(tip.add(v3(@cos(t) * 0.055, -0.185, @sin(t) * 0.055)), tip.add(v3(@cos(t) * 0.078, -0.03, @sin(t) * 0.078)), 0.004, 0.004, 4, false, 1);
    }

    paint(.{ 214, 200, 164 }, paint_layer, 1);
    lathe(tip.add(v3(0, -0.18, 0)), 0.05, 0.05, &.{ .{ 1, 0 }, .{ 1.4, 0.15 } }, 12, 1);
}
