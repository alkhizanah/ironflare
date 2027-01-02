const std = @import("std");
const shared = @import("shared");
const kit = @import("kit.zig");
const grit = @import("grit.zig");

const neon = shared.maps.neon;
const Vec3 = shared.math.Vec3;
const Part = neon.Part;
const gpa = kit.gpa;
const vec = shared.math.vec;

pub const Place = struct { piece: *const kit.Piece, at: Vec3, yaw: f32, scale: [3]f32, front: bool = false, tint: f32 = 1, lit: bool = true, glow: [3]f32 = .{ 1, 1, 1 }, calm: bool = false, power: f32 = 1, fine: bool = false };
pub const Quad = struct { p: [4]Vec3, n: Vec3, uv: [4][2]f32, layer: u8, tint: [3]f32, cell: f32 = 4, ground: bool = false };

pub var places: std.ArrayList(Place) = .empty;
pub var quads: std.ArrayList(Quad) = .empty;
pub var lamps: std.ArrayList(Lamp) = .empty;

pub const Lamp = struct { at: Vec3, along: Vec3, up: Vec3, normal: Vec3, tone: kit.Tone, w: f32, h: f32, power: f32, display: bool = false };

const pi = std.math.pi;
const hp = pi / 2.0;
const slate = [3]f32{ 0.50, 0.58, 0.72 };
const plum = [3]f32{ 0.66, 0.46, 0.58 };
const brown = [3]f32{ 0.72, 0.53, 0.42 };
const trim = [3]f32{ 0.30, 0.32, 0.40 };
const steel = [3]f32{ 0.46, 0.50, 0.60 };
const suffix = [_][]const u8{ "", "_plum", "_brown", "_green" };

pub fn hash(x: f32, y: f32, z: f32, salt: u32) f32 {
    var h: u32 = @bitCast(@as(i32, @intFromFloat(@round(x * 4))) *% 73856093 ^ @as(i32, @intFromFloat(@round(y * 4))) *% 19349663 ^ @as(i32, @intFromFloat(@round(z * 4))) *% 83492791);

    h ^= salt *% 0x9e3779b1;
    h = (h ^ (h >> 15)) *% 0x2c1b3c6d;
    h = (h ^ (h >> 12)) *% 0x297a2d39;
    h ^= h >> 15;

    return @as(f32, @floatFromInt(h >> 8)) / 16777216.0;
}

fn faceDir(face: u2) Vec3 {
    return switch (face) {
        0 => vec(0, 0, 1),
        1 => vec(1, 0, 0),
        2 => vec(0, 0, -1),
        3 => vec(-1, 0, 0),
    };
}

fn yawOf(face: u2) f32 {
    return @as(f32, @floatFromInt(face)) * hp;
}

pub fn turned(v: Vec3, yaw: f32) Vec3 {
    const c = @cos(yaw);
    const s = @sin(yaw);

    return vec(v.x * c + v.z * s, v.y, -v.x * s + v.z * c);
}

pub const Options = struct { front: bool = false, tint: f32 = 1, lit: bool = true, tone: ?kit.Tone = null, power: f32 = 1, dim: f32 = 1, fine: bool = false };

fn bright(t: kit.Tone) [3]f32 {
    return switch (t) {
        .white, .warm => .{ 1, 1, 1 },
        .teal => .{ 0.28, 0.98, 1 },
        .blue => .{ 0.26, 0.55, 1 },
        .pink => .{ 1, 0.20, 0.62 },
        .yellow => .{ 1, 0.84, 0.20 },
        .green => .{ 0.26, 1, 0.55 },
        .red => .{ 1, 0.26, 0.20 },
        .violet => .{ 0.66, 0.34, 1 },
        .orange => .{ 1, 0.48, 0.16 },
    };
}

fn zone(x: f32, z: f32, r: f32) kit.Tone {
    const pair: [2]kit.Tone = if (neon.canalDepth(x, z) > -3.5 and z < 15.6 and @abs(z) > 3) .{ .teal, .green } else if (x > -28 and x < 5 and z < 1 and z > -30) .{ .orange, .pink } else if (x < -23 and z < 3 and z > -32) .{ .violet, .pink } else if (z < -30) (if (x < -6) .{ .pink, .blue } else .{ .teal, .violet }) else if (z > 41) (if (x < 0) .{ .pink, .violet } else .{ .blue, .teal }) else if (z > 15 and x < 24) (if (x < -40) .{ .violet, .teal } else .{ .yellow, .orange }) else if (x > 23 and z > -2) .{ .green, .teal } else .{ .blue, .pink };

    return if (r < 0.62) pair[0] else pair[1];
}

fn muted(name: []const u8) bool {
    for ([_][]const u8{ "wall_", "pod_", "stack_", "balcony", "roof_edge", "skybridge" }) |k| {
        if (std.mem.startsWith(u8, name, k) and !std.mem.startsWith(u8, name, "wall_pic")) return true;
    }

    return false;
}

fn put(name: []const u8, at: Vec3, yaw: f32, scale: [3]f32, o: Options) void {
    if (kit.phone and o.fine) return;

    const piece = kit.get(name) orelse {
        std.debug.print("missing piece {s}\n", .{name});

        return;
    };

    places.append(gpa, .{ .piece = piece, .at = at, .yaw = yaw, .scale = scale, .front = o.front, .tint = o.tint, .lit = o.lit, .glow = if (o.tone) |t| bright(t) else .{ 1, 1, 1 }, .calm = muted(name), .power = o.dim, .fine = o.fine }) catch {};

    if (!o.lit or o.dim < 0.5) return;

    const mood: ?Mood = if (shopfront(piece)) moodOf(at) else null;
    const shine = if (mood) |m| m.power * 0.8 else litness(piece, at);

    if (shine < 0.02) return;

    for (kit.lightsOf(piece)) |l| {
        const local = vec(l.at[0] * scale[0], l.at[1] * scale[1], l.at[2] * scale[2]);
        const upward = @abs(l.at[2]) < 0.01;
        const sideways = std.mem.startsWith(u8, name, "flag_") or std.mem.eql(u8, name, "blade_n");

        lamps.append(gpa, .{
            .at = at.add(turned(local, yaw)),
            .along = turned(if (sideways) vec(0, 0, 1) else vec(1, 0, 0), yaw),
            .up = vec(0, 1, 0),
            .normal = if (sideways) turned(vec(std.math.sign(l.at[0]), 0, 0), yaw) else if (std.mem.startsWith(u8, name, "span_lamp") or std.mem.eql(u8, name, "gantry") or std.mem.eql(u8, name, "street_lamp") or std.mem.eql(u8, name, "tram_mast")) vec(0, -1, 0) else if (upward) vec(0, 0, 0) else turned(vec(0, 0, std.math.sign(l.at[2])), yaw),
            .tone = o.tone orelse if (mood) |m| m.tone else l.tone,
            .w = l.w * scale[0],
            .h = l.h * scale[1],
            .power = l.power * o.power * shine,
            .display = std.mem.startsWith(u8, name, "sign_") or std.mem.startsWith(u8, name, "wall_pic_") or std.mem.startsWith(u8, name, "flag_") or std.mem.eql(u8, name, "blade_n"),
        }) catch {};
    }
}

const dark_rooms = [_]u8{ 0, 1, 2, 3, 10, 11, 13, 11, 1, 2 };
const lit_rooms = [_]u8{ 4, 5, 6, 7, 12, 14, 8, 5, 15 };

pub const Room = struct { pick: u8, power: f32, lit: bool };

pub fn roomOf(at: Vec3, seed: u8) Room {
    const x = @round(at.x);
    const y = @round(at.y);
    const z = @round(at.z);
    const r = hash(x, y, z, 400 + @as(u32, seed) * 7);
    const k = hash(x, y, z, 401 + @as(u32, seed) * 7);

    if (r < 0.66) return .{ .pick = dark_rooms[@intFromFloat(r / 0.66 * dark_rooms.len)], .power = 0.8 + 0.2 * k, .lit = false };

    return .{ .pick = lit_rooms[@intFromFloat((r - 0.66) / 0.3401 * lit_rooms.len)], .power = if (k < 0.55) 0.06 + 0.5 * k else 0.78 + 0.22 * k, .lit = true };
}

pub const Mood = struct { power: f32, tint: [3]f32, tone: kit.Tone };

pub fn moodOf(at: Vec3) Mood {
    const r = hash(@round(at.x), @round(at.y), @round(at.z), 457);

    if (at.z > 48 and at.x > -26 and at.x < -20) return .{ .power = 1, .tint = .{ 1, 0.95, 0.86 }, .tone = .warm };
    if (r < 0.26) return .{ .power = 0.26, .tint = .{ 0.6, 0.75, 1 }, .tone = .blue };
    if (r < 0.46) return .{ .power = 0.85, .tint = .{ 0.55, 0.97, 1 }, .tone = .teal };
    if (r < 0.62) return .{ .power = 0.75, .tint = .{ 0.72, 0.88, 1 }, .tone = .white };
    if (r < 0.72) return .{ .power = 0.8, .tint = .{ 1, 0.42, 0.46 }, .tone = .red };

    return .{ .power = 1, .tint = .{ 1, 0.95, 0.86 }, .tone = .warm };
}

pub fn shopfront(piece: *const kit.Piece) bool {
    return std.mem.startsWith(u8, piece.name, "wall_shop") or std.mem.startsWith(u8, piece.name, "wall_diner");
}

pub fn goods(piece: *const kit.Piece, at: Vec3) bool {
    if (!std.mem.startsWith(u8, piece.name, "wall_diner") or at.z > 48 and at.x > -26 and at.x < -20) return false;

    return hash(@round(at.x), @round(at.y), @round(at.z), 463) < 0.6 or at.z > 48 and at.x < -9;
}

fn litness(piece: *const kit.Piece, at: Vec3) f32 {
    if (piece.near.panes == 0) return 1;

    var sum: f32 = 0;

    for (1..@as(usize, piece.near.panes) + 1) |i| {
        const room = roomOf(at, @intCast(i));

        if (room.lit) sum += room.power;
    }

    return sum / @as(f32, @floatFromInt(piece.near.panes));
}

pub fn add(name: []const u8, at: Vec3, yaw: f32, scale: [3]f32, o: Options) void {
    put(name, at, yaw, scale, o);
}

fn covered(p: Vec3) bool {
    for (neon.parts()) |q| {
        switch (q.skin) {
            .block, .plain, .shop, .diner, .shutter, .grille, .pipes, .band, .teal, .window1, .window2, .window3, .window4, .tunnel => {},
            else => continue,
        }

        if (p.x > q.min.x and p.x < q.max.x and p.y > q.min.y and p.y < q.max.y and p.z > q.min.z and p.z < q.max.z) return true;
    }

    return false;
}

fn roofed(p: Vec3) bool {
    for (neon.parts()) |q| {
        if (q.skin != .slab and q.skin != .block and q.skin != .head) continue;

        if (p.x > q.min.x and p.x < q.max.x and p.y > q.min.y and p.y < q.max.y and p.z > q.min.z and p.z < q.max.z) return true;
    }

    return false;
}

fn quad(p: [4]Vec3, n: Vec3, layer: u8, tint: [3]f32, repeat: f32, cell: f32) void {
    var uv: [4][2]f32 = undefined;

    for (&uv, p) |*o, q| {
        o.* = if (@abs(n.y) > 0.5) .{ q.x / repeat, q.z / repeat } else if (@abs(n.x) > 0.5) .{ -q.z * std.math.sign(n.x) / repeat, -q.y / repeat } else .{ q.x * std.math.sign(n.z) / repeat, -q.y / repeat };
    }

    quads.append(gpa, .{ .p = p, .n = n, .uv = uv, .layer = layer, .tint = tint, .cell = cell }) catch {};
}

fn sideQuad(face: u2, lo: Vec3, hi: Vec3) [4]Vec3 {
    return switch (face) {
        0 => .{ vec(lo.x, lo.y, hi.z), vec(hi.x, lo.y, hi.z), vec(hi.x, hi.y, hi.z), vec(lo.x, hi.y, hi.z) },
        1 => .{ vec(hi.x, lo.y, hi.z), vec(hi.x, lo.y, lo.z), vec(hi.x, hi.y, lo.z), vec(hi.x, hi.y, hi.z) },
        2 => .{ vec(hi.x, lo.y, lo.z), vec(lo.x, lo.y, lo.z), vec(lo.x, hi.y, lo.z), vec(hi.x, hi.y, lo.z) },
        3 => .{ vec(lo.x, lo.y, lo.z), vec(lo.x, lo.y, hi.z), vec(lo.x, hi.y, hi.z), vec(lo.x, hi.y, lo.z) },
    };
}

fn topQuad(lo: Vec3, hi: Vec3, y: f32) [4]Vec3 {
    return .{ vec(lo.x, y, hi.z), vec(hi.x, y, hi.z), vec(hi.x, y, lo.z), vec(lo.x, y, lo.z) };
}

fn underQuad(lo: Vec3, hi: Vec3, y: f32) [4]Vec3 {
    return .{ vec(lo.x, y, lo.z), vec(hi.x, y, lo.z), vec(hi.x, y, hi.z), vec(lo.x, y, hi.z) };
}

fn centreOf(p: Part) Vec3 {
    return p.min.add(p.max).scale(0.5);
}

fn module(name: []const u8, style: u8, face: u2, lo: Vec3, hi: Vec3, o: Options) void {
    var buf: [64]u8 = undefined;
    const full = std.fmt.bufPrint(&buf, "wall_{s}_4x3{s}", .{ name, suffix[style % 16 % 3] }) catch return;

    plate(full, face, lo, hi, o);
}

fn plate(name: []const u8, face: u2, lo: Vec3, hi: Vec3, o: Options) void {
    const n = faceDir(face);
    const mid = lo.add(hi).scale(0.5);
    const wide = if (face == 0 or face == 2) hi.x - lo.x else hi.z - lo.z;
    const deep = if (face == 0 or face == 2) hi.z - lo.z else hi.x - lo.x;
    const at = vec(mid.x, lo.y, mid.z).add(n.scale(deep / 2 - 0.2));

    if (!o.front) {
        const cut = std.mem.indexOf(u8, name, "_4x3") orelse name.len;
        const kind = if (cut > 5) name[5..cut] else "plain";
        const ahead = at.add(n.scale(1.2)).add(vec(0, 1.5, 0));

        if (!indoors(ahead.x, ahead.z)) grit.bay(.{ .foot = at, .out = n, .yaw = yawOf(face), .w = wide, .step = hi.y - lo.y, .floor = if (lo.y < 1) 0 else 1, .top = false, .kind = kind, .hidden = false, .airy = !covered(ahead) and !roofed(ahead) });
    }

    put(name, at, yawOf(face), .{ wide / 4, (hi.y - lo.y) / 3.2, 1 }, o);
}

fn behindSign(at: Vec3, face: u2, y: f32) bool {
    const out = faceDir(face);
    const side = turned(vec(1, 0, 0), yawOf(face));

    for (signs) |s| {
        if (s.size == 0 or s.face != face) continue;

        const d = vec(s.x, 0, s.z).sub(vec(at.x, 0, at.z));

        if (@abs(d.dot(out)) < 1.2 and @abs(d.dot(side)) < 1.9 + s.size * 0.8 and s.y < y + 3.4 and s.y + s.size * 1.9 > y - 0.5) return true;
    }

    for (neon.parts()) |q| {
        if (q.skin != .blade or q.face != face) continue;

        const d = centreOf(q).sub(at);

        if (@abs(d.dot(out)) < 3.4 and @abs(d.dot(side)) < 2.6 and q.min.y < y + 3.4 and q.max.y > y - 0.5) return true;
    }

    for (corners) |c| {
        const d = vec(c.x, 0, c.z).sub(vec(at.x, 0, at.z));

        if (d.length() < 4.6 and c.y < y + 3.4 and c.y + 8 > y - 0.5) return true;
    }

    return pictured(at, face, y);
}

const Picture = struct { name: []const u8, x: f32, y: f32, z: f32, face: u2, w: f32, h: f32 };
const pictures = [_]Picture{
    .{ .name = "wall_pic_sun", .x = -22.75, .y = 4.8, .z = -46, .face = 0, .w = 8, .h = 9.6 },
    .{ .name = "wall_pic_wave", .x = 52, .y = 4.8, .z = 16.4, .face = 3, .w = 8, .h = 9.6 },
    .{ .name = "wall_pic_sun", .x = -52, .y = 4.8, .z = -22, .face = 1, .w = 8, .h = 9.6 },
    .{ .name = "wall_pic_wave", .x = 31, .y = 4.8, .z = -46, .face = 0, .w = 8, .h = 9.6 },
    .{ .name = "wall_pic_city", .x = 33.3, .y = 3.3, .z = 50, .face = 2, .w = 4, .h = 12.8 },
};
const Corner = struct { name: []const u8, x: f32, y: f32, z: f32, yaw: f32 };
const corners = [_]Corner{
    .{ .name = "sign_corner_pink", .x = -30, .y = 4.2, .z = -24, .yaw = 0 },
    .{ .name = "sign_corner_cyan", .x = 18, .y = 4.2, .z = -20, .yaw = 0 },
    .{ .name = "sign_corner_cyan", .x = 12, .y = 4.6, .z = 30, .yaw = pi },
};

fn pictured(at: Vec3, face: u2, y: f32) bool {
    const out = faceDir(face);
    const side = turned(vec(1, 0, 0), yawOf(face));

    for (pictures) |c| {
        const d = vec(c.x, 0, c.z).sub(vec(at.x, 0, at.z));

        if (c.face == face and @abs(d.dot(out)) < 1 and @abs(d.dot(side)) < c.w / 2 + 1.6 and c.y < y + 3 and c.y + c.h > y + 0.2) return true;
    }

    return false;
}

const quiet = [_][]const u8{ "shutter", "plain", "pipes", "vent", "window", "shutter", "door", "band", "window2", "pipes" };
const lively = [_][]const u8{ "shop", "diner", "shop", "shutter", "door", "diner", "shop", "band", "teal" };
const upper = [_][]const u8{ "window", "window2", "window3", "window4", "band", "teal", "balcony", "pipes", "window", "plain", "window3", "balcony", "vent", "window4", "window2" };

fn bayName(buf: []u8, kind: []const u8, style: u8) []const u8 {
    const tail = suffix[style];

    if (std.mem.eql(u8, kind, "plain") or std.mem.eql(u8, kind, "door")) return std.fmt.bufPrint(buf, "wall_4x3{s}", .{tail}) catch "";
    if (std.mem.eql(u8, kind, "balcony")) return std.fmt.bufPrint(buf, "balcony_4x3{s}", .{tail}) catch "";

    return std.fmt.bufPrint(buf, "wall_{s}_4x3{s}", .{ kind, tail }) catch "";
}

fn block(p: Part) void {
    const tall = p.max.y - p.min.y;
    const floors: usize = @intFromFloat(@max(1, @round(tall / 3.2)));
    const step = tall / @as(f32, @floatFromInt(floors));
    const shown = @min(floors, 5);
    const style: u8 = if (hash(p.min.x + p.max.x, 0, p.min.z + p.max.z, 91) < 0.24) 3 else p.style % 16 % 3;
    var buf: [64]u8 = undefined;
    var open_side: [4]bool = @splat(false);
    var podded: [4][8][6]bool = @splat(@splat(@splat(false)));

    for (0..4) |f| {
        const face: u2 = @intCast(f);
        const along_x = face == 0 or face == 2;
        const len = if (along_x) p.max.x - p.min.x else p.max.z - p.min.z;
        const n: usize = @intFromFloat(@max(1, @round(len / 4)));
        const w = len / @as(f32, @floatFromInt(n));
        const out = faceDir(face);

        for (0..n) |i| {
            const a = @as(f32, @floatFromInt(i)) * w;

            for (0..shown) |k| {
                const y = p.min.y + @as(f32, @floatFromInt(k)) * step;
                const lo = if (along_x) vec(p.min.x + a, y, if (face == 0) p.max.z - 0.4 else p.min.z) else vec(if (face == 1) p.max.x - 0.4 else p.min.x, y, p.min.z + a);
                const hi = if (along_x) vec(lo.x + w, y + step, lo.z + 0.4) else vec(lo.x + 0.4, y + step, lo.z + w);
                const mid = lo.add(hi).scale(0.5);
                const q = mid.add(out.scale(0.8));

                if (@max(@abs(q.x), @abs(q.z)) > 60 or covered(q)) continue;

                open_side[f] = true;

                const r = hash(mid.x, y, mid.z, 7);
                const list: []const []const u8 = if (k > 0) &upper else if (p.style >= 16) &lively else &quiet;
                var kind = list[@intFromFloat(r * @as(f32, @floatFromInt(list.len)))];

                if (std.mem.eql(u8, kind, "balcony") and (covered(mid.add(out.scale(1.8))) or roofed(mid.add(out.scale(1.2))) or roofed(vec(mid.x, y + 0.2, mid.z).add(out.scale(1))))) kind = "window2";
                const hidden = behindSign(mid, face, y);
                const airy = !covered(mid.add(out.scale(1.8))) and !roofed(mid.add(out.scale(1.2))) and !roofed(vec(mid.x, y + 0.2, mid.z).add(out.scale(1)));

                const bare = pictured(mid, face, y);

                if (bare or hidden and (std.mem.eql(u8, kind, "balcony") or std.mem.eql(u8, kind, "pipes"))) kind = if (bare) "plain" else "window2";

                if (i < 8 and k > 0 and !hidden and airy and !podded[f][i][k]) {
                    const tail = suffix[style];
                    const wall = vec(mid.x, y, mid.z).add(out.scale(0.2));
                    const roll = hash(mid.x, y, mid.z, 71);
                    const along = if (along_x) vec(w / 2, 0, 0) else vec(0, 0, w / 2);

                    if (roll < 0.16 and i + 1 < @min(n, 8) and k + 1 < shown and !podded[f][i + 1][k] and !podded[f][i][k + 1] and !behindSign(mid.add(along.scale(2)), face, y) and !behindSign(mid, face, y + step) and !covered(mid.add(along.scale(2)).add(out.scale(2)))) {
                        put(std.fmt.bufPrint(&buf, "pod_8{s}", .{tail}) catch "", wall.add(along), yawOf(face), .{ w / 4, step / 3.2, 1 }, .{});

                        for ([_][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 0, 1 }, .{ 1, 1 } }) |c| podded[f][i + c[0]][k + c[1]] = true;
                    } else if (roll > 0.70 and (i == 0 or !podded[f][i - 1][k])) {
                        put(std.fmt.bufPrint(&buf, "pod_4{s}", .{tail}) catch "", wall, yawOf(face), .{ w / 4, step / 3.2, 1 }, .{});
                        podded[f][i][k] = true;
                    }
                }

                if (i < 8 and k > 0 and podded[f][i][k]) {
                    plate(bayName(&buf, "plain", style), face, lo, hi, .{ .front = true });

                    continue;
                }

                plate(bayName(&buf, kind, style), face, lo, hi, .{ .front = true });
                if (!bare) grit.bay(.{ .foot = vec(mid.x, y, mid.z), .out = out, .yaw = yawOf(face), .w = w, .step = step, .floor = if (y < 1) 0 else @max(k, 1), .top = k + 1 == shown, .kind = kind, .hidden = hidden, .airy = airy });

                if (std.mem.eql(u8, kind, "door")) {
                    const foot = vec(mid.x, y, mid.z).add(out.scale(0.24));

                    put("door", foot, yawOf(face), .{ 1, 1, 1 }, .{});
                    put("door_lamp", foot.add(vec(0, 2.6, 0)), yawOf(face), .{ 1, 1, 1 }, .{});
                }

                if (k > 0 and k < 4 and (std.mem.eql(u8, kind, "plain") or std.mem.eql(u8, kind, "window3")) and hash(mid.x, y, mid.z, 11) < 0.6) {
                    const side = turned(vec((hash(mid.x, y, mid.z, 13) - 0.5) * 0.6, 0, 0), yawOf(face));

                    if (std.mem.eql(u8, kind, "plain") and !hidden) put(if (hash(mid.x, y, mid.z, 15) < 0.6) "cluster_3" else "ac_unit", vec(mid.x, if (hash(mid.x, y, mid.z, 15) < 0.6) y else y + 0.9, mid.z).add(out.scale(0.3)).add(side), yawOf(face), .{ 1, 1, 1 }, .{});
                }
            }
        }
    }

    for ([_][3]f32{ .{ p.min.x, p.min.z, 0 }, .{ p.max.x, p.min.z, 1 }, .{ p.min.x, p.max.z, 2 }, .{ p.max.x, p.max.z, 3 } }) |c| {
        const sx: f32 = if (c[2] == 0 or c[2] == 2) -1 else 1;
        const sz: f32 = if (c[2] < 2) -1 else 1;

        for (0..shown) |k| {
            const y = p.min.y + @as(f32, @floatFromInt(k)) * step;
            const q = vec(c[0] + sx * 0.5, y + 1.6, c[1] + sz * 0.5);

            if (@max(@abs(q.x), @abs(q.z)) > 60 or covered(q) or covered(q.sub(vec(sx, 0, 0))) or covered(q.sub(vec(0, 0, sz)))) continue;

            put("corner_post_3", vec(c[0] - sx * 0.2, y, c[1] - sz * 0.2), 0, .{ 1, step / 3.2, 1 }, .{});
        }
    }

    if (p.min.y > 0.5) quad(underQuad(p.min, p.max, p.min.y), vec(0, -1, 0), 1, .{ 0.62, 0.6, 0.62 }, 2, 2);

    if (tall < 3) return;

    const y = p.min.y + @as(f32, @floatFromInt(shown)) * step;

    quad(topQuad(p.min, p.max, y), vec(0, 1, 0), 19, .{ 0.5, 0.54, 0.62 }, 4, 4);

    if (p.style == 6 or tall < 6 and p.min.y < 1) return;

    for (0..4) |f| {
        if (!open_side[f]) continue;

        const face: u2 = @intCast(f);
        const along_x = face == 0 or face == 2;
        const len = if (along_x) p.max.x - p.min.x else p.max.z - p.min.z;
        const n: usize = @intFromFloat(@max(1, @round(len / 4)));
        const w = len / @as(f32, @floatFromInt(n));

        for (0..n) |i| {
            const a = (@as(f32, @floatFromInt(i)) + 0.5) * w;
            const at = if (along_x) vec(p.min.x + a, y, if (face == 0) p.max.z - 0.15 else p.min.z + 0.15) else vec(if (face == 1) p.max.x - 0.15 else p.min.x + 0.15, y, p.min.z + a);

            if (covered(at.add(faceDir(face).scale(0.6)).add(vec(0, 0.5, 0)))) continue;

            put(std.fmt.bufPrint(&buf, "roof_edge_4{s}", .{suffix[style]}) catch "", at, yawOf(face), .{ w / 4, 1, 1 }, .{});
        }
    }

    const mid = centreOf(p);
    const r = hash(mid.x, y, mid.z, 21);

    if (crown(p, y, floors)) return;

    if (p.max.x - p.min.x > 7 and p.max.z - p.min.z > 7) {
        put("roof_tank", vec(mid.x + 1.6, y, mid.z - 1.2), r * 6, .{ 1.2, 1.2, 1.2 }, .{});
        put("vent_box", vec(mid.x - 2, y, mid.z + 1.5), 0, .{ 1.3, 1.3, 1.3 }, .{});
    }

    if (r < 0.6) put("roof_antenna", vec(mid.x - 1.4, y, mid.z - 1.8), r * 9, .{ 1.2, 1.2, 1.2 }, .{});
}

const Crown = struct { name: []const u8, x: f32, z: f32, y: f32, yaw: f32, s: f32 = 1 };
const crowns = [_]Crown{
    .{ .name = "stack_green", .x = -37, .z = -30.6, .y = 12.8, .yaw = 0 },
    .{ .name = "stack_plum", .x = 12, .z = -27.6, .y = 12.8, .yaw = 0 },
    .{ .name = "stack_ink", .x = 42, .z = -27.8, .y = 16, .yaw = 0, .s = 0.9 },
    .{ .name = "stack_plum", .x = -20, .z = 39.4, .y = 16, .yaw = pi },
    .{ .name = "stack_ink", .x = -40, .z = 32.4, .y = 12.8, .yaw = hp, .s = 0.9 },
    .{ .name = "stack_green", .x = 16, .z = 36.8, .y = 16, .yaw = pi, .s = 0.92 },
};

fn crown(p: Part, y: f32, floors: usize) bool {
    const mid = centreOf(p);

    for (crowns) |c| {
        if (@abs(c.x - mid.x) < 1 and @abs(c.z - mid.z) < 4 and @abs(c.y - y) < 0.2) {
            put(c.name, vec(c.x, y, c.z), c.yaw, .{ c.s, 1, c.s }, .{});

            return true;
        }
    }

    const side: u2 = if (p.max.z < -43) 0 else if (p.min.z > 47) 2 else if (p.max.x < -49) 1 else if (p.min.x > 49) 3 else return false;
    const r = hash(mid.x, 0, mid.z, 81);

    if (floors <= 5 and r < 0.35) return false;

    const long = side == 0 or side == 2;
    const len = if (long) p.max.x - p.min.x else p.max.z - p.min.z;
    const pick: usize = if (len < 9) 0 else if (len < 11) 1 else if (r < 0.62) 2 else 3;
    const name = ([_][]const u8{ "stack_green", "stack_plum", "stack_ink", "stack_ox" })[pick];
    const room = ([_]f32{ 10, 12, 14, 14 })[pick];
    const front = if (side == 0) p.max.z else if (side == 1) p.max.x else if (side == 2) p.min.z else p.min.x;
    const back: f32 = if (floors <= 5) 7.4 else 5.8;
    const at = if (long) vec(mid.x, y, front - faceDir(side).z * back) else vec(front - faceDir(side).x * back, y, mid.z);
    const k = std.math.clamp(len / room, 0.8, 1.15);

    put(name, at, yawOf(side), .{ k, 0.85 + 0.4 * hash(mid.x, 0, mid.z, 83), 1 }, .{});

    return true;
}

fn slabTop(style: u8) struct { layer: u8, tint: [3]f32, repeat: f32 } {
    return switch (style) {
        0 => .{ .layer = 13, .tint = .{ 0.56, 0.56, 0.62 }, .repeat = 4 },
        1 => .{ .layer = 19, .tint = .{ 0.62, 0.66, 0.74 }, .repeat = 4 },
        else => .{ .layer = 6, .tint = .{ 0.62, 0.64, 0.74 }, .repeat = 4 },
    };
}

fn slab(p: Part) void {
    const look = slabTop(p.style);

    quad(topQuad(p.min, p.max, p.max.y), vec(0, 1, 0), look.layer, look.tint, look.repeat, 2);

    if (p.min.y > 0.1) quad(underQuad(p.min, p.max, p.min.y), vec(0, -1, 0), if (p.style < 2) 1 else 10, .{ 0.56, 0.56, 0.62 }, 2, 2);

    for (0..4) |f| {
        const face: u2 = @intCast(f);
        const n = faceDir(face);
        const s = sideQuad(face, p.min, p.max);
        const q = s[0].add(s[2]).scale(0.5).add(n.scale(0.3));

        if (covered(q) or roofed(q)) continue;

        quad(s, n, if (p.style == 3) 8 else 0, if (p.style == 3) steel else trim, 2, 4);
    }
}

fn run(name: []const u8, native: f32, p: Part, along_x: bool, extra_yaw: f32, sy: f32, sz: f32, y: f32) void {
    const len = if (along_x) p.max.x - p.min.x else p.max.z - p.min.z;
    const n: usize = @intFromFloat(@max(1, @round(len / native)));
    const w = len / @as(f32, @floatFromInt(n));
    const mid = centreOf(p);

    for (0..n) |i| {
        const a = (@as(f32, @floatFromInt(i)) + 0.5) * w;
        const at = if (along_x) vec(p.min.x + a, y, mid.z) else vec(mid.x, y, p.min.z + a);

        put(name, at, (if (along_x) @as(f32, 0) else hp) + extra_yaw, .{ w / native, sy, sz }, .{});
    }
}

fn core(foot: Vec3, yaw: f32, tall: f32) void {
    for ([_][4]f32{ .{ 0.3, 2.9, 0.75, 0.22 }, .{ 0.85, 2.35, 0.2, 0.2 } }) |c| {
        for ([_]f32{ -1, 1 }) |s| {
            const x = s * c[3];
            const n = turned(vec(s, 0, 0), yaw);

            quad(.{
                foot.add(turned(vec(x, c[2], c[0]), yaw)),
                foot.add(turned(vec(x, c[2], c[1]), yaw)),
                foot.add(turned(vec(x, tall - c[2], c[1]), yaw)),
                foot.add(turned(vec(x, tall - c[2], c[0]), yaw)),
            }, n, 0, .{ 0.10, 0.10, 0.15 }, 2, 2);
        }

        for ([_]f32{ c[0], c[1] }) |z| {
            quad(.{
                foot.add(turned(vec(-c[3], c[2], z), yaw)),
                foot.add(turned(vec(c[3], c[2], z), yaw)),
                foot.add(turned(vec(c[3], tall - c[2], z), yaw)),
                foot.add(turned(vec(-c[3], tall - c[2], z), yaw)),
            }, turned(vec(0, 0, if (z == c[0]) -1 else 1), yaw), 0, .{ 0.10, 0.10, 0.15 }, 2, 2);
        }
    }
}

fn dress(p: Part) void {
    const size = p.max.sub(p.min);
    const mid = centreOf(p);
    const foot = vec(mid.x, p.min.y, mid.z);
    const along_x = size.x >= size.z;
    const yaw = yawOf(p.face);

    switch (p.skin) {
        .block => block(p),
        .plain => {
            var buf: [64]u8 = undefined;

            plate(std.fmt.bufPrint(&buf, "wall_4x3{s}", .{suffix[p.style % 3]}) catch return, p.face, p.min, p.max, .{});
        },
        .shop => module("shop", p.style, p.face, p.min, p.max, .{}),
        .diner => module("diner", p.style, p.face, p.min, p.max, .{}),
        .door => {
            var buf: [64]u8 = undefined;
            const gate = std.fmt.bufPrint(&buf, "wall_gate_4x3{s}", .{suffix[p.style % 3]}) catch return;

            if (kit.get(gate) != null) plate(gate, p.face, p.min, p.max, .{}) else module("door", p.style, p.face, p.min, p.max, .{});
        },
        .shutter => module("shutter", p.style, p.face, p.min, p.max, .{}),
        .grille => module("vent", p.style, p.face, p.min, p.max, .{}),
        .pipes => module("pipes", p.style, p.face, p.min, p.max, .{}),
        .band => module("band", p.style, p.face, p.min, p.max, .{}),
        .teal => module("teal", p.style, p.face, p.min, p.max, .{}),
        .window1 => module("window", p.style, p.face, p.min, p.max, .{}),
        .window2 => module("window2", p.style, p.face, p.min, p.max, .{}),
        .window3 => module("window3", p.style, p.face, p.min, p.max, .{}),
        .window4 => module("window4", p.style, p.face, p.min, p.max, .{}),
        .slab => slab(p),
        .quay => {
            quad(topQuad(p.min, p.max, p.max.y), vec(0, 1, 0), 8, .{ 0.66, 0.68, 0.78 }, 2, 2);

            if (p.style == 1) {
                for (0..4) |f| quad(sideQuad(@intCast(f), p.min, p.max), faceDir(@intCast(f)), 8, .{ 0.5, 0.56, 0.62 }, 2, 2);

                return;
            }

            const n = faceDir(p.face);
            const line = p.face == 0 or p.face == 2;
            const len = if (line) size.x else size.z;
            const count: usize = @intFromFloat(@round(len / 4));
            const w = len / @as(f32, @floatFromInt(count));
            const wall = if (line) (if (p.face == 0) p.max.z else p.min.z) else (if (p.face == 1) p.max.x else p.min.x);

            for (0..count) |i| {
                const a = (@as(f32, @floatFromInt(i)) + 0.5) * w;
                const at = (if (line) vec(p.min.x + a, neon.deep, wall) else vec(wall, neon.deep, p.min.z + a)).sub(n.scale(0.2));

                put("quay_4", at, yaw, .{ w / 4, -neon.deep / 2, 1 }, .{});
            }

            for ([_]f32{ 0, 1 }) |end| {
                const at = (if (line) vec(if (end == 0) p.min.x + 0.1 else p.max.x - 0.1, neon.deep, wall) else vec(wall, neon.deep, if (end == 0) p.min.z + 0.1 else p.max.z - 0.1)).sub(n.scale(0.15));

                put("quay_corner_out", at, 0, .{ 1, -neon.deep / 2, 1 }, .{});
            }
        },
        .bridge => run("bridge_deck_4", 4, p, along_x, 0, size.y / 0.4, (if (along_x) size.z else size.x) / 5, p.min.y),
        .cover => run("bridge_cover_4", 4, p, true, 0, 1, size.z / 5, p.min.y),
        .road => {
            if (p.rise) |r| {
                const turn: f32 = switch (r) {
                    .pos_x => 0,
                    .neg_x => pi,
                    .pos_z => -hp,
                    .neg_z => hp,
                };
                const x = r == .pos_x or r == .neg_x;

                put("road_ramp_8", foot, turn, .{ (if (x) size.x else size.z) / 8, size.y / 2.8, (if (x) size.z else size.x) / 7 }, .{});

                return;
            }

            run("road_deck_8", 8, p, false, 0, size.y / 0.8, 1, p.min.y);
        },
        .stair => {
            const r = p.rise orelse return;
            const turn: f32 = switch (r) {
                .neg_z => 0,
                .pos_z => pi,
                .pos_x => -hp,
                .neg_x => hp,
            };
            const x = r == .pos_x or r == .neg_x;

            put("stairs_3", foot, turn, .{ (if (x) size.z else size.x) / 3, size.y / 3.2, (if (x) size.x else size.z) / 6.4 }, .{});
        },
        .rail => {
            const len = if (p.style == 0) size.x else size.z;

            if (len < 3) run("rail_2", 2, p, p.style == 0, 0, 1, 1, p.min.y) else run("rail_4", 4, p, p.style == 0, 0, 1, 1, p.min.y);
        },
        .post => if (p.style == 2) put("pillar_5", foot, 0, .{ size.x / 1.2, size.y / 4.8, size.z / 1.2 }, .{}) else put("corner_post_3", foot, 0, .{ size.x / 0.6, size.y / 3.2, size.z / 0.6 }, .{}),
        .edge => {
            const line = p.face == 0 or p.face == 2;
            const len = if (line) size.x else size.z;
            const n: usize = @intFromFloat(@max(1, @round(len / 4)));
            const w = len / @as(f32, @floatFromInt(n));

            for (0..n) |i| {
                const a = (@as(f32, @floatFromInt(i)) + 0.5) * w;

                put("roof_edge_4", if (line) vec(p.min.x + a, p.min.y, mid.z) else vec(mid.x, p.min.y, p.min.z + a), yaw, .{ w / 4, 1, 1 }, .{});
            }
        },
        .crate => if (p.style == 0) put("crate_a", foot, 0, .{ size.x / 1.2, size.y / 1.2, size.z / 1.2 }, .{}) else put("crate_b", foot, if (along_x) 0 else hp, if (along_x) .{ size.x / 1.6, size.y, size.z } else .{ size.z / 1.6, size.y, size.x }, .{}),
        .container => put(([_][]const u8{ "container", "container_teal", "container_slate" })[@intFromFloat(hash(mid.x, 0, mid.z, 31) * 3)], foot, if (along_x) (if (p.style == 0) @as(f32, 0) else pi) else hp, .{ 1, size.y / 2.6, 1 }, .{ .tint = if (p.style == 0) 1 else 0.86 }),
        .pipe => {
            for ([_]f32{ 0, pi }) |turn| put("pipe_run_4", foot, turn, .{ size.x / 4, size.y / 0.9, size.z / 2 / 0.39 }, .{});
        },
        .stall => put("stall", foot.sub(turned(vec(0, 0, 0.225), yaw)), yaw, .{ 1, 1, 1 }, .{}),
        .kiosk => put("kiosk", foot, yaw, .{ if (p.face == 0) size.x / 3 else size.z / 3, 1, 1 }, .{}),
        .vending => put("vending", foot, yaw, .{ 1, 1, 1 }, .{}),
        .bench => put("bench", foot, yaw, .{ 1, 1, 1 }, .{}),
        .planter => put("planter", foot, yaw + (if (p.style == 0) @as(f32, 0) else pi), .{ 1, 1, 1 }, .{ .lit = false }),
        .vent => put("vent_box", foot, 0, .{ size.x / 1.4, size.y / 1.1, size.z / 1.4 }, .{}),
        .barrier => put("street_barrier", foot, if (along_x) 0 else hp, .{ 1, 1, 1 }, .{}),
        .tunnel => {
            const n = faceDir(p.face);
            const s = sideQuad(p.face, p.min, p.max);

            if (kit.get("grate_12x5") != null) {
                put("grate_12x5", vec(if (p.face == 1) p.max.x else p.min.x, neon.deep, if (p.face == 1) 9 else -9).sub(n.scale(0.2)), yaw, .{ 1, 1, 1 }, .{});

                return;
            }

            quad(s, n, 5, trim, 2, 2);
        },
        .lamp => put("street_lamp", foot, yaw, .{ 1, 1, 1 }, .{ .tone = if (hash(mid.x, 0, mid.z, 61) < 0.7) .warm else .white, .power = 0.42 }),
        .mast => put("tram_mast", foot, 0, .{ 1, 1, 1 }, .{}),
        .bollard => put("bollard", foot, 0, .{ 1, 1, 1 }, .{}),
        .bin => put("bin", foot, yaw, .{ 1, 1, 1 }, .{}),
        .blade => {
            const n = faceDir(p.face);
            const at = vec(if (p.face == 1) p.min.x else if (p.face == 3) p.max.x else mid.x, p.min.y, if (p.face == 0) p.min.z else if (p.face == 2) p.max.z else mid.z);

            if ((mid.x > 0 and mid.z > 40) or (mid.x < -30 and mid.z < 12) or (mid.x > 24 and mid.z < -8)) {
                put("blade_n", at, yaw, .{ 1, (p.max.y - p.min.y) / 9.4, 1 }, .{});

                return;
            }

            core(at.add(n.scale(0.1)), yaw, p.max.y - p.min.y);
            put(([_][]const u8{ "sign_tall_cyan", "sign_tall_pink", "sign_tall_red", "sign_tall_yellow" })[p.style], at.add(n.scale(0.1)), yaw, .{ 1, 1, 1 }, .{ .power = 2.8 });
        },
        .board => put(([_][]const u8{ "sign_roof_cyan", "sign_roof_pink", "sign_roof_yellow" })[p.style], foot, yaw, .{ 1, 1, 1 }, .{ .power = 2.8 }),
        .shelf => put("shelf_3", foot, yaw, .{ 1, 1, 1 }, .{}),
        .counter => put("counter_3", foot, yaw, .{ 1, 1, 1 }, .{}),
        .table => put("table_stools", foot, hash(mid.x, 0, mid.z, 5) * 6, .{ 1, 1, 1 }, .{}),
        .tube => put("ceiling_lamp", vec(mid.x, p.max.y, mid.z), 0, .{ 1, 1, 1 }, .{ .tone = if (hash(mid.x, 0, mid.z, 9) < 0.6) .yellow else zone(mid.x, mid.z, 0.2) }),
        .head => put("tower_head", vec(-18.6, neon.roof, -12.2), 0, .{ 1, 1, 1 }, .{}),
    }
}

const Zone = struct { x0: f32, z0: f32, x1: f32, z1: f32 };
const lanes = [_]Zone{
    .{ .x0 = -48, .z0 = -42, .x1 = 50, .z1 = -36 },
    .{ .x0 = -48, .z0 = 43, .x1 = 48, .z1 = 48 },
    .{ .x0 = -51, .z0 = 16, .x1 = -46, .z1 = 48 },
    .{ .x0 = 32, .z0 = 0, .x1 = 52, .z1 = 48 },
    .{ .x0 = 20, .z0 = 2, .x1 = 24, .z1 = 48 },
    .{ .x0 = 24, .z0 = -44, .x1 = 31, .z1 = -32 },
    .{ .x0 = 19, .z0 = -36, .x1 = 24, .z1 = -16 },
    .{ .x0 = 31, .z0 = -36, .x1 = 36, .z1 = -16 },
};

fn indoors(x: f32, z: f32) bool {
    const rooms = [_]Zone{ .{ .x0 = -24, .z0 = -20, .x1 = -8, .z1 = -4 }, .{ .x0 = 6, .z0 = -32, .x1 = 18, .z1 = -20 }, .{ .x0 = -46, .z0 = 24, .x1 = -34, .z1 = 40 } };

    for (rooms) |r| if (x > r.x0 and x < r.x1 and z > r.z0 and z < r.z1) return true;

    return false;
}

fn paved(x: f32, z: f32) bool {
    for (lanes) |r| if (x > r.x0 and x < r.x1 and z > r.z0 and z < r.z1) return true;

    return false;
}

fn tile(x: f32, z: f32, w: f32, d: f32, y: f32, layer: u8, tint: [3]f32, repeat: f32) void {
    quad(topQuad(vec(x, y, z), vec(x + w, y, z + d), y), vec(0, 1, 0), layer, tint, repeat, 2);
    quads.items[quads.items.len - 1].ground = true;
}

fn shaded(tint: [3]f32, k: f32) [3]f32 {
    return .{ tint[0] * k, tint[1] * k, tint[2] * k };
}

pub fn free(x: f32, z: f32, w: f32, d: f32) bool {
    for ([_][2]f32{ .{ 0.05, 0.05 }, .{ 0.95, 0.05 }, .{ 0.05, 0.95 }, .{ 0.95, 0.95 }, .{ 0.5, 0.5 } }) |k| {
        const p = vec(x + w * k[0], 0, z + d * k[1]);

        if (neon.canalDepth(p.x, p.z) > -0.05 or @max(@abs(p.x), @abs(p.z)) > 52) return false;

        for (neon.parts()) |q| {
            if (q.min.y > 0.5 or q.max.y < 0.1) continue;

            if (p.x > q.min.x - 0.05 and p.x < q.max.x + 0.05 and p.z > q.min.z - 0.05 and p.z < q.max.z + 0.05) return false;
        }
    }

    return true;
}

const chalk = [3]f32{ 0.70, 0.72, 0.76 };
const amber = [3]f32{ 0.80, 0.54, 0.14 };
const iron = [3]f32{ 0.34, 0.36, 0.42 };

fn mark(x: f32, z: f32, w: f32, d: f32, y: f32, tint: [3]f32) void {
    if (y > 1 or free(x, z, w, d)) tile(x, z, w, d, y + 0.018, 15, tint, 2);
}

fn drain(x: f32, z: f32, along_x: bool, y: f32) void {
    const w: f32 = if (along_x) 1.2 else 0.5;
    const d: f32 = if (along_x) 0.5 else 1.2;

    if (y < 1 and !free(x, z, w, d)) return;

    tile(x - 0.06, z - 0.06, w + 0.12, d + 0.12, y + 0.012, 10, shaded(iron, 0.8), 2);
    tile(x, z, w, d, y + 0.02, 5, iron, 1.2);
}

fn markings() void {
    var x: f32 = -46;

    while (x < 48) : (x += 4) {
        if (x < -28 or x > -23) mark(x, -39.07, 2, 0.14, 0, chalk);
        if (x < -26 or x > -21) mark(x, 45.43, 2, 0.14, 0, chalk);
        mark(x, -41.75, 3.9, 0.1, 0, amber);
        mark(x, 43.15, 3.9, 0.1, 0, amber);
    }

    var z: f32 = -22;

    while (z < 34) : (z += 4) mark(27.43, z, 0.14, 2, neon.up, chalk);

    z = -24;

    while (z < 34) : (z += 4) {
        mark(24.45, z, 0.1, 3.9, neon.up, amber);
        mark(30.45, z, 0.1, 3.9, neon.up, amber);
    }

    z = 18;

    while (z < 44) : (z += 4) mark(-48.57, z, 0.14, 2, 0, chalk);

    for (0..6) |i| {
        const k: f32 = @floatFromInt(i);

        mark(-26, -41.4 + k * 0.92, 3, 0.48, 0, chalk);
        if (i < 5) mark(-24, 43.4 + k * 0.92, 3, 0.48, 0, chalk);
        if (i < 5) mark(-51 + k * 0.95, 20.2, 0.48, 3, 0, chalk);
    }

    for (0..5) |i| {
        const k: f32 = @floatFromInt(i);

        mark(44.6, 26.5 + k * 2.9, 5, 0.12, 0, chalk);
        mark(33 + k * 3, 17.4, 0.12, 4.4, 0, amber);
    }

    x = -44;

    while (x < 50) : (x += 11) {
        drain(x, -36.5, true, 0);
        drain(x + 4, 42.4, true, 0);
        drain(x + 2, 1.4, true, 0);
        drain(x + 6, 16.1, true, 0);
        drain(x + 3, -16.7, true, 0);
    }

    z = -20;

    while (z < 34) : (z += 9) {
        drain(24.7, z, false, neon.up);
        drain(29.8, z + 4, false, neon.up);
        drain(32.2, z + 6, false, 0);
        drain(23.4, z + 3, false, 0);
    }

    for ([_][2]f32{ .{ -31, -39 }, .{ 7.5, -38 }, .{ -41, -3.4 }, .{ -18, 24.6 }, .{ 36.4, 26 }, .{ -48.4, 27 }, .{ 13, 46.4 }, .{ 2.6, 21 } }) |p| put("hatch", vec(p[0], 0.004, p[1]), 0, .{ 1, 0.6, 1 }, .{});
}

fn ground() void {
    var z: f32 = -52;

    while (z < 52) : (z += 2) {
        var x: f32 = -52;

        while (x < 52) : (x += 2) {
            const depth = neon.canalDepth(x + 1, z + 1);

            if (depth > 0) {
                tile(x, z, 2, 2, neon.deep, 8, .{ 0.42, 0.52, 0.56 }, 2);

                continue;
            }

            if (depth > -2) continue;

            if (covered(vec(x + 0.1, 1, z + 0.1)) and covered(vec(x + 1.9, 1, z + 0.1)) and covered(vec(x + 0.1, 1, z + 1.9)) and covered(vec(x + 1.9, 1, z + 1.9)) and covered(vec(x + 1, 1, z + 1))) continue;

            const gx: i32 = @intFromFloat(@round(x / 2));
            const gz: i32 = @intFromFloat(@round(z / 2));
            const wander = 0.90 + 0.18 * hash(x, 0, z, 41);

            if (indoors(x + 1, z + 1)) {
                tile(x, z, 2, 2, 0, 13, .{ 0.56, 0.54, 0.56 }, 4);
            } else if (paved(x + 1, z + 1)) {
                tile(x, z, 2, 2, 0, 7, .{ 0.42, 0.44, 0.52 }, 4);
            } else if (depth > -4) {
                tile(x, z, 2, 2, 0, 8, shaded(.{ 0.34, 0.35, 0.45 }, wander), 2);
            } else if (@mod(gx, 5) == 0 or @mod(gz, 5) == 0) {
                tile(x, z, 2, 2, 0, 8, shaded(.{ 0.29, 0.28, 0.38 }, wander), 2);
            } else {
                const patched = hash(x, 0, z, 43) < 0.07;

                tile(x, z, 2, 2, 0, 6, if (patched) .{ 0.31, 0.31, 0.41 } else shaded(.{ 0.40, 0.38, 0.50 }, wander), 4);
            }
        }
    }

    markings();
}

const Sign = struct { name: []const u8, x: f32, y: f32, z: f32, face: u2, size: f32 };
const signs = [_]Sign{
    .{ .name = "sign_bowl", .x = -20, .y = 6.6, .z = 32, .face = 2, .size = 3 },
    .{ .name = "sign_cup", .x = -1, .y = 6.2, .z = 32, .face = 2, .size = 2.6 },
    .{ .name = "sign_umbrella", .x = -40.8, .y = 4.2, .z = 24, .face = 2, .size = 1.5 },
    .{ .name = "neon_bars", .x = -37.4, .y = 5, .z = -24, .face = 0, .size = 2.05 },
    .{ .name = "neon_wave", .x = -24, .y = 3.4, .z = -12, .face = 3, .size = 1.6 },
    .{ .name = "sign_coil", .x = 6, .y = 5, .z = -26, .face = 3, .size = 1.5 },
    .{ .name = "sign_bars", .x = 18, .y = 5, .z = -26, .face = 1, .size = 1.8 },
    .{ .name = "sign_dots", .x = 36, .y = 5.2, .z = -26, .face = 3, .size = 2.3 },
    .{ .name = "sign_ring", .x = 43.6, .y = 5.6, .z = -20, .face = 0, .size = 1.9 },
    .{ .name = "neon_arrow", .x = 50, .y = 5.4, .z = 36.4, .face = 3, .size = 1.8 },
    .{ .name = "sign_cup", .x = -37.4, .y = 4.2, .z = -44, .face = 0, .size = 1.9 },
    .{ .name = "neon_cup", .x = 3, .y = 4.6, .z = -44, .face = 0, .size = 2.3 },
    .{ .name = "neon_drop", .x = -50, .y = 5, .z = 20.4, .face = 1, .size = 2.1 },
    .{ .name = "neon_ring", .x = -50, .y = 5.4, .z = -4, .face = 1, .size = 2.5 },
    .{ .name = "sign_wave", .x = -26, .y = 6, .z = 37, .face = 3, .size = 1.6 },
    .{ .name = "sign_bowl", .x = 12, .y = 4.6, .z = 36, .face = 3, .size = 1.5 },
    .{ .name = "sign_gear", .x = -34, .y = 5, .z = 36, .face = 1, .size = 2.05 },
    .{ .name = "sign_umbrella", .x = -32, .y = 4.6, .z = -34, .face = 2, .size = 3 },
    .{ .name = "sign_bars", .x = -12, .y = 3.4, .z = -36, .face = 2, .size = 2.6 },
};

const Far = struct { name: []const u8, x: f32, z: f32, yaw: f32, s: f32, t: f32 };
const far = [_]Far{
    .{ .name = "sky_a", .x = -78.6, .z = -80.2, .yaw = 4.712, .s = 1.07, .t = 1.01 },
    .{ .name = "sky_f", .x = -56.2, .z = -76.6, .yaw = 3.142, .s = 1.15, .t = 0.98 },
    .{ .name = "sky_e", .x = -31.3, .z = -76.7, .yaw = 3.142, .s = 1.14, .t = 0.9 },
    .{ .name = "sky_d", .x = -7.4, .z = -73.5, .yaw = 0, .s = 1.16, .t = 1.15 },
    .{ .name = "sky_c", .x = 19.6, .z = -79.5, .yaw = 3.142, .s = 1.02, .t = 0.85 },
    .{ .name = "sky_b", .x = 44.2, .z = -74.2, .yaw = 3.142, .s = 0.97, .t = 1.03 },
    .{ .name = "sky_b", .x = 66.2, .z = -77, .yaw = 1.571, .s = 1.01, .t = 1.16 },
    .{ .name = "sky_a", .x = 79.7, .z = -62.6, .yaw = 3.142, .s = 0.95, .t = 0.88 },
    .{ .name = "sky_f", .x = 78.2, .z = -43, .yaw = 1.571, .s = 1.05, .t = 1.04 },
    .{ .name = "sky_e", .x = 76.6, .z = -20.5, .yaw = 3.142, .s = 1.01, .t = 1.07 },
    .{ .name = "sky_d", .x = 74.5, .z = 5.6, .yaw = 3.142, .s = 1.08, .t = 0.86 },
    .{ .name = "sky_c", .x = 78.2, .z = 26.8, .yaw = 1.571, .s = 0.97, .t = 0.98 },
    .{ .name = "sky_c", .x = 77.8, .z = 52.8, .yaw = 1.571, .s = 1.04, .t = 1.1 },
    .{ .name = "sky_b", .x = 75.9, .z = 77.5, .yaw = 3.142, .s = 0.98, .t = 1.01 },
    .{ .name = "sky_a", .x = 51.7, .z = 79.1, .yaw = 1.571, .s = 0.98, .t = 1.1 },
    .{ .name = "sky_f", .x = 28.4, .z = 73.2, .yaw = 3.142, .s = 1.12, .t = 0.91 },
    .{ .name = "sky_e", .x = 8.7, .z = 78.9, .yaw = 3.142, .s = 0.95, .t = 0.93 },
    .{ .name = "sky_d", .x = -15, .z = 79.2, .yaw = 4.712, .s = 1.17, .t = 0.89 },
    .{ .name = "sky_d", .x = -40.4, .z = 73.6, .yaw = 1.571, .s = 1.17, .t = 1.03 },
    .{ .name = "sky_c", .x = -66.7, .z = 77.8, .yaw = 1.571, .s = 1.03, .t = 1.17 },
    .{ .name = "sky_b", .x = -79.7, .z = 62.5, .yaw = 3.142, .s = 1.2, .t = 1.06 },
    .{ .name = "sky_a", .x = -77.4, .z = 39.1, .yaw = 1.571, .s = 0.98, .t = 1.12 },
    .{ .name = "sky_f", .x = -75.6, .z = 18.5, .yaw = 1.571, .s = 1.1, .t = 0.98 },
    .{ .name = "sky_e", .x = -76.5, .z = -7.4, .yaw = 0, .s = 0.98, .t = 1.11 },
    .{ .name = "sky_e", .x = -75.4, .z = -30.3, .yaw = 1.571, .s = 1.07, .t = 0.89 },
    .{ .name = "sky_d", .x = -77.5, .z = -57, .yaw = 4.712, .s = 1.06, .t = 0.95 },
    .{ .name = "sky_c", .x = -87.1, .z = -106.3, .yaw = 1.571, .s = 1.1, .t = 1.09 },
    .{ .name = "sky_b", .x = -53.5, .z = -106.3, .yaw = 1.571, .s = 1.21, .t = 1.1 },
    .{ .name = "sky_a", .x = -18.4, .z = -100.9, .yaw = 3.142, .s = 1.26, .t = 1 },
    .{ .name = "sky_f", .x = 16.8, .z = -100.8, .yaw = 0, .s = 1.23, .t = 0.88 },
    .{ .name = "sky_e", .x = 50.3, .z = -101, .yaw = 1.571, .s = 1.19, .t = 0.94 },
    .{ .name = "sky_d", .x = 88.5, .z = -102.9, .yaw = 4.712, .s = 1.24, .t = 0.92 },
    .{ .name = "sky_d", .x = 105.1, .z = -88.5, .yaw = 4.712, .s = 1.37, .t = 0.95 },
    .{ .name = "sky_c", .x = 106.8, .z = -48.3, .yaw = 1.571, .s = 1.11, .t = 1.13 },
    .{ .name = "sky_b", .x = 101.8, .z = -13.6, .yaw = 0, .s = 1.34, .t = 0.92 },
    .{ .name = "sky_a", .x = 103.8, .z = 17.1, .yaw = 4.712, .s = 1.36, .t = 1.16 },
    .{ .name = "sky_f", .x = 101, .z = 55.4, .yaw = 0, .s = 1.27, .t = 1.16 },
    .{ .name = "sky_e", .x = 103.4, .z = 88.8, .yaw = 4.712, .s = 1.34, .t = 0.87 },
    .{ .name = "sky_e", .x = 88.9, .z = 101.6, .yaw = 3.142, .s = 1.33, .t = 0.98 },
    .{ .name = "sky_d", .x = 53.7, .z = 107.3, .yaw = 4.712, .s = 1.1, .t = 1.02 },
    .{ .name = "sky_c", .x = 17.9, .z = 103.9, .yaw = 3.142, .s = 1.27, .t = 0.86 },
    .{ .name = "sky_b", .x = -18.2, .z = 106.1, .yaw = 0, .s = 1.18, .t = 1 },
    .{ .name = "sky_a", .x = -54.6, .z = 107.7, .yaw = 4.712, .s = 1.2, .t = 1.17 },
    .{ .name = "sky_f", .x = -87.8, .z = 101.9, .yaw = 4.712, .s = 1.34, .t = 0.89 },
    .{ .name = "sky_f", .x = -106.5, .z = 90, .yaw = 3.142, .s = 1.24, .t = 1.06 },
    .{ .name = "sky_e", .x = -101.9, .z = 54.2, .yaw = 0, .s = 1.27, .t = 0.89 },
    .{ .name = "sky_d", .x = -103.2, .z = 20.8, .yaw = 4.712, .s = 1.21, .t = 1.05 },
    .{ .name = "sky_c", .x = -106, .z = -14.3, .yaw = 1.571, .s = 1.3, .t = 1.16 },
    .{ .name = "sky_b", .x = -101.8, .z = -53.9, .yaw = 0, .s = 1.3, .t = 0.92 },
    .{ .name = "sky_a", .x = -105.1, .z = -86.3, .yaw = 4.712, .s = 1.32, .t = 0.85 },
};

pub const steams = grit.steams;

pub const tram_y: f32 = 10.6;
pub const tram_z: f32 = 17.4;

pub fn clear() void {
    places.clearAndFree(gpa);
    quads.clearAndFree(gpa);
    lamps.clearAndFree(gpa);
}

pub fn all() void {
    for (neon.parts()) |p| dress(p);

    ground();

    for (signs) |s| {
        if (s.size == 0) continue;

        put(s.name, vec(s.x, s.y, s.z).add(faceDir(s.face).scale(0.24)), yawOf(s.face), .{ s.size, s.size, 1.6 }, .{ .power = 2.4 });
    }

    for (far) |s| {
        const quiet_one = hash(s.x, 0, s.z, 101) < 0.42;

        put(s.name, vec(s.x, -0.5, s.z), s.yaw, .{ s.s, s.s * s.t, s.s }, .{ .dim = if (quiet_one) 0.12 else 1 });
    }
    for (pictures) |c| put(c.name, vec(c.x, c.y, c.z).add(faceDir(c.face).scale(0.26)), yawOf(c.face), .{ 1, 1, 1 }, .{ .power = 2.4 });
    for (corners) |c| put(c.name, vec(c.x, c.y, c.z).add(turned(vec(0.24, 0, 0.24), c.yaw)), c.yaw, .{ 1, 1, 1 }, .{ .power = 2.8 });

    grit.street();
    put("skybridge_12", vec(-35, 20.4, -42.4), hp, .{ 1.3, 1, 1 }, .{});
    put("skybridge_12", vec(-19, 19.8, 47.6), hp, .{ 0.75, 1, 1 }, .{});

    var x: f32 = -56;

    while (x < 58) : (x += 8) put("tram_rail_8", vec(x, tram_y, tram_z), 0, .{ 1, 1, 1 }, .{ .lit = false });

    for ([_][5]f32{ .{ -48, 4.6, 16.4, 0, 3.6 }, .{ -8, 6, 26, hp, 0 }, .{ -28, 6.6, -30, 0, 0 }, .{ 33.5, 8, -28, 0, 0.7 } }) |c| {
        if (c[4] > 0) put("cables_8", vec(c[0], c[1], c[2]), c[3], .{ if (c[4] > 1) 1 else c[4], 1, 1 }, .{});
    }

    for ([_][2]f32{ .{ 38.8, 25 }, .{ 40, 24.8 }, .{ 23, 43 }, .{ -10.4, -39.6 }, .{ 43.6, -39.8 } }) |c| put("cone", vec(c[0], 0, c[1]), 0, .{ 1, 1, 1 }, .{});
}
