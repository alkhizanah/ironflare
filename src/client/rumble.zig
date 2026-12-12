const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const haptics = @import("haptics.zig");
const motors = @import("motors.zig");
const walkcam = @import("walkcam.zig");
const pads = @import("pads.zig");

const c = std.c;
const android = builtin.abi.isAndroid();
const linux = builtin.os.tag == .linux and !android;
const windows = builtin.os.tag == .windows;
pub const supported = linux or windows or android;

pub const Target = enum { none, pad, phone };

pub const Options = struct {
    pad: bool,
    phone: bool,
    live: bool,
    on: bool,
    strength: f32,
};

const frame_s: f32 = 0.02;
const max_frames = 25;
const watchdog_ms = 400;

const Job = struct {
    target: Target = .none,
    low: u8 = 0,
    high: u8 = 0,
    frames: [max_frames][2]u8 = @splat(.{ 0, 0 }),
    count: u8 = 0,
    name: [128]u8 = @splat(0),
    name_len: u8 = 0,
    device: u32 = 0,
};

const io = std.Io.Threaded.global_single_threaded.io();

var job: Job = .{};
var mutex: std.Io.Mutex = .init;
var seq = std.atomic.Value(u32).init(0);
var started = false;
var gate: motors.Gate = .{};
var wave: Wave = .{};
var clock: f32 = 0;
var logging: ?bool = null;
var demo: ?Demo = null;

const Wave = struct {
    since: f32 = 1,
    span: f32 = 0,
    peak: f32 = 0,
    pending: f32 = 0,
    textured: bool = false,
};

pub fn attach(gamepad_name: []const u8) void {
    const n: u8 = @intCast(@min(gamepad_name.len, job.name.len));

    if (std.mem.eql(u8, job.name[0..job.name_len], gamepad_name[0..n])) return;

    mutex.lockUncancelable(io);
    @memcpy(job.name[0..n], gamepad_name[0..n]);
    job.name_len = n;
    job.device +%= 1;
    job.low = 0;
    job.high = 0;
    job.count = 0;
    mutex.unlock(io);
    gate = .{};
    post();
}

pub fn silence() void {
    haptics.mixer = .{};

    if (job.low == 0 and job.high == 0 and job.count == 0) return;

    mutex.lockUncancelable(io);
    job.low = 0;
    job.high = 0;
    job.count = 0;
    mutex.unlock(io);
    gate = .{};
    wave = .{};
    post();

    if (windows) Windows.stop();
}

pub fn drive(dt: f32, o: Options) void {
    clock += dt;

    const log = logging orelse blk: {
        logging = (walkcam.setting("DF_HAPTICLOG", "debug.df.hapticlog") orelse 0) > 0;

        if ((walkcam.setting("DF_HAPTICDEMO", "debug.df.hapticdemo") orelse 0) > 0) demo = .{};

        break :blk logging.?;
    };

    if (demo) |*d| d.step(dt) else if (!o.live) haptics.mixer.quiet();

    const target: Target = if (!o.on or o.strength <= 0) .none else if (o.pad) .pad else if (o.phone) .phone else .none;

    if (target == .phone) haptics.mixer.dropShots();

    if (log) {
        for (haptics.mixer.news[0..haptics.mixer.fresh]) |p| print("HAPTIC t={d:.2} event {s} gain={d:.2} side={d:.2}", .{ clock, @tagName(p.kind), p.gain, p.side });

        const t = haptics.mixer.textures;

        if (t.any() and @floor(clock * 2) != @floor((clock - dt) * 2)) print("HAPTIC t={d:.2} texture offroad={d:.2} drift={d:.2} flat={d:.2}@{d:.1} scrape={d:.2} boost={d:.2} charge={d:.2} spinup={d:.2}", .{ clock, t.offroad, t.drift, t.flat, t.flat_rate, t.scrape, t.boost, t.charge, t.spinup });
    }

    if (android) waveDrive(dt, target, o.strength, log);

    haptics.mixer.fresh = 0;

    const frame = haptics.mixer.step(@min(dt, 0.05));

    if (android) return;

    const shown = if (target == .none and !log) haptics.Frame{} else frame;
    const strength = if (target == .none and log) 1 else o.strength;
    const low = if (target == .phone) 0 else motors.level(shown.low, strength, motors.low_floor);
    const high = if (target == .phone) 0 else motors.level(shown.high, strength, motors.high_floor);

    if (!gate.want(low, high, dt)) return;

    if (log) print("HAPTIC t={d:.2} out {s} low={d} high={d}", .{ clock, @tagName(target), low, high });

    if (!supported) return;

    mutex.lockUncancelable(io);
    job.target = target;
    job.low = if (target == .pad) low else 0;
    job.high = if (target == .pad) high else 0;
    mutex.unlock(io);
    post();
}

fn waveDrive(dt: f32, target: Target, strength: f32, log: bool) void {
    const m = &haptics.mixer;
    const textured = m.textures.any() and target == .pad;

    wave.since += dt;

    for (m.news[0..m.fresh]) |p| {
        for (haptics.pattern(p.kind)) |part| wave.pending = @max(wave.pending, @max(part.low, part.high) * p.gain);
    }

    const playing = wave.since < wave.span;
    const fresh = wave.pending > (if (target == .phone) @as(f32, 0.15) else 0.05) and (wave.since >= 0.05 or wave.pending > wave.peak * 1.25 or !playing);
    const refresh = textured and wave.since >= 0.12;
    const cut = playing and (target == .none or (wave.textured and !textured) or (!m.busy() and wave.span - wave.since > 0.06));

    if (!fresh and !refresh and !cut) return;

    var frames: [max_frames][2]u8 = @splat(.{ 0, 0 });
    var count: u8 = 0;

    if (target != .none) {
        var view = m.*;

        if (target == .phone) view.textures = .{};

        const reach: usize = if (textured and !fresh) 10 else max_frames;

        for (frames[0..reach], 0..) |*f, i| {
            const from = @as(f32, @floatFromInt(i)) * frame_s;
            const got = view.peek(from, from + frame_s - 0.001);

            f.* = .{ motors.level(got.low, strength, motors.low_floor), motors.level(got.high, strength, motors.high_floor) };

            if (f[0] > 0 or f[1] > 0) count = @intCast(i + 1);
        }
    }

    if (count == 0 and !playing) {
        wave.pending = 0;

        return;
    }

    if (log) {
        var top: u8 = 0;

        for (frames[0..count]) |f| top = @max(top, @max(f[0], f[1]));

        print("HAPTIC t={d:.2} wave {s} ms={d} peak={d}", .{ clock, @tagName(target), @as(u32, count) * 20, top });
    }

    wave = .{ .since = 0, .span = @as(f32, @floatFromInt(count)) * frame_s, .peak = wave.pending, .textured = textured };

    mutex.lockUncancelable(io);
    job.target = target;
    job.frames = frames;
    job.count = count;
    mutex.unlock(io);
    post();
}

const Demo = struct {
    next: usize = 0,
    wait: f32 = 2,
    texture: haptics.Textures = .{},

    const textures = [_]struct { name: []const u8, value: haptics.Textures }{
        .{ .name = "off road", .value = .{ .offroad = 0.8 } },
        .{ .name = "drift", .value = .{ .drift = 0.9 } },
        .{ .name = "flat tyre", .value = .{ .flat = 0.9, .flat_rate = 6 } },
        .{ .name = "wall scrape", .value = .{ .scrape = 0.8 } },
        .{ .name = "nitro burn", .value = .{ .boost = 0.65 } },
        .{ .name = "charge", .value = .{ .charge = 1 } },
        .{ .name = "spin up", .value = .{ .spinup = 1 } },
    };

    fn step(d: *Demo, dt: f32) void {
        const kinds = std.enums.values(haptics.Kind);

        d.wait -= dt;

        if (d.wait <= 0) {
            d.texture = .{};

            if (d.next < kinds.len) {
                print("HAPTIC demo {d}/{d} {s}", .{ d.next + 1, kinds.len + textures.len, @tagName(kinds[d.next]) });
                haptics.play(kinds[d.next], 1);
                d.wait = 1.6;
            } else {
                const t = textures[d.next - kinds.len];

                print("HAPTIC demo {d}/{d} {s}", .{ d.next + 1, kinds.len + textures.len, t.name });
                d.texture = t.value;
                d.wait = 2;
            }

            d.next = (d.next + 1) % (kinds.len + textures.len);
        }

        if (d.wait < 0.5 and d.texture.any()) d.texture = .{};

        haptics.mixer.textures = d.texture;
    }
};

fn print(comptime fmt: []const u8, args: anytype) void {
    if (!android) return std.debug.print(fmt ++ "\n", args);

    var buf: [160]u8 = undefined;
    const line = std.fmt.bufPrintSentinel(&buf, fmt, args, 0) catch return;

    rl.TraceLog(rl.LOG_INFO, "%s", line.ptr);
}

fn post() void {
    if (!supported) return;

    if (!started) {
        const thread = std.Thread.spawn(.{ .stack_size = 512 * 1024 }, work, .{}) catch return;

        thread.detach();
        started = true;
    }

    _ = seq.fetchAdd(1, .release);
    io.futexWake(u32, &seq.raw, 1);
}

fn work() void {
    var seen: u32 = 0;
    var device: u32 = 0;
    var active = false;
    var output: if (windows) Windows else Linux = .{};

    while (true) {
        if (active) {
            io.futexWaitTimeout(u32, &seq.raw, seen, .{ .duration = .{ .raw = .fromMilliseconds(watchdog_ms), .clock = .awake } }) catch {};
        } else {
            io.futexWaitUncancelable(u32, &seq.raw, seen);
        }

        const now = seq.load(.acquire);
        const stalled = now == seen;

        if (stalled and !active) continue;

        seen = now;

        mutex.lockUncancelable(io);
        var next = job;
        mutex.unlock(io);

        if (android) {
            if (!stalled) pads.buzz(next.frames[0..next.count], 20, next.target == .pad);

            continue;
        }

        if (stalled) {
            next.low = 0;
            next.high = 0;
        }

        if (next.device != device) {
            device = next.device;
            output.open(next.name[0..next.name_len]);
        }

        output.apply(next.low, next.high);
        active = next.low > 0 or next.high > 0;
    }
}

const Linux = struct {
    fd: c_int = -1,
    effect: i16 = -1,
    playing: bool = false,

    fn close(l: *Linux) void {
        if (!linux) return;

        if (l.fd >= 0) _ = c.close(l.fd);

        l.* = .{};
    }

    fn open(l: *Linux, wanted: []const u8) void {
        if (!linux) return;

        l.close();

        if (wanted.len == 0) return;

        var i: u32 = 0;

        while (i < 64) : (i += 1) {
            var path_buf: [96]u8 = undefined;
            const name_path = std.fmt.bufPrintSentinel(&path_buf, "/sys/class/input/event{d}/device/name", .{i}, 0) catch continue;
            var name_buf: [160]u8 = undefined;
            const name = pads.readSmall(name_path, &name_buf) orelse continue;

            if (!std.mem.eql(u8, std.mem.trimEnd(u8, name, "\n "), std.mem.trimEnd(u8, wanted, " "))) continue;

            var dev_buf: [64]u8 = undefined;
            const dev = std.fmt.bufPrintSentinel(&dev_buf, "/dev/input/event{d}", .{i}, 0) catch continue;
            const fd = c.open(dev.ptr, .{ .ACCMODE = .RDWR, .NONBLOCK = true, .CLOEXEC = true });

            if (fd < 0) continue;

            var effect = motors.effect(-1, 0, 0);

            if (c.ioctl(fd, motors.eviocsff, &effect) < 0) {
                _ = c.close(fd);

                continue;
            }

            l.fd = fd;
            l.effect = effect.id;
            print("rumble: /dev/input/event{d} {s}", .{ i, wanted });

            return;
        }

        print("rumble: {s} has no force feedback on Linux; if it has an Xbox (XInput) mode, switch to it", .{wanted});
    }

    fn apply(l: *Linux, low: u8, high: u8) void {
        if (!linux or l.fd < 0) return;

        const on = low > 0 or high > 0;

        if (!on and !l.playing) return;

        if (on) {
            var effect = motors.effect(l.effect, low, high);

            if (c.ioctl(l.fd, motors.eviocsff, &effect) < 0) return l.close();
        }

        const event: motors.InputEvent = .{ .kind = motors.ev_ff, .code = @bitCast(l.effect), .value = @intFromBool(on) };

        if (c.write(l.fd, @ptrCast(&event), @sizeOf(motors.InputEvent)) < 0) return l.close();

        l.playing = on;
    }
};

const XState = extern struct {
    packet: u32 = 0,
    buttons: u16 = 0,
    left_trigger: u8 = 0,
    right_trigger: u8 = 0,
    sticks: [4]i16 = @splat(0),
};

const XVibration = extern struct { low: u16, high: u16 };

const kernel32 = struct {
    extern "kernel32" fn LoadLibraryA(name: [*:0]const u8) callconv(.winapi) ?*anyopaque;
    extern "kernel32" fn GetProcAddress(module: *anyopaque, name: [*:0]const u8) callconv(.winapi) ?*anyopaque;
};

const Windows = struct {
    const GetState = *const fn (u32, *XState) callconv(.winapi) u32;
    const SetState = *const fn (u32, *XVibration) callconv(.winapi) u32;

    var get: ?GetState = null;
    var set: ?SetState = null;
    var loaded = false;
    var used: ?u32 = null;

    packets: [4]u32 = @splat(0),

    fn load() void {
        if (!windows or loaded) return;

        loaded = true;

        for ([_][*:0]const u8{ "xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll" }) |name| {
            const module = kernel32.LoadLibraryA(name) orelse continue;

            get = @ptrCast(@alignCast(kernel32.GetProcAddress(module, "XInputGetState")));
            set = @ptrCast(@alignCast(kernel32.GetProcAddress(module, "XInputSetState")));

            if (get != null and set != null) return;
        }
    }

    fn open(_: *Windows, _: []const u8) void {
        load();
    }

    fn stop() void {
        if (!windows) return;

        const send = set orelse return;
        var none: XVibration = .{ .low = 0, .high = 0 };

        if (used) |slot| _ = send(slot, &none);
    }

    fn apply(w: *Windows, low: u8, high: u8) void {
        if (!windows) return;

        load();

        const read = get orelse return;
        const send = set orelse return;
        var pick = used;

        for (0..4) |i| {
            if (low == 0 and high == 0) break;

            const slot: u32 = @intCast(i);
            var state: XState = .{};

            if (read(slot, &state) != 0) {
                if (pick == slot) pick = null;

                continue;
            }

            if (pick == null or (state.packet != w.packets[i] and w.packets[i] != 0)) pick = slot;

            w.packets[i] = state.packet;
        }

        if (pick != used) stop();

        used = pick;

        const slot = used orelse return;
        var value: XVibration = .{ .low = @as(u16, low) * 257, .high = @as(u16, high) * 257 };

        _ = send(slot, &value);
    }
};
