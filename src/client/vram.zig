const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const settings = @import("settings.zig");
const skygl = @import("skygl.zig");

extern fn glGetError() callconv(.c) c_uint;
extern fn glGetString(name: c_uint) callconv(.c) ?[*:0]const u8;
extern fn glFinish() callconv(.c) void;
extern fn glGenTextures(n: c_int, ids: *c_uint) callconv(.c) void;
extern fn glDeleteTextures(n: c_int, ids: *const c_uint) callconv(.c) void;
extern fn glBindTexture(target: c_uint, id: c_uint) callconv(.c) void;
extern fn glTexImage2D(target: c_uint, level: c_int, internal: c_int, w: c_int, h: c_int, border: c_int, format: c_uint, kind: c_uint, data: ?*const anyopaque) callconv(.c) void;

const flat: c_uint = 0x0DE1;
const dedicated: c_uint = 0x9047;
const available: c_uint = 0x9049;
const most_dedicated = 1 << 20;
const spare = 16 << 10;
const block_side = 2048;
const block = block_side * block_side * 4 >> 10;
const room_side = 1024;
const room_block = room_side * room_side * 4;
pub const target_bytes = 19;

pub const settle_time = 1.5;

var dedicated_kb: ?c_int = null;
var held: [64]c_uint = @splat(0);
var room: [64]c_uint = @splat(0);
var holding = false;

fn read(name: c_uint) c_int {
    const value = skygl.getInt(name);

    for (0..8) |_| if (glGetError() == 0) break;

    return value;
}

fn radeon() bool {
    const vendor = glGetString(0x1F00) orelse return false;

    return std.mem.startsWith(u8, std.mem.span(vendor), "AMD");
}

pub fn wanted() bool {
    if (assets.mobile or settings.map_detail >= settings.max_map_detail) return false;
    if (dedicated_kb == null) dedicated_kb = if (radeon()) read(dedicated) else 0;

    return dedicated_kb.? > 0 and dedicated_kb.? <= most_dedicated;
}

pub fn left() c_int {
    return read(available);
}

pub fn placed(before: c_int, w: c_int, h: c_int, bytes: i64) bool {
    return before - read(available) > @divTrunc(@as(i64, w) * h * bytes, 2048);
}

fn blank(side: c_int) c_uint {
    var id: c_uint = 0;

    glGenTextures(1, &id);
    glBindTexture(flat, id);
    glTexImage2D(flat, 0, 0x8058, side, side, 0, 0x1908, 0x1401, null);
    glBindTexture(flat, 0);

    return id;
}

fn drop(list: []c_uint) void {
    for (list) |*id| {
        if (id.* == 0) continue;

        glDeleteTextures(1, id);
        id.* = 0;
    }
}

pub fn hold() void {
    if (holding or !wanted()) return;

    holding = true;

    for (&held) |*id| {
        if (read(available) < spare + block) break;

        id.* = blank(block_side);
    }
}

pub fn free() void {
    if (!holding) return;

    holding = false;
    drop(&held);
}

pub fn settle(seconds: f64) void {
    const until = rl.GetTime() + seconds;

    glFinish();

    while (true) {
        var poke = blank(64);

        glDeleteTextures(1, &poke);

        if (rl.GetTime() >= until) return;

        rl.WaitTime(0.05);
    }
}

pub fn openRoom() void {
    drop(&room);
}

pub fn fillRoom(w: c_int, h: c_int) void {
    drop(&room);

    if (!wanted()) return;

    const monitor = rl.GetCurrentMonitor();
    const full = @as(i64, rl.GetMonitorWidth(monitor)) * rl.GetMonitorHeight(monitor);
    const missing = @max(0, full - @as(i64, w) * h) * target_bytes;
    const blocks: usize = @intCast(@divTrunc(missing + room_block - 1, room_block));

    for (room[0..@min(blocks, room.len)]) |*id| {
        if (read(available) < spare) break;

        id.* = blank(room_side);
    }
}
