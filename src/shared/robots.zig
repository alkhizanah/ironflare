const std = @import("std");
const math = @import("math.zig");
const nav = @import("nav.zig");
const world = @import("world.zig");
const botmind = @import("botmind.zig");
const movement = @import("movement.zig");
const survival = @import("survival.zig");
const weapons = @import("weapons.zig");

const Vec3 = math.Vec3;

pub const Kind = enum(u2) { trooper, heavy, runner };

pub const kinds = std.enums.values(Kind).len;
pub const first_look: u8 = 10;
pub const return_s: f32 = 1.8;
pub const retry_s: f32 = 0.25;
pub const patience: u8 = 14;
pub const too_near: f32 = 26;

pub const names = std.enums.directEnumArray(Kind, [:0]const u8, 0, .{ .trooper = "Trooper", .heavy = "Heavy", .runner = "Runner" });

pub const Part = struct { y: f32, r: f32, ahead: f32 = 0 };

pub const Spec = struct {
    hp: f32 = 1,
    walk: f32 = movement.walk_speed,
    front: f32 = 1,
    side: f32 = 1,
    back: f32 = 1,
    head: f32 = 1,
    splash: f32 = 1,
    sturdy: bool = false,
    stagger: f32 = 0.45,
    warn: f32 = 0.5,
    legs: Part = .{ .y = 0.45, .r = 0.3 },
    torso: Part = .{ .y = 1.12, .r = 0.36 },
    top: Part = .{ .y = 1.68, .r = 0.2 },
};

const specs = std.enums.directEnumArray(Kind, Spec, 0, .{
    .trooper = .{},
    .heavy = .{
        .hp = 1.7,
        .walk = 3.3,
        .front = 0.42,
        .side = 0.8,
        .back = 1.9,
        .head = 2.4,
        .splash = 0.9,
        .sturdy = true,
        .stagger = 0.7,
        .warn = 0.75,
        .legs = .{ .y = 0.55, .r = 0.42 },
        .torso = .{ .y = 1.42, .r = 0.52 },
        .top = .{ .y = 1.98, .r = 0.22, .ahead = 0.12 },
    },
    .runner = .{
        .hp = 0.6,
        .walk = 7.2,
        .front = 1.1,
        .side = 1.15,
        .back = 1.3,
        .warn = 0.38,
        .legs = .{ .y = 0.42, .r = 0.3 },
        .torso = .{ .y = 1.02, .r = 0.33 },
        .top = .{ .y = 1.47, .r = 0.2, .ahead = 0.2 },
    },
});

const order = [survival.max_enemies]Kind{ .trooper, .trooper, .trooper, .runner, .trooper, .runner, .heavy, .runner, .heavy };

pub fn of(kind: Kind) Spec {
    return specs[@backingInt(kind)];
}

pub fn lookOf(kind: Kind) u8 {
    return first_look + @as(u8, @backingInt(kind));
}

pub fn kindOf(look: u8) ?Kind {
    return if (look >= first_look and look < first_look + kinds) @fromBackingInt(@intCast(look - first_look)) else null;
}

pub fn slotKind(slot: usize) Kind {
    return order[@min(slot -| survival.crew_slots, order.len - 1)];
}

pub fn next(at: u16, have: [kinds]u8) ?Kind {
    var left = have;

    for (order[0..survival.crowd(at)]) |kind| {
        const n = &left[@backingInt(kind)];

        if (n.* == 0) return kind;

        n.* -= 1;
    }

    return null;
}

pub fn newcomer(at: u16) ?Kind {
    if (at < 2) return null;

    const before = order[0..survival.crowd(at - 1)];

    for (order[before.len..survival.crowd(at)]) |kind| {
        if (std.mem.indexOfScalar(Kind, before, kind) == null) return kind;
    }

    return null;
}

pub fn health(kind: Kind, at: u16) f32 {
    return of(kind).hp * survival.health(at);
}

pub fn warning(kind: Kind, at: u16) f32 {
    return of(kind).warn * @max(0.75, 1.1 - 0.05 * @as(f32, @floatFromInt(at)));
}

pub fn soak(kind: Kind, amount: f32, from: Vec3, at: Vec3, yaw: f32, head: bool, splash: bool) f32 {
    const s = of(kind);

    if (amount >= 1e5) return amount;
    if (splash) return amount * s.splash;
    if (head) return amount * s.head;

    const to: Vec3 = .{ .x = from.x - at.x, .z = from.z - at.z };
    const far = to.length();

    if (far < 0.05) return amount;

    const facing = to.scale(1 / far).dot(math.flatDir(yaw));

    return amount * if (facing > 0.4) s.front else if (facing < -0.3) s.back else s.side;
}

pub fn broke(before: f32, after: f32, whole: f32) bool {
    for ([_]f32{ 0.62, 0.3 }) |at| {
        if (before > whole * at and after <= whole * at and after > 0) return true;
    }

    return false;
}

pub fn persona(kind: Kind, slot: usize) botmind.Persona {
    var p = botmind.persona(slot);

    p.retreat_hp = 0;

    switch (kind) {
        .trooper => {},
        .heavy => {
            p.trait = .aggressive;
            p.reach = 0.85;
            p.hop = 0;
            p.push = 0.5;
            p.tracking = 0.75;
            p.reload_at = 0.1;
        },
        .runner => {
            p.trait = .aggressive;
            p.reach = 0.75;
            p.hop = 0.25;
            p.push = 0.7;
            p.patience = 0.5;
            p.rotate = 0.9;
            p.react = 0.85;
        },
    }

    return p;
}

pub fn drive(kind: Kind, mind: *const botmind.Mind, given: movement.Input, gap: ?f32) movement.Input {
    var in = given;

    in.walk_pace = of(kind).walk;

    switch (kind) {
        .trooper => {},
        .heavy => {
            in.sprint = false;
            in.crouch = false;
            in.right *= 0.4;
        },
        .runner => {
            in.crouch = false;

            const far = gap orelse return in;

            if (far < 7 or @abs(in.forward) + @abs(in.right) < 0.1) return in;

            const beat = mind.time / 0.85 + mind.persona.tracking * 9;
            const stride = @floor(beat);
            const turn = @as(f32, if (chance(stride, 1) < 0.5) -1 else 1) * (0.5 + 0.55 * chance(stride, 2));
            const c = @cos(turn);
            const s = @sin(turn);

            in.forward = given.forward * c - given.right * s;
            in.right = given.forward * s + given.right * c;
            in.sprint = in.sprint and in.forward > 0.5;
            in.jump = in.jump or (far > 11 and beat - stride < 0.1 and chance(stride, 3) > 0.45);
        },
    }

    return in;
}

fn chance(n: f32, salt: f32) f32 {
    const v = @sin(n * 12.9898 + salt * 78.233) * 437.585;

    return v - @floor(v);
}

fn fits(kind: Kind, class: weapons.Class, at: u16) bool {
    return switch (kind) {
        .trooper => switch (class) {
            .pistol => at <= 3,
            .smg, .shotgun => at >= 2,
            .rifle => at >= 3,
            .dmr => at >= 5,
            .sniper => at >= 9,
            else => false,
        },
        .heavy => class == .lmg,
        .runner => switch (class) {
            .pistol => at <= 3,
            .smg => true,
            .shotgun => at >= 5,
            else => false,
        },
    };
}

pub fn weapon(rng: std.Random, kind: Kind, at: u16) u8 {
    var pick: u8 = 0;
    var seen: u32 = 0;

    for (weapons.specs, 0..) |spec, i| {
        if (spec.fire != .hitscan or spec.spinup > 0 or !fits(kind, spec.class, at)) continue;

        seen += 1;

        if (rng.uintLessThan(u32, seen) == 0) pick = @intCast(i);
    }

    return pick;
}

pub const Watcher = struct { pos: Vec3, look: Vec3 };

fn clear(at: Vec3, crew: []const Watcher, relaxed: bool) bool {
    for (crew) |w| {
        const eye = w.pos.add(.{ .y = movement.eye_height });
        const flat = at.sub(w.pos).flatLength();

        if (flat < too_near) return false;
        if (relaxed and flat > 40) {
            const to = at.sub(w.pos);

            if ((to.x * w.look.x + to.z * w.look.z) / flat < 0.1) continue;
        }

        for ([_]f32{ 0.4, 1.9 }) |y| {
            const to = at.add(.{ .y = y }).sub(eye);
            const far = to.length();

            if (far < 110 and movement.raycast(world.pieces, eye, to.scale(1 / far), far - 0.3) == null) return false;
        }
    }

    return true;
}

pub fn place(rng: std.Random, crew: []const Watcher, others: []const Vec3, field: ?*const nav.Field, rim: f32, misses: u8) ?Vec3 {
    if (!nav.ready() or crew.len == 0) return null;

    var tries: u8 = 0;

    while (tries < 12) : (tries += 1) {
        const near = crew[rng.uintLessThan(usize, crew.len)].pos;
        const ang = rng.float(f32) * std.math.tau;
        const far = too_near + 3 + rng.float(f32) * 42;
        const x = std.math.clamp(near.x + @sin(ang) * far, -rim, rim);
        const z = std.math.clamp(near.z + @cos(ang) * far, -rim, rim);
        const at = nav.floorAt(x, z) orelse continue;

        if (field) |f| if (f.valid and !f.reaches(at)) continue;

        for (others) |o| {
            if (o.distance(at) < 3) break;
        } else if (clear(at, crew, misses >= 5)) return at;
    }

    return null;
}

test "robots join in stages and never pass the limit" {
    for (1..40) |i| {
        const at: u16 = @intCast(i);
        var have: [kinds]u8 = @splat(0);
        var total: u16 = 0;

        while (next(at, have)) |kind| {
            have[@backingInt(kind)] += 1;
            total += 1;
        }

        try std.testing.expectEqual(survival.crowd(at), total);
        try std.testing.expect(total <= survival.max_enemies);
        try std.testing.expect(have[@backingInt(Kind.runner)] == 0 or at >= 2);
        try std.testing.expect(have[@backingInt(Kind.heavy)] == 0 or at >= 5);
        try std.testing.expect(have[@backingInt(Kind.heavy)] <= 2);
        try std.testing.expect(100 * health(.heavy, at) <= 255.01);
    }

    try std.testing.expectEqual(Kind.runner, newcomer(2).?);
    try std.testing.expectEqual(Kind.heavy, newcomer(5).?);
    try std.testing.expect(newcomer(4) == null);
}

test "a heavy robot is tough in front and weak behind" {
    const front = soak(.heavy, 100, .{ .z = 10 }, .{}, 0, false, false);
    const back = soak(.heavy, 100, .{ .z = -10 }, .{}, 0, false, false);
    const head = soak(.heavy, 100, .{ .z = 10 }, .{}, 0, true, false);

    try std.testing.expect(front < 50 and back > 150 and head > 200);
    try std.testing.expectEqual(@as(f32, 100), soak(.trooper, 100, .{ .z = 10 }, .{}, 0, false, false));
}

test "robot warning and recovery gates cannot be skipped" {
    var a: survival.Attackers = .{};
    const delay = warning(.heavy, 1);

    try std.testing.expect(!a.allow(3, 1, delay));
    try std.testing.expect(a.warning(3));
    a.tick(delay * 0.5);
    try std.testing.expect(!a.allow(3, 1, delay));
    a.tick(delay * 0.5 + 0.01);
    try std.testing.expect(!a.warning(3));
    try std.testing.expect(a.allow(3, 1, delay));
    a.cancel(3, 0.5);
    try std.testing.expect(!a.allow(3, 1, delay));
    try std.testing.expect(!a.warning(3));
    a.tick(0.6);
    try std.testing.expect(!a.allow(3, 1, delay));
    try std.testing.expect(a.warning(3));
}

test "every robot finds a gun at every level" {
    var prng = std.Random.DefaultPrng.init(3);

    for (std.enums.values(Kind)) |kind| {
        for (1..14) |i| {
            const at: u16 = @intCast(i);
            const spec = weapons.specs[weapon(prng.random(), kind, at)];

            try std.testing.expect(spec.fire == .hitscan and fits(kind, spec.class, at));
        }
    }
}
