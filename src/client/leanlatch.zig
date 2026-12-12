const std = @import("std");

pub const Latch = struct {
    on: bool = false,
    was_down: bool = false,
    pending: bool = false,

    pub fn feed(l: *Latch, down: bool) void {
        if (down and !l.was_down) l.pending = !l.pending;

        l.was_down = down;
    }

    pub fn step(l: *Latch, clear: bool) bool {
        const flip = l.pending;

        l.pending = false;

        if (clear) {
            l.on = false;

            return false;
        }

        if (flip) l.on = !l.on;

        return l.on;
    }

    pub fn reset(l: *Latch) void {
        l.* = .{ .was_down = l.was_down };
    }
};

const testing = std.testing;

const run = struct {
    fn frames(l: *Latch, down: bool, n: usize) bool {
        var out = false;

        for (0..n) |_| {
            l.feed(down);
            out = l.step(false);
        }

        return out;
    }
};

test "a press turns lean on and it stays on after release" {
    var l: Latch = .{};

    try testing.expect(run.frames(&l, true, 1));
    try testing.expect(run.frames(&l, true, 20));
    try testing.expect(run.frames(&l, false, 200));
}

test "a second press turns lean off" {
    var l: Latch = .{};

    _ = run.frames(&l, true, 5);
    _ = run.frames(&l, false, 30);

    try testing.expect(!run.frames(&l, true, 1));
    try testing.expect(!run.frames(&l, true, 10));
    try testing.expect(!run.frames(&l, false, 30));
}

test "holding the button does not flicker" {
    var l: Latch = .{};

    for (0..300) |_| try testing.expect(run.frames(&l, true, 1));
}

test "a one frame tap between ticks still toggles" {
    var l: Latch = .{};

    l.feed(true);
    l.feed(false);
    l.feed(false);

    try testing.expect(l.step(false));
    try testing.expect(l.step(false));
}

test "losing input for a while keeps lean on" {
    var l: Latch = .{};

    _ = run.frames(&l, true, 1);

    try testing.expect(run.frames(&l, false, 600));
}

test "leaving the car clears lean and a held button does not relatch" {
    var l: Latch = .{};

    _ = run.frames(&l, true, 1);
    _ = run.frames(&l, false, 1);

    l.feed(true);

    try testing.expect(!l.step(true));
    try testing.expect(!run.frames(&l, true, 5));
    try testing.expect(!run.frames(&l, false, 1));
    try testing.expect(run.frames(&l, true, 1));
}

test "a crash clears lean" {
    var l: Latch = .{};

    _ = run.frames(&l, true, 1);
    _ = run.frames(&l, false, 10);

    try testing.expect(!l.step(true));
    try testing.expect(!run.frames(&l, false, 10));
}

test "reset keeps a held button from relatching" {
    var l: Latch = .{};

    _ = run.frames(&l, true, 1);
    l.reset();

    try testing.expect(!run.frames(&l, true, 3));
    try testing.expect(!run.frames(&l, false, 1));
}
