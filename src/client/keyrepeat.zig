const std = @import("std");

pub const delay: f32 = 0.4;
pub const rate: f32 = 0.03;

pub const Repeat = struct {
    held: f32 = 0,
    due: f32 = delay,
    on: bool = false,

    pub fn tick(r: *Repeat, down: bool, dt: f32) u32 {
        if (!down) {
            r.* = .{};

            return 0;
        }

        if (!r.on) {
            r.on = true;

            return 1;
        }

        r.held += dt;

        var count: u32 = 0;

        while (r.held >= r.due and count < 16) {
            r.due += rate;
            count += 1;
        }

        return count;
    }
};

pub const release_grace: f32 = 0.07;

pub const Hold = struct {
    up: f32 = release_grace,

    pub fn tick(h: *Hold, down: bool, dt: f32) bool {
        if (down) {
            h.up = 0;

            return true;
        }

        h.up += dt;

        return h.up < release_grace;
    }
};

const testing = std.testing;

const total = struct {
    fn over(fps: f32, seconds: f32) u32 {
        var r: Repeat = .{};
        var sum: u32 = 0;
        var t: f32 = 0;

        while (t < seconds) : (t += 1 / fps) sum += r.tick(true, 1 / fps);

        return sum;
    }
};

test "first press deletes once and waits for the delay" {
    var r: Repeat = .{};

    try testing.expectEqual(@as(u32, 1), r.tick(true, 0.016));
    try testing.expectEqual(@as(u32, 0), r.tick(true, 0.2));
    try testing.expectEqual(@as(u32, 0), r.tick(true, 0.15));
}

test "repeat rate does not depend on frame rate" {
    const a = total.over(30, 1.4);
    const b = total.over(60, 1.4);
    const c = total.over(120, 1.4);

    try testing.expect(a >= 32 and a <= 36);
    try testing.expect(b >= 32 and b <= 36);
    try testing.expect(c >= 32 and c <= 36);
}

test "release stops and resets" {
    var r: Repeat = .{};

    _ = r.tick(true, 0.016);
    _ = r.tick(true, 0.5);

    try testing.expectEqual(@as(u32, 0), r.tick(false, 0.016));
    try testing.expectEqual(@as(u32, 1), r.tick(true, 0.016));
    try testing.expectEqual(@as(u32, 0), r.tick(true, 0.1));
}

test "a held button starts off and turns on at once" {
    var h: Hold = .{};

    try testing.expect(!h.tick(false, 0.026));
    try testing.expect(h.tick(true, 0.026));
}

test "a one or two frame dropout while held is bridged" {
    var h: Hold = .{};

    _ = h.tick(true, 0.026);

    try testing.expect(h.tick(false, 0.026));
    try testing.expect(h.tick(false, 0.026));
    try testing.expect(h.tick(true, 0.026));
}

test "a real release ends within the grace at any frame rate" {
    for ([_]f32{ 1.0 / 30.0, 1.0 / 60.0, 1.0 / 144.0 }) |dt| {
        var h: Hold = .{};
        var t: f32 = 0;

        _ = h.tick(true, dt);

        while (h.tick(false, dt)) t += dt;

        try testing.expect(t < release_grace);
    }
}
