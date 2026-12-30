const std = @import("std");
const shared = @import("shared");
const kit = @import("kit.zig");
const dress = @import("dress.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const gpa = kit.gpa;

pub const Vertex = extern struct { p: [3]f32, uv: [2]f32, n: [4]i8, c: [4]u8 };
pub const Level = enum { near, mid, far };

pub const Block = struct {
    lo: Vec3 = vec(1e9, 1e9, 1e9),
    hi: Vec3 = vec(-1e9, -1e9, -1e9),
    verts: std.ArrayList(Vertex) = .empty,
    index: std.ArrayList(u32) = .empty,
};

pub const span: f32 = 16;
const reach: f32 = 128;
pub const side: usize = 16;

pub fn cellOf(p: Vec3) usize {
    const x: usize = @intFromFloat(std.math.clamp((p.x + reach) / span, 0, @as(f32, side - 1)));
    const z: usize = @intFromFloat(std.math.clamp((p.z + reach) / span, 0, @as(f32, side - 1)));

    return z * side + x;
}

fn byte(v: f32) u8 {
    return @intFromFloat(@round(std.math.clamp(v, 0, 1) * 255));
}

fn signed(v: f32) i8 {
    return @intFromFloat(@round(std.math.clamp(v, -1, 1) * 127));
}

fn grow(b: *Block, p: Vec3) void {
    b.lo = vec(@min(b.lo.x, p.x), @min(b.lo.y, p.y), @min(b.lo.z, p.z));
    b.hi = vec(@max(b.hi.x, p.x), @max(b.hi.y, p.y), @max(b.hi.z, p.z));
}

const Mark = struct { size: f32 = 1, power: f32 = 1, hue: f32 = 0, picture: ?u8 = null };

const sheets = [_]u8{ 22, 23, 27 };

fn markOf(p: dress.Place, b: kit.Board) Mark {
    const name = p.piece.name;
    const tower = std.mem.startsWith(u8, name, "stack_") or std.mem.startsWith(u8, name, "sky_");
    const x = @round(p.at.x);
    const y = @round(p.at.y) + @as(f32, @floatFromInt(b.id)) * 7;
    const z = @round(p.at.z);
    const r = dress.hash(x, y, z, 111);
    const pick = dress.hash(x, y, z, 113);
    const hue = @floor(dress.hash(x, y, z, 117) * 8) / 8;
    const picture: u8 = @intFromFloat(@min(11, dress.hash(x, y, z, 119) * 12));

    if (!tower) return .{};
    if (p.power < 0.5) return .{ .size = if (r < 0.12) 1.5 else 0, .hue = hue, .picture = picture };

    const wide = @max(b.hi[0] - b.lo[0], b.hi[2] - b.lo[2]);
    const size: f32 = if (b.id != 0) (if (r < 0.84) 0 else if (r < 0.92) 0.6 else 1) else if (r < 0.50) 0 else if (r < 0.66) 0.45 else if (r < 0.86) 1 else if (wide < 5) 1.6 else 1;

    return .{ .size = size, .power = if (pick > 0.3 and pick < 0.42) 0.4 + 2.4 * (pick - 0.3) * 0.8 else if (pick > 0.9) 0.05 else 1, .hue = hue, .picture = picture };
}

fn keeps(p: dress.Place) bool {
    return std.mem.startsWith(u8, p.piece.name, "tram");
}

fn within(p: [3]f32, b: kit.Board) bool {
    for (p, b.lo, b.hi) |v, lo, hi| {
        if (hi - lo > 0.5 and (v < lo + 0.05 or v > hi - 0.05)) return false;
    }

    return true;
}

fn addPlace(b: *Block, p: dress.Place, level: Level) !void {
    const s = switch (level) {
        .near => if (p.at.y > 8 or std.mem.startsWith(u8, p.piece.name, "stack_") or std.mem.startsWith(u8, p.piece.name, "sky_")) p.piece.mid else p.piece.near,
        .mid => p.piece.mid,
        .far => if (std.mem.startsWith(u8, p.piece.name, "stairs")) p.piece.mid else p.piece.far,
    };
    const base: u32 = @intCast(b.verts.items.len);
    const c = @cos(p.yaw);
    const q = @sin(p.yaw);

    try b.verts.ensureUnusedCapacity(gpa, s.verts.len);
    try b.index.ensureUnusedCapacity(gpa, s.index.len);

    var marks: [256]Mark = undefined;

    for (s.boards, 1..) |a, i| marks[i] = markOf(p, a);

    for (s.verts) |v| {
        var spot = v.p;
        var uv = v.uv;
        var layer = v.layer;
        var power = p.power;

        if (v.board != 0) {
            const m = marks[v.board];
            const a = s.boards[v.board - 1].at;

            const box = s.boards[v.board - 1];
            const old = m.picture != null and box.id == 0 and v.layer == 25 and within(v.p, box);
            const size = if (old) 0 else m.size;

            for (&spot, a) |*o, k| o.* = k + (o.* - k) * size;

            if (kit.pictured(v.layer) or v.layer == 25) power = m.power;
            if (v.layer == 25) uv[1] += m.hue;

            if (kit.pictured(v.layer)) {
                if (m.picture) |k| {
                    layer = sheets[k / 4];
                    uv = .{ uv[0] + (@as(f32, @floatFromInt(k % 2)) - @floor(v.uv[0] * 2)) * 0.5, uv[1] + (@as(f32, @floatFromInt(k / 2 % 2)) - @floor(v.uv[1] * 2)) * 0.5 };
                }
            }
        }

        if (v.pane != 0 and !keeps(p)) {
            const room = dress.roomOf(p.at, v.pane);
            const pick = room.pick;
            const old = [2]f32{ @floor(v.uv[0] * 4), @floor(v.uv[1] * 4) };

            uv = .{ uv[0] + (@as(f32, @floatFromInt(pick % 4)) - old[0]) / 4, uv[1] + (@as(f32, @floatFromInt(pick / 4)) - old[1]) / 4 };
            power = room.power;
        }

        if (v.layer == 28 and dress.hash(@round(p.at.x), @round(p.at.y), @round(p.at.z), 451) < 0.5) {
            uv[0] = if (v.uv[1] < 0.626) 1 - uv[0] else if (v.uv[0] < 0.501) 0.5 - uv[0] else 1.5 - uv[0];
        }

        if (v.layer == 28 and dress.goods(p.piece, p.at) and v.uv[1] > 0.624 and v.uv[0] < 0.501) uv = .{ uv[0] * 2, (uv[1] - 0.625) / 0.6 };

        var cast: [3]f32 = .{ 1, 1, 1 };

        if (v.layer == 28 and dress.shopfront(p.piece)) {
            const mood = dress.moodOf(p.at);

            power = mood.power;
            cast = mood.tint;
        }

        const lx = spot[0] * p.scale[0];
        const ly = spot[1] * p.scale[1];
        const lz = spot[2] * p.scale[2];
        const at = vec(p.at.x + lx * c + lz * q, p.at.y + ly, p.at.z - lx * q + lz * c);
        const n = vec(v.n[0] / p.scale[0], v.n[1] / p.scale[1], v.n[2] / p.scale[2]).normalize();
        const flat = v.layer < 20;
        const grey = (v.c[0] + v.c[1] + v.c[2]) / 3;
        const own = if (p.calm and flat) [3]f32{ 0.80 * (grey + (v.c[0] - grey) * 0.62), 0.80 * (grey + (v.c[1] - grey) * 0.62), 0.80 * (grey + (v.c[2] - grey) * 0.62) } else [3]f32{ v.c[0], v.c[1], v.c[2] };
        const su: f32 = if (!flat) 1 else if (@abs(n.x) > 0.7) p.scale[2] else p.scale[0];
        const sv: f32 = if (!flat) 1 else if (@abs(n.y) > 0.7) p.scale[2] else p.scale[1];

        grow(b, at);
        b.verts.appendAssumeCapacity(.{
            .p = .{ at.x, at.y, at.z },
            .uv = .{ uv[0] * (if (@abs(su - 1) > 0.3) su else 1), uv[1] * (if (@abs(sv - 1) > 0.3) sv else 1) },
            .n = .{ signed(n.x * c + n.z * q), signed(n.y), signed(-n.x * q + n.z * c), @bitCast(layer) },
            .c = if (v.layer == 25) .{ byte(v.c[0] * p.glow[0]), byte(v.c[1] * p.glow[1]), byte(v.c[2] * p.glow[2]), byte(power) } else .{ byte(own[0] * p.tint * cast[0]), byte(own[1] * p.tint * cast[1]), byte(own[2] * p.tint * cast[2]), byte(power) },
        });
    }

    for (s.index) |i| b.index.appendAssumeCapacity(base + i);
}

fn addQuad(b: *Block, q: dress.Quad) !void {
    const base: u32 = @intCast(b.verts.items.len);

    for (q.p, q.uv) |p, uv| {
        grow(b, p);
        try b.verts.append(gpa, .{ .p = .{ p.x, p.y, p.z }, .uv = uv, .n = .{ signed(q.n.x), signed(q.n.y), signed(q.n.z), @bitCast(q.layer) }, .c = .{ byte(q.tint[0]), byte(q.tint[1]), byte(q.tint[2]), 255 } });
    }

    const turn = q.p[1].sub(q.p[0]).cross(q.p[2].sub(q.p[0])).dot(q.n) > 0;
    const order: [6]u32 = if (turn) .{ 0, 1, 2, 0, 2, 3 } else .{ 0, 2, 1, 0, 3, 2 };

    for (order) |i| try b.index.append(gpa, base + i);
}

pub fn build(level: Level) ![]Block {
    const blocks = try gpa.alloc(Block, side * side);

    for (blocks) |*b| b.* = .{};
    for (dress.quads.items) |q| try addQuad(&blocks[cellOf(q.p[0].add(q.p[2]).scale(0.5))], q);
    for (dress.places.items) |p| if (!p.fine or level == .near) try addPlace(&blocks[cellOf(p.at)], p, level);

    return blocks;
}

pub fn single(b: *Block, name: []const u8, level: Level) void {
    const piece = kit.get(name) orelse return;

    addPlace(b, .{ .piece = piece, .at = .{}, .yaw = 0, .scale = .{ 1, 1, 1 } }, level) catch {};
}
