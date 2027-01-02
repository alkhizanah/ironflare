const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");
const shared = @import("shared");
const info = @import("build_info");
const assets = @import("assets.zig");
const render = @import("render.zig");
const settings = @import("settings.zig");
const bigground = @import("bigground.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const chrome = @import("frame.zig");
const pads = @import("pads.zig");
const game_mod = @import("game.zig");

const Game = game_mod.Game;
const Controls = game_mod.Controls;
const Map = shared.terrain.Map;
const Vec3 = shared.math.Vec3;

const Entry = struct { map: Map, name: [:0]const u8 };

const list = blk: {
    var entries: []const Entry = &.{};

    for (@typeInfo(Map).@"enum".field_names) |tag| {
        const map = @field(Map, tag);
        const def = shared.maps.get(map) orelse continue;
        if (def.ready) entries = entries ++ [_]Entry{.{
            .map = map,
            .name = if (def.mode == .racing and map != .neon_race) def.name ++ " Racing" else def.name,
        }};
    }

    break :blk entries;
};

pub const seed: u64 = 4242;
pub const step: f32 = 1.0 / 45.0;
// Set once at startup so configuration, rendering and reporting agree.
pub var scale: f32 = 0.85;

const warm_frames = 120;
const run_frames = 900;
const crowd_warm = 120;
const crowd_frames = 450;
const crowd = 16;
const magic: u32 = 0x42463108;

const Stats = extern struct {
    fps: f32 = 0,
    low: f32 = 0,
    worst: f32 = 0,
    median: f32 = 0,
    p95: f32 = 0,
    p99: f32 = 0,
    cpu: f32 = 0,
    gpu: f32 = -1,
    sim: f32 = 0,
    soldiers: f32 = 0,
    tris: f32 = 0,
    draws: f32 = 0,
    bots: f32 = 0,
};

const Result = extern struct {
    done: u32 = 0,
    map: u32 = 0,
    load: f32 = 0,
    memory: f32 = 0,
    run: Stats = .{},
    full: Stats = .{},
};

const State = extern struct {
    magic: u32 = magic,
    armed: u32 = 0,
    next: u32 = 0,
    mask: u32 = 0,
    started: f32 = -1,
    ended: f32 = -1,
    token: [64]u8 = @splat(0),
    results: [list.len]Result = @splat(.{}),
};

pub const Sample = struct {
    dt: f32,
    cpu: f32,
    sim: f32,
    soldiers: f32,
    gpu: ?f32,
    tris: u64,
    draws: u64,
};

pub var active = false;
pub var adaptive = false;
pub var bazooka_round = false;
/// Run two sampling windows of the same auto-played match. Keep the normal
/// camera and simulation, including point transitions and accumulated marks.
pub var badminton = false;
pub var legacy_court = false;
pub var screen = false;
pub var clock: f32 = 0;
pub var relaunch: *const fn () void = undefined;

var state: State = .{};
var frame: u32 = 0;
var load_time: f32 = 0;
var booted: f64 = 0;
var times: [60 * 180]f32 = undefined;
var count: u32 = 0;
var sums: Stats = .{};
var gpu_sum: f64 = 0;
var gpu_n: u32 = 0;
var home: Vec3 = .{};
var scroll: f32 = 0;
var drag: ?f32 = null;
var json_path: [320]u8 = @splat(0);
var shown: u32 = 0;

extern fn __system_property_get(name: [*:0]const u8, value: *[92]u8) callconv(.c) c_int;
extern fn glGetString(name: c_uint) callconv(.c) ?[*:0]const u8;
extern fn GetAndroidApp() ?*anyopaque;
extern "c" fn mkdir(path: [*:0]const u8, mode: c_uint) c_int;

const Activity = extern struct {
    callbacks: ?*anyopaque,
    vm: *const *const [8]?*const anyopaque,
    env: ?*anyopaque,
    clazz: ?*anyopaque,
    internal_path: ?[*:0]const u8,
    external_path: ?[*:0]const u8,
};

fn activity() ?*Activity {
    if (!assets.mobile) return null;

    const app: *extern struct { user: ?*anyopaque, cmd: ?*anyopaque, input: ?*anyopaque, activity: ?*Activity } = @ptrCast(@alignCast(GetAndroidApp() orelse return null));

    return app.activity;
}

fn path(buf: []u8, name: []const u8) ?[:0]const u8 {
    const root: []const u8 = if (assets.mobile) blk: {
        const a = activity() orelse return null;

        break :blk std.mem.span(a.external_path orelse return null);
    } else if (std.c.getenv("DF_BENCH_DIR")) |d| std.mem.span(d) else "bench";

    if (!assets.mobile) {
        var dir_buf: [300]u8 = undefined;
        const z = std.fmt.bufPrintSentinel(&dir_buf, "{s}", .{root}, 0) catch return null;

        _ = mkdir(z.ptr, 0o755);
    }

    return std.fmt.bufPrintSentinel(buf, "{s}/{s}", .{ root, name }, 0) catch null;
}

fn store() void {
    var buf: [320]u8 = undefined;
    const p = path(&buf, "bench.state") orelse return;
    const f = std.c.fopen(p.ptr, "wb") orelse return;

    defer _ = std.c.fclose(f);

    _ = std.c.fwrite(std.mem.asBytes(&state).ptr, 1, @sizeOf(State), f);
}

fn restore() bool {
    var buf: [320]u8 = undefined;
    const p = path(&buf, "bench.state") orelse return false;
    const f = std.c.fopen(p.ptr, "rb") orelse return false;

    defer _ = std.c.fclose(f);

    var read: State = .{};

    if (std.c.fread(std.mem.asBytes(&read).ptr, 1, @sizeOf(State), f) != @sizeOf(State) or read.magic != magic) return false;

    state = read;

    return true;
}

fn trigger(buf: *[92]u8) []const u8 {
    if (assets.mobile) {
        const n = __system_property_get("debug.df.bench", buf);

        return if (n > 0) buf[0..@intCast(n)] else "";
    }

    return if (std.c.getenv("DF_BENCH")) |t| std.mem.span(t) else "";
}

pub fn raceBenchmarkMuted() bool {
    var prop: [92]u8 = undefined;

    return std.mem.startsWith(u8, trigger(&prop), "bazooka-");
}

fn begin(token: []const u8) void {
    var mask: u32 = 0;

    const filter = std.mem.indexOfScalar(u8, token, ':');
    if (filter) |at| {
        var it = std.mem.tokenizeScalar(u8, token[at + 1 ..], ',');

        while (it.next()) |name| {
            for (list, 0..) |e, i| {
                if (std.mem.eql(u8, name, @tagName(e.map))) mask |= @as(u32, 1) << @intCast(i);
            }
        }
    }

    state = .{ .mask = if (filter == null or filter.? + 1 == token.len) (1 << list.len) - 1 else mask, .started = battery() };

    @memcpy(state.token[0..@min(token.len, state.token.len)], token[0..@min(token.len, state.token.len)]);
    state.next = following(0);
}

fn following(from: u32) u32 {
    var i = from;

    while (i < list.len and state.mask & (@as(u32, 1) << @intCast(i)) == 0) i += 1;

    return i;
}

fn preview() void {
    for (&state.results, 0..) |*r, i| {
        const k: f32 = @floatFromInt(i);

        r.* = .{
            .done = 1,
            .map = @intCast(i),
            .load = 2.1 + 0.3 * k,
            .memory = 182 + 6 * k,
            .run = .{ .fps = 59.6, .low = 55 - k, .worst = 22 + k, .cpu = 6.1 + 0.2 * k, .gpu = 8.4 + 0.3 * k, .tris = 410000 + 12000 * k, .draws = 880 + 30 * k },
            .full = .{ .fps = 57.8 - 0.2 * k, .sim = 1.2 + 0.1 * k },
        };
    }

    screen = true;
}

pub fn boot() ?Map {
    var prop: [92]u8 = @splat(0);

    if (std.c.getenv("DF_BENCHVIEW") != null and !screen) preview();
    const token = trigger(&prop);
    const had = restore();
    const fresh = token.len > 0 and !std.mem.eql(u8, token, "0") and !(had and std.mem.startsWith(u8, &state.token, token[0..@min(token.len, state.token.len)]));

    if (fresh) {
        begin(token);
    } else if (!had or state.armed == 0) return null;

    if (state.next >= list.len) return null;

    state.armed = 0;
    store();
    active = true;
    badminton = std.mem.startsWith(u8, &state.token, "court-");
    legacy_court = std.mem.startsWith(u8, &state.token, "court-old-");
    if (badminton) scale = 1;
    bazooka_round = std.mem.startsWith(u8, &state.token, "bazooka-");
    adaptive = bazooka_round or std.mem.startsWith(u8, &state.token, "adaptive");
    screen = false;
    frame = 0;
    clock = 0;
    booted = rl.GetTime();
    clear();

    return list[state.next].map;
}

pub fn request() void {
    var prop: [92]u8 = @splat(0);
    const token = trigger(&prop);

    _ = restore();

    var keep: [64]u8 = state.token;

    if (token.len > 0) {
        keep = @splat(0);
        @memcpy(keep[0..@min(token.len, keep.len)], token[0..@min(token.len, keep.len)]);
    }

    begin("");
    state.token = keep;
    state.armed = 1;
    store();
    relaunch();
}

pub fn cancel() void {
    state.armed = 0;
    state.next = list.len;
    store();
    active = false;
    screen = false;
    relaunch();
}

pub fn configure() void {
    settings.frozen = true;
    settings.render_scale = scale;
    settings.view_dist = 1;
    settings.fov = 80;
    if (!badminton) settings.effects = 0;
    settings.show_fps = false;
    settings.vibration = false;
    game_mod.god_mode = true;
    load_time = @floatCast(rl.GetTime() - booted);
}

fn crowded() bool {
    return frame >= warm_frames + run_frames;
}

fn free(x: f32, z: f32) bool {
    const y = shared.terrain.height(x, z);

    var near = shared.grid.rect(shared.world.pieces, shared.geom.Rect.around(.{ .x = x, .z = z }, 0.5));

    while (near.next()) |p| {
        const b = p.shape.bounds();

        if (x > b.min.x - 0.5 and x < b.max.x + 0.5 and z > b.min.z - 0.5 and z < b.max.z + 0.5 and y + 1.7 > b.min.y and y + 0.4 < b.max.y) return false;
    }

    return true;
}

fn snap(x: f32, z: f32) [2]f32 {
    if (free(x, z)) return .{ x, z };

    for (1..24) |ring| {
        const r = @as(f32, @floatFromInt(ring)) * 0.5;

        for (0..12) |k| {
            const a = @as(f32, @floatFromInt(k)) * std.math.tau / 12;

            if (free(x + @cos(a) * r, z + @sin(a) * r)) return .{ x + @cos(a) * r, z + @sin(a) * r };
        }
    }

    return .{ x, z };
}

const Pose = struct { x: f32, z: f32, yaw: f32, pitch: f32 };

fn route(t: f32) Pose {
    const play = shared.terrain.play;

    if (t < 0.25) return .{ .x = home.x, .z = home.z, .yaw = t / 0.25 * std.math.tau, .pitch = 0 };

    if (bigground.active() and shared.world.vehicle_spots.len > 0) return stroll((t - 0.25) / 0.75);

    if (t < 0.65) {
        const a = (t - 0.25) / 0.4 * std.math.tau;
        const x = @cos(a) * play * 0.6;
        const z = @sin(a) * play * 0.6;

        return .{ .x = x, .z = z, .yaw = std.math.atan2(-x, -z), .pitch = -0.04 };
    }

    const k = (t - 0.65) / 0.35;

    return .{ .x = (k * 2 - 1) * play * 0.7, .z = play * 0.08, .yaw = std.math.pi / 2.0 + @sin(k * std.math.tau * 2) * 1.1, .pitch = 0 };
}

const stops = 9;

fn stroll(t: f32) Pose {
    const spots = shared.world.vehicle_spots;
    const leg = @min(t * stops, stops - 0.001);
    const stop: usize = @intFromFloat(leg);
    const part = leg - @floor(leg);
    const spot = spots[stop * spots.len / stops];
    const ahead = shared.math.lookDir(spot.yaw, 0);
    const out = (part - 0.5) * 14;

    return .{ .x = spot.pos.x + ahead.x * out + ahead.z * 3, .z = spot.pos.z + ahead.z * out - ahead.x * 3, .yaw = spot.yaw + (part - 0.5) * 2.4, .pitch = -0.03 };
}

fn progress() f32 {
    if (frame < warm_frames) return 0;

    if (!crowded()) return @as(f32, @floatFromInt(frame - warm_frames)) / run_frames;

    const k = frame - warm_frames - run_frames;

    return @as(f32, @floatFromInt(k -| crowd_warm)) / crowd_frames;
}

pub fn place(g: *Game) void {
    if (frame == 0) home = g.player.pos;

    const t = std.math.clamp(progress(), 0, 0.999);
    const grid: f32 = 120;
    const a = @floor(t * grid) / grid;
    const mix = t * grid - @floor(t * grid);
    const from = route(a);
    const to = route(@min(0.999, a + 1.0 / grid));
    const p = snap(from.x, from.z);
    const q = snap(to.x, to.z);
    const near = @abs(p[0] - q[0]) + @abs(p[1] - q[1]) < 12;
    const x = if (near) p[0] + (q[0] - p[0]) * mix else p[0];
    const z = if (near) p[1] + (q[1] - p[1]) * mix else p[1];
    const exact = route(t);

    g.player.pos = .{ .x = x, .y = shared.terrain.height(x, z), .z = z };
    g.prev_pos = g.player.pos;
    g.yaw = exact.yaw;
    g.pitch = exact.pitch;
}

pub fn drive(g: *Game) Controls {
    const t = progress();
    const burst = (t > 0.08 and t < 0.18) or (t > 0.34 and t < 0.46) or (t > 0.72 and t < 0.84);
    const aiming = (t > 0.40 and t < 0.50) or (t > 0.76 and t < 0.88);

    clock = @as(f32, @floatFromInt(frame)) * step;
    g.hp = game_mod.max_hp;

    for (&g.arsenal.slots) |*slot| {
        if (slot.*) |*h| h.reserve = shared.weapons.specs[h.weapon].reserve;
    }

    if (crowded()) {
        g.bots_off = true;
        g.fill(crowd);
    }

    return .{ .fire_down = burst, .fire_pressed = burst and frame % 20 == 0, .aim = aiming };
}

pub fn warming() bool {
    if (frame < warm_frames) return true;

    return crowded() and frame < warm_frames + run_frames + crowd_warm;
}

fn finishStats() Stats {
    if (count == 0) return .{};

    const n: f32 = @floatFromInt(count);
    var total: f32 = 0;

    for (times[0..count]) |t| total += t;

    std.mem.sort(f32, times[0..count], {}, std.sort.desc(f32));

    const tail = @max(1, (count + 99) / 100);
    var slow: f32 = 0;

    for (times[0..tail]) |t| slow += t;

    return .{
        .fps = n / total,
        .low = @as(f32, @floatFromInt(tail)) / slow,
        .median = (times[(count - 1) / 2] + times[count / 2]) * 500,
        .p95 = times[count / 20] * 1000,
        .p99 = times[count / 100] * 1000,
        .worst = times[0] * 1000,
        .cpu = sums.cpu / n,
        .gpu = if (gpu_n > 0 and gpu_sum / @as(f64, @floatFromInt(gpu_n)) > 0.5) @floatCast(gpu_sum / @as(f64, @floatFromInt(gpu_n))) else -1,
        .sim = sums.sim / n,
        .soldiers = sums.soldiers / n,
        .tris = sums.tris / n,
        .draws = sums.draws / n,
        .bots = sums.bots / n,
    };
}

fn clear() void {
    count = 0;
    sums = .{ .gpu = 0 };
    gpu_sum = 0;
    gpu_n = 0;
}

fn memory() f32 {
    const f = std.c.fopen("/proc/self/smaps_rollup", "r") orelse return 0;

    defer _ = std.c.fclose(f);

    var buf: [2048]u8 = undefined;
    const n = std.c.fread(&buf, 1, buf.len, f);
    var lines = std.mem.tokenizeScalar(u8, buf[0..n], '\n');

    while (lines.next()) |row| {
        if (!std.mem.startsWith(u8, row, "Pss:")) continue;

        var parts = std.mem.tokenizeAny(u8, row[4..], " \t");
        const kb = std.fmt.parseFloat(f32, parts.next() orelse return 0) catch return 0;

        return kb / 1024;
    }

    return 0;
}

pub var hold = false;
pub var split: [3]f32 = .{ 0, 0, 0 };

pub fn sample(s: Sample, bots: usize, race_finished: bool) void {
    if (!active or screen or hold) return;

    const measuring = if (bazooka_round) frame >= warm_frames else !warming();

    if (measuring and (s.dt > 0.0205 or frame % 60 == 0 or std.c.getenv("DF_BENCH_LOGALL") != null)) {
        var line_buf: [300]u8 = undefined;
        const pt = render.part_tris;
        const slow = std.fmt.bufPrintSentinel(&line_buf, "bench {s} frame {d} dt {d:.1} cpu {d:.1} tris {d}k draws {d} world {d} props {d} cars {d} soldiers {d} fx {d} vehicles {d} riders {d} sim {d:.1} input {d:.1} post {d:.1} scene {d:.1}", .{ if (s.dt > 0.0205) "slow" else "tick", frame, s.dt * 1000, s.cpu, s.tris / 1000, s.draws, pt[0] / 1000, pt[1] / 1000, pt[3] / 1000, pt[4] / 1000, pt[5], render.car_tris / 1000, render.rider_tris / 1000, s.sim, split[0], split[1], split[2] }, 0) catch "";

        rl.TraceLog(rl.LOG_INFO, "%s", slow.ptr);
    }

    const seen_tris = render.part_tris;

    render.part_tris = @splat(0);
    render.car_tris = 0;
    render.rider_tris = 0;

    if (std.c.getenv("DF_BENCH_AT")) |at| {
        var it = std.mem.tokenizeScalar(u8, std.mem.span(at), ',');

        while (it.next()) |item| {
            if ((std.fmt.parseInt(u32, item, 10) catch continue) != frame) continue;

            var name: [64]u8 = undefined;
            const file = std.fmt.bufPrintSentinel(&name, "at_{d}.png", .{frame}, 0) catch "at.png";

            theme.screenshot(file.ptr);
            std.debug.print("bench at {d} parts {any}\n", .{ frame, seen_tris });
            @import("propart.zig").dumpTris();
        }
    }

    if (measuring and count < times.len) {
        times[count] = s.dt;
        count += 1;
        sums.cpu += s.cpu;
        sums.sim += s.sim;
        sums.soldiers += s.soldiers;
        sums.tris += @floatFromInt(s.tris);
        sums.draws += @floatFromInt(s.draws);
        sums.bots += @floatFromInt(bots);

        if (s.gpu) |g| {
            gpu_sum += g;
            gpu_n += 1;
        }
    }

    if (std.c.getenv("DF_BENCH_SHOTS") != null and measuring and !crowded() and (frame - warm_frames) % 150 == 75) {
        var name: [64]u8 = undefined;
        const file = std.fmt.bufPrintSentinel(&name, "{s}_{d}.png", .{ @tagName(list[state.next].map), frame }, 0) catch "shot.png";

        theme.screenshot(file.ptr);
    }

    frame += 1;

    const result = &state.results[state.next];

    if (bazooka_round) {
        if (!race_finished) return;
        result.run = finishStats();
        result.full = result.run;
    } else {
        if (frame == warm_frames or frame == warm_frames + run_frames + crowd_warm) clear();
        if (frame == warm_frames + run_frames) result.run = finishStats();
        if (frame < warm_frames + run_frames + crowd_warm + crowd_frames) return;

        result.full = finishStats();
    }
    result.done = 1;
    result.map = state.next;
    result.load = load_time;
    result.memory = memory();
    state.next = following(state.next + 1);

    if (state.next < list.len) {
        state.armed = 1;
        store();
        relaunch();

        return;
    }

    state.ended = battery();
    store();
    write();
    screen = true;
}

fn line(buf: []u8, len: *usize, comptime fmt: []const u8, args: anytype) void {
    const out = std.fmt.bufPrint(buf[len.*..], fmt, args) catch return;

    len.* += out.len;
}

fn optional(buf: []u8, len: *usize, name: []const u8, v: f32) void {
    if (v < 0) line(buf, len, "\"{s}\":null", .{name}) else line(buf, len, "\"{s}\":{d:.2}", .{ name, v });
}

fn stats(buf: []u8, len: *usize, name: []const u8, s: Stats) void {
    line(buf, len, "\"{s}\":{{\"avg_fps\":{d:.2},\"low1_fps\":{d:.2},\"worst_ms\":{d:.2},\"cpu_ms\":{d:.2},", .{ name, s.fps, s.low, s.worst, s.cpu });
    line(buf, len, "\"median_ms\":{d:.2},\"p95_ms\":{d:.2},\"p99_ms\":{d:.2},", .{ s.median, s.p95, s.p99 });
    optional(buf, len, "gpu_ms", s.gpu);
    line(buf, len, ",\"sim_ms\":{d:.2},\"soldiers_ms\":{d:.2},\"triangles\":{d:.0},\"draws\":{d:.0},\"bots\":{d:.1}}}", .{ s.sim, s.soldiers, s.tris, s.draws, s.bots });
}

fn model(buf: *[92]u8) []const u8 {
    if (!assets.mobile) return "desktop";

    const n = __system_property_get("ro.product.model", buf);

    return if (n > 0) buf[0..@intCast(n)] else "android";
}

fn renderer() []const u8 {
    return if (glGetString(0x1F01)) |s| std.mem.span(s) else "";
}

var report: [16384]u8 = undefined;

fn write() void {
    const buf = &report;
    var len: usize = 0;
    var prop: [92]u8 = @splat(0);
    const override = if (assets.mobile) @import("walkcam.zig").setting("DF_SCALE", "debug.df.scale") orelse 0 else 0;
    const reported_scale = if (override > 0) override else scale;

    line(buf, &len, "{{\n\"device\":\"{s}\",\"gpu\":\"{s}\",\"screen\":[{d},{d}],\"refresh_hz\":{d:.0},\"render_scale\":{d:.2},\"build\":\"{s}\",", .{ model(&prop), renderer(), rl.GetScreenWidth(), rl.GetScreenHeight(), refresh(), reported_scale, info.commit });
    optional(buf, &len, "battery_c_start", state.started);
    line(buf, &len, ",", .{});
    optional(buf, &len, "battery_c_end", state.ended);
    line(buf, &len, ",\n\"maps\":[", .{});

    var first = true;

    for (state.results) |r| {
        if (r.done == 0) continue;

        line(buf, &len, "{s}\n{{\"map\":\"{s}\",\"load_s\":{d:.2},\"memory_mb\":{d:.1},", .{ if (first) "" else ",", @tagName(list[r.map].map), r.load, r.memory });
        stats(buf, &len, "run", r.run);
        line(buf, &len, ",", .{});
        stats(buf, &len, "full_match", r.full);
        line(buf, &len, "}}", .{});
        first = false;
    }

    line(buf, &len, "\n]\n}}\n", .{});

    const p = path(&json_path, "results.json") orelse return;
    const f = std.c.fopen(p.ptr, "wb") orelse return;

    defer _ = std.c.fclose(f);

    _ = std.c.fwrite(buf, 1, len, f);
    rl.TraceLog(rl.LOG_INFO, "benchmark results %s", p.ptr);
}

fn cancelRect(v: theme.View) rl.Rectangle {
    const w = v.sp(220);

    return .{ .x = v.right - w, .y = v.top, .width = w, .height = v.up(v.tap(56)) };
}

pub fn overlay() void {
    const v = theme.view();
    const r = cancelRect(v);
    var buf: [96]u8 = undefined;
    var total: u32 = 0;
    var at: u32 = 0;

    for (0..list.len) |i| {
        if (state.mask & (@as(u32, 1) << @intCast(i)) == 0) continue;

        total += 1;

        if (i <= state.next) at += 1;
    }

    const label = std.fmt.bufPrintSentinel(&buf, "BENCHMARK {d}/{d}  {s}{s}", .{ at, total, list[@min(state.next, list.len - 1)].name, if (crowded()) "  FULL MATCH" else "" }, 0) catch "BENCHMARK";
    const size = v.fs(24);
    const w = @round(theme.measure(theme.bold, label, size)) + v.sp(48);
    const h = v.sp(48);
    const y = v.top + v.sp(52);

    chrome.framed(.{ .x = v.cx() - w / 2, .y = y, .width = w, .height = h }, h * 0.2, @max(1.5, h / 28), kit.cream, theme.fade(kit.navy, 0.94));
    theme.center(theme.bold, label, v.cx(), y + h / 2, size, kit.cream);

    const click = theme.press(theme.tag("benchcancel", 0), kit.hit(r));

    chrome.slim(r, r.height / 56, "CANCEL", .{ .primary = true, .hover = kit.hovering(kit.hit(r)) }, 1);

    if (click or rl.IsKeyPressed(rl.KEY_BACK) or rl.IsKeyPressed(rl.KEY_ESCAPE)) cancel();
}

pub fn results() void {
    const v = theme.view();
    const panel: rl.Rectangle = .{ .x = v.left, .y = v.top, .width = v.width(), .height = v.height() };
    const pad = v.sp(32);
    const title_size = v.fs(40);
    const sub_size = v.fs(22);
    const label_size = v.fs(22);
    const tcap = theme.capHeight(theme.heavy, title_size);
    const scap = theme.capHeight(theme.body, sub_size);
    const lcap = theme.capHeight(theme.heavy, label_size);
    const row = v.sp(48);
    const title_cy = panel.y + pad + tcap / 2;
    const sub_cy = panel.y + pad + tcap + v.sp(12) + scap / 2;
    const label_cy = panel.y + pad + tcap + v.sp(12) + scap + v.sp(24) + lcap / 2;
    const body_top = label_cy + lcap / 2 + v.sp(12);
    const close_h = v.up(v.tap(64));
    const close_y = panel.y + panel.height - pad - close_h;
    const body: rl.Rectangle = .{ .x = panel.x + pad, .y = body_top, .width = panel.width - pad * 2, .height = close_y - v.sp(24) - body_top };
    const columns = [_][:0]const u8{ "Map", "FPS", "1% low", "Worst", "CPU", "GPU", if (bazooka_round) "Race FPS" else "16 bots", "Sim", "Tris", "Draws", "MB", "Load" };

    const s = chrome.scale();

    chrome.dim(1);
    chrome.dialog(panel, s, 1);
    _ = chrome.title(panel.x + pad, title_cy, s, "BENCHMARK RESULTS", 1);

    var info_buf: [200]u8 = undefined;
    var prop: [92]u8 = @splat(0);
    const sub = std.fmt.bufPrintSentinel(&info_buf, "{s}   {s}   {d}x{d} @ {d:.0} Hz   scale {d:.2}   {s}", .{ model(&prop), renderer(), rl.GetScreenWidth(), rl.GetScreenHeight(), refresh(), scale, info.commit }, 0) catch "";

    theme.write(theme.body, sub, panel.x + pad, sub_cy, theme.fit(theme.body, sub, sub_size, panel.width - pad * 2), kit.muted);

    const first = v.down(body.width * 0.18);
    const cell = v.down((body.width - first) / @as(f32, @floatFromInt(columns.len - 1)));

    for (columns, 0..) |c, i| {
        const x = body.x + (if (i == 0) v.sp(16) else first + @as(f32, @floatFromInt(i - 1)) * cell);

        theme.write(theme.bold, c, x, label_cy, label_size, kit.muted);
    }

    var rows: u32 = 0;

    for (state.results) |r| rows += r.done;

    const content = @as(f32, @floatFromInt(rows + 1)) * row;
    const p = theme.pointer;

    if (p.pressed and p.over(body)) drag = p.at.y;

    if (!p.down) drag = null;

    if (drag) |from| {
        scroll += from - p.at.y;
        drag = p.at.y;
    }

    scroll = std.math.clamp(scroll - rl.GetMouseWheelMove() * row, 0, @max(0, content - body.height));

    rl.BeginScissorMode(@intFromFloat(body.x), @intFromFloat(body.y), @intFromFloat(body.width), @intFromFloat(body.height));

    var y = body.y - scroll;
    var sum: Stats = .{ .low = 1e9, .gpu = 0 };
    var n: f32 = 0;

    for (state.results) |r| {
        if (r.done == 0) continue;

        drawRow(body, y, first, cell, list[r.map].name, r.run, r.full, r.memory, r.load, false);
        y += row;
        n += 1;
        sum.fps += r.run.fps;
        sum.low = @min(sum.low, r.run.low);
        sum.worst = @max(sum.worst, r.run.worst);
        sum.cpu += r.run.cpu;
        sum.gpu += r.run.gpu;
        sum.sim += r.full.sim;
        sum.tris += r.run.tris;
        sum.draws += r.run.draws;
        sum.bots += r.full.fps;
    }

    if (n > 0) {
        var full: Stats = .{ .fps = sum.bots / n, .sim = sum.sim / n };
        var mem: f32 = 0;
        var load: f32 = 0;

        for (state.results) |r| {
            mem = @max(mem, r.memory);
            load += r.load;
        }

        sum.fps /= n;
        sum.cpu /= n;
        sum.gpu = if (sum.gpu < 0) -1 else sum.gpu / n;
        sum.tris /= n;
        sum.draws /= n;
        full.low = 0;
        drawRow(body, y, first, cell, "Overall", sum, full, mem, load / n, true);
    }

    rl.EndScissorMode();

    const bw = v.sp(232);
    const close: rl.Rectangle = .{ .x = panel.x + panel.width - pad - bw, .y = close_y, .width = bw, .height = close_h };
    const button: rl.Rectangle = .{ .x = close.x - 90 * s, .y = close.y + (close.height - 56 * s) / 2, .width = close.width, .height = 56 * s };
    const click = theme.press(theme.tag("benchclose", 0), kit.hit(button));

    chrome.slim(button, s, "CLOSE", .{ .primary = true, .hover = kit.hovering(kit.hit(button)) }, 1);

    var file_buf: [360]u8 = undefined;
    const saved = std.fmt.bufPrintSentinel(&file_buf, "Saved to {s}", .{std.mem.sliceTo(&json_path, 0)}, 0) catch "";

    theme.write(theme.body, saved, panel.x + pad + 90 * s, close.y + close.height / 2, theme.fit(theme.body, saved, v.fs(22), button.x - panel.x - pad * 2 - 90 * s), kit.muted);

    shown += 1;

    if (!assets.mobile and shown == 40 and std.c.getenv("DF_BENCH_SHOTS") != null) {
        theme.screenshot("results.png");
        std.c.exit(0);
    }

    const dismissed = if (pads.find()) |id| rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT) else false;

    if (click or dismissed or rl.IsKeyPressed(rl.KEY_BACK) or rl.IsKeyPressed(rl.KEY_ESCAPE)) cancel();
}

fn drawRow(body: rl.Rectangle, y: f32, first: f32, cell: f32, name: [:0]const u8, run: Stats, full: Stats, mem: f32, load: f32, total: bool) void {
    const v = theme.view();
    const face = v.sp(40);
    const mid = y + face / 2;

    chrome.cut(.{ .x = body.x, .y = y, .width = body.width, .height = face }, face * 0.2, if (total) kit.line else theme.mix(kit.navy, kit.cream, 0.045));
    theme.write(theme.bold, name, body.x + v.sp(16), mid, theme.fit(theme.bold, name, v.fs(24), first - v.sp(24)), kit.cream);

    const values = [_]f32{ run.fps, run.low, run.worst, run.cpu, run.gpu, full.fps, full.sim, run.tris / 1000, run.draws, mem, load };

    for (values, 0..) |value, i| {
        var buf: [24]u8 = undefined;
        const text = if (value < 0) "-" else if (i == 7) std.fmt.bufPrintSentinel(&buf, "{d:.0}k", .{value}, 0) catch "" else if (i == 8 or i == 9 or i == 2) std.fmt.bufPrintSentinel(&buf, "{d:.0}", .{value}, 0) catch "" else std.fmt.bufPrintSentinel(&buf, "{d:.1}", .{value}, 0) catch "";

        theme.write(theme.body, text, body.x + first + @as(f32, @floatFromInt(i)) * cell, mid, v.fs(24), kit.cream);
    }
}

const JValue = extern union { l: ?*anyopaque, i: i32 };

const Java = struct {
    env: *const *const [240]?*const anyopaque,
    clazz: ?*anyopaque,

    fn call(j: Java, comptime index: usize, comptime T: type) T {
        return @ptrCast(@alignCast(j.env.*[index].?));
    }

    fn method(j: Java, target: ?*anyopaque, name: [*:0]const u8, signature: [*:0]const u8) ?*anyopaque {
        const class = j.call(31, *const fn (*const anyopaque, ?*anyopaque) callconv(.c) ?*anyopaque)(@ptrCast(j.env), target);

        return j.call(33, *const fn (*const anyopaque, ?*anyopaque, [*:0]const u8, [*:0]const u8) callconv(.c) ?*anyopaque)(@ptrCast(j.env), class, name, signature);
    }

    fn object(j: Java, target: ?*anyopaque, name: [*:0]const u8, signature: [*:0]const u8, args: ?[*]const JValue) ?*anyopaque {
        const id = j.method(target, name, signature) orelse return null;

        return j.call(36, *const fn (*const anyopaque, ?*anyopaque, ?*anyopaque, ?[*]const JValue) callconv(.c) ?*anyopaque)(@ptrCast(j.env), target, id, args);
    }
};

fn java() ?Java {
    const a = activity() orelse return null;
    const attach: *const fn (*const anyopaque, *?*anyopaque, ?*anyopaque) callconv(.c) c_int = @ptrCast(@alignCast(a.vm.*[4].?));
    var raw: ?*anyopaque = null;

    if (attach(@ptrCast(a.vm), &raw, null) != 0) return null;

    return .{ .env = @ptrCast(@alignCast(raw orelse return null)), .clazz = a.clazz };
}

var refresh_hz: f32 = 0;
var refresh_monitor: c_int = -1;

pub fn refresh() f32 {
    if (!assets.mobile) {
        const monitor = rl.GetCurrentMonitor();

        if (monitor != refresh_monitor) {
            refresh_monitor = monitor;
            refresh_hz = @floatFromInt(rl.GetMonitorRefreshRate(monitor));
        }

        return refresh_hz;
    }

    if (refresh_hz > 0) return refresh_hz;

    const j = java() orelse return 0;
    const manager = j.object(j.clazz, "getWindowManager", "()Landroid/view/WindowManager;", null) orelse return 0;
    const display = j.object(manager, "getDefaultDisplay", "()Landroid/view/Display;", null) orelse return 0;
    const id = j.method(display, "getRefreshRate", "()F") orelse return 0;

    refresh_hz = j.call(57, *const fn (*const anyopaque, ?*anyopaque, ?*anyopaque, ?[*]const JValue) callconv(.c) f32)(@ptrCast(j.env), display, id, null);

    return refresh_hz;
}

fn battery() f32 {
    if (!assets.mobile) return -1;

    const j = java() orelse return -1;
    const e: *const anyopaque = @ptrCast(j.env);
    const find = j.call(6, *const fn (*const anyopaque, [*:0]const u8) callconv(.c) ?*anyopaque);
    const text = j.call(167, *const fn (*const anyopaque, [*:0]const u8) callconv(.c) ?*anyopaque);
    const create = j.call(30, *const fn (*const anyopaque, ?*anyopaque, ?*anyopaque, ?[*]const JValue) callconv(.c) ?*anyopaque);
    const get = j.call(33, *const fn (*const anyopaque, ?*anyopaque, [*:0]const u8, [*:0]const u8) callconv(.c) ?*anyopaque);
    const filter_class = find(e, "android/content/IntentFilter") orelse return -1;
    const make = get(e, filter_class, "<init>", "(Ljava/lang/String;)V") orelse return -1;
    const action = [_]JValue{.{ .l = text(e, "android.intent.action.BATTERY_CHANGED") }};
    const filter = create(e, filter_class, make, &action) orelse return -1;
    const register = [_]JValue{ .{ .l = null }, .{ .l = filter } };
    const intent = j.object(j.clazz, "registerReceiver", "(Landroid/content/BroadcastReceiver;Landroid/content/IntentFilter;)Landroid/content/Intent;", &register) orelse return -1;
    const read = j.method(intent, "getIntExtra", "(Ljava/lang/String;I)I") orelse return -1;
    const args = [_]JValue{ .{ .l = text(e, "temperature") }, .{ .i = -10 } };
    const tenths = j.call(51, *const fn (*const anyopaque, ?*anyopaque, ?*anyopaque, ?[*]const JValue) callconv(.c) i32)(e, intent, read, &args);

    return @as(f32, @floatFromInt(tenths)) / 10;
}
