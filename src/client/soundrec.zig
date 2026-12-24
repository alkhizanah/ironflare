const std = @import("std");
const builtin = @import("builtin");
const rl = @import("raylib");

const channels = 4;

pub var on = false;
var path: [*:0]const u8 = "";
var tape: []f32 = &.{};
var used = std.atomic.Value(usize).init(0);
var heard = std.atomic.Value(usize).init(0);
var due: f64 = -1;
var late: f64 = 0;
var saved = false;
var calls: f64 = 0;
var spent: f64 = 0;
var worst: f64 = 0;
var slow: u32 = 0;
const rate: f64 = 48000;

const Clock = extern struct { t: f64, tid: c_int };

var clock: ?*volatile Clock = null;

pub fn setup() bool {
    path = std.c.getenv("DF_AUDIOREC") orelse return false;

    const seconds = if (std.c.getenv("DF_AUDIOREC_SECS")) |s| std.fmt.parseFloat(f64, std.mem.sliceTo(s, 0)) catch 40 else 40;

    tape = std.heap.page_allocator.alloc(f32, @as(usize, @intFromFloat(seconds * rate)) * channels) catch return false;
    @memset(tape, 0);

    if (std.c.getenv("DF_AUDIOCLOCK")) |s| clock = @ptrFromInt(std.fmt.parseInt(usize, std.mem.sliceTo(s, 0), 10) catch 0);

    on = true;

    return true;
}

pub fn before(out: []const f32) void {
    if (clock) |c| {
        if (c.tid == 0) c.tid = @intCast(std.Thread.getCurrentId());
    }

    copy(out, 0);
}

pub fn after(out: []f32) void {
    const frames = out.len / 2;

    copy(out, 2);
    _ = used.fetchAdd(frames, .monotonic);
    _ = heard.fetchAdd(frames, .release);
    @memset(out, 0);
}

fn copy(out: []const f32, side: usize) void {
    const from = used.load(.monotonic);

    for (0..out.len / 2) |i| {
        const k = (from + i) * channels + side;

        if (k + 1 >= tape.len) return;

        tape[k] = out[i * 2];
        tape[k + 1] = out[i * 2 + 1];
    }
}

pub fn time() f64 {
    return if (on) now() else rl.GetTime();
}

pub fn now() f64 {
    return @as(f64, @floatFromInt(heard.load(.acquire))) / rate;
}

pub fn begin() void {
    used.store(0, .monotonic);
    heard.store(0, .release);
    due = 0;
}

pub fn pace(dt: f32) void {
    if (!on) return;

    if (due < 0) begin();

    due += dt;

    if (clock) |c| c.t += dt;

    if (now() > due + 0.05) {
        late += now() - due;
        due = now();
    }

    while (now() < due) rl.WaitTime(0.0005);

    if (used.load(.monotonic) * channels >= tape.len) {
        save();
        std.c.exit(0);
    }
}

fn busy() f64 {
    if (builtin.os.tag != .linux) return rl.GetTime();

    var ts: std.os.linux.timespec = undefined;

    _ = std.os.linux.clock_gettime(.THREAD_CPUTIME_ID, &ts);

    return @as(f64, @floatFromInt(ts.sec)) + @as(f64, @floatFromInt(ts.nsec)) / 1e9;
}

pub fn start() f64 {
    return if (on) busy() else 0;
}

pub fn finish(began: f64) void {
    if (!on or saved) return;

    const took = (busy() - began) * 1000;

    calls += 1;
    spent += took;
    worst = @max(worst, took);

    if (took > 1) slow += 1;
}

pub fn save() void {
    if (!on or saved) return;

    saved = true;

    const frames = @min(used.load(.monotonic) * channels, tape.len) / channels;

    _ = rl.SaveFileData(path, tape.ptr, @intCast(frames * channels * 4));
    std.debug.print("AUDIOREC {s} {d:.1} s, late {d:.2} s, update mean {d:.3} ms worst {d:.2} ms, {d} of {d} over 1 ms\n", .{ path, @as(f64, @floatFromInt(frames)) / rate, late, spent / @max(calls, 1), worst, slow, calls });
}
