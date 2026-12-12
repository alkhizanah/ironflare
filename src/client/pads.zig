const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const assets = @import("assets.zig");
const padshape = @import("padshape.zig");

const scan_every: f64 = 0.25;
const source_gamepad: i32 = 0x00000401;
const source_joystick: i32 = 0x01000010;

var started = false;
var blocked = false;
var fake: ?[2]f64 = null;
var scanned_at: f64 = -1;
var attached: ?bool = null;
var attached_name: [128]u8 = @splat(0);
var judged: ?bool = null;
var judged_name: [128]u8 = @splat(0);
var judged_len: usize = 0;

pub fn find() ?c_int {
    start();

    if (blocked) return null;

    if (fake) |span| {
        const t = rl.GetTime();

        if (t >= span[0] and (span[1] <= span[0] or t < span[1])) return 0;
    }

    if (assets.mobile) {
        scan();

        if (attached) |present| return if (present) 0 else null;
    }

    var i: c_int = 0;

    while (i < 4) : (i += 1) {
        if (rl.IsGamepadAvailable(i) and real(std.mem.span(rl.GetGamepadName(i)))) return i;
    }

    return null;
}

pub fn name(id: c_int) []const u8 {
    if (assets.mobile) return std.mem.sliceTo(&attached_name, 0);

    return std.mem.span(rl.GetGamepadName(id));
}

pub fn trigger(id: c_int, axis: c_int) f32 {
    const raw = rl.GetGamepadAxisMovement(id, axis);

    if (assets.mobile and raw == 0) return 0;

    return std.math.clamp((raw + 1) / 2, 0, 1);
}

pub fn hall(id: c_int) bool {
    const current = name(id);
    const n = @min(current.len, judged_name.len);

    if (judged != null and std.mem.eql(u8, judged_name[0..judged_len], current[0..n])) return judged.?;

    @memcpy(judged_name[0..n], current[0..n]);
    judged_len = n;

    var buf: [384]u8 = undefined;

    judged = padshape.isHall(describe(current, &buf));

    return judged.?;
}

fn describe(device: []const u8, buf: *[384]u8) []const u8 {
    var len: usize = @min(device.len, 128);

    @memcpy(buf[0..len], device[0..len]);

    if (builtin.os.tag != .linux or assets.mobile) return buf[0..len];

    var i: u32 = 0;

    while (i < 64) : (i += 1) {
        var path_buf: [96]u8 = undefined;
        const name_path = std.fmt.bufPrintSentinel(&path_buf, "/sys/class/input/event{d}/device/name", .{i}, 0) catch continue;
        var name_buf: [160]u8 = undefined;
        const found = readSmall(name_path, &name_buf) orelse continue;

        if (!std.mem.eql(u8, std.mem.trimEnd(u8, found, "\n "), std.mem.trimEnd(u8, device, " "))) continue;

        for ([_][]const u8{ "product", "manufacturer" }) |part| {
            var part_path_buf: [128]u8 = undefined;
            const part_path = std.fmt.bufPrintSentinel(&part_path_buf, "/sys/class/input/event{d}/device/device/../{s}", .{ i, part }, 0) catch continue;
            var part_buf: [96]u8 = undefined;
            const text = std.mem.trimEnd(u8, readSmall(part_path, &part_buf) orelse continue, "\n ");

            if (len + 1 + text.len > buf.len) continue;

            buf[len] = ' ';
            @memcpy(buf[len + 1 ..][0..text.len], text);
            len += 1 + text.len;
        }

        break;
    }

    return buf[0..len];
}

pub fn readSmall(path: [:0]const u8, buf: []u8) ?[]const u8 {
    if (builtin.os.tag == .windows) return null;

    const fd = std.c.open(path.ptr, .{ .ACCMODE = .RDONLY, .CLOEXEC = true });

    if (fd < 0) return null;

    defer _ = std.c.close(fd);

    const n = std.c.read(fd, buf.ptr, buf.len);

    if (n <= 0) return null;

    return buf[0..@intCast(n)];
}

pub fn real(device: []const u8) bool {
    const skip = [_][]const u8{ "touchpad", "mouse", "keyboard", "consumer control", "system control", "power button", "video bus", "fingerprint", "uinput", "gpio", "accelerometer", "sensor" };
    var low: [128]u8 = undefined;
    const n = @min(device.len, low.len);

    for (device[0..n], 0..) |c, k| low[k] = std.ascii.toLower(c);

    for (skip) |word| {
        if (std.mem.indexOf(u8, low[0..n], word) != null) return false;
    }

    return true;
}

fn start() void {
    if (started) return;

    started = true;
    blocked = std.c.getenv("DF_NOPAD") != null;

    var prop: [92]u8 = @splat(0);
    var text: []const u8 = if (std.c.getenv("DF_FAKEPAD")) |env| std.mem.sliceTo(env, 0) else "";

    if (assets.mobile and __system_property_get("debug.df.fakepad", &prop) > 0) text = std.mem.sliceTo(&prop, 0);

    if (text.len == 0 or std.mem.eql(u8, text, "off")) return;

    var it = std.mem.splitScalar(u8, text, ',');
    const on = std.fmt.parseFloat(f64, it.next() orelse "0") catch 0;
    const off = std.fmt.parseFloat(f64, it.next() orelse "0") catch 0;

    fake = .{ on, off };
}

fn scan() void {
    const now = rl.GetTime();

    if (scanned_at >= 0 and now - scanned_at < scan_every) return;

    scanned_at = now;

    const before = attached;

    attached = devices();

    if (attached != before) rl.TraceLog(rl.LOG_INFO, "pads: connected %d name %s", @as(c_int, @intFromBool(attached orelse false)), @as([*:0]const u8, @ptrCast(&attached_name)));
}

pub const Env = *const *const [240]?*const anyopaque;

const Activity = extern struct {
    callbacks: ?*anyopaque,
    vm: *const *const [8]?*const anyopaque,
    env: ?*anyopaque,
    clazz: ?*anyopaque,
};

const App = extern struct {
    user_data: ?*anyopaque,
    on_app_cmd: ?*anyopaque,
    on_input_event: ?*anyopaque,
    activity: ?*Activity,
};

extern fn GetAndroidApp() ?*anyopaque;
extern fn __system_property_get(name: [*:0]const u8, value: [*]u8) c_int;

pub fn jni(env: Env, index: usize, comptime T: type) T {
    return @ptrCast(@alignCast(env.*[index].?));
}

pub fn failed(env: Env) bool {
    if (jni(env, 228, *const fn (Env) callconv(.c) u8)(env) == 0) return false;

    jni(env, 17, *const fn (Env) callconv(.c) void)(env);

    return true;
}

const Vm = *const *const [8]?*const anyopaque;

var thread_vm: ?Vm = null;
var exit_key: c_uint = 0;
var exit_key_made = false;

extern fn pthread_key_create(key: *c_uint, destructor: ?*const fn (?*anyopaque) callconv(.c) void) c_int;
extern fn pthread_setspecific(key: c_uint, value: ?*const anyopaque) c_int;

fn detachAtExit(_: ?*anyopaque) callconv(.c) void {
    const vm = thread_vm orelse return;
    const detach: *const fn (Vm) callconv(.c) c_int = @ptrCast(@alignCast(vm.*[5].?));

    _ = detach(vm);
}

pub fn threadEnv() ?Env {
    const app: *App = @ptrCast(@alignCast(GetAndroidApp() orelse return null));
    const activity = app.activity orelse return null;
    const vm: Vm = activity.vm;
    const get_env: *const fn (Vm, *?Env, i32) callconv(.c) i32 = @ptrCast(@alignCast(vm.*[6].?));
    const attach: *const fn (Vm, *?Env, ?*anyopaque) callconv(.c) c_int = @ptrCast(@alignCast(vm.*[4].?));
    var raw: ?Env = null;

    if (get_env(vm, &raw, 0x00010006) == 0 and raw != null) return raw;

    if (attach(vm, &raw, null) != 0) return null;

    thread_vm = vm;

    if (!exit_key_made) exit_key_made = pthread_key_create(&exit_key, &detachAtExit) == 0;

    if (exit_key_made) _ = pthread_setspecific(exit_key, @ptrCast(vm));

    return raw;
}

pub fn activityObject() ?*anyopaque {
    const app: *App = @ptrCast(@alignCast(GetAndroidApp() orelse return null));
    const activity = app.activity orelse return null;

    return activity.clazz;
}

fn devices() ?bool {
    if (!assets.mobile) return null;

    const env = threadEnv() orelse return null;

    if (jni(env, 19, *const fn (Env, i32) callconv(.c) i32)(env, 64) != 0) return null;

    defer _ = jni(env, 20, *const fn (Env, ?*anyopaque) callconv(.c) ?*anyopaque)(env, null);

    return gamepad(env);
}

pub const Arg = extern union { i: i32, j: i64, l: ?*anyopaque };

const Find = *const fn (Env, [*:0]const u8) callconv(.c) ?*anyopaque;
const GetId = *const fn (Env, ?*anyopaque, [*:0]const u8, [*:0]const u8) callconv(.c) ?*anyopaque;
const CallObject = *const fn (Env, ?*anyopaque, ?*anyopaque, ?[*]const Arg) callconv(.c) ?*anyopaque;
const CallInt = *const fn (Env, ?*anyopaque, ?*anyopaque, ?[*]const Arg) callconv(.c) i32;
const CallBool = *const fn (Env, ?*anyopaque, ?*anyopaque, ?[*]const Arg) callconv(.c) u8;
const CallVoid = *const fn (Env, ?*anyopaque, ?*anyopaque, ?[*]const Arg) callconv(.c) void;
const ClassOf = *const fn (Env, ?*anyopaque) callconv(.c) ?*anyopaque;
const NewArray = *const fn (Env, i32) callconv(.c) ?*anyopaque;
const SetInts = *const fn (Env, ?*anyopaque, i32, i32, [*]const i32) callconv(.c) void;
const SetLongs = *const fn (Env, ?*anyopaque, i32, i32, [*]const i64) callconv(.c) void;
const GetInts = *const fn (Env, ?*anyopaque, i32, i32, [*]i32) callconv(.c) void;
const Length = *const fn (Env, ?*anyopaque) callconv(.c) i32;

const max_frames = 32;

var shaking_pad = false;
var route: ?Route = null;

const Route = enum { two, one, borrowed, phone };

fn routed(next: Route) void {
    if (route == next) return;

    route = next;

    const text: [*:0]const u8 = switch (next) {
        .two => "rumble: controller, two motors",
        .one => "rumble: controller, one vibrator",
        .borrowed => "rumble: controller reports no vibrator, using the phone",
        .phone => "rumble: phone",
    };

    rl.TraceLog(rl.LOG_INFO, "%s", text);
}

fn api() u32 {
    var sdk: [92]u8 = @splat(0);

    if (__system_property_get("ro.build.version.sdk", &sdk) <= 0) return 0;

    return std.fmt.parseInt(u32, std.mem.sliceTo(&sdk, 0), 10) catch 0;
}

fn method(env: Env, object: ?*anyopaque, method_name: [*:0]const u8, signature: [*:0]const u8) ?*anyopaque {
    const kind = jni(env, 31, ClassOf)(env, object) orelse return null;
    const id = jni(env, 33, GetId)(env, kind, method_name, signature);

    if (failed(env)) return null;

    return id;
}

pub fn ask(env: Env, object: ?*anyopaque, method_name: [*:0]const u8, signature: [*:0]const u8, args: ?[*]const Arg) ?*anyopaque {
    const id = method(env, object, method_name, signature) orelse return null;
    const out = jni(env, 36, CallObject)(env, object, id, args);

    if (failed(env)) return null;

    return out;
}

fn yes(env: Env, object: ?*anyopaque, method_name: [*:0]const u8) bool {
    const id = method(env, object, method_name, "()Z") orelse return false;
    const out = jni(env, 39, CallBool)(env, object, id, null);

    if (failed(env)) return false;

    return out != 0;
}

pub fn tell(env: Env, object: ?*anyopaque, method_name: [*:0]const u8, signature: [*:0]const u8, args: ?[*]const Arg) void {
    const id = method(env, object, method_name, signature) orelse return;

    jni(env, 63, CallVoid)(env, object, id, args);
    _ = failed(env);
}

fn phoneVibrator(env: Env) ?*anyopaque {
    const app: *App = @ptrCast(@alignCast(GetAndroidApp() orelse return null));
    const activity = app.activity orelse return null;
    const word = jni(env, 167, Find)(env, "vibrator") orelse return null;
    const arg = [_]Arg{.{ .l = word }};

    return ask(env, activity.clazz, "getSystemService", "(Ljava/lang/String;)Ljava/lang/Object;", &arg);
}

fn padDevice(env: Env) ?*anyopaque {
    const kind = jni(env, 6, Find)(env, "android/view/InputDevice") orelse return null;
    const static = jni(env, 113, GetId);
    const ids_of = static(env, kind, "getDeviceIds", "()[I") orelse return null;
    const device_of = static(env, kind, "getDevice", "(I)Landroid/view/InputDevice;") orelse return null;
    const list = jni(env, 116, CallObject)(env, kind, ids_of, null) orelse return null;

    if (failed(env)) return null;

    var ids: [64]i32 = undefined;
    const count: usize = @intCast(std.math.clamp(jni(env, 171, Length)(env, list), 0, ids.len));

    jni(env, 203, GetInts)(env, list, 0, @intCast(count), &ids);

    for (ids[0..count]) |id| {
        const arg = [_]Arg{.{ .i = id }};
        const device = jni(env, 116, CallObject)(env, kind, device_of, &arg) orelse continue;

        if (failed(env)) continue;

        const sources_of = method(env, device, "getSources", "()I") orelse continue;

        if (jni(env, 51, CallInt)(env, device, sources_of, null) & source_gamepad != source_gamepad) continue;

        return device;
    }

    return null;
}

const Wave = struct {
    timings: [max_frames]i64 = undefined,
    levels: [max_frames]i32 = undefined,
    count: usize = 0,
    total: i64 = 0,
    top: i32 = 0,

    fn build(frames: []const [2]u8, ms: u16, motor: enum { both, low, high }, crisp: bool, floor: i32) Wave {
        var w: Wave = .{};

        for (frames[0..@min(frames.len, max_frames)]) |f| {
            var v: i32 = switch (motor) {
                .low => f[0],
                .high => f[1],
                .both => @max(f[0], @divTrunc(@as(i32, f[1]) * 4, 5)),
            };

            if (v < floor) v = 0;

            if (crisp) v = if (v >= 85) 255 else 0;

            if (w.count > 0 and w.levels[w.count - 1] == v) {
                w.timings[w.count - 1] += ms;
            } else {
                w.timings[w.count] = ms;
                w.levels[w.count] = v;
                w.count += 1;
            }

            w.top = @max(w.top, v);

            if (v > 0) w.total += ms;
        }

        return w;
    }

    fn effect(w: *const Wave, env: Env) ?*anyopaque {
        const kind = jni(env, 6, Find)(env, "android/os/VibrationEffect") orelse return null;
        const make = jni(env, 113, GetId)(env, kind, "createWaveform", "([J[II)Landroid/os/VibrationEffect;") orelse return null;
        const timings = jni(env, 180, NewArray)(env, @intCast(w.count)) orelse return null;
        const levels = jni(env, 179, NewArray)(env, @intCast(w.count)) orelse return null;

        jni(env, 212, SetLongs)(env, timings, 0, @intCast(w.count), &w.timings);
        jni(env, 211, SetInts)(env, levels, 0, @intCast(w.count), &w.levels);

        const args = [_]Arg{ .{ .l = timings }, .{ .l = levels }, .{ .i = -1 } };
        const out = jni(env, 116, CallObject)(env, kind, make, &args);

        if (failed(env)) return null;

        return out;
    }
};

pub fn buzz(frames: []const [2]u8, ms: u16, pad: bool) void {
    if (!assets.mobile) return;

    const env = threadEnv() orelse return;

    if (jni(env, 19, *const fn (Env, i32) callconv(.c) i32)(env, 128) != 0) return;

    defer _ = jni(env, 20, *const fn (Env, ?*anyopaque) callconv(.c) ?*anyopaque)(env, null);
    defer _ = failed(env);

    const version = api();

    if (frames.len == 0) {
        if (shaking_pad) {
            if (padDevice(env)) |device| {
                if (ask(env, device, "getVibrator", "()Landroid/os/Vibrator;", null)) |v| tell(env, v, "cancel", "()V", null);
            }

            shaking_pad = false;
        }

        if (phoneVibrator(env)) |v| tell(env, v, "cancel", "()V", null);

        return;
    }

    if (pad) {
        if (padDevice(env)) |device| {
            if (version >= 31 and pair(env, device, frames, ms)) return routed(.two);

            if (ask(env, device, "getVibrator", "()Landroid/os/Vibrator;", null)) |v| {
                if (yes(env, v, "hasVibrator")) {
                    shaking_pad = true;
                    routed(.one);

                    return single(env, v, Wave.build(frames, ms, .both, false, 1), version);
                }
            }
        }
    }

    const phone = phoneVibrator(env) orelse return;

    routed(if (pad) .borrowed else .phone);
    const crisp = version >= 26 and !yes(env, phone, "hasAmplitudeControl");

    single(env, phone, Wave.build(frames, ms, .both, crisp, if (pad) 90 else 40), version);
}

fn single(env: Env, target: *anyopaque, w: Wave, version: u32) void {
    if (w.top == 0) return tell(env, target, "cancel", "()V", null);

    if (version < 26) {
        const arg = [_]Arg{.{ .j = w.total }};

        return tell(env, target, "vibrate", "(J)V", &arg);
    }

    const effect = w.effect(env) orelse return;
    const arg = [_]Arg{.{ .l = effect }};

    tell(env, target, "vibrate", "(Landroid/os/VibrationEffect;)V", &arg);
}

fn pair(env: Env, device: *anyopaque, frames: []const [2]u8, ms: u16) bool {
    const manager = ask(env, device, "getVibratorManager", "()Landroid/os/VibratorManager;", null) orelse return false;
    const list = ask(env, manager, "getVibratorIds", "()[I", null) orelse return false;

    if (jni(env, 171, Length)(env, list) < 2) return false;

    var ids: [2]i32 = undefined;

    jni(env, 203, GetInts)(env, list, 0, 2, &ids);
    shaking_pad = true;

    const low = Wave.build(frames, ms, .low, false, 1);
    const high = Wave.build(frames, ms, .high, false, 1);

    if (low.top == 0 and high.top == 0) {
        tell(env, manager, "cancel", "()V", null);

        return true;
    }

    const kind = jni(env, 6, Find)(env, "android/os/CombinedVibration") orelse return false;
    const start_id = jni(env, 113, GetId)(env, kind, "startParallel", "()Landroid/os/CombinedVibration$ParallelCombination;") orelse return false;
    const combination = jni(env, 116, CallObject)(env, kind, start_id, null) orelse return false;

    if (failed(env)) return false;

    for ([_]Wave{ low, high }, ids) |w, id| {
        if (w.top == 0) continue;

        const effect = w.effect(env) orelse return false;
        const args = [_]Arg{ .{ .i = id }, .{ .l = effect } };

        _ = ask(env, combination, "addVibrator", "(ILandroid/os/VibrationEffect;)Landroid/os/CombinedVibration$ParallelCombination;", &args) orelse return false;
    }

    const combined = ask(env, combination, "combine", "()Landroid/os/CombinedVibration;", null) orelse return false;
    const arg = [_]Arg{.{ .l = combined }};

    tell(env, manager, "vibrate", "(Landroid/os/CombinedVibration;)V", &arg);

    return true;
}

fn gamepad(env: Env) ?bool {
    const Chars = *const fn (Env, ?*anyopaque, ?*u8) callconv(.c) ?[*:0]const u8;
    const Release = *const fn (Env, ?*anyopaque, [*:0]const u8) callconv(.c) void;
    const Drop = *const fn (Env, ?*anyopaque) callconv(.c) void;

    const kind = jni(env, 6, Find)(env, "android/view/InputDevice") orelse return null;
    const static = jni(env, 113, GetId);
    const ids_of = static(env, kind, "getDeviceIds", "()[I") orelse return null;
    const device_of = static(env, kind, "getDevice", "(I)Landroid/view/InputDevice;") orelse return null;
    const find_method = jni(env, 33, GetId);
    const sources_of = find_method(env, kind, "getSources", "()I") orelse return null;
    const virtual_of = find_method(env, kind, "isVirtual", "()Z") orelse return null;
    const name_of = find_method(env, kind, "getName", "()Ljava/lang/String;") orelse return null;
    const list = jni(env, 116, CallObject)(env, kind, ids_of, null) orelse return null;

    if (failed(env)) return null;

    var ids: [64]i32 = undefined;
    const count: usize = @intCast(std.math.clamp(jni(env, 171, Length)(env, list), 0, ids.len));

    jni(env, 203, GetInts)(env, list, 0, @intCast(count), &ids);

    for (ids[0..count]) |id| {
        const arg = [_]Arg{.{ .i = id }};
        const device = jni(env, 116, CallObject)(env, kind, device_of, &arg) orelse continue;

        if (failed(env)) continue;

        defer jni(env, 23, Drop)(env, device);

        const sources = jni(env, 51, CallInt)(env, device, sources_of, null);

        if (sources & source_gamepad != source_gamepad and sources & source_joystick != source_joystick) continue;
        if (jni(env, 39, CallBool)(env, device, virtual_of, null) != 0) continue;

        const text = jni(env, 36, CallObject)(env, device, name_of, null) orelse continue;

        defer jni(env, 23, Drop)(env, text);

        const chars = jni(env, 169, Chars)(env, text, null) orelse continue;

        defer jni(env, 170, Release)(env, text, chars);

        const device_name = std.mem.span(chars);

        if (!real(device_name)) continue;

        const n = @min(device_name.len, attached_name.len - 1);

        attached_name = @splat(0);
        @memcpy(attached_name[0..n], device_name[0..n]);

        return true;
    }

    return false;
}
