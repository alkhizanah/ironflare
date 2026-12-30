const std = @import("std");
const shared = @import("shared");
const kit = @import("kit.zig");
const dress = @import("dress.zig");

const Vec3 = shared.math.Vec3;

pub const most = 12;
const pool = 48;
const checks = 8;

const Source = struct { at: Vec3, normal: Vec3, hue: [3]f32, wide: f32, tall: f32, power: f32, size: f32, seen: f32 = 0, clear: bool = false };
const Pick = struct { index: u16, score: f32 };

pub const Rows = struct { at: [most][4]f32 = @splat(@splat(0)), out: [most][4]f32 = @splat(@splat(0)), hue: [most][4]f32 = @splat(@splat(0)) };

var sources: []Source = &.{};
var last: Vec3 = .{};
var turn: usize = 0;

pub fn keep() void {
    drop();

    const list = kit.gpa.alloc(Source, dress.lamps.items.len) catch return;

    for (list, dress.lamps.items) |*s, l| {
        const flat = @abs(l.normal.x) + @abs(l.normal.z) > 0.5;

        s.* = .{ .at = l.at, .normal = if (flat) l.normal else .{}, .hue = kit.hueOf(l.tone), .wide = @max(l.w, 0.12) / 2, .tall = @max(l.h, 0.1) / 2, .power = @min(l.power, 3), .size = l.power * @sqrt(@max(l.w, 0.12) * @max(l.h, 0.12)) };
    }

    sources = list;
}

pub fn drop() void {
    if (sources.len > 0) kit.gpa.free(sources);

    sources = &.{};
    last = .{};
    turn = 0;
}

fn open(eye: Vec3, s: *const Source) bool {
    const way = s.at.add(s.normal.scale(0.3)).sub(eye);
    const far = way.length();

    if (far < 1.5) return true;

    return shared.movement.raycast(shared.world.pieces, eye, way.scale(1 / far), far - 0.9) == null;
}

pub fn gather(eye: Vec3, ahead: [4]f32, dt: f32, strength: f32, room: usize) Rows {
    var best: [pool]Pick = undefined;
    var n: usize = 0;

    for (sources, 0..) |*s, i| {
        const d = s.at.sub(eye);
        const distance_sq = d.dot(d);

        if (distance_sq < 1 or distance_sq > 75 * 75 or s.at.y < 0.6 or ahead[0] * s.at.x + ahead[1] * s.at.y + ahead[2] * s.at.z + ahead[3] < -1) {
            s.seen = 0;

            continue;
        }

        const far = @sqrt(distance_sq);
        const face = if (s.normal.dot(s.normal) > 0.1) @sqrt(@max(-s.normal.dot(d) / far, 0)) else 0.6;
        const score = s.size * face / (6 + far);

        if (score < 0.002 or n == pool and score <= best[n - 1].score) continue;

        var k = if (n == pool) n - 1 else n;

        while (k > 0 and best[k - 1].score < score) : (k -= 1) best[k] = best[k - 1];

        best[k] = .{ .index = @intCast(i), .score = score };
        n = @min(n + 1, pool);
    }

    const jumped = last.sub(eye).dot(last.sub(eye)) > 9;

    last = eye;

    for (0..if (jumped) n else @min(checks, n)) |_| {
        turn = (turn + 1) % n;

        const s = &sources[best[turn].index];

        s.clear = open(eye, s);
        if (jumped) s.seen = if (s.clear) 1 else 0;
    }

    var rows: Rows = .{};
    var used: usize = 0;
    var cut: f32 = 0;

    for (best[0..n]) |b| {
        const s = &sources[b.index];

        s.seen = std.math.clamp(s.seen + (if (s.clear) dt else -dt) * 4, 0, 1);

        if (s.seen <= 0) continue;

        if (used == room) {
            cut = b.score;

            break;
        }

        rows.at[used] = .{ s.at.x, s.at.y, s.at.z, s.tall };
        rows.out[used] = .{ s.normal.x, s.normal.z, s.wide, if (s.normal.dot(s.normal) > 0.1) 0 else 1 };

        const k = strength * s.power * s.seen;

        rows.hue[used] = .{ s.hue[0] * k, s.hue[1] * k, s.hue[2] * k, b.score };
        used += 1;
    }

    for (rows.hue[0..used]) |*h| {
        const k = if (cut > 0) @min((h[3] / cut - 1) * 2, 1) else 1;

        h.* = .{ h[0] * k, h[1] * k, h[2] * k, k };
    }

    return rows;
}
