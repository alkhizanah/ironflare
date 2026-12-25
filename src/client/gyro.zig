const std = @import("std");
const rl = @import("raylib");
const assets = @import("assets.zig");
const settings = @import("settings.zig");
const pads = @import("pads.zig");
const Game = @import("game.zig").Game;

const V = @Vector(3, f32);

pub const Mode = enum(u8) { off, aiming, always };

pub const modes = [_][:0]const u8{ "Off", "While aiming", "Always" };

const rest_rate: f32 = 0.05;
const settle_time: f32 = 0.5;
const blend_time: f32 = 1;
const tight_rate: f32 = 0.015;

pub const Filter = struct {
    bias: V = @splat(0),
    still: f32 = 0,

    pub fn feed(f: *Filter, rate: V, dt: f32) V {
        const off = rate - f.bias;
        const mag = @sqrt(@reduce(.Add, off * off));

        if (mag < rest_rate) f.still += dt else f.still = 0;

        if (f.still > settle_time) f.bias += (rate - f.bias) * @as(V, @splat(@min(1, dt / blend_time)));

        const fresh = rate - f.bias;
        const left = @sqrt(@reduce(.Add, fresh * fresh));

        return fresh * @as(V, @splat(@min(1, left / tight_rate)));
    }
};

pub const Integrator = struct {
    filter: Filter = .{},
    angle: V = @splat(0),
    last: i64 = 0,

    pub fn sample(it: *Integrator, rate: V, ns: i64) void {
        const dt = if (it.last == 0) 0 else std.math.clamp(@as(f32, @floatFromInt(ns - it.last)) * 1e-9, 0, 0.05);

        it.last = ns;
        it.angle += it.filter.feed(rate, dt) * @as(V, @splat(dt));
    }

    pub fn take(it: *Integrator) V {
        const a = it.angle;

        it.angle = @splat(0);

        return a;
    }
};

pub fn toScreen(v: V, rotation: u2) V {
    return switch (rotation) {
        0 => v,
        1 => .{ -v[1], v[0], v[2] },
        2 => .{ -v[0], -v[1], v[2] },
        3 => .{ v[1], -v[0], v[2] },
    };
}

pub fn turn(screen: V, sens: f32, invert: bool) [2]f32 {
    const flip: f32 = if (invert) -1 else 1;

    return .{ screen[1] * sens, screen[0] * sens * flip };
}

const Event = extern struct {
    version: i32,
    sensor: i32,
    kind: i32,
    reserved: i32,
    timestamp: i64,
    data: [16]f32,
    flags: u32,
    reserved1: [3]i32,
};

comptime {
    std.debug.assert(@sizeOf(Event) == 104);
}

const Callback = *const fn (c_int, c_int, ?*anyopaque) callconv(.c) c_int;

extern fn ASensorManager_getInstance() ?*anyopaque;
extern fn ASensorManager_getDefaultSensor(manager: ?*anyopaque, kind: c_int) ?*const anyopaque;
extern fn ASensorManager_createEventQueue(manager: ?*anyopaque, looper: ?*anyopaque, ident: c_int, callback: ?Callback, data: ?*anyopaque) ?*anyopaque;
extern fn ASensorEventQueue_enableSensor(queue: ?*anyopaque, sensor: ?*const anyopaque) c_int;
extern fn ASensorEventQueue_disableSensor(queue: ?*anyopaque, sensor: ?*const anyopaque) c_int;
extern fn ASensorEventQueue_setEventRate(queue: ?*anyopaque, sensor: ?*const anyopaque, usec: i32) c_int;
extern fn ASensorEventQueue_getEvents(queue: ?*anyopaque, events: [*]Event, count: usize) isize;
extern fn ALooper_forThread() ?*anyopaque;

const sensor_gyroscope: c_int = 4;

var looked = false;
var manager: ?*anyopaque = null;
var sensor: ?*const anyopaque = null;
var queue: ?*anyopaque = null;
var on = false;
var state: Integrator = .{};
var facing: u2 = 1;
var rotation_at: f64 = -1;

pub fn present() bool {
    if (!assets.mobile) return false;

    if (!looked) {
        looked = true;
        manager = ASensorManager_getInstance();
        sensor = ASensorManager_getDefaultSensor(manager, sensor_gyroscope);
        rl.TraceLog(rl.LOG_INFO, "gyro: present %d", @as(c_int, @intFromBool(sensor != null)));
    }

    return sensor != null;
}

pub fn frame(g: *Game, live: bool, aiming: bool) void {
    if (!assets.mobile) return;

    const mode: Mode = @fromBackingInt(@intCast(@min(settings.gyro_mode, 2)));
    const want = live and mode != .off and (mode == .always or aiming);

    if (!want) {
        if (on) release();

        return;
    }

    if (!on and !hold()) return;

    const now = rl.GetTime();

    if (now - rotation_at > 0.5) {
        rotation_at = now;
        facing = readRotation() orelse facing;
    }

    const t = turn(toScreen(state.take(), facing), settings.gyro_sens, settings.gyro_invert);

    g.turn(t[0], t[1]);
}

fn hold() bool {
    if (!present()) return false;

    if (queue == null) queue = ASensorManager_createEventQueue(manager, ALooper_forThread(), 3, drain, null);

    if (queue == null or ASensorEventQueue_enableSensor(queue, sensor) < 0) {
        sensor = null;

        return false;
    }

    _ = ASensorEventQueue_setEventRate(queue, sensor, 5000);
    on = true;
    state.angle = @splat(0);
    state.last = 0;
    rotation_at = -1;
    rl.TraceLog(rl.LOG_INFO, "gyro: on");

    return true;
}

fn release() void {
    _ = ASensorEventQueue_disableSensor(queue, sensor);
    on = false;
    rl.TraceLog(rl.LOG_INFO, "gyro: off, bias %.4f %.4f %.4f", state.filter.bias[0], state.filter.bias[1], state.filter.bias[2]);
}

fn drain(_: c_int, _: c_int, _: ?*anyopaque) callconv(.c) c_int {
    var events: [32]Event = undefined;

    while (true) {
        const n = ASensorEventQueue_getEvents(queue, &events, events.len);

        if (n <= 0) break;

        for (events[0..@intCast(n)]) |e| {
            if (e.kind == sensor_gyroscope) state.sample(.{ e.data[0], e.data[1], e.data[2] }, e.timestamp);
        }
    }

    if (on and !rl.IsWindowFocused()) release();

    return 1;
}

const App = extern struct {
    user_data: ?*anyopaque,
    on_app_cmd: ?*anyopaque,
    on_input_event: ?*anyopaque,
    activity: ?*extern struct {
        callbacks: ?*anyopaque,
        vm: ?*anyopaque,
        env: ?*anyopaque,
        clazz: ?*anyopaque,
    },
};

extern fn GetAndroidApp() ?*anyopaque;

var display: ?*anyopaque = null;
var get_rotation: ?*anyopaque = null;

fn readRotation() ?u2 {
    const env = pads.threadEnv() orelse return null;
    const at = struct {
        fn at(e: @TypeOf(env), index: usize, comptime T: type) T {
            return @ptrCast(@alignCast(e.*[index].?));
        }
    }.at;

    if (display == null) {
        const app: *App = @ptrCast(@alignCast(GetAndroidApp() orelse return null));
        const activity = app.activity orelse return null;
        const clazz = activity.clazz orelse return null;
        const Obj = ?*anyopaque;
        const getClass = at(env, 31, *const fn (@TypeOf(env), Obj) callconv(.c) Obj);
        const getMethod = at(env, 33, *const fn (@TypeOf(env), Obj, [*:0]const u8, [*:0]const u8) callconv(.c) Obj);
        const call = at(env, 36, *const fn (@TypeOf(env), Obj, Obj, ?*const anyopaque) callconv(.c) Obj);

        if (at(env, 19, *const fn (@TypeOf(env), i32) callconv(.c) i32)(env, 8) != 0) return null;

        defer _ = at(env, 20, *const fn (@TypeOf(env), Obj) callconv(.c) Obj)(env, null);

        const wm = call(env, clazz, getMethod(env, getClass(env, clazz), "getWindowManager", "()Landroid/view/WindowManager;"), null);
        const shown = if (wm != null) call(env, wm, getMethod(env, getClass(env, wm), "getDefaultDisplay", "()Landroid/view/Display;"), null) else null;

        if (shown != null) {
            get_rotation = getMethod(env, getClass(env, shown), "getRotation", "()I");
            display = at(env, 21, *const fn (@TypeOf(env), Obj) callconv(.c) Obj)(env, shown);
        }

        if (at(env, 228, *const fn (@TypeOf(env)) callconv(.c) u8)(env) != 0) {
            at(env, 17, *const fn (@TypeOf(env)) callconv(.c) void)(env);
            display = null;

            return null;
        }

        if (display == null or get_rotation == null) return null;
    }

    const value = at(env, 51, *const fn (@TypeOf(env), ?*anyopaque, ?*anyopaque, ?*const anyopaque) callconv(.c) i32)(env, display, get_rotation, null);

    return @intCast(value & 3);
}

const tau: f32 = std.math.pi * 2;

fn spin(it: *Integrator, rate: V, seconds: f32, ns: *i64) void {
    const steps: usize = @intFromFloat(seconds * 200);

    for (0..steps) |_| {
        ns.* += 5_000_000;
        it.sample(rate, ns.*);
    }
}

test "both landscapes turn left and look up the same way" {
    for ([_]struct { r: u2, left: V, up: V }{
        .{ .r = 1, .left = .{ 1, 0, 0 }, .up = .{ 0, -1, 0 } },
        .{ .r = 3, .left = .{ -1, 0, 0 }, .up = .{ 0, 1, 0 } },
    }) |c| {
        const yaw = turn(toScreen(c.left, c.r), 1, false);
        const pitch = turn(toScreen(c.up, c.r), 1, false);
        const inverted = turn(toScreen(c.up, c.r), 1, true);

        try std.testing.expectApproxEqAbs(@as(f32, 1), yaw[0], 1e-6);
        try std.testing.expectApproxEqAbs(@as(f32, 0), yaw[1], 1e-6);
        try std.testing.expectApproxEqAbs(@as(f32, 1), pitch[1], 1e-6);
        try std.testing.expectApproxEqAbs(@as(f32, -1), inverted[1], 1e-6);
    }
}

test "drift at rest is calibrated out and a real turn still lands" {
    var it: Integrator = .{};
    var ns: i64 = 1;
    const drift: V = .{ 0.02, -0.012, 0.008 };

    spin(&it, drift, 4, &ns);
    _ = it.take();
    spin(&it, drift, 2, &ns);

    const idle = turn(toScreen(it.take(), 3), 1, false);

    try std.testing.expect(@abs(idle[0]) < 0.002 and @abs(idle[1]) < 0.002);

    spin(&it, drift + V{ -tau / 4 / 0.5, 0, 0 }, 0.5, &ns);

    const swing = turn(toScreen(it.take(), 3), 1.5, false);

    try std.testing.expectApproxEqAbs(tau / 4 * 1.5, swing[0], 0.01);
    try std.testing.expect(@abs(swing[1]) < 0.01);
}

test "a slow steady aim is not eaten by calibration" {
    var it: Integrator = .{};
    var ns: i64 = 1;

    spin(&it, .{ 0, 0.2, 0 }, 3, &ns);

    const a = it.take();

    try std.testing.expectApproxEqAbs(@as(f32, 0.6), a[1], 0.01);
}

test "a long frame gap does not jump the view" {
    var it: Integrator = .{};

    it.sample(.{ 1, 0, 0 }, 1_000_000_000);
    it.sample(.{ 1, 0, 0 }, 3_000_000_000);

    try std.testing.expect(it.take()[0] <= 0.05 + 1e-6);
}
