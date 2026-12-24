const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const settings = @import("settings.zig");

const terrain = shared.terrain;
const Map = terrain.Map;
const plan = shared.dronemission;

pub const Mission = plan.Mission;
pub const Goal = plan.Goal;
pub const per_map = plan.per_map;
pub const maps = plan.maps;
pub const lives = plan.lives;

pub var picked: usize = 0;
pub var fail_reason: [:0]const u8 = "";
pub var result: plan.Result = .{};
pub var record = false;
pub var best_wave: u16 = 0;

var best: [maps.len][per_map]u8 = @splat(@splat(0));
var loaded = false;
var path_buf: [512]u8 = undefined;

pub fn get(m: Map, i: usize) Mission {
    return plan.get(m, i);
}

pub fn current() Mission {
    return get(terrain.current, picked);
}

pub fn stars(m: Map, i: usize) u8 {
    load();

    return best[plan.mapIndex(m)][i % per_map];
}

pub fn cleared(m: Map, i: usize) bool {
    return stars(m, i) > 0;
}

fn file() ?[:0]const u8 {
    if (assets.mobile) return "/data/data/com.dronefire.game/files/drone.ini";

    return settings.configFile(&path_buf, "drone.ini");
}

fn load() void {
    if (loaded) return;

    loaded = true;

    const f = file() orelse return;

    if (!rl.FileExists(f.ptr)) return;

    const data = rl.LoadFileText(f.ptr);

    if (data == null) return;

    defer rl.UnloadFileText(data);

    const text: [*:0]const u8 = @ptrCast(data);
    var lines = std.mem.splitScalar(u8, std.mem.sliceTo(text, 0), '\n');

    while (lines.next()) |raw| {
        const line = std.mem.trim(u8, raw, " \r\t");
        var parts = std.mem.splitScalar(u8, line, '=');
        const key = parts.next() orelse continue;
        const value = parts.next() orelse continue;

        if (std.mem.eql(u8, key, "survival")) {
            best_wave = std.fmt.parseInt(u16, value, 10) catch 0;

            continue;
        }

        const map = std.meta.stringToEnum(Map, key) orelse continue;

        for (value, 0..) |ch, i| {
            if (i < per_map and ch >= '0' and ch <= '3') best[plan.mapIndex(map)][i] = ch - '0';
        }
    }
}

fn save() void {
    if (std.c.getenv("DF_TEST") != null) return;

    const f = file() orelse return;
    var buf: [512]u8 = undefined;
    var len: usize = 0;

    for (maps, 0..) |m, i| {
        const head = std.fmt.bufPrint(buf[len..], "{s}=", .{@tagName(m)}) catch return;

        len += head.len;

        for (best[i]) |d| {
            buf[len] = '0' + d;
            len += 1;
        }

        buf[len] = '\n';
        len += 1;
    }

    const tail = std.fmt.bufPrint(buf[len..], "survival={d}\n", .{best_wave}) catch return;

    len += tail.len;
    buf[len] = 0;
    _ = rl.SaveFileText(f.ptr, @ptrCast(buf[0..len :0].ptr));
}

pub fn finish(r: plan.Result) void {
    load();
    result = r;

    const slot = &best[plan.mapIndex(terrain.current)][picked % per_map];

    record = r.stars > slot.*;

    if (record) {
        slot.* = r.stars;
        save();
    }
}

pub fn survived(wave: u16) void {
    load();
    record = wave > best_wave;

    if (!record) return;

    best_wave = wave;
    save();
}

pub fn bestWave() u16 {
    load();

    return best_wave;
}
