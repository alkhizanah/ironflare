const std = @import("std");
const api = @import("maps/api.zig");
const vehicle = @import("vehicle.zig");
const rush = @import("rush.zig");

pub const max_bends = 32;

pub const Grade = enum(u8) { gentle, medium, sharp, hairpin };

pub const Bend = struct {
    from: f32,
    entry: f32,
    to: f32,
    radius: f32,
    turn: f32,
    grade: Grade,

    pub fn right(b: Bend) bool {
        return b.turn > 0;
    }

    pub fn posted(b: Bend) bool {
        return b.grade != .gentle or b.radius < tight_radius;
    }
};

const half_window = 3;
const slight: f32 = 1.0 / 250.0;
const join_gap: f32 = 24;
const least_turn: f32 = std.math.degreesToRadians(15);
const tight_radius: f32 = 66;

pub const Course = struct {
    items: [max_bends]Bend = undefined,
    count: usize = 0,
    length: f32 = 0,
    spacing: f32 = 1,

    pub fn list(c: *const Course) []const Bend {
        return c.items[0..c.count];
    }

    pub fn ahead(c: *const Course, distance: f32, to: f32) f32 {
        return @mod(to - distance, c.length);
    }

    pub fn scan(route: *const api.Route) Course {
        const n = route.samples.len;
        var c: Course = .{ .length = route.spacing * @as(f32, @floatFromInt(n)), .spacing = route.spacing };

        if (n < 32) return c;

        var origin: usize = 0;

        while (origin < n and @abs(curvature(route, origin)) > slight) origin += 1;

        if (origin == n) return c;

        var k: usize = 0;

        while (k < n) {
            const first = curvature(route, origin + k);

            if (@abs(first) <= slight) {
                k += 1;

                continue;
            }

            const start = k;
            var turn: f32 = 0;
            var peak: f32 = 0;

            while (k < n) : (k += 1) {
                const bow = curvature(route, origin + k);

                if (@abs(bow) <= slight or bow * first < 0) break;

                turn += bow * route.spacing;
                peak = @max(peak, @abs(bow));
            }

            c.add(route, origin, start, k, turn, peak);
        }

        var kept: usize = 0;

        for (c.items[0..c.count]) |b| {
            if (@abs(b.turn) < least_turn) continue;

            c.items[kept] = b;
            c.items[kept].grade = gradeOf(b.radius, @abs(b.turn));
            kept += 1;
        }

        c.count = kept;
        std.mem.sort(Bend, c.items[0..kept], {}, struct {
            fn before(_: void, a: Bend, b: Bend) bool {
                return a.entry < b.entry;
            }
        }.before);

        return c;
    }

    fn add(c: *Course, route: *const api.Route, origin: usize, start: usize, end: usize, turn: f32, peak: f32) void {
        const from = route.spacing * @as(f32, @floatFromInt(origin + start));
        const to = route.spacing * @as(f32, @floatFromInt(origin + end));

        if (c.count > 0) {
            const last = &c.items[c.count - 1];

            if (last.turn * turn > 0 and from - last.to < join_gap) {
                last.to = to;
                last.turn += turn;

                if (1 / peak < last.radius) last.radius = 1 / peak;

                return;
            }
        }

        if (c.count == max_bends) return;

        var entry = start;

        while (@abs(curvature(route, origin + entry)) < peak * 0.6) entry += 1;

        c.items[c.count] = .{
            .from = from,
            .entry = @mod(route.spacing * @as(f32, @floatFromInt(origin + entry)), c.length),
            .to = to,
            .radius = 1 / peak,
            .turn = turn,
            .grade = .gentle,
        };
        c.count += 1;
    }
};

fn curvature(route: *const api.Route, i: usize) f32 {
    const n = route.samples.len;
    const a = heading(route, i + n - half_window);
    const b = heading(route, i + half_window);
    const turn = std.math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1]);

    return turn / (2 * half_window * route.spacing);
}

fn heading(route: *const api.Route, i: usize) [2]f32 {
    const n = route.samples.len;
    const a = route.samples[(i + n - 1) % n];
    const b = route.samples[(i + 1) % n];

    return .{ b.x - a.x, b.z - a.z };
}

fn gradeOf(radius: f32, turn: f32) Grade {
    const degrees = std.math.radiansToDegrees(turn);

    if (degrees > 135 and radius < 90) return .hairpin;
    if (degrees > 60 and radius < 66) return .sharp;
    if (degrees > 28 and radius < 80) return .medium;
    if (degrees > 60 and radius < 100) return .medium;

    return .gentle;
}

const gravity: f32 = 22;
const easy_grip: f32 = 0.88;
const full_grip: f32 = 1.05;
const easy_play: f32 = 1;
const full_play: f32 = 6;
const easy_brake: f32 = 0.7;
const notice: f32 = 2;
const brake_reaction: f32 = 0.6;
const chain_time: f32 = 1.5;
const slowest: f32 = 12;

fn holds(kind: u8, bend: Bend, share: f32, play: f32) f32 {
    const spare = play / (1 - @cos(@min(@abs(bend.turn), std.math.pi) * 0.5));

    return @sqrt(share * gravity * vehicle.race_setups[kind].grip * (bend.radius + spare));
}

pub fn easySpeed(kind: u8, bend: Bend) f32 {
    return holds(kind, bend, easy_grip, easy_play);
}

pub fn fullSpeed(kind: u8, bend: Bend) f32 {
    return holds(kind, bend, full_grip, full_play);
}

pub const Car = struct {
    kind: u8,
    distance: f32,
    speed: f32,
    tier: rush.Tier = .off,

    fn arriving(car: Car, gap: f32) f32 {
        const setup = vehicle.race_setups[car.kind];
        const boost = rush.tune(car.tier);
        const top = setup.top * boost.top;

        if (car.speed >= top) return car.speed;

        return @min(top, @sqrt(car.speed * car.speed + 2 * (setup.drive * 0.7 + boost.force * 0.5) * gap));
    }

    fn braking(car: Car, want: f32) f32 {
        return @max(0, (car.speed * car.speed - want * want) / (2 * vehicle.race_setups[car.kind].brake * easy_brake));
    }

    pub fn lead(car: Car, bend: Bend) f32 {
        return car.speed * notice + car.braking(easySpeed(car.kind, bend));
    }

    fn slows(car: Car, bend: Bend, gap: f32) bool {
        return car.arriving(gap) > easySpeed(car.kind, bend);
    }
};

pub const Pace = enum { fine, fast, brake };

pub const Warning = struct {
    bend: Bend,
    gap: f32,
    near: f32,
    pace: Pace,
    next: ?Bend,
};

pub const Watch = struct {
    held: ?usize = null,
    gap: f32 = 0,
    from: f32 = 1,

    pub fn update(w: *Watch, c: *const Course, car: Car) ?Warning {
        if (c.count == 0 or car.speed < slowest) {
            w.held = null;

            return null;
        }

        if (w.held) |i| {
            const gap = c.ahead(car.distance, c.items[i].entry);

            if (gap <= w.gap + 5) {
                w.gap = gap;

                return w.tell(c, car, i);
            }

            w.held = null;
        }

        const i = soonest(c, car) orelse return null;

        w.held = i;
        w.gap = c.ahead(car.distance, c.items[i].entry);
        w.from = @max(w.gap, 1);

        return w.tell(c, car, i);
    }

    fn tell(w: *const Watch, c: *const Course, car: Car, i: usize) Warning {
        const bend = c.items[i];
        const full = fullSpeed(car.kind, bend);
        const fast = car.speed > easySpeed(car.kind, bend);
        const late = car.speed > full and w.gap < car.braking(full) + car.speed * brake_reaction;

        return .{
            .bend = bend,
            .gap = w.gap,
            .near = std.math.clamp(1 - w.gap / w.from, 0, 1),
            .pace = if (late) .brake else if (fast) .fast else .fine,
            .next = following(c, car, i),
        };
    }
};

fn soonest(c: *const Course, car: Car) ?usize {
    var best: ?usize = null;
    var least = std.math.inf(f32);

    for (c.list(), 0..) |bend, i| {
        const gap = c.ahead(car.distance, bend.entry);

        if (gap >= least or gap > car.lead(bend) or !car.slows(bend, gap)) continue;

        least = gap;
        best = i;
    }

    const found = best orelse return null;

    for (c.list(), 0..) |bend, i| {
        const gap = c.ahead(car.distance, bend.entry);

        if (gap >= least or !bend.posted() or bend.right() == c.items[found].right()) continue;

        least = gap;
        best = i;
    }

    return best;
}

fn following(c: *const Course, car: Car, i: usize) ?Bend {
    if (c.count < 2) return null;

    const bend = c.items[i];
    const next = c.items[(i + 1) % c.count];
    const between = c.ahead(@mod(bend.to, c.length), next.entry);
    const through = @min(car.arriving(c.ahead(car.distance, bend.entry)), fullSpeed(car.kind, bend));

    if (between > through * chain_time) return null;

    const leaving: Car = .{ .kind = car.kind, .distance = 0, .speed = through, .tier = car.tier };

    return if (leaving.slows(next, between)) next else null;
}

const registry = @import("maps/registry.zig");
const tracks = [_]*const api.Route{ registry.get(.desert_race).?.route.?, registry.get(.forest_race).?.route.? };

test "bends are found in order with a grade from the centre line" {
    const frontier = Course.scan(tracks[0]);
    const forest = Course.scan(tracks[1]);

    try std.testing.expectEqual(@as(usize, 9), frontier.count);
    try std.testing.expectEqual(@as(usize, 8), forest.count);
    try std.testing.expectEqual(Grade.sharp, frontier.items[8].grade);
    try std.testing.expect(!frontier.items[5].right());

    const grades = [_]Grade{ .gentle, .sharp, .hairpin, .hairpin, .gentle, .medium, .gentle, .sharp };

    for (forest.list(), grades) |bend, grade| try std.testing.expectEqual(grade, bend.grade);

    try std.testing.expect(!forest.items[2].right() and forest.items[3].right());
}

test "every bend that needs braking is announced in time to brake for it" {
    for (tracks) |track| {
        const c = Course.scan(track);

        for (0..vehicle.race_setups.len) |k| {
            const kind: u8 = @intCast(k);

            for ([_]rush.Tier{ .off, .blue, .orange }) |tier| {
                const speed = vehicle.race_setups[kind].top * rush.tune(tier).top;

                for (c.list(), 0..) |bend, i| {
                    const need = easySpeed(kind, bend);

                    if (speed <= need) continue;

                    const run = (speed * speed - need * need) / (2 * vehicle.race_setups[kind].brake);
                    var watch: Watch = .{};
                    var gap: f32 = 400;
                    var seen: f32 = 0;

                    while (gap > 0) : (gap -= speed / 60) {
                        const say = watch.update(&c, .{ .kind = kind, .distance = @mod(bend.entry - gap, c.length), .speed = speed, .tier = tier }) orelse continue;
                        const next = if (say.next) |n| n.entry == bend.entry else false;

                        if (seen == 0 and (watch.held == i or next)) seen = gap;
                    }

                    try std.testing.expect(seen > run + speed * 0.5);
                }
            }
        }
    }
}

test "a bend that holds at the car's speed stays quiet" {
    for (tracks) |track| {
        const c = Course.scan(track);

        for (c.list()) |bend| {
            var watch: Watch = .{};
            const car: Car = .{ .kind = 0, .distance = @mod(bend.entry - 20, c.length), .speed = 25 };

            try std.testing.expect(watch.update(&c, car) == null);
        }
    }
}

test "a warning never flickers on the way to its bend" {
    const c = Course.scan(tracks[1]);
    var watch: Watch = .{};
    var distance: f32 = 1160 - 220;
    var changes: u32 = 0;
    var on = false;

    while (distance < 1158) : (distance += 1) {
        const speed: f32 = 60 - 14 * std.math.clamp((distance - 1000) / 100, 0, 1);
        const now = watch.update(&c, .{ .kind = 8, .distance = distance, .speed = speed }) != null;

        if (now != on) changes += 1;

        on = now;
    }

    try std.testing.expect(on);
    try std.testing.expectEqual(@as(u32, 1), changes);
}

test "a left before a slower right is shown first with the right beside it" {
    const c = Course.scan(tracks[0]);
    var watch: Watch = .{};
    const say = watch.update(&c, .{ .kind = 8, .distance = 565, .speed = 63 }).?;

    try std.testing.expect(!say.bend.right());
    try std.testing.expect(say.next.?.right());
}
