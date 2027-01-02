const std = @import("std");
const info = @import("build_info");

pub const max_workers = 4;

const Task = *const fn (context: *anyopaque, index: usize) void;

const Batch = struct {
    task: Task,
    context: *anyopaque,
};

const Ticket = packed struct(u64) {
    index: u20,
    count: u20,
    round: u24,
};

const io = std.Io.Threaded.global_single_threaded.io();

pub var enabled = true;

var worker_count: usize = 0;
var batch: Batch = undefined;
var round = std.atomic.Value(u32).init(0);
var ticket = std.atomic.Value(u64).init(0);
var done = std.atomic.Value(u32).init(0);

pub fn start(workers: usize) void {
    if (!info.threads or worker_count > 0) return;

    for (0..@min(workers, max_workers)) |_| {
        const thread = std.Thread.spawn(.{ .stack_size = 1024 * 1024 }, work, .{}) catch break;

        thread.detach();
        worker_count += 1;
    }
}

pub fn threads() usize {
    return if (enabled) worker_count + 1 else 1;
}

pub fn each(count: usize, context: anytype, comptime task: fn (@TypeOf(context), usize) void) void {
    const C = @TypeOf(context);
    const wrap = struct {
        fn run(raw: *anyopaque, index: usize) void {
            task(@as(C, @ptrCast(@alignCast(raw))), index);
        }
    };

    if (!enabled or worker_count == 0 or count < 2 or count >= 1 << 20) {
        for (0..count) |i| task(context, i);

        return;
    }

    const next_round = round.load(.monotonic) +% 1;

    batch = .{ .task = wrap.run, .context = @ptrCast(@constCast(context)) };
    done.store(0, .monotonic);
    ticket.store(@bitCast(Ticket{ .index = 0, .count = @intCast(count), .round = @truncate(next_round) }), .release);
    round.store(next_round, .release);
    io.futexWake(u32, &round.raw, max_workers);
    share(@truncate(next_round));

    while (true) {
        const finished = done.load(.acquire);

        if (finished == count) return;

        io.futexWaitUncancelable(u32, &done.raw, finished);
    }
}

fn share(wanted: u24) void {
    var seen = ticket.load(.acquire);

    while (true) {
        const t: Ticket = @bitCast(seen);

        if (t.round != wanted or t.index >= t.count) return;

        var claimed = t;

        claimed.index += 1;

        if (ticket.cmpxchgWeak(seen, @bitCast(claimed), .acq_rel, .acquire)) |now| {
            seen = now;

            continue;
        }

        batch.task(batch.context, t.index);

        if (done.fetchAdd(1, .acq_rel) + 1 == t.count) io.futexWake(u32, &done.raw, 1);

        seen = ticket.load(.acquire);
    }
}

fn work() void {
    var seen: u32 = round.load(.acquire);

    while (true) {
        var now = round.load(.acquire);

        while (now == seen) {
            io.futexWaitUncancelable(u32, &round.raw, seen);
            now = round.load(.acquire);
        }

        seen = now;
        share(@truncate(now));
    }
}

extern "c" fn sched_setaffinity(pid: c_int, size: usize, mask: *const [16]u8) c_int;

extern "c" fn setpriority(which: c_int, who: c_uint, nice: c_int) c_int;

pub fn background() void {
    if (@import("builtin").os.tag != .linux) return;

    pin(0xffff);
    _ = setpriority(0, 0, 8);
}

pub fn pin(mask: u16) void {
    if (@import("builtin").os.tag != .linux) return;

    var set: [16]u8 = @splat(0);

    set[0] = @truncate(mask);
    set[1] = @truncate(mask >> 8);
    _ = sched_setaffinity(0, set.len, &set);
}

pub fn fastCores() u16 {
    var best: u64 = 0;
    var mask: u16 = 0xffff;

    for (0..16) |cpu| {
        var path: [80]u8 = undefined;
        var text: [64]u8 = undefined;
        const max_path = std.fmt.bufPrintSentinel(&path, "/sys/devices/system/cpu/cpu{d}/cpufreq/cpuinfo_max_freq", .{cpu}, 0) catch break;
        const max = std.fmt.parseInt(u64, readSmall(max_path, &text), 10) catch continue;

        if (max < best) continue;

        const group_path = std.fmt.bufPrintSentinel(&path, "/sys/devices/system/cpu/cpu{d}/cpufreq/related_cpus", .{cpu}, 0) catch break;
        var group: u16 = 0;
        var it = std.mem.tokenizeScalar(u8, readSmall(group_path, &text), ' ');

        while (it.next()) |word| {
            const k = std.fmt.parseInt(u4, word, 10) catch continue;

            group |= @as(u16, 1) << k;
        }

        if (group == 0) continue;

        if (max > best) {
            best = max;
            mask = group;
        } else if (@popCount(mask) < 4) {
            mask |= group;
        }
    }

    return mask;
}

fn readSmall(path: [:0]const u8, buf: []u8) []const u8 {
    const file = std.c.fopen(path.ptr, "rb") orelse return "";

    defer _ = std.c.fclose(file);

    const n = std.c.fread(buf.ptr, 1, buf.len, file);

    return std.mem.trim(u8, buf[0..n], " \n");
}
