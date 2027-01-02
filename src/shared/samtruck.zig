const std = @import("std");
const math = @import("math.zig");
const map = @import("map.zig");
const grid = @import("grid.zig");
const geom = @import("geom.zig");
const terrain = @import("terrain.zig");
const battle_ground = @import("maps/battle_ground.zig");
const floor = @import("floor.zig");
const guided = @import("guided.zig");
const carguns = @import("carguns.zig");

const Vec3 = math.Vec3;
const vec = math.vec;

pub const length: f32 = 8.5;
pub const width: f32 = 3.2;
pub const height: f32 = 2.4;
pub const max_hp: f32 = 520;
pub const max_rounds: u8 = 4;
pub const lock_need: f32 = 2;
pub const lock_near: f32 = 60;
pub const lock_far: f32 = 1700;
pub const lock_cone: f32 = 0.16;
pub const reload_time: f32 = 14;
pub const wreck_time: f32 = 18;
pub const damage: f32 = 1100;

pub const Kind = enum(u8) {
    battle_tank,
    strela,
    t12,
    abrams,
    predator,
    rover,

    pub fn cannon(kind: Kind) bool {
        return kind != .strela and kind != .rover;
    }

    pub fn wheeled(kind: Kind) bool {
        return switch (kind) {
            .strela, .predator, .rover => true,
            else => false,
        };
    }

    pub fn top(kind: Kind) f32 {
        return switch (kind) {
            .predator => 26,
            .rover => 21,
            else => 16,
        };
    }

    pub fn reach(kind: Kind) f32 {
        return if (kind == .rover) 0.45 else lift_high;
    }

    pub fn sink(kind: Kind) f32 {
        return if (kind == .predator) 0.94 else draft;
    }

    pub fn radii(kind: Kind) [2]f32 {
        return switch (kind) {
            .predator => .{ 0.441, 0.53 },
            .rover => .{ 0.589, 0.589 },
            else => .{ wheel_radius, wheel_radius },
        };
    }

    pub fn keel(kind: Kind) [3]f32 {
        const end = @min(2.75, kind.dimensions().z / 2 - 0.45);

        return .{ end, 0, -end };
    }

    pub fn name(kind: Kind) [:0]const u8 {
        return switch (kind) {
            .battle_tank => "Battle Tank",
            .t12 => "T-12 Twin Cannon",
            .abrams => "M1 Abrams",
            .predator => "Predator LTA",
            .rover => "Predator Rover",
            .strela => "9K31 Strela-1",
        };
    }

    pub fn dimensions(kind: Kind) Vec3 {
        return switch (kind) {
            .battle_tank => vec(3.84, 3.05, 7.5),
            .t12 => vec(3.78, 2.4, 6.24),
            .abrams => vec(3.5, 2.55, 7.55),
            .predator => vec(2.85, 2.18, 5.8),
            .rover => vec(3.7, 3.54, 4.8),
            .strela => vec(2.67, 3.5, 6.4),
        };
    }

    pub fn wheelSide(kind: Kind) f32 {
        return switch (kind) {
            .strela => 1.14,
            .predator => 1.126,
            .rover => 1.373,
            else => 1.42,
        };
    }

    pub fn contacts(kind: Kind) [2]f32 {
        return switch (kind) {
            .battle_tank => .{ 2.72, -2.24 },
            .strela => .{ 1.61, -1.882 },
            .t12 => .{ 2.28, -2.39 },
            .abrams => .{ 2.35, -2.15 },
            .predator => .{ 2.016, -2.014 },
            .rover => .{ 1.81, -1.811 },
        };
    }
};

pub const wheel_radius: f32 = 0.615;
pub const tank_salvos: u8 = 2;
pub const cannon_gap = carguns.shell_gap;
pub const tank_rearm: f32 = 1.4;

pub const roster = [_]Kind{ .battle_tank, .t12, .abrams, .predator, .rover, .strela };

pub fn kindOf(slot: usize) Kind {
    return switch (slot % 8) {
        1, 7 => .battle_tank,
        2 => .abrams,
        3 => .t12,
        4 => .predator,
        5 => .rover,
        else => .strela,
    };
}

pub fn fielded(slot: usize) bool {
    return std.mem.indexOfScalar(Kind, &roster, kindOf(slot)) != null;
}

const reverse: f32 = 5;
const push: f32 = 4.2;
const brake: f32 = 11;
const roll_drag: f32 = 1.3;
const rough: f32 = 0.72;
const wheelbase: f32 = 5.3;
const steer_most: f32 = 0.56;
const steer_rate: f32 = 1.1;
const gravity: f32 = 22;
const climb: f32 = 0.75;
const steepest: f32 = 0.62;
pub const draft: f32 = 1.22;
const probe_r: f32 = 0.25;
const keel_r: f32 = 1.45;
const stride: f32 = 0.35;
const still: f32 = 0.6;
const settle_time: f32 = 0.5;
const slew: f32 = 1.7;
const lift_rate: f32 = 1.1;
const lift_low: f32 = 0.02;
const lift_high: f32 = 1.15;
const cannon_low: f32 = -0.15;
const cannon_high: f32 = 0.34;
const sag: f32 = 0.12;
const rise_most: f32 = 6;
const nod_rate: f32 = 9;
const nod_damp: f32 = 0.45;
const nod_most: f32 = 0.05;
const nod_land: f32 = 0.045;
const nod_brake: f32 = 0.0018;

pub const make: guided.Make = .{ .top = 320, .push = 230, .turn = 0.4, .fuel = 7.5, .view = 1.35, .reach = 5 };

pub const Input = struct {
    throttle: f32 = 0,
    steer: f32 = 0,
    brake: bool = false,
};

pub const Truck = struct {
    kind: Kind = .strela,
    active: bool = false,
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    yaw: f32 = 0,
    prev_yaw: f32 = 0,
    pitch: f32 = 0,
    roll: f32 = 0,
    speed: f32 = 0,
    steer: f32 = 0,
    fall: f32 = 0,
    climb: f32 = 0,
    nod: f32 = 0,
    nod_v: f32 = 0,
    rolled: f32 = 0,
    turret: f32 = 0,
    lift: f32 = lift_low,
    parked: f32 = 0,
    hp: f32 = max_hp,
    wreck: f32 = 0,
    recoil: f32 = 0,
    rounds: u8 = max_rounds,
    reload: f32 = 0,
    gap: f32 = 0,
    guided_wait: f32 = 0,
    lock: guided.Lock = .{},

    pub fn missileWait(t: Truck) f32 {
        const refill = if (t.kind.cannon()) tank_rearm else reload_time;
        return @max(t.gap, t.guided_wait, if (t.rounds == 0) refill - t.reload else 0);
    }

    pub fn alive(t: Truck) bool {
        return t.active and t.hp > 0;
    }

    pub fn forward(t: Truck) Vec3 {
        return math.flatDir(t.yaw);
    }

    pub fn center(t: Truck) Vec3 {
        return t.pos.add(.{ .y = t.kind.dimensions().y * 0.57 });
    }

    pub fn steady(t: Truck) bool {
        return t.parked >= settle_time;
    }
};

pub fn spawn(pos: Vec3, yaw: f32) Truck {
    return spawnKind(.strela, pos, yaw);
}

pub fn spawnKind(kind: Kind, pos: Vec3, yaw: f32) Truck {
    return .{
        .kind = kind,
        .active = true,
        .pos = pos,
        .prev = pos,
        .yaw = yaw,
        .prev_yaw = yaw,
        .rounds = if (kind.cannon()) tank_salvos else max_rounds,
    };
}

pub fn wrap(a: f32) f32 {
    return std.math.atan2(@sin(a), @cos(a));
}

fn ground(pieces: []const map.Piece, x: f32, z: f32, y: f32, sink: f32) f32 {
    var best = terrain.height(x, z);
    const box: geom.Rect = .{ .min_x = x - probe_r, .max_x = x + probe_r, .min_z = z - probe_r, .max_z = z + probe_r };
    var near = grid.rect(pieces, box);

    while (near.next()) |pc| {
        const t = pc.shape.topOver(box) orelse continue;

        if (t <= y + climb and t > best) best = t;
    }

    if (floor.height(x, z, y + climb)) |t| best = @max(best, t);

    if (terrain.waterSurface(x, z)) |level| best = @max(best, level - sink);

    return best;
}

fn walled(pieces: []const map.Piece, p: Vec3) bool {
    const box: geom.Rect = .{ .min_x = p.x - keel_r, .max_x = p.x + keel_r, .min_z = p.z - keel_r, .max_z = p.z + keel_r };
    var near = grid.rect(pieces, box);

    while (near.next()) |pc| {
        const t = pc.shape.topOver(box) orelse continue;

        if (t > p.y + climb and pc.shape.bottom() < p.y + height) return true;
    }

    return false;
}

fn closed(pieces: []const map.Piece, p: Vec3, from_y: f32) bool {
    if (@max(@abs(p.x), @abs(p.z)) > terrain.play - keel_r) return true;

    return walled(pieces, vec(p.x, from_y, p.z));
}

fn fits(t: Truck, pieces: []const map.Piece, pos: Vec3, yaw: f32) bool {
    const f = math.flatDir(yaw);
    const rise = @tan(t.pitch);

    for (t.kind.keel()) |k| {
        if (closed(pieces, pos.add(f.scale(k)), pos.y + rise * k)) return false;
    }

    return true;
}

fn rest(t: *Truck, pieces: []const map.Piece, dt: f32, snap: bool) void {
    const f = t.forward();
    const side = vec(f.z, 0, -f.x);
    var front: f32 = 0;
    var back: f32 = 0;
    var left: f32 = 0;
    var right: f32 = 0;

    const axles = t.kind.contacts();
    const wheel_side = t.kind.wheelSide();

    for ([_]f32{ -1, 1 }) |s| {
        for (axles, 0..) |z, i| {
            const p = t.pos.add(f.scale(z)).add(side.scale(s * wheel_side));
            const y = ground(pieces, p.x, p.z, t.pos.y + @tan(t.pitch) * z, t.kind.sink());

            if (i == 0) front += y * 0.5 else back += y * 0.5;
            if (s > 0) left += y * 0.5 else right += y * 0.5;
        }
    }

    const span = axles[0] - axles[1];
    const pitch = std.math.clamp(std.math.atan2(front - back, span), -steepest, steepest);
    const roll = std.math.clamp(std.math.atan2(left - right, wheel_side * 2), -0.5, 0.5);
    const mean = back + (front - back) * (-axles[1] / span);
    const k = if (snap) 1 else 1 - @exp(-dt * @as(f32, if (t.fall == 0) 11 else 1.5));

    t.pitch += (pitch - t.pitch) * k;
    t.roll += (roll - t.roll) * k;

    const support = battle_ground.support(t.pos, t.yaw, t.pitch + (if (snap) 0 else t.nod), t.roll, .{
        vec(wheel_side, 0, axles[0]), vec(wheel_side, 0, axles[1]),
    }, !t.kind.wheeled());
    const y = @max(mean, support);

    if (snap) {
        t.pos.y = y;
        t.fall = 0;
        t.climb = 0;
        t.nod = 0;
        t.nod_v = 0;

        return;
    }

    const lead = std.math.clamp(t.speed * @sin(pitch), -16, rise_most);

    if (t.fall == 0) {
        const fly = t.climb - gravity * dt;

        if (y >= t.pos.y + fly * dt - sag) {
            const next = t.pos.y + lead * dt;

            t.climb += (lead - t.climb) * @min(1, dt * 12);
            t.pos.y = @max(support, next + (y - next) * (1 - @exp(-dt * 16)));

            return;
        }

        t.fall = if (fly == 0) -gravity * dt else fly;
    } else t.fall -= gravity * dt;

    t.pos.y += t.fall * dt;

    if (t.pos.y > y) return;

    t.nod_v -= std.math.clamp((lead - t.fall) * nod_land, 0, 0.6);
    t.pos.y = y;
    t.fall = 0;
    t.climb = lead;
}

fn sway(t: *Truck, push_now: f32, dt: f32) void {
    const want = if (t.fall == 0) std.math.clamp(push_now * nod_brake, -0.02, 0.012) else 0;

    t.nod_v += ((want - t.nod) * nod_rate - 2 * nod_damp * t.nod_v) * nod_rate * dt;
    t.nod = std.math.clamp(t.nod + t.nod_v * dt, -nod_most, nod_most);
}

pub fn settle(t: *Truck, pieces: []const map.Piece) void {
    for (0..3) |_| rest(t, pieces, 0, true);

    t.prev = t.pos;
    t.prev_yaw = t.yaw;
}

pub fn wetness(pos: Vec3) f32 {
    const level = terrain.waterSurface(pos.x, pos.z) orelse return 0;

    return math.clamp01((level - @max(terrain.height(pos.x, pos.z), pos.y - 0.4)) / draft);
}

pub fn free(pieces: []const map.Piece, pos: Vec3, yaw: f32) bool {
    var t = spawn(pos, yaw);

    settle(&t, pieces);

    if (wetness(t.pos) > 0) return false;

    return fits(t, pieces, t.pos, yaw) and @abs(t.pitch) < 0.2 and @abs(t.roll) < 0.2;
}

pub fn drive(t: *Truck, input: Input, pieces: []const map.Piece, dt: f32) void {
    t.prev = t.pos;
    t.prev_yaw = t.yaw;

    const planted = t.fall == 0;
    const before = t.speed;
    const paved = terrain.roadDistance(t.pos.x, t.pos.z) < terrain.road_half + 1;
    const limit = t.kind.top() * (if (paved) @as(f32, 1) else rough);
    const gas = std.math.clamp(input.throttle, -1, 1);

    if (planted) {
        t.speed -= gravity * 0.35 * @sin(t.pitch) * dt;

        if (gas > 0 and t.speed > -0.3) {
            t.speed += gas * push * (1 - math.clamp01(t.speed / limit)) * dt * 1.6;
        } else if (gas < 0 and t.speed < 0.3) {
            t.speed = @max(-reverse, t.speed + gas * push * dt);
        } else if (gas != 0) {
            t.speed = math.approach(t.speed, 0, brake * @abs(gas) * dt);
        } else {
            t.speed = math.approach(t.speed, 0, (roll_drag + gravity * 0.35 * @abs(@sin(t.pitch))) * dt);
        }

        if (input.brake) t.speed = math.approach(t.speed, 0, brake * dt);

        if (t.speed > limit) t.speed = math.approach(t.speed, limit, 5 * dt);
    }

    const want = std.math.clamp(input.steer, -1, 1) * steer_most / (1 + @abs(t.speed) / 14);

    t.steer = math.approach(t.steer, want, steer_rate * dt);
    travel(t, pieces, dt);
    sway(t, (t.speed - before) / dt, dt);
    rest(t, pieces, dt, false);
    t.rolled += t.speed * dt / wheel_radius;
    t.parked = if (@abs(t.speed) < still) t.parked + dt else 0;
}

fn travel(t: *Truck, pieces: []const map.Piece, dt: f32) void {
    const way = t.speed * @cos(t.pitch) * dt;
    const parts = @max(1, @ceil(@abs(way) / stride));
    const step = way / parts;
    const turn = -t.speed * @tan(t.steer) / wheelbase * dt / parts;

    for (0..@intFromFloat(parts)) |_| {
        const yaw = wrap(t.yaw + turn);
        const move = math.flatDir(yaw).scale(step);

        if (fits(t.*, pieces, t.pos.add(move), yaw)) {
            t.pos = t.pos.add(move);
            t.yaw = yaw;

            continue;
        }

        if (!fits(t.*, pieces, t.pos, t.yaw)) {
            const out = t.pos.add(math.flatDir(t.yaw).scale(step));

            if (depth(t.*, pieces, out) < depth(t.*, pieces, t.pos)) {
                t.pos = out;

                continue;
            }
        }

        if (graze(t, pieces, move, dt / parts)) continue;

        const slides = [_]Vec3{ vec(move.x, 0, 0), vec(0, 0, move.z) };
        const first: usize = if (@abs(move.x) > @abs(move.z)) 0 else 1;

        for ([_]usize{ first, 1 - first }) |k| {
            if (slides[k].length() < @abs(step) * 0.35 or !fits(t.*, pieces, t.pos.add(slides[k]), t.yaw)) continue;

            t.pos = t.pos.add(slides[k]);
            t.speed *= 0.97;

            break;
        } else {
            t.speed = 0;

            return;
        }
    }
}

const graze_blunt: f32 = 0.8;
const graze_loss: f32 = 0.35;
const graze_turn: f32 = 0.9;
const pivot_rate: f32 = 0.7;

fn wallFace(t: Truck, pieces: []const map.Piece) ?Vec3 {
    var out: Vec3 = .{};

    for (0..12) |k| {
        const dir = math.flatDir(@as(f32, @floatFromInt(k)) * std.math.pi / 6.0);

        if (fits(t, pieces, t.pos.add(dir.scale(0.5)), t.yaw)) out = out.add(dir);
    }

    return if (out.length() > 0.3) out.normalize() else null;
}

fn graze(t: *Truck, pieces: []const map.Piece, move: Vec3, dt: f32) bool {
    const n = wallFace(t.*, pieces) orelse return false;
    const size = move.length();
    const into = @max(0, -move.dot(n));

    if (size < 1e-6) return false;

    const way = if (move.dot(math.flatDir(t.yaw)) < 0) @as(f32, -1) else 1;
    const blunt = into > size * graze_blunt;
    const along = if (blunt) Vec3{} else move.add(n.scale(into));
    const want = std.math.atan2(along.x * way, along.z * way);
    const turn = if (blunt or @abs(t.speed) < 2) -t.steer / steer_most * pivot_rate * way * dt else std.math.clamp(wrap(want - t.yaw), -graze_turn * dt, graze_turn * dt);

    for ([_]f32{ turn, 0 }) |spin| {
        if (blunt and spin == 0) return false;

        for ([_][2]f32{ .{ 1, 0 }, .{ 1, 0.03 }, .{ 1, 0.08 }, .{ 0.5, 0.1 }, .{ 0, 0.05 }, .{ 0, 0.12 }, .{ 0, 0.25 } }) |k| {
            const to = t.pos.add(along.scale(k[0])).add(n.scale(k[1]));

            if (!fits(t.*, pieces, to, wrap(t.yaw + spin))) continue;

            t.pos.x = to.x;
            t.pos.z = to.z;
            t.yaw = wrap(t.yaw + spin);
            t.speed = if (blunt) 0 else t.speed * (1 - graze_loss * dt);

            return true;
        }
    }

    return false;
}

fn depth(t: Truck, pieces: []const map.Piece, pos: Vec3) usize {
    const f = math.flatDir(t.yaw);
    var n: usize = 0;

    for (t.kind.keel()) |k| n += @intFromBool(closed(pieces, pos.add(f.scale(k)), pos.y + @tan(t.pitch) * k));

    return n;
}

pub const Sight = struct {
    pitch: f32,
    aligned: bool,
};

pub fn trackCannon(t: *Truck, yaw: f32, pitch: f32, dt: f32) Sight {
    const side = @sin(yaw - t.yaw);
    const ahead = @cos(yaw - t.yaw);
    const sp = @sin(t.pitch + t.nod);
    const cp = @cos(t.pitch + t.nod);
    const sr = @sin(t.roll);
    const cr = @cos(t.roll);
    const horizontal = -sr * side - cr * sp * ahead;
    const vertical = cr * cp;
    const slope = std.math.atan2(-horizontal, vertical);
    const span = @sqrt(horizontal * horizontal + vertical * vertical);
    const low = slope + std.math.asin(@sin(cannon_low) / span);
    const high = slope + std.math.asin(@sin(cannon_high) / span);
    const sight = std.math.clamp(pitch, low, high);
    const c = @cos(sight);
    const s = @sin(sight);
    const x = cr * side * c + sr * (cp * s - sp * ahead * c);
    const z = sp * s + cp * ahead * c;
    const heading = std.math.atan2(x, z);
    const elevation = std.math.asin(std.math.clamp(horizontal * c + vertical * s, @sin(cannon_low), @sin(cannon_high)));
    slewTo(t, heading, elevation, dt);
    return .{
        .pitch = sight,
        .aligned = @abs(pitch - sight) < 0.035 and @abs(wrap(heading - t.turret)) < 0.035 and @abs(elevation - t.lift) < 0.035,
    };
}

fn slewTo(t: *Truck, heading: f32, elevation: f32, dt: f32) void {
    const off = wrap(heading - t.turret);

    t.turret = wrap(t.turret + std.math.clamp(off, -slew * dt, slew * dt));
    t.lift = math.approach(t.lift, elevation, lift_rate * dt);
}

pub fn aim(t: *Truck, yaw: f32, pitch: f32, dt: f32) void {
    if (t.kind.cannon()) {
        _ = trackCannon(t, yaw, pitch, dt);
    } else {
        slewTo(t, yaw - t.yaw, std.math.clamp(pitch, lift_low, t.kind.reach()), dt);
    }
}

pub fn idle(t: *Truck, dt: f32) void {
    slewTo(t, 0, lift_low, dt * 0.4);
}

pub fn clock(t: *Truck, dt: f32) void {
    t.gap = if (t.kind.cannon()) carguns.shellDelay(t.gap, dt) else @max(0, t.gap - dt);
    t.guided_wait = @max(0, t.guided_wait - dt);
    t.recoil = @max(0, t.recoil - dt * 3.2);

    const cannon = t.kind.cannon();
    const capacity = if (cannon) tank_salvos else max_rounds;

    if (t.rounds >= capacity) {
        t.rounds = capacity;
        t.reload = 0;

        return;
    }

    t.reload += dt;

    if (t.reload < (if (cannon) tank_rearm else reload_time)) return;

    t.reload = 0;
    t.rounds += 1;
}

pub fn sees(from: Vec3, look: Vec3, at: Vec3) ?f32 {
    const to = at.sub(from);
    const d = to.length();

    if (d < lock_near or d > lock_far) return null;

    const off = guided.angle(look, to);

    return if (off < lock_cone) off else null;
}

pub const Trouble = enum { none, moving, empty, locking, waiting };

pub fn trouble(t: Truck, gunner: bool) Trouble {
    if (t.kind.cannon()) return if (t.gap > 0) .waiting else .none;

    if (t.rounds == 0) return .empty;

    if (!gunner and !t.steady()) return .moving;

    if (!t.lock.full) return .locking;

    return if (t.gap > 0) .waiting else .none;
}

pub fn fireCannon(t: *Truck) bool {
    if (!t.kind.cannon() or !t.alive() or trouble(t.*, false) != .none) return false;

    t.gap = cannon_gap;
    t.recoil = 1;

    return true;
}

pub fn fireTankVolley(t: *Truck) bool {
    if (t.rounds == 0 or t.guided_wait > 0 or !fireCannon(t)) return false;
    t.rounds -= 1;
    t.guided_wait = carguns.gap;
    return true;
}

pub fn fire(t: *Truck, muzzle: Vec3, dir: Vec3, owner: u8, gunner: bool) ?guided.Missile {
    if (t.kind.cannon() or trouble(t.*, gunner) != .none) return null;

    t.rounds -= 1;
    t.gap = carguns.gap;

    return guided.launchMade(.air, make, muzzle, dir.scale(45), owner, t.lock.target);
}

const tick: f32 = 1.0 / 60.0;

test "the truck must stand still to shoot unless a gunner rides along" {
    var t = spawn(.{}, 0);

    t.lock = .{ .target = .{ .jet = 1 }, .held = lock_need, .full = true };
    t.speed = 8;

    try std.testing.expect(trouble(t, false) == .moving);
    try std.testing.expect(trouble(t, true) == .none);

    t.speed = 0;
    t.parked = 1;

    try std.testing.expect(fire(&t, .{}, vec(0, 1, 0), 0, false) != null);
    try std.testing.expect(t.rounds == max_rounds - 1);
    try std.testing.expect(trouble(t, false) == .waiting);
}

test "four missiles, then one comes back at a time" {
    var t = spawn(.{}, 0);

    t.lock = .{ .target = .{ .jet = 1 }, .held = lock_need, .full = true };
    t.parked = 1;

    var fired: usize = 0;

    for (0..600) |_| {
        t.gap = 0;

        if (fire(&t, .{}, vec(0, 1, 0), 0, false) != null) fired += 1;
    }

    try std.testing.expectEqual(@as(usize, max_rounds), fired);

    var s: f32 = 0;

    while (s < reload_time + 0.1) : (s += tick) clock(&t, tick);

    try std.testing.expect(t.rounds == 1);
}

test "a lock takes two seconds" {
    var t = spawn(.{}, 0);

    for (0..115) |_| guided.lockStep(&t.lock, .{ .jet = 0 }, lock_need, tick);

    try std.testing.expect(!t.lock.full);

    for (0..10) |_| guided.lockStep(&t.lock, .{ .jet = 0 }, lock_need, tick);

    try std.testing.expect(t.lock.full);
}

test "only a jet near the middle of the view and in range is seen" {
    const look = vec(0, 0, 1);

    try std.testing.expect(sees(.{}, look, vec(0, 20, 600)) != null);
    try std.testing.expect(sees(.{}, look, vec(300, 20, 600)) == null);
    try std.testing.expect(sees(.{}, look, vec(0, 0, 30)) == null);
    try std.testing.expect(sees(.{}, look, vec(0, 0, 3000)) == null);
}

fn chased(turning: f32, late: f32) f32 {
    var m = guided.launchMade(.air, make, .{}, vec(0, 30, 30), 0, .{ .jet = 0 });
    var at = vec(0, 220, 620);
    var yaw: f32 = 1.4;
    var least: f32 = 1e9;
    var t: f32 = 0;

    while (t < 10 and m.active) : (t += tick) {
        if (at.distance(m.pos) < late) yaw += turning * tick;

        const vel = math.flatDir(yaw).scale(160);

        at = at.add(vel.scale(tick));
        guided.step(&m, at, vel, tick);
        least = @min(least, guided.passed(m, at, vel, tick));
    }

    return least;
}

test "a missile reaches a jet that flies straight and a late hard turn can lose it" {
    try std.testing.expect(chased(0, 500) < make.reach);
    try std.testing.expect(chased(-0.4, 500) < make.reach);
    try std.testing.expect(chased(-0.8, 500) > make.reach + 4);
    try std.testing.expect(chased(-0.8, 90) < make.reach);
}

fn wallAt(z: f32) map.Piece {
    return .{ .shape = .{ .box = .{ .min = vec(-20, 0, z), .max = vec(20, 6, z + 0.4) } } };
}

fn hitWall(speed: f32, steer: f32, step: f32) Truck {
    const pieces = [_]map.Piece{wallAt(20)};

    grid.prepare(&pieces);

    var t = spawn(vec(0, terrain.height(0, 0), 0), 0);

    settle(&t, &pieces);

    var s: f32 = 0;

    while (s < 6) : (s += step) {
        if (s < 0.1) t.speed = speed;

        drive(&t, .{ .throttle = 1, .steer = steer }, &pieces, step);
    }

    return t;
}

test "a wall stops the truck at any speed" {
    for ([_]f32{ 4, 16, 60, 200 }) |speed| {
        for ([_]f32{ 1.0 / 60.0, 1.0 / 20.0 }) |step| {
            const t = hitWall(speed, 0, step);

            try std.testing.expect(t.pos.z < 20 - t.kind.keel()[0]);
            try std.testing.expect(t.pos.z > 8);
        }
    }
}

test "turning into a wall never puts a corner through it" {
    for ([_]f32{ -1, -0.4, 0.4, 1 }) |steer| {
        const t = hitWall(16, steer, tick);

        for (t.kind.keel()) |k| try std.testing.expect(t.pos.add(t.forward().scale(k)).z < 20);
    }
}

test "the truck backs away from a wall" {
    const pieces = [_]map.Piece{wallAt(20)};

    grid.prepare(&pieces);

    var t = spawn(vec(0, terrain.height(0, 0), 0), 0);

    for (0..400) |_| drive(&t, .{ .throttle = 1 }, &pieces, tick);

    const stuck = t.pos.z;

    for (0..180) |_| drive(&t, .{ .throttle = -1 }, &pieces, tick);

    try std.testing.expect(t.pos.z < stuck - 3);
    try std.testing.expect(@abs(t.speed) <= reverse + 0.01);
}

test "the truck slides along a slanted wall and steers off a flat one" {
    var store: [80]map.Piece = undefined;

    for (&store, 0..) |*p, i| {
        const z = @as(f32, @floatFromInt(i)) * 0.6;

        p.* = .{ .shape = .{ .box = .{ .min = vec(3 - z * 0.2, 0, z), .max = vec(4 - z * 0.2, 6, z + 0.6) } } };
    }

    grid.reset();
    defer grid.reset();

    grid.prepare(&store);

    var t = spawn(vec(0, terrain.height(0, 0), 0), 0);

    settle(&t, &store);
    t.speed = 14;

    var least: f32 = 99;

    for (0..150) |_| {
        drive(&t, .{ .throttle = 1 }, &store, tick);
        least = @min(least, t.speed);
    }

    try std.testing.expect(least > 8);
    try std.testing.expect(t.pos.z > 20);

    for ([_]f32{ -1, 1 }) |steer| {
        const pieces = [_]map.Piece{wallAt(20)};

        grid.reset();
        grid.prepare(&pieces);

        var b = spawn(vec(0, terrain.height(0, 0), 0), 0);

        for (0..400) |_| drive(&b, .{ .throttle = 1 }, &pieces, tick);
        for (0..360) |_| drive(&b, .{ .throttle = 1, .steer = steer }, &pieces, tick);

        try std.testing.expect(-b.pos.x * steer > 5);
    }
}

test "Battle Tank berths retain a separate cannon cooldown from Strela missile locks" {
    try std.testing.expectEqual(Kind.strela, kindOf(0));
    try std.testing.expectEqual(Kind.battle_tank, kindOf(1));

    var tank = spawnKind(kindOf(1), .{}, 0);
    tank.speed = 12;
    try std.testing.expectEqual(Trouble.none, trouble(tank, false));
    try std.testing.expect(fire(&tank, .{}, .{ .z = 1 }, 0, false) == null);

    try std.testing.expectEqual(@as(u8, 2), tank.rounds);
    try std.testing.expect(fireCannon(&tank));
    try std.testing.expect(!fireCannon(&tank));
    try std.testing.expectEqual(Trouble.waiting, trouble(tank, false));
    clock(&tank, cannon_gap * 0.5);
    try std.testing.expectEqual(Trouble.waiting, trouble(tank, false));
    clock(&tank, cannon_gap * 0.5);
    try std.testing.expectEqual(@as(f32, 0), tank.recoil);
    try std.testing.expect(fireCannon(&tank));
    try std.testing.expectEqual(Trouble.waiting, trouble(tank, true));
    try std.testing.expectEqual(tank_salvos, tank.rounds);
    tank.rounds = 0;
    clock(&tank, cannon_gap);
    try std.testing.expect(!fireTankVolley(&tank));
    try std.testing.expect(fireCannon(&tank));
    try std.testing.expectEqual(@as(u8, 0), tank.rounds);

    var strela = spawn(.{}, 0);
    try std.testing.expect(!fireCannon(&strela));
    try std.testing.expectEqual(max_rounds, strela.rounds);
}

test "tank sights and barrel agree at every bearing on slopes and at both lift stops" {
    var tank = spawnKind(.battle_tank, .{}, -2.8);
    tank.nod = 0.03;
    for ([_]f32{ -steepest, -0.19, 0, 0.22, steepest }) |pitch| {
        tank.pitch = pitch;
        const forward = math.lookDir(tank.yaw, tank.pitch + tank.nod);
        const side = math.flatDir(tank.yaw + std.math.pi / 2.0);
        const up = forward.cross(side);
        for ([_]f32{ -0.5, 0, 0.5 }) |roll| {
            tank.roll = roll;
            const axle = side.scale(@cos(roll)).add(up.scale(@sin(roll)));
            const roof = forward.cross(axle);
            for (0..12) |step| {
                const yaw = @as(f32, @floatFromInt(step)) * std.math.tau / 12;
                for ([_]f32{ -1.4, -0.14, 0, 0.27, 1.4 }) |wanted| {
                    const sight = trackCannon(&tank, yaw, wanted, 2);
                    const turret = forward.scale(@cos(tank.turret)).add(axle.scale(@sin(tank.turret)));
                    const barrel = turret.scale(@cos(tank.lift)).add(roof.scale(@sin(tank.lift)));
                    try std.testing.expect(barrel.distance(math.lookDir(yaw, sight.pitch)) < 0.00001);
                    try std.testing.expect(tank.lift >= cannon_low - 0.00001 and tank.lift <= cannon_high + 0.00001);
                    if (@abs(wanted) > 1) try std.testing.expect(!sight.aligned);
                }
            }
        }
    }
}

test "tank sights retain the turret slew delay and limited elevation" {
    var tank = spawnKind(.battle_tank, .{}, 0);
    try std.testing.expect(!trackCannon(&tank, 1, 0, tick).aligned);
    try std.testing.expectApproxEqAbs(slew * tick, tank.turret, 0.00001);
    try std.testing.expect(trackCannon(&tank, 1, 0, 1).aligned);
    try std.testing.expectApproxEqAbs(cannon_low, trackCannon(&tank, 1, -1, 1).pitch, 0.00001);
    try std.testing.expectApproxEqAbs(cannon_high, trackCannon(&tank, 1, 1, 1).pitch, 0.00001);
}

test "holding the tank trigger matches the car bazooka across firing and recovery" {
    for ([_]f32{ tick, 0.05 }) |dt| {
        var tank = spawnKind(.battle_tank, .{}, 0);
        var rack: carguns.Rack = .{};

        for (0..600) |step| {
            clock(&tank, dt);
            carguns.clock(&rack, carguns.car, dt);

            if (step < 240 or step >= 450) try std.testing.expectEqual(carguns.shoot(&rack), fireCannon(&tank));
            try std.testing.expectEqual(tank_salvos, tank.rounds);
            try std.testing.expectEqual(rack.shell_wait, tank.gap);
            try std.testing.expectEqual(@as(f32, 0), tank.reload);
        }
    }
}

test "a truck brakes on the way down a hill and flies off a ledge before it falls" {
    const before = terrain.current;

    terrain.current = .town;
    terrain.bakeHeights(std.testing.allocator);
    terrain.current = .facility;
    terrain.configure();

    defer {
        terrain.current = before;
        terrain.configure();
    }

    const pieces = [_]map.Piece{.{ .shape = .{ .box = .{ .min = vec(-20, -2, -60), .max = vec(20, 3, 0) } } }};

    grid.reset();
    defer grid.reset();

    var t = spawn(vec(0, 3, -20), 0);

    settle(&t, &pieces);
    t.pos.y = 3;
    settle(&t, &pieces);
    t.speed = 15;

    var air: f32 = 0;
    var drop: f32 = 0;
    var sink: f32 = 0;
    var nod: f32 = 0;

    for (0..240) |_| {
        const was = t;

        drive(&t, .{ .throttle = 1 }, &pieces, 1.0 / 60.0);
        drop = @max(drop, was.pos.y - t.pos.y);
        nod = @min(nod, t.nod);

        if (t.fall != 0) {
            air += 1.0 / 60.0;
            sink = @max(sink, -t.fall);
        }
    }

    try std.testing.expect(air > 0.25 and air < 0.8);
    try std.testing.expect(sink > 6 and drop < 0.25);
    try std.testing.expect(nod < -0.01 and @abs(t.nod) < 0.01);
    try std.testing.expectApproxEqAbs(terrain.height(t.pos.x, t.pos.z), t.pos.y, 0.05);
}

test "ground missile reload does not interrupt or get reset by the tank cannon" {
    var tank = spawnKind(.battle_tank, .{}, 0);
    try std.testing.expect(fireTankVolley(&tank));
    clock(&tank, cannon_gap);
    try std.testing.expect(!fireTankVolley(&tank));
    try std.testing.expect(fireCannon(&tank));
    clock(&tank, tank_rearm - cannon_gap);
    try std.testing.expectEqual(tank_salvos, tank.rounds);
    try std.testing.expect(!fireTankVolley(&tank));
    clock(&tank, tank.missileWait());
    try std.testing.expect(fireTankVolley(&tank));

    var strela = spawn(.{}, 0);
    strela.lock = .{ .target = .{ .jet = 1 }, .held = lock_need, .full = true };
    try std.testing.expect(fire(&strela, .{}, .{ .z = 1 }, 0, true) != null);
    clock(&strela, 1);
    try std.testing.expect(fire(&strela, .{}, .{ .z = 1 }, 0, true) == null);
    clock(&strela, strela.missileWait());
    try std.testing.expect(fire(&strela, .{}, .{ .z = 1 }, 0, true) != null);
}
