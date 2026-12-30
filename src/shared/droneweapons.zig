const std = @import("std");
const math = @import("math.zig");
const world = @import("world.zig");
const movement = @import("movement.zig");
const drone = @import("drone.zig");
const Vec3 = math.Vec3;

pub const blaster_gap: f32 = 0.1;
pub const blaster_damage: f32 = 10;
pub const heat_per_shot: f32 = 0.04;
pub const cool_rate: f32 = 0.4;
pub const jam_clear: f32 = 0.35;
pub const missile_gap: f32 = 3;
pub const missile_speed: f32 = 46;
pub const missile_turn: f32 = 2.4;
pub const missile_damage: f32 = 60;
pub const missile_splash: f32 = 4;
pub const missile_life: f32 = 3;
pub const missile_lock: f32 = 0.3;
pub const hit_radius: f32 = 0.6;
pub const bot_scale: f32 = 0.42;
pub const strike_bot_scale: f32 = 0.4;
pub const ram_reach: f32 = 1.6;
pub const ram_speed: f32 = 10;
pub const arm_time: f32 = 0.35;

pub const Secondary = enum { missile, detonate };

pub const Gun = struct {
    wait: f32 = 0,
    heat: f32 = 0,
    jammed: bool = false,
    missile_wait: f32 = 0,
    side: bool = false,
    flash: f32 = 0,
    gap: f32 = blaster_gap,
    secondary: Secondary = .missile,

    pub fn of(code: u8) Gun {
        const c = drone.class(code);

        return .{ .gap = c.gap, .secondary = if (c.ram) .detonate else .missile };
    }

    pub fn cool(gun: *Gun, dt: f32, firing: bool) void {
        gun.wait = @max(0, gun.wait - dt);
        gun.missile_wait = @max(0, gun.missile_wait - dt);
        gun.flash = @max(0, gun.flash - dt);

        if (!firing or gun.jammed) gun.heat = @max(0, gun.heat - cool_rate * dt);

        if (gun.jammed and gun.heat <= jam_clear) gun.jammed = false;
    }

    pub fn trigger(gun: *Gun) bool {
        if (gun.jammed or gun.wait > 0) return false;

        gun.wait = gun.gap;
        gun.heat += heat_per_shot;
        gun.side = !gun.side;
        gun.flash = 0.05;

        if (gun.heat >= 1) {
            gun.heat = 1;
            gun.jammed = true;
        }

        return true;
    }

    pub fn launch(gun: *Gun) bool {
        if (gun.missile_wait > 0) return false;

        gun.missile_wait = missile_gap;

        return true;
    }
};

pub const Missile = struct {
    active: bool = false,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    owner: u8 = 0,
    target: ?u8 = null,
    life: f32 = 0,
    smoke: f32 = 0,
};

pub fn blastAt(code: u8, d: f32) f32 {
    const c = drone.class(code);

    if (d >= c.burst) return 0;

    return c.blast * (1 - 0.6 * d / c.burst);
}

pub fn blastScale(code: u8) f32 {
    return drone.class(code).blast / drone.class(drone.kamikaze).blast;
}

pub fn wall(from: Vec3, dir: Vec3, range: f32) f32 {
    if (movement.raycast(world.pieces, from, dir, range)) |h| return h.t;

    return range;
}

pub fn steer(m: *Missile, goal: Vec3, dt: f32) void {
    const speed = m.vel.length();
    const have = m.vel.scale(1 / @max(speed, 1e-3));
    const want = goal.sub(m.pos).normalize();
    const off = std.math.acos(std.math.clamp(have.dot(want), -1, 1));

    if (off < 1e-3) return;

    const k = @min(1, missile_turn * dt / off);

    m.vel = have.lerp(want, k).normalize().scale(speed);
}

test "kamikaze frames carry the detonator and racers fire faster" {
    try std.testing.expectEqual(Secondary.detonate, Gun.of(drone.kamikaze).secondary);
    try std.testing.expectEqual(Secondary.missile, Gun.of(drone.racer).secondary);
    try std.testing.expect(Gun.of(drone.racer).gap < Gun.of(drone.heavy).gap);
    try std.testing.expect(blastAt(drone.kamikaze, 0) > blastAt(drone.kamikaze, 5));
    try std.testing.expect(blastAt(drone.warhead, 7) > 0);
    try std.testing.expectEqual(@as(f32, 0), blastAt(drone.kamikaze, 7));
}
