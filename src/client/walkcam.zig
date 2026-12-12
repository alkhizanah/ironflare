const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const game_mod = @import("game.zig");

const warm: u32 = 150;

var points: [16][5]f32 = undefined;
var count: usize = 0;
var frames: u32 = 0;
var frame: u32 = 0;
var parsed = false;
var found = false;

fn parse() void {
    parsed = true;

    const spec = std.mem.sliceTo(std.c.getenv("DF_WALK") orelse return, 0);
    var legs = std.mem.tokenizeScalar(u8, spec, ';');

    frames = std.fmt.parseInt(u32, legs.next() orelse return, 10) catch return;

    while (legs.next()) |leg| {
        if (count == points.len) break;

        var it = std.mem.tokenizeScalar(u8, leg, ',');

        for (&points[count]) |*v| v.* = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

        count += 1;
    }
}

pub fn active() bool {
    if (!parsed) parse();

    return count >= 2 and frames > 0;
}

pub fn place(game: *game_mod.Game) void {
    if (frame == 0 and !found) {
        found = true;
        find();
    }

    if (!active()) return;

    @import("gfx.zig").clock = @as(f32, @floatFromInt(frame)) / 60.0;

    const step = @min(frame -| warm, frames - 1);
    const t = @as(f32, @floatFromInt(step)) / @as(f32, @floatFromInt(frames - 1)) * @as(f32, @floatFromInt(count - 1));
    const i = @min(@as(usize, @intFromFloat(t)), count - 2);
    const f = t - @as(f32, @floatFromInt(i));
    var v: [5]f32 = undefined;

    for (&v, points[i], points[i + 1]) |*o, a, b| o.* = a + (b - a) * f;

    game.player.pos = .{ .x = v[0], .y = v[1] + @import("shared").terrain.height(v[0], v[2]), .z = v[2] };
    game.prev_pos = game.player.pos;
    game.player.vel = .{};
    game.yaw = v[3];
    game.pitch = v[4];
    game.bots_off = true;
}

pub fn shoot() void {
    if (!active()) return;

    frame += 1;

    if (frame <= warm) return;

    if (std.c.getenv("DF_WALKTRIS") != null) {
        var total: u64 = 0;

        for (@import("propart.zig").tri_count) |t| total += t;

        std.debug.print("walktris {d} {d}\n", .{ frame - warm - 1, total });

        if (frame - warm >= frames) std.c.exit(0);

        return;
    }

    const dir = std.mem.sliceTo(std.c.getenv("DF_WALKDIR") orelse "walk", 0);
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/f{d:0>4}.png", .{ dir, frame - warm - 1 }, 0) catch return;

    rlgl.rlDrawRenderBatchActive();
    rl.TakeScreenshot(path.ptr);

    if (frame - warm >= frames) std.c.exit(0);
}

pub fn find() void {
    const shared = @import("shared");
    const name = std.mem.sliceTo(std.c.getenv("DF_FIND") orelse return, 0);

    for (shared.world.placements) |pl| {
        const file = shared.props.info(pl.kind).file;

        if (std.mem.indexOf(u8, file, name) != null) std.debug.print("found {s} {d:.1} {d:.1} {d:.1} yaw {d:.2}\n", .{ file, pl.pos.x, pl.pos.y, pl.pos.z, pl.yaw });
    }
}

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;

pub fn lodSwitch() void {
    const propart = @import("propart.zig");

    propart.hysteresis = setting("DF_LODHYST", "debug.df.lodhyst") orelse propart.hysteresis;
    propart.near_ramp = setting("DF_LODRAMP", "debug.df.lodramp") orelse propart.near_ramp;
    propart.near_start = setting("DF_LODNEAR", "debug.df.lodnear") orelse propart.near_start;
    propart.shrink_band = setting("DF_LODSHRINK", "debug.df.lodshrink") orelse propart.shrink_band;
}

pub fn setting(env: [*:0]const u8, prop: [*:0]const u8) ?f32 {
    var buf: [92]u8 = @splat(0);

    if (@import("assets.zig").mobile) {
        if (__system_property_get(prop, &buf) <= 0) return null;

        return std.fmt.parseFloat(f32, std.mem.sliceTo(&buf, 0)) catch null;
    }

    const text = std.c.getenv(env) orelse return null;

    return std.fmt.parseFloat(f32, std.mem.sliceTo(text, 0)) catch null;
}
