const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const assets = @import("assets.zig");

const able = builtin.os.tag == .linux and !assets.mobile;
const timestamp: c_uint = 0x8E28;
const result: c_uint = 0x8866;
const available: c_uint = 0x8867;
const depth = 64;
const most = 24;
const window = 60;

pub const Part = enum(u8) { start, dynamic, statics, props, forest, world, cars, soldiers, backdrop, effects, held, final };

const part_n = @typeInfo(Part).@"enum".field_names.len;

extern fn glGenQueries(n: c_int, ids: [*]c_uint) void;
extern fn glQueryCounter(id: c_uint, target: c_uint) void;
extern fn glGetQueryObjectiv(id: c_uint, name: c_uint, out: *c_int) void;
extern fn glGetQueryObjectui64v(id: c_uint, name: c_uint, out: *u64) void;

const Frame = struct { ids: [most]c_uint = undefined, parts: [most]Part = undefined, at: [most]f64 = undefined, n: usize = 0 };

var frames: [depth]Frame = @splat(.{});
var now: usize = 0;
pub var hold = false;
var on: ?bool = null;
var gpu: [part_n]f64 = @splat(0);
var cpu: [part_n]f64 = @splat(0);
var peak: [part_n]f64 = @splat(0);
var count: f64 = 0;

var old: ?bool = null;

pub fn plain() bool {
    if (!able) return false;
    if (old == null) old = std.c.getenv("DF_OLDDRAW") != null;

    return old.?;
}

fn wanted() bool {
    if (!able) return false;
    if (on) |v| return v;

    on = std.c.getenv("DF_GPUPARTS") != null;

    if (on.?) for (&frames) |*f| glGenQueries(most, &f.ids);

    return on.?;
}

pub fn cut(part: Part) void {
    if (!able or hold or !wanted()) return;

    const f = &frames[now];

    if (f.n == most) return;

    rlgl.rlDrawRenderBatchActive();
    glQueryCounter(f.ids[f.n], timestamp);
    f.parts[f.n] = part;
    f.at[f.n] = rl.GetTime();
    f.n += 1;
}

fn read(f: *Frame) void {
    var ready: c_int = 0;

    glGetQueryObjectiv(f.ids[f.n - 1], available, &ready);

    if (ready == 0) return;

    var last: u64 = 0;

    for (0..f.n) |i| {
        var t: u64 = 0;

        glGetQueryObjectui64v(f.ids[i], result, &t);

        const k = @backingInt(f.parts[i]);

        if (f.parts[i] != .start and i > 0) {
            const took = @as(f64, @floatFromInt(t -| last)) / 1e6;

            gpu[k] += took;
            peak[k] = @max(peak[k], took);
            cpu[k] += (f.at[i] - f.at[i - 1]) * 1000;
        }

        last = t;
    }

    count += 1;
}

pub fn endFrame() void {
    if (!able or !wanted()) return;

    now = (now + 1) % depth;

    const f = &frames[now];

    if (f.n > 0) read(f);

    f.n = 0;

    if (count < window) return;

    std.debug.print("gpu parts", .{});

    for (gpu, cpu, peak, 0..) |g, c, p, k| {
        if (g + c <= 0) continue;

        std.debug.print(" {s} {d:.2}/{d:.2}/{d:.1}", .{ @tagName(@as(Part, @fromBackingInt(@intCast(k)))), g / count, c / count, p });
    }

    std.debug.print("\n", .{});
    gpu = @splat(0);
    cpu = @splat(0);
    peak = @splat(0);
    count = 0;
}
