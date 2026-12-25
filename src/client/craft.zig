const std = @import("std");
const shared = @import("shared");
const matlib = @import("matlib.zig");

pub const Vec3 = shared.math.Vec3;
pub const Tone = [3]f32;
pub const Corner = extern struct { x: f32, y: f32, z: f32, n: [4]i8, c: [4]u8 };

pub const plaster: u8 = 1;
pub const detail: u8 = 13;
pub const grain: u8 = 11;
pub const metal: u8 = 15;
pub const rust: u8 = 27;
pub const stone: u8 = 14;
pub const bark: u8 = 29;
pub const glass: u8 = 9;
pub const cloth: u8 = 23;
pub const planks: u8 = 17;
pub const corrugated: u8 = 19;
pub const concrete: u8 = 5;
pub const shingle: u8 = 22;

const gpa = std.heap.page_allocator;
const most: usize = 64000;

pub const Batch = struct { corners: std.ArrayList(Corner) = .empty, faces: std.ArrayList(u16) = .empty };

pub threadlocal var out: ?*std.ArrayList(Batch) = null;
pub threadlocal var base: Set = .{};
pub threadlocal var layer: u8 = plaster;
pub threadlocal var fast = false;
pub threadlocal var coarse = false;
pub threadlocal var stain: ?Stain = null;
threadlocal var scratch: std.ArrayList(Knot) = .empty;

pub const Stain = struct { low: f32, high: f32, c: Tone, k: f32 };

pub fn finish() void {
    scratch.clearAndFree(gpa);
}

pub fn v(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

pub fn num(i: usize) f32 {
    return @floatFromInt(i);
}

pub fn mesh(n: usize) usize {
    return if (coarse) n / 2 + 2 else n;
}

pub fn count(x: f32) usize {
    return @intFromFloat(@max(1, @round(x)));
}

pub const Set = struct {
    o: Vec3 = .{},
    x: Vec3 = .{ .x = 1 },
    y: Vec3 = .{ .y = 1 },
    z: Vec3 = .{ .z = 1 },

    pub fn dir(s: Set, p: Vec3) Vec3 {
        return s.x.scale(p.x).add(s.y.scale(p.y)).add(s.z.scale(p.z));
    }

    pub fn pt(s: Set, p: Vec3) Vec3 {
        return s.o.add(s.dir(p));
    }

    pub fn then(s: Set, c: Set) Set {
        return .{ .o = s.pt(c.o), .x = s.dir(c.x), .y = s.dir(c.y), .z = s.dir(c.z) };
    }

    pub fn moved(s: Set, x: f32, y: f32, z: f32) Set {
        return s.then(.{ .o = v(x, y, z) });
    }

    pub fn yawed(s: Set, a: f32) Set {
        return s.then(.{ .x = v(@cos(a), 0, -@sin(a)), .z = v(@sin(a), 0, @cos(a)) });
    }

    pub fn pitched(s: Set, a: f32) Set {
        return s.then(.{ .y = v(0, @cos(a), @sin(a)), .z = v(0, -@sin(a), @cos(a)) });
    }

    pub fn rolled(s: Set, a: f32) Set {
        return s.then(.{ .x = v(@cos(a), @sin(a), 0), .y = v(-@sin(a), @cos(a), 0) });
    }
};

pub fn hash(i: usize, salt: u32) f32 {
    var h: u32 = @as(u32, @truncate(i)) *% 0x9e3779b1 ^ salt *% 0x85ebca77;

    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn lattice(x: i32, y: i32, z: i32) f32 {
    var h: u32 = @as(u32, @bitCast(x)) *% 0x8da6b343 ^ @as(u32, @bitCast(y)) *% 0xd8163841 ^ @as(u32, @bitCast(z)) *% 0xcb1ab31f;

    h = (h ^ (h >> 13)) *% 0x5bd1e995;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h & 0xffff)) / 32767.5 - 1;
}

pub fn noise(at: Vec3) f32 {
    const p = v(
        0.6124 * at.x + 0.5000 * at.y + 0.6124 * at.z,
        -0.3536 * at.x + 0.8660 * at.y - 0.3536 * at.z,
        -0.7071 * at.x + 0.7071 * at.z,
    );
    const f = v(@floor(p.x), @floor(p.y), @floor(p.z));
    const x: i32 = @intFromFloat(f.x);
    const y: i32 = @intFromFloat(f.y);
    const z: i32 = @intFromFloat(f.z);
    const t = p.sub(f);
    const u = v(t.x * t.x * (3 - 2 * t.x), t.y * t.y * (3 - 2 * t.y), t.z * t.z * (3 - 2 * t.z));
    const lerp = std.math.lerp;
    const a = lerp(lerp(lattice(x, y, z), lattice(x + 1, y, z), u.x), lerp(lattice(x, y + 1, z), lattice(x + 1, y + 1, z), u.x), u.y);
    const b = lerp(lerp(lattice(x, y, z + 1), lattice(x + 1, y, z + 1), u.x), lerp(lattice(x, y + 1, z + 1), lattice(x + 1, y + 1, z + 1), u.x), u.y);

    return lerp(a, b, u.z);
}

pub fn rough(p: Vec3) f32 {
    return 0.6 * noise(p) + 0.28 * noise(p.scale(2.13).add(v(5.1, 1.7, 9.2))) + 0.12 * noise(p.scale(4.31).add(v(2.3, 8.1, 3.4)));
}

pub fn dim(c: Tone, k: f32) Tone {
    return .{ c[0] * k, c[1] * k, c[2] * k };
}

pub fn blend(a: Tone, b: Tone, k: f32) Tone {
    const t = std.math.clamp(k, 0, 1);

    return .{ a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t };
}

pub fn batch(n: usize) *Batch {
    const list = out.?;

    if (list.items.len == 0 or list.items[list.items.len - 1].corners.items.len + n > most) list.append(gpa, .{}) catch @panic("memory");

    return &list.items[list.items.len - 1];
}

fn byte(x: f32) u8 {
    return @intFromFloat(std.math.clamp(x, 0, 255));
}

fn corner(p: Vec3, n: Vec3, tone: Tone) Corner {
    const q = base.pt(p);
    const c = if (stain) |s| blend(tone, s.c, s.k * std.math.clamp((s.high - p.y) / (s.high - s.low) + 0.5 * noise(q.scale(2.7)), 0, 1)) else tone;
    const m = base.dir(n);

    return .{
        .x = q.x,
        .y = q.y,
        .z = q.z,
        .n = .{ @intFromFloat(std.math.clamp(m.x, -1, 1) * 127), @intFromFloat(std.math.clamp(m.y, -1, 1) * 127), @intFromFloat(std.math.clamp(m.z, -1, 1) * 127), 0 },
        .c = .{ byte(c[0]), byte(c[1]), byte(c[2]), matlib.alpha(layer) },
    };
}

fn face(b: *Batch, i: [3]u16) void {
    const p = b.corners.items;
    const a = p[i[0]];
    const q = p[i[1]];
    const r = p[i[2]];
    const e = v(q.x - a.x, q.y - a.y, q.z - a.z);
    const f = v(r.x - a.x, r.y - a.y, r.z - a.z);
    const n = e.cross(f);

    if (n.dot(n) < 1e-12) return;

    const lean = v(@floatFromInt(@as(i32, a.n[0]) + q.n[0] + r.n[0]), @floatFromInt(@as(i32, a.n[1]) + q.n[1] + r.n[1]), @floatFromInt(@as(i32, a.n[2]) + q.n[2] + r.n[2]));

    b.faces.appendSlice(gpa, &(if (n.dot(lean) < 0) [3]u16{ i[0], i[2], i[1] } else i)) catch @panic("memory");
}

pub fn quad(q: [4]Vec3, n: [4]Vec3, c: [4]Tone) void {
    const b = batch(4);
    const first: u16 = @intCast(b.corners.items.len);

    for (0..4) |i| b.corners.append(gpa, corner(q[i], n[i], c[i])) catch @panic("memory");

    face(b, .{ first, first + 1, first + 2 });
    face(b, .{ first, first + 2, first + 3 });
}

pub fn flat(q: [4]Vec3, away: Vec3, c: Tone) void {
    var n = q[2].sub(q[0]).cross(q[3].sub(q[1]));

    if (n.length() < 1e-7) return;

    n = n.normalize();

    if (n.dot(away) < 0) n = n.neg();

    quad(q, @splat(n), @splat(c));
}

pub const Knot = struct { p: Vec3, c: Tone };

pub fn weave(rows: usize, cols: usize, away: ?Vec3, ctx: anytype) void {
    std.debug.assert(rows * cols < most);

    scratch.resize(gpa, rows * cols) catch return;

    const knots = scratch.items;

    for (0..rows) |r| {
        for (0..cols) |k| knots[r * cols + k] = ctx.at(r, k);
    }

    const b = batch(rows * cols);
    const first = b.corners.items.len;
    var facing: f32 = 0;
    var mid = v(0, 0, 0);

    for (knots) |k| mid = mid.add(k.p.scale(1 / num(knots.len)));

    for (0..2) |pass| {
        for (0..rows) |r| {
            for (0..cols) |k| {
                const along = knots[@min(r + 1, rows - 1) * cols + k].p.sub(knots[(r -| 1) * cols + k].p);
                const over = knots[r * cols + @min(k + 1, cols - 1)].p.sub(knots[r * cols + (k -| 1)].p);
                var n = along.cross(over);

                const here = knots[r * cols + k];
                const lone = away orelse here.p.sub(mid).normalize();

                n = if (n.length() < 1e-7) (if (facing < 0) lone.neg() else lone) else n.normalize();

                if (pass == 0) facing += n.dot(away orelse here.p.sub(mid)) else b.corners.append(gpa, corner(here.p, if (facing < 0) n.neg() else n, here.c)) catch @panic("memory");
            }
        }
    }

    for (0..rows - 1) |r| {
        for (0..cols - 1) |k| {
            const a: u16 = @intCast(first + r * cols + k);
            const w: u16 = @intCast(cols);

            face(b, .{ a, a + 1, a + w + 1 });
            face(b, .{ a, a + w + 1, a + w });
        }
    }
}

pub const Beam = struct {
    w: f32,
    h: f32,
    bevel: f32 = 0.008,
    step: f32 = 0.45,
    wander: f32 = 0.002,
    fade: f32 = 0.1,
    salt: usize = 0,
    ends: bool = true,
    under: f32 = 0.7,
};

pub fn beam(a: Vec3, b: Vec3, up: Vec3, s: Beam, c: Tone) void {
    const axis = b.sub(a);
    const long = axis.length();

    if (long < 1e-4) return;

    const ahead = axis.scale(1 / long);
    const side = up.cross(ahead).normalize();
    const top = ahead.cross(side);
    const n = if (fast) 1 else @max(1, count(long / s.step * if (coarse) @as(f32, 0.4) else 1));
    const hw = s.w / 2;
    const hh = s.h / 2;
    const e = if (coarse or fast) 0 else @min(s.bevel, @min(hw, hh) * 0.6);
    const edges = [8][4]f32{
        .{ hw, -hh + e, 1, 0 }, .{ hw, hh - e, 1, 0 },
        .{ hw - e, hh, 0, 1 },  .{ -hw + e, hh, 0, 1 },
        .{ -hw, hh - e, -1, 0 }, .{ -hw, -hh + e, -1, 0 },
        .{ -hw + e, -hh, 0, -1 }, .{ hw - e, -hh, 0, -1 },
    };
    const k = batch((n + 1) * 8 + 16);
    const first: u16 = @intCast(k.corners.items.len);
    const age = 1 - s.fade * hash(s.salt, 7);

    for (0..n + 1) |i| {
        const t = num(i) / num(n);
        const at = a.lerp(b, t);
        const drift = if (n > 1) side.scale(s.wander * 2 * (hash(s.salt * 31 + i, 11) - 0.5)).add(top.scale(s.wander * 2 * (hash(s.salt * 31 + i, 13) - 0.5))) else v(0, 0, 0);

        for (edges, 0..) |q, j| {
            const lit = if (q[3] < 0) s.under else 1;
            const tone = age * lit * (1 - s.fade * 0.6 * hash(s.salt * 131 + i * 8 + j / 2, 17));

            k.corners.append(gpa, corner(at.add(drift).add(side.scale(q[0])).add(top.scale(q[1])), side.scale(q[2]).add(top.scale(q[3])), dim(c, tone))) catch @panic("memory");
        }
    }

    for (0..n) |i| {
        const o: u16 = first + @as(u16, @intCast(i * 8));

        for (0..8) |j| {
            if (e == 0 and j % 2 == 1) continue;

            const p: u16 = o + @as(u16, @intCast(j));
            const q: u16 = o + @as(u16, @intCast((j + 1) % 8));

            face(k, .{ p, q, q + 8 });
            face(k, .{ p, q + 8, p + 8 });
        }
    }

    if (!s.ends) return;

    for ([_]f32{ 0, 1 }) |t| {
        const o: u16 = @intCast(k.corners.items.len);
        const at = a.lerp(b, t);

        for (edges) |q| k.corners.append(gpa, corner(at.add(side.scale(q[0])).add(top.scale(q[1])), ahead.scale(t * 2 - 1), dim(c, age * 0.86))) catch @panic("memory");
        for (1..7) |j| face(k, .{ o, o + @as(u16, @intCast(j)), o + @as(u16, @intCast(j + 1)) });
    }
}

pub fn bar(a: [3]f32, b: [3]f32, s: Beam, c: Tone) void {
    const d = [3]f32{ b[0] - a[0], b[1] - a[1], b[2] - a[2] };
    const m = v((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2);
    var q = s;

    if (d[0] >= d[1] and d[0] >= d[2]) {
        q.w = d[2];
        q.h = d[1];
        beam(v(a[0], m.y, m.z), v(b[0], m.y, m.z), v(0, 1, 0), q, c);
    } else if (d[1] >= d[2]) {
        q.w = d[0];
        q.h = d[2];
        beam(v(m.x, a[1], m.z), v(m.x, b[1], m.z), v(0, 0, 1), q, c);
    } else {
        q.w = d[0];
        q.h = d[1];
        beam(v(m.x, m.y, a[2]), v(m.x, m.y, b[2]), v(0, 1, 0), q, c);
    }
}

pub const Round = struct {
    sides: usize = 10,
    step: f32 = 0.35,
    lump: f32 = 0,
    salt: usize = 0,
    caps: ?Tone = null,
    sag: f32 = 0,
    fade: f32 = 0.12,
    foot: f32 = 1,
};

pub fn round(a: Vec3, b: Vec3, ra: f32, rb: f32, s: Round, c: Tone) void {
    const axis = b.sub(a);
    const long = axis.length();

    if (long < 1e-4) return;

    const ahead = axis.scale(1 / long);
    const u = (if (@abs(ahead.y) > 0.8) v(1, 0, 0) else v(0, 1, 0)).cross(ahead).normalize();
    const w = ahead.cross(u);
    const sides = if (fast) @min(6, s.sides) else if (coarse) @max(@min(5, s.sides), s.sides / 2) else s.sides;
    const n = if (fast) 1 else count(long / s.step * if (coarse) @as(f32, 0.4) else 1);
    const k = batch((n + 1) * (sides + 1) + 2 * (sides + 2));
    const first: u16 = @intCast(k.corners.items.len);
    const seed = v(num(s.salt % 977) * 3.7, num(s.salt % 311) * 1.3, 0);

    for (0..n + 1) |i| {
        const t = num(i) / num(n);
        const at = a.lerp(b, t).add(v(0, -s.sag * 4 * t * (1 - t), 0));
        const r = ra + (rb - ra) * t;

        for (0..sides + 1) |j| {
            const q = std.math.tau * num(j % sides) / num(sides);
            const d = u.scale(@cos(q)).add(w.scale(@sin(q)));
            const bump = if (s.lump > 0) s.lump * noise(seed.add(v(@cos(q) * 1.7, @sin(q) * 1.7, t * long * 2.1))) else 0;
            const shade = (1 - s.fade * (0.5 + 0.5 * noise(seed.add(v(@cos(q) * 3.1, @sin(q) * 3.1, t * long * 1.3))))) * (s.foot + (1 - s.foot) * @min(1, t * 4));

            k.corners.append(gpa, corner(at.add(d.scale(r * (1 + bump))), d, dim(c, shade))) catch @panic("memory");
        }
    }

    const wide: u16 = @intCast(sides + 1);

    for (0..n) |i| {
        for (0..sides) |j| {
            const p: u16 = first + @as(u16, @intCast(i)) * wide + @as(u16, @intCast(j));

            face(k, .{ p, p + 1, p + wide + 1 });
            face(k, .{ p, p + wide + 1, p + wide });
        }
    }

    const cut = s.caps orelse return;

    for ([_]f32{ 0, 1 }) |t| {
        const o: u16 = @intCast(k.corners.items.len);
        const at = a.lerp(b, t);
        const r = (if (t == 0) ra else rb);
        const facing = ahead.scale(t * 2 - 1);

        k.corners.append(gpa, corner(at.add(facing.scale(r * 0.02)), facing, dim(cut, 0.8))) catch @panic("memory");

        for (0..sides + 1) |j| {
            const q = std.math.tau * num(j % sides) / num(sides);

            k.corners.append(gpa, corner(at.add(u.scale(@cos(q) * r)).add(w.scale(@sin(q) * r)), facing, dim(cut, 0.9 + 0.2 * hash(s.salt + j, 23)))) catch @panic("memory");
        }

        for (0..sides) |j| face(k, .{ o, o + 1 + @as(u16, @intCast(j)), o + 2 + @as(u16, @intCast(j)) });
    }
}

pub fn cord(points: []const Vec3, r: f32, sides: usize, c: Tone) void {
    for (points[1..], points[0 .. points.len - 1], 0..) |b, a, i| round(a, b, r, r, .{ .sides = sides, .step = 0.2, .salt = i, .fade = 0.2 }, c);
}

pub fn slung(a: Vec3, b: Vec3, sag: f32, r: f32, c: Tone) void {
    var points: [9]Vec3 = undefined;

    for (&points, 0..) |*p, i| {
        const t = num(i) / 8;

        p.* = a.lerp(b, t).add(v(0, -sag * 4 * t * (1 - t), 0));
    }

    cord(&points, r, 5, c);
}

pub fn coil(hub: Vec3, axis: Vec3, r: f32, thick: f32, turns: usize, c: Tone) void {
    const Hoop = struct {
        at_: Vec3,
        u: Vec3,
        w: Vec3,
        a: Vec3,
        r: f32,
        k: f32,
        c: Tone,
        rows: usize,
        cols: usize,

        pub fn at(s: @This(), i: usize, j: usize) Knot {
            const q = std.math.tau * num(i) / num(s.rows - 1);
            const p = std.math.tau * num(j) / num(s.cols - 1);
            const d = s.u.scale(@cos(q)).add(s.w.scale(@sin(q)));

            return .{ .p = s.at_.add(d.scale(s.r + @cos(p) * s.k)).add(s.a.scale(@sin(p) * s.k)), .c = dim(s.c, 0.84 + 0.16 * @cos(p)) };
        }
    };
    const a = axis.normalize();
    const u = (if (@abs(a.y) > 0.8) v(1, 0, 0) else v(0, 1, 0)).cross(a).normalize();

    const rows: usize = if (coarse) 11 else 21;
    const cols: usize = if (coarse) 5 else 9;

    for (0..turns) |i| weaveRound(rows, cols, Hoop{ .rows = rows, .cols = cols, .at_ = hub.add(a.scale(num(i) * thick * 1.8)), .u = u, .w = a.cross(u), .a = a, .r = r * (1 - 0.02 * num(i % 3)), .k = thick, .c = c });
}

pub fn weaveRound(rows: usize, cols: usize, ctx: anytype) void {
    const b = batch(rows * cols);
    const first = b.corners.items.len;

    for (0..rows) |r| {
        for (0..cols) |k| {
            const here = ctx.at(r, k);
            const along = ctx.at(r + 1, k).p.sub(ctx.at(r + rows - 2, k).p);
            const over = ctx.at(r, k + 1).p.sub(ctx.at(r, k + cols - 2).p);
            const n = along.cross(over);

            b.corners.append(gpa, corner(here.p, if (n.length() < 1e-9) v(0, 1, 0) else n.normalize(), here.c)) catch @panic("memory");
        }
    }

    for (0..rows - 1) |r| {
        for (0..cols - 1) |k| {
            const a: u16 = @intCast(first + r * cols + k);
            const w: u16 = @intCast(cols);

            face(b, .{ a, a + 1, a + w + 1 });
            face(b, .{ a, a + w + 1, a + w });
        }
    }
}

pub const Boulder = struct {
    r: Vec3,
    salt: usize,
    c: Tone,
    rows: usize = 9,
    cols: usize = 13,
    square: f32 = 0.55,
    lump: f32 = 0.16,
    capped: ?Tone = null,

    pub fn at(s: Boulder, i: usize, j: usize) Knot {
        const a = std.math.pi * (num(i) / num(s.rows - 1) - 0.5);
        const b = std.math.tau * num(j % (s.cols - 1)) / num(s.cols - 1);
        const d = v(@cos(a) * @cos(b), @sin(a), @cos(a) * @sin(b));
        const box = @max(@abs(d.x), @max(@abs(d.y), @abs(d.z)));
        const k = (1 - s.square) + s.square / @max(box, 0.3);
        const bump = 1 + s.lump * rough(d.scale(1.6).add(v(num(s.salt % 613) * 2.3, num(s.salt % 97), 0)));
        const p = d.scale(k * bump);
        const base_tone = dim(s.c, 0.86 + 0.3 * hash(s.salt, 41) + 0.16 * noise(d.scale(3.7).add(v(num(s.salt), 0, 0))));

        return .{ .p = v(p.x * s.r.x, p.y * s.r.y, p.z * s.r.z), .c = if (s.capped) |snow| blend(base_tone, snow, (d.y - 0.35) * 5) else dim(base_tone, 0.8 + 0.2 * std.math.clamp(d.y + 0.8, 0, 1)) };
    }
};

pub fn boulder(at: Vec3, s: Boulder) void {
    const keep = base;

    defer base = keep;
    base = base.then(.{ .o = at });

    var q = s;

    q.rows = mesh(s.rows);
    q.cols = mesh(s.cols);
    weave(q.rows, q.cols, null, q);
}

pub const Pillow = struct {
    w: f32,
    d: f32,
    h: f32,
    salt: usize = 0,
    rows: usize = 12,
    cols: usize = 12,
    ragged: f32 = 0.08,
    c: Tone = .{ 212, 221, 234 },
    low: Tone = .{ 186, 204, 226 },
    rim: ?Tone = null,
    edge: f32 = 5,

    pub fn at(s: Pillow, i: usize, j: usize) Knot {
        const a = spread(num(i) / num(s.rows - 1));
        const b = spread(num(j) / num(s.cols - 1));
        const seed = num(s.salt % 1999) * 1.7;
        const fray = 1 + s.ragged * noise(v(a * 2.4 + seed, b * 2.4, seed));
        const k = @max(0, 1 - std.math.pow(f32, @abs(a), s.edge) - std.math.pow(f32, @abs(b), s.edge) * (1 - std.math.pow(f32, @abs(a), s.edge)));
        const lift = std.math.pow(f32, k, 0.36);
        const x = a * s.w / 2 * fray;
        const z = b * s.d / 2 * fray;

        return .{ .p = v(x, s.h * lift * (0.9 + 0.22 * noise(v(x * 1.9 + seed, seed, z * 1.9))), z), .c = tint(s, x, z, lift, seed) };
    }

    fn tint(s: Pillow, x: f32, z: f32, lift: f32, seed: f32) Tone {
        const crust = 0.93 + 0.07 * noise(v(x * 0.9 + seed, 3, z * 0.9)) + 0.05 * noise(v(x * 4.1 + seed, 9, z * 4.1));
        const body = dim(blend(s.low, s.c, lift * 1.15), crust);
        const rim = s.rim orelse return body;

        return blend(rim, body, (lift - 0.18) * 1.5 + 0.35 * noise(v(x * 5 + seed, 5, z * 5)));
    }

    fn spread(t: f32) f32 {
        const q = t * 2 - 1;

        return @as(f32, std.math.sign(q)) * (1 - std.math.pow(f32, 1 - @abs(q), 1.8));
    }
};

pub fn pillow(at: Vec3, s: Pillow) void {
    const keep = base;

    defer base = keep;
    base = base.then(.{ .o = at });

    var q = s;

    q.rows = mesh(s.rows);
    q.cols = mesh(s.cols);
    weave(q.rows, q.cols, v(0, 1, 0), q);
}

pub fn icicle(root: Vec3, long: f32, wide: f32, salt: usize) void {
    const Drip = struct {
        l: f32,
        w: f32,
        salt: usize,
        rows: usize,
        cols: usize,

        pub fn at(s: @This(), i: usize, j: usize) Knot {
            const t = num(i) / num(s.rows - 1);
            const q = std.math.tau * num(j % (s.cols - 1)) / num(s.cols - 1);
            const r = s.w * (std.math.pow(f32, 1 - t, 0.8) * (1 + 0.24 * (hash(s.salt * 9 + i, 51) - 0.5)) + 0.02);
            const bend = 0.05 * s.l * t * t * (hash(s.salt, 53) - 0.5);

            return .{ .p = v(@cos(q) * r + bend, -t * s.l, @sin(q) * r), .c = blend(.{ 214, 230, 242 }, .{ 158, 200, 226 }, t * 0.7 + 0.3 * hash(s.salt + i, 57)) };
        }
    };
    const keep = base;

    defer base = keep;
    base = base.then(.{ .o = root });

    const rows: usize = if (coarse) 3 else 7;
    const cols: usize = if (coarse) 4 else 7;

    weave(rows, cols, null, Drip{ .l = long, .w = wide, .salt = salt, .rows = rows, .cols = cols });
}

const Mound = struct {
    r: f32,
    h: f32,
    salt: usize,
    rows: usize,
    cols: usize,
    ragged: f32,
    rim: ?Tone,

    pub fn at(s: Mound, i: usize, j: usize) Knot {
        const t = num(i) / num(s.rows - 1);
        const a = std.math.tau * num(j % (s.cols - 1)) / num(s.cols - 1);
        const seed = num(s.salt % 1999) * 1.7;
        const reach = s.r * (1 + s.ragged * noise(v(@cos(a) * 1.3 + seed, 2, @sin(a) * 1.3)) + s.ragged * 0.4 * noise(v(@cos(a) * 4 + seed, 7, @sin(a) * 4)));
        const x = @cos(a) * reach * t;
        const z = @sin(a) * reach * t;
        const bell = 1 - t * t;
        const lift = bell * bell * (3 - 2 * bell);
        const body = dim(blend(.{ 166, 189, 209 }, .{ 186, 204, 218 }, lift * 1.6), 0.94 + 0.08 * noise(v(x * 1.3 + seed, 3, z * 1.3)));

        return .{ .p = v(x, s.h * lift * (0.92 + 0.2 * noise(v(x * 2.1 + seed, seed, z * 2.1))) - 0.03 * t, z), .c = if (s.rim) |rim| blend(rim, body, lift * 2.6 - 0.2 + 0.5 * noise(v(x * 4 + seed, 5, z * 4))) else body };
    }
};

pub fn mound(at: Vec3, r: f32, h: f32, salt: usize, ragged: f32, rim: ?Tone) void {
    const keep = base;

    defer base = keep;
    base = base.then(.{ .o = at });

    const rows = if (fast) 4 else mesh(count(std.math.clamp(r * 7, 7, 26)));
    const cols = if (fast) 7 else mesh(count(std.math.clamp(r * 26, 18, 80)));

    weave(rows, cols, v(0, 1, 0), Mound{ .r = r, .h = h, .salt = salt, .rows = rows, .cols = cols, .ragged = ragged, .rim = rim });
}
