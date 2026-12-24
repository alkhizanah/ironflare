const std = @import("std");
const rl = @import("raylib");
const cfg = @import("dronecfg.zig");
const frame = @import("frame.zig");
const theme = @import("theme.zig");

pub const Faction = struct {
    name: [:0]const u8,
    motto: [:0]const u8,
    ink: rl.Color,
};

pub const all = [_]Faction{
    .{ .name = "QUILLON ARRAY", .motto = "Survey pilots of the high plateau", .ink = .{ .r = 242, .g = 178, .b = 62, .a = 255 } },
    .{ .name = "TESSARY DRIFT", .motto = "Couriers from the salt coast", .ink = .{ .r = 74, .g = 182, .b = 170, .a = 255 } },
    .{ .name = "MARROW RELAY", .motto = "Mast crews of the old signal line", .ink = .{ .r = 226, .g = 98, .b = 74, .a = 255 } },
};

pub fn index() usize {
    return @min(cfg.v.faction, all.len - 1);
}

pub fn mine() *const Faction {
    return &all[index()];
}

pub fn pick(i: usize) void {
    cfg.v.faction = @intCast(i % all.len);
    cfg.save();
}

pub fn step(dir: i32) void {
    pick(@intCast(@mod(@as(i32, @intCast(index())) + dir, @as(i32, all.len))));
}

fn chevron(cx: f32, y: f32, half: f32, drop: f32, thick: f32, ink: rl.Color) void {
    frame.shape(&.{ frame.at(cx - half, y + drop), frame.at(cx, y), frame.at(cx, y + thick), frame.at(cx - half, y + drop + thick) }, ink);
    frame.shape(&.{ frame.at(cx, y), frame.at(cx + half, y + drop), frame.at(cx + half, y + drop + thick), frame.at(cx, y + thick) }, ink);
}

fn arc(cx: f32, cy: f32, r: f32, thick: f32, from: f32, to: f32, ink: rl.Color) void {
    rl.DrawRing(.{ .x = cx, .y = cy }, r - thick, r, from, to, 40, ink);
}

fn slab(cx: f32, cy: f32, w: f32, h: f32, lean: f32, ink: rl.Color) void {
    frame.shape(&.{ frame.at(cx - w / 2, cy - h / 2 + lean), frame.at(cx + w / 2, cy - h / 2 - lean), frame.at(cx + w / 2, cy + h / 2 - lean), frame.at(cx - w / 2, cy + h / 2 + lean) }, ink);
}

fn facet(cx: f32, cy: f32, r: f32, from: f32, out: f32, ink: rl.Color) void {
    const mid = std.math.degreesToRadians(from + 60);
    const ox = cx + @cos(mid) * out;
    const oy = cy + @sin(mid) * out;
    var pts: [4]frame.Point = .{ frame.at(ox, oy), undefined, undefined, undefined };

    for (pts[1..], 0..) |*q, i| {
        const a = std.math.degreesToRadians(from + 60 * @as(f32, @floatFromInt(i)));

        q.* = frame.at(ox + @cos(a) * r, oy + @sin(a) * r);
    }

    frame.shape(&pts, ink);
}

pub fn insignia(i: usize, cx: f32, cy: f32, size: f32, a: f32) void {
    const f = &all[i % all.len];
    const ink = theme.fade(f.ink, a);
    const k = size / 100;

    switch (i % all.len) {
        0 => {
            chevron(cx, cy - 48 * k, 48 * k, 34 * k, 17 * k, ink);
            chevron(cx, cy - 20 * k, 48 * k, 34 * k, 17 * k, ink);
            frame.shape(&.{ frame.at(cx, cy + 14 * k), frame.at(cx + 17 * k, cy + 31 * k), frame.at(cx, cy + 48 * k), frame.at(cx - 17 * k, cy + 31 * k) }, ink);
        },
        1 => {
            facet(cx, cy, 42 * k, -30, 5 * k, ink);
            facet(cx, cy, 42 * k, 90, 5 * k, ink);
            facet(cx, cy, 42 * k, 210, 12 * k, ink);
        },
        else => {
            for (0..3) |j| {
                const at = 38 + 120 * @as(f32, @floatFromInt(j));

                arc(cx, cy, 50 * k, 11 * k, at, at + 92, ink);
            }

            slab(cx - 10 * k, cy - 7 * k, 15 * k, 38 * k, 5 * k, ink);
            slab(cx + 10 * k, cy + 7 * k, 15 * k, 38 * k, 5 * k, ink);
        },
    }
}

test "the saved faction always points at a real one" {
    const was = cfg.v.faction;
    defer cfg.v.faction = was;

    cfg.v.faction = 200;
    try std.testing.expect(index() < all.len);
}
