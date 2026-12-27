const std = @import("std");
const math = @import("math.zig");
const weapons = @import("weapons.zig");

const Vec3 = math.Vec3;
const Rarity = weapons.Rarity;

pub const fighters = 16;
pub const solo_goal: u16 = 15;
pub const team_goal: u16 = 40;
pub const back_time: f32 = 4;
pub const squad = 3;
pub const nobody: u8 = 255;

pub const full_time: f32 = 720;
pub const short_time: f32 = 270;
pub const full_play: f32 = 1000;
pub const short_play: f32 = 75;

pub const Dry = *const fn (x: f32, z: f32) bool;

fn unit(random: std.Random) f32 {
    return random.float(f32);
}

fn ease(play: f32, small: f32, large: f32) f32 {
    const k = math.clamp01((play - short_play) / (full_play - short_play));

    return small + (large - small) * k;
}

pub fn matchTime(play: f32) f32 {
    return ease(play, short_time, full_time);
}

pub const Stage = struct {
    wait: f32,
    close: f32,
    share: f32,
    damage: f32,
};

pub const stages = [_]Stage{
    .{ .wait = 0.19, .close = 0.1, .share = 0.62, .damage = 1 },
    .{ .wait = 0.1, .close = 0.08, .share = 0.4, .damage = 1.6 },
    .{ .wait = 0.085, .close = 0.07, .share = 0.25, .damage = 2.6 },
    .{ .wait = 0.07, .close = 0.055, .share = 0.15, .damage = 4 },
    .{ .wait = 0.055, .close = 0.045, .share = 0.08, .damage = 7 },
    .{ .wait = 0.04, .close = 0.035, .share = 0.035, .damage = 11 },
    .{ .wait = 0.03, .close = 0.045, .share = 0, .damage = 18 },
};

pub const Circle = struct {
    x: f32 = 0,
    z: f32 = 0,
    r: f32 = 0,

    pub fn past(c: Circle, x: f32, z: f32) f32 {
        const dx = x - c.x;
        const dz = z - c.z;

        return @sqrt(dx * dx + dz * dz) - c.r;
    }

    pub fn holds(c: Circle, x: f32, z: f32) bool {
        return c.past(x, z) <= 0;
    }

    pub fn within(c: Circle, outer: Circle) bool {
        return outer.past(c.x, c.z) + c.r <= 0.01;
    }

    fn mix(a: Circle, b: Circle, k: f32) Circle {
        return .{ .x = a.x + (b.x - a.x) * k, .z = a.z + (b.z - a.z) * k, .r = a.r + (b.r - a.r) * k };
    }
};

pub const Storm = struct {
    rings: [stages.len + 1]Circle = @splat(.{}),
    span: f32 = full_time,
    time: f32 = 0,

    pub const Now = struct {
        circle: Circle,
        next: Circle,
        stage: u8,
        closing: bool,
        left: f32,
        damage: f32,
        done: bool,
    };

    pub fn plan(random: std.Random, coast: *const Coast, play: f32) Storm {
        return towards(random, play, play * 1.42, coast.heartland(random));
    }

    pub fn towards(random: std.Random, play: f32, full: f32, heart: Vec3) Storm {
        var s: Storm = .{ .span = matchTime(play) };

        s.rings[0] = .{ .r = full };

        for (stages, 1..) |stage, i| {
            const outer = s.rings[i - 1];
            const r = full * stage.share;
            const slack = outer.r - r;
            var pick: Circle = .{ .x = heart.x, .z = heart.z, .r = r };

            if (i < stages.len - 1) {
                for (0..24) |_| {
                    const turn = unit(random) * std.math.tau;
                    const out = @sqrt(unit(random)) * slack;
                    const c: Circle = .{ .x = outer.x + @cos(turn) * out, .z = outer.z + @sin(turn) * out, .r = r };

                    if (c.past(heart.x, heart.z) + full * stages[i].share <= 0) {
                        pick = c;

                        break;
                    }
                }
            }

            const off = @sqrt((pick.x - outer.x) * (pick.x - outer.x) + (pick.z - outer.z) * (pick.z - outer.z));

            if (off > slack and off > 0) {
                pick.x = outer.x + (pick.x - outer.x) * slack / off;
                pick.z = outer.z + (pick.z - outer.z) * slack / off;
            }

            s.rings[i] = pick;
        }

        return s;
    }

    pub fn at(s: *const Storm, time: f32) Now {
        var t = @max(0, time);

        for (stages, 0..) |stage, i| {
            const wait = stage.wait * s.span;
            const close = stage.close * s.span;
            const from = s.rings[i];
            const to = s.rings[i + 1];
            const damage = if (i == 0) stage.damage else stages[i - 1].damage;

            if (t < wait) return .{ .circle = from, .next = to, .stage = @intCast(i), .closing = false, .left = wait - t, .damage = damage, .done = false };

            t -= wait;

            if (t < close) return .{ .circle = from.mix(to, t / close), .next = to, .stage = @intCast(i), .closing = true, .left = close - t, .damage = stage.damage, .done = false };

            t -= close;
        }

        const last = s.rings[stages.len];

        return .{ .circle = last, .next = last, .stage = stages.len, .closing = false, .left = 0, .damage = stages[stages.len - 1].damage, .done = true };
    }

    pub fn now(s: *const Storm) Now {
        return s.at(s.time);
    }
};

pub const Coast = struct {
    pub const n = 128;

    const none: u16 = 0xffff;

    reach: f32 = 1,
    near: [n * n]u16 = @splat(none),
    dry: usize = 0,

    fn cell(c: *const Coast) f32 {
        return 2 * c.reach / n;
    }

    fn centre(c: *const Coast, i: usize) f32 {
        return -c.reach + (@as(f32, @floatFromInt(i)) + 0.5) * c.cell();
    }

    fn index(c: *const Coast, v: f32) usize {
        return @intFromFloat(std.math.clamp((v + c.reach) / c.cell(), 0, n - 1));
    }

    fn gap(a: usize, b: usize) i32 {
        const dx = @as(i32, @intCast(a % n)) - @as(i32, @intCast(b % n));
        const dz = @as(i32, @intCast(a / n)) - @as(i32, @intCast(b / n));

        return dx * dx + dz * dz;
    }

    pub fn survey(c: *Coast, play: f32, dry: Dry) void {
        var land: [n * n]bool = undefined;

        c.reach = play;
        c.near = @splat(none);
        c.dry = 0;

        for (0..n * n) |i| land[i] = dry(c.centre(i % n), c.centre(i / n));

        for (0..n * n) |i| {
            const x = i % n;
            const z = i / n;

            if (!land[i] or x == 0 or z == 0 or x == n - 1 or z == n - 1) continue;
            if (!land[i - 1] or !land[i + 1] or !land[i - n] or !land[i + n]) continue;

            c.near[i] = @intCast(i);
            c.dry += 1;
        }

        if (c.dry == 0) {
            const mid = n / 2 * n + n / 2;

            c.near[mid] = mid;
            c.dry = 1;
        }

        for (0..2) |_| {
            for (0..n * n) |i| c.relax(i, true);

            var i: usize = n * n;

            while (i > 0) {
                i -= 1;
                c.relax(i, false);
            }
        }
    }

    pub fn radius(c: *const Coast) f32 {
        var most: f32 = 0;

        for (c.near, 0..) |near, i| {
            const x = c.centre(i % n);
            const z = c.centre(i / n);

            if (near == i) most = @max(most, x * x + z * z);
        }

        return @sqrt(most) + c.cell() * 1.5;
    }

    pub fn extent(c: *const Coast) f32 {
        var most: f32 = 0;

        for (c.near, 0..) |near, i| {
            if (near == i) most = @max(most, @max(@abs(c.centre(i % n)), @abs(c.centre(i / n))));
        }

        return @min(c.reach, most + c.cell() * 2.5);
    }

    fn relax(c: *Coast, i: usize, down: bool) void {
        const x: i32 = @intCast(i % n);
        const z: i32 = @intCast(i / n);
        const back: i32 = if (down) -1 else 1;

        for ([_][2]i32{ .{ back, 0 }, .{ -1, back }, .{ 0, back }, .{ 1, back } }) |step| {
            const nx = x + step[0];
            const nz = z + step[1];

            if (nx < 0 or nz < 0 or nx >= n or nz >= n) continue;

            const other = c.near[@intCast(nz * n + nx)];

            if (other == none) continue;

            if (c.near[i] == none or gap(i, other) < gap(i, c.near[i])) c.near[i] = other;
        }
    }

    pub fn shore(c: *const Coast, x: f32, z: f32) Vec3 {
        const at = c.near[c.index(z) * n + c.index(x)];

        return .{ .x = c.centre(at % n), .z = c.centre(at / n) };
    }

    pub fn away(c: *const Coast, x: f32, z: f32) f32 {
        const i = c.index(z) * n + c.index(x);

        if (c.near[i] == i) return 0;

        const at = c.shore(x, z);
        const dx = at.x - x;
        const dz = at.z - z;

        return @max(0.01, @sqrt(dx * dx + dz * dz) - c.cell() * 0.5);
    }

    fn landShare(c: *const Coast, x: f32, z: f32, r: f32) f32 {
        var hits: f32 = 0;

        for (0..16) |k| {
            const turn = @as(f32, @floatFromInt(k)) * std.math.tau / 16;
            const out = r * @as(f32, if (k % 2 == 0) 1 else 0.5);

            if (c.away(x + @cos(turn) * out, z + @sin(turn) * out) <= 0) hits += 1;
        }

        return hits / 16;
    }

    pub fn heartland(c: *const Coast, random: std.Random) Vec3 {
        const reach = c.reach * 0.72;
        const ring = c.reach * 1.42 * stages[4].share;
        var best = c.shore(0, 0);
        var most: f32 = -1;

        for (0..40) |_| {
            const x = (unit(random) * 2 - 1) * reach;
            const z = (unit(random) * 2 - 1) * reach;
            const at = c.shore(x, z);
            const share = c.landShare(at.x, at.z, ring);

            if (share > most) {
                most = share;
                best = at;
            }

            if (share >= 1) break;
        }

        return best;
    }
};

pub const plane_lead: f32 = 0.45;

pub const Flight = struct {
    from: Vec3 = .{},
    to: Vec3 = .{},
    time: f32 = 0,
    span: f32 = 1,
    open: f32 = 0,
    shut: f32 = 1,

    pub fn height(play: f32) f32 {
        return ease(play, 150, 430);
    }

    pub fn plan(random: std.Random, coast: *const Coast, play: f32, ground: f32) Flight {
        const turn = unit(random) * std.math.tau;
        const along: Vec3 = .{ .x = @sin(turn), .z = @cos(turn) };
        const across: Vec3 = .{ .x = along.z, .z = -along.x };
        const lead = play * (1 + plane_lead) + 60;
        const shift = across.scale((unit(random) * 2 - 1) * play * 0.3);
        const up: Vec3 = .{ .y = ground + height(play) };
        const span = ease(play, 17, 46);
        var f: Flight = .{
            .from = along.scale(-lead).add(shift).add(up),
            .to = along.scale(lead).add(shift).add(up),
            .span = span,
        };
        var opened = false;

        f.open = span * 0.5;
        f.shut = span * 0.5;

        for (0..121) |i| {
            const t = span * @as(f32, @floatFromInt(i)) / 120;
            if (!f.inReach(coast, t)) continue;

            if (!opened) f.open = t;

            opened = true;
            f.shut = t;
        }

        f.time = @max(0, f.open - 2);

        return f;
    }

    pub fn at(f: *const Flight, time: f32) Vec3 {
        return f.from.lerp(f.to, math.clamp01(time / f.span));
    }

    pub fn heading(f: *const Flight) f32 {
        const d = f.to.sub(f.from);

        return std.math.atan2(d.x, d.z);
    }

    pub fn velocity(f: *const Flight) Vec3 {
        return f.to.sub(f.from).scale(1 / f.span);
    }

    pub fn inReach(f: *const Flight, coast: *const Coast, time: f32) bool {
        const spot = f.at(time);

        return @max(@abs(spot.x), @abs(spot.z)) <= coast.reach * 0.96 and coast.away(spot.x, spot.z) <= glide(height(coast.reach)) * 0.42;
    }

    pub fn doorOpen(f: *const Flight, coast: *const Coast) bool {
        return f.time >= f.open and f.time <= f.shut and (f.inReach(coast, f.time) or f.shut - f.time < 0.05);
    }

    pub fn over(f: *const Flight) bool {
        return f.time >= f.span;
    }

    pub fn nearest(f: *const Flight, x: f32, z: f32) f32 {
        const d = f.to.sub(f.from);
        const k = ((x - f.from.x) * d.x + (z - f.from.z) * d.z) / (d.x * d.x + d.z * d.z);

        return std.math.clamp(k * f.span, f.open, f.shut);
    }
};

pub const dive_fall: f32 = 78;
pub const flat_fall: f32 = 52;
pub const dive_drift: f32 = 22;
pub const canopy_fall: f32 = 11;
pub const canopy_drift: f32 = 19;
pub const canopy_flare: f32 = 3;
pub const open_height: f32 = 80;
const snatch: f32 = 30;
pub const settle_height: f32 = 3;

pub fn glide(height: f32) f32 {
    return glideFrom(height, 0);
}

fn glideFrom(height: f32, bloom: f32) f32 {
    const dive = if (bloom > 0) 0 else @max(0, height - open_height);
    const canopy = @max(0, height - dive - snatch * (1 - bloom));

    return canopy / canopy_fall * canopy_drift + dive / dive_fall * dive_drift;
}

pub const Steer = struct {
    yaw: f32 = 0,
    forward: f32 = 0,
    right: f32 = 0,
    open: bool = false,

    pub fn wish(s: Steer) Vec3 {
        const fwd = math.flatDir(s.yaw);
        const side = fwd.cross(math.up);
        const w = fwd.scale(s.forward).add(side.scale(s.right));
        const len = w.flatLength();

        return if (len > 1) w.scale(1 / len) else w;
    }
};

const gravity: f32 = 9.81;
const trim_drag: f32 = 0.0076;
const trim_lift: f32 = 0.0145;
const brake_drag: f32 = 0.04;
const brake_lift: f32 = 0.04;
const track: f32 = 6.6;
const most_pull: f32 = 46;
const swing_rate: f32 = 2.3;
const swing_calm: f32 = 0.2;
const steepest: f32 = 0.9;
pub const inflate: f32 = 1.1;

fn turnBy(a: f32) f32 {
    return a - std.math.tau * @round(a / std.math.tau);
}

fn toward(now: f32, want: f32, pace: f32, dt: f32) f32 {
    return now + (want - now) * (1 - @exp(-dt * pace));
}

pub fn wind(pos: Vec3, time: f32) Vec3 {
    const gust = 0.6 * @sin(time * 0.53 + pos.x * 0.011) + 0.4 * @sin(time * 1.37 + pos.z * 0.017 + 1.3);
    const cross = 0.6 * @sin(time * 0.41 + pos.z * 0.013 + 2.1) + 0.4 * @sin(time * 1.13 + pos.x * 0.019);

    return .{ .x = 2.4 + 1.5 * gust, .y = 0.8 * @sin(time * 0.9 + pos.x * 0.023 + pos.z * 0.019), .z = -1.6 + 1.5 * cross };
}

pub const Fall = struct {
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    canopy: bool = false,
    bloom: f32 = 0,
    time: f32 = 0,
    yaw: f32 = 0,
    dive: f32 = 0,
    bank: f32 = 0,
    brake: f32 = 0,
    tilt: [2]f32 = .{ 0, 0 },
    sway: [2]f32 = .{ 0, 0 },
    pull: Vec3 = .{},
    air: Vec3 = .{},

    pub fn leave(from: Vec3, vel: Vec3) Fall {
        return .{ .pos = from, .vel = .{ .x = vel.x, .y = -3, .z = vel.z }, .yaw = std.math.atan2(vel.x, vel.z), .air = vel };
    }

    pub fn open(f: *const Fall) f32 {
        return f.bloom * f.bloom * (3 - 2 * f.bloom);
    }

    fn homeward(f: *const Fall, coast: *const Coast) Vec3 {
        const inner = coast.reach * 0.85;
        const near = coast.shore(f.pos.x, f.pos.z);
        const home: Vec3 = .{ .x = std.math.clamp(near.x, -inner, inner), .z = std.math.clamp(near.z, -inner, inner) };
        const back: Vec3 = .{ .x = home.x - f.pos.x, .z = home.z - f.pos.z };

        return back.scale(1 / @max(back.flatLength(), 0.01));
    }

    fn risk(f: *const Fall, coast: *const Coast, ground: f32) f32 {
        const left = glideFrom(@max(0, f.pos.y - ground - settle_height), f.bloom) * 0.45;
        const ahead = f.pos.add(f.vel.scale(1.6));
        const edge = @max(@max(@abs(f.pos.x), @abs(f.pos.z)), @max(@abs(ahead.x), @abs(ahead.z))) - coast.reach * 0.93;
        const gap = @max(edge, @max(coast.away(f.pos.x, f.pos.z), coast.away(ahead.x, ahead.z)));

        if (gap <= 0) return 0;

        return math.clamp01((gap - left * 0.55) / @max(left * 0.45, 2));
    }

    fn freefall(f: *Fall, wish: Vec3, steer: Steer, dt: f32) Vec3 {
        const push = std.math.clamp(steer.forward, -1, 1);
        const settled = math.clamp01(f.time / 1.1);

        f.dive = toward(f.dive, if (push > 0) push else push * 0.6, 2.4, dt);

        const speed = f.air.length();
        const most = if (f.dive > 0) std.math.lerp(flat_fall, dive_fall, f.dive) else std.math.lerp(flat_fall, flat_fall * 0.9, -f.dive);
        const grip = @min(1.4, speed * speed / (flat_fall * flat_fall)) * settled;

        return f.air.scale(-gravity * speed / (most * most)).add(wish.scale(track * grip));
    }

    fn flown(f: *Fall, wish: Vec3, steer: Steer, height: f32, dt: f32) Vec3 {
        const s = f.open();
        const speed = @max(f.air.length(), 0.5);
        const along = f.air.scale(1 / speed);
        const asked = wish.flatLength();
        const back = steer.forward < -0.3 and @abs(steer.right) < 0.3;
        const low = math.clamp01(height / 20);
        const course = std.math.atan2(f.air.x, f.air.z);
        const turn = if (asked < 0.1 or back) 0 else turnBy(std.math.atan2(wish.x, wish.z) - course);
        const lean = std.math.clamp(turn * 1.25, -steepest, steepest) * (0.25 + 0.75 * low) * s;
        const brake: f32 = if (height < 14) 1 else if (back) 0.9 else if (asked < 0.1) 0.35 else 0.35 * (1 - asked) + @min(0.3, @abs(turn) * 0.12);

        f.bank = toward(f.bank, lean, 2.6, dt);
        f.brake = toward(f.brake, brake, if (height < 14) 5 else 2.5, dt);

        const flat = Vec3{ .x = along.z, .z = -along.x };
        const side = flat.scale(1 / @max(flat.flatLength(), 0.05));
        const up = along.cross(side).normalize();
        const lift = if (up.y < 0) up.neg() else up;
        const way = lift.scale(@cos(f.bank)).add(side.scale(@sin(f.bank)));
        const swell = 4 * f.bloom * (1 - f.bloom);
        const drag = (trim_drag + brake_drag * f.brake + 0.034 * swell) * s + gravity / (flat_fall * flat_fall) * (1 - s);
        const force = way.scale((trim_lift + brake_lift * f.brake) * s * speed * speed).sub(along.scale(drag * speed * speed));
        const total = force.length();

        return if (total > most_pull) force.scale(most_pull / total) else force;
    }

    pub fn step(f: *Fall, coast: *const Coast, ground: f32, steer: Steer, dt: f32) void {
        const height = f.pos.y - ground;

        f.time += dt;

        if (!f.canopy and f.time > 0.9 and (steer.open or height < open_height)) f.canopy = true;

        if (f.canopy) f.bloom = @min(1, f.bloom + dt / inflate);

        const blow = wind(f.pos, f.time);
        const danger = f.risk(coast, ground);
        const home = if (danger > 0) f.homeward(coast) else Vec3{};
        const wish = steer.wish().lerp(home, math.clamp01(danger * 2));

        f.air = f.vel.sub(blow.scale(math.clamp01(height / 25)));

        const force = if (f.canopy) f.flown(wish, steer, height, dt) else f.freefall(wish, steer, dt);
        const rescue = home.scale(danger * 14).sub((Vec3{ .x = f.vel.x, .z = f.vel.z }).scale(danger * 0.35));

        f.pull = force;
        f.vel = f.vel.add(force.add(rescue).add(.{ .y = -gravity }).scale(dt));

        if (height < 16 and f.bloom > 0.6) f.vel.y = @max(f.vel.y, -5.4 - height * 0.45);

        f.pos = f.pos.add(f.vel.scale(dt));

        const course = std.math.atan2(f.air.x, f.air.z);
        const face = if (f.canopy) course else steer.yaw;

        f.yaw += turnBy(face - f.yaw) * (1 - @exp(-dt * @as(f32, if (f.canopy) 3 else 4)));

        const load = @max(force.y, 4);

        for (&f.tilt, &f.sway, [2]f32{ force.x, force.z }) |*lean, *rate, pull| {
            const want = if (f.canopy) std.math.clamp(pull / load, -0.75, 0.75) * f.open() else 0;

            rate.* += (swing_rate * swing_rate * (want - lean.*) - 2 * swing_calm * swing_rate * rate.*) * dt;
            lean.* = std.math.clamp(lean.* + rate.* * dt, -1.2, 1.2);
        }
    }
};

pub const Kind = enum(u8) { gun, ammo, heal, armour };

pub const Item = struct {
    kind: Kind = .gun,
    weapon: u8 = 0,
    rarity: Rarity = .common,
};

pub const max_health: f32 = 100;
pub const max_armour: f32 = 100;
pub const max_packs: u8 = 4;
pub const heal_time: f32 = 3;
pub const heal_health: f32 = 55;
pub const gun_limit = 2;

fn named(comptime list: []const []const u8) [list.len]u8 {
    var out: [list.len]u8 = undefined;

    for (list, 0..) |name, i| out[i] = weapons.indexOf(name);

    return out;
}

const light = named(&.{ "Nine", "Hand Cannon", "Wheelgun", "Buzz", "Whip", "Scatter" });
const field = named(&.{ "Liner", "Brick", "Scout Carbine", "Tri-Shot", "Breacher", "Buzz", "Murmur", "Tapper" });
const heavy = named(&.{ "Bruiser", "Relic", "Marksman", "Prism", "Needle", "Chatter", "Redline", "Longshot" });
const prize = named(&.{ "Ranger", "Twinrail", "Coil", "Quartet", "Lancet", "Harrow" });

pub fn risk(neighbours: f32, crowd: f32, off_route: f32, play: f32) f32 {
    const town = math.clamp01(neighbours / @max(crowd, 1));
    const line = 1 - math.clamp01(off_route / @max(play * 0.8, 1));

    return math.clamp01(town * 0.65 + line * 0.35);
}

pub fn rollGun(random: std.Random, danger: f32) Item {
    const luck = unit(random) + (danger - 0.5) * 0.55;
    const list: []const u8 = if (luck < 0.34) &light else if (luck < 0.8) &field else if (luck < 1.06) &heavy else &prize;
    const shine = unit(random) + danger * 0.4;
    const rarity: Rarity = if (shine < 0.62) .common else if (shine < 0.88) .uncommon else if (shine < 1.1) .rare else if (shine < 1.28) .epic else .legendary;

    return .{ .kind = .gun, .weapon = list[random.uintLessThan(usize, list.len)], .rarity = rarity };
}

pub fn roll(random: std.Random, danger: f32) Item {
    const pick = unit(random);

    if (pick < 0.46) return rollGun(random, danger);

    if (pick < 0.68) return .{ .kind = .ammo };

    return .{ .kind = if (pick < 0.86) .heal else .armour, .rarity = if (unit(random) + danger * 0.3 > 0.85) .rare else .common };
}

pub fn plate(rarity: Rarity) f32 {
    return if (rarity == .common) 50 else max_armour;
}

pub fn lootCount(play: f32) usize {
    return @intFromFloat(ease(play, 84, 400));
}

pub fn soak(armour: *f32, amount: f32) f32 {
    if (amount <= 0 or armour.* <= 0) return amount;

    const taken = @min(armour.*, amount * 0.55);

    armour.* -= taken;

    return amount - taken;
}

pub fn ammoFor(mag: u16) u16 {
    return @max(4, mag * 2);
}

pub fn reloadFrom(full: u16, rounds: u16, spare: *u16) u16 {
    const take = @min(full -| rounds, spare.*);

    spare.* -= take;

    return rounds + take;
}

pub const Roster = struct {
    standing: [fighters]bool = @splat(false),
    side: [fighters]u8 = @splat(nobody),
    place: [fighters]u8 = @splat(0),
    kills: [fighters]u8 = @splat(0),
    by: [fighters]u8 = @splat(nobody),
    count: usize = 0,
    teams: bool = false,

    pub fn open(count: usize, teams: bool) Roster {
        var r: Roster = .{ .count = @min(count, fighters), .teams = teams };

        for (0..r.count) |i| {
            const seat = fighters - 1 - i;

            r.standing[seat] = true;
            r.side[seat] = @intCast(if (teams) i / squad else i);
        }

        return r;
    }

    pub fn mates(r: *const Roster, a: usize, b: usize) bool {
        return a < fighters and b < fighters and r.side[a] != nobody and r.side[a] == r.side[b];
    }

    pub fn left(r: *const Roster) usize {
        var total: usize = 0;

        for (r.standing) |s| total += @intFromBool(s);

        return total;
    }

    pub fn sidesLeft(r: *const Roster) usize {
        var seen: u32 = 0;

        for (r.standing, r.side) |s, side| {
            if (s) seen |= @as(u32, 1) << @intCast(side);
        }

        return @popCount(seen);
    }

    fn sideStands(r: *const Roster, side: u8) bool {
        for (r.standing, r.side) |s, other| {
            if (s and other == side) return true;
        }

        return false;
    }

    pub fn fall(r: *Roster, slot: usize, killer: u8) bool {
        if (slot >= fighters or !r.standing[slot] or r.over()) return false;

        const before = r.sidesLeft();

        r.standing[slot] = false;
        r.by[slot] = killer;

        if (killer < fighters and killer != slot and !r.mates(killer, slot)) r.kills[killer] +|= 1;

        if (!r.sideStands(r.side[slot])) {
            for (r.side, 0..) |side, i| {
                if (side == r.side[slot]) r.place[i] = @intCast(before);
            }
        }

        if (r.over()) {
            const won = r.winner();

            for (r.side, 0..) |side, i| {
                if (side == won and side != nobody) r.place[i] = 1;
            }
        }

        return true;
    }

    pub fn over(r: *const Roster) bool {
        return r.sidesLeft() <= 1;
    }

    pub fn winner(r: *const Roster) u8 {
        if (!r.over()) return nobody;

        for (r.standing, r.side) |s, side| {
            if (s) return side;
        }

        return nobody;
    }

    pub fn placing(r: *const Roster, slot: usize) u8 {
        return if (r.place[slot] > 0) r.place[slot] else @intCast(r.sidesLeft());
    }
};

fn island(x: f32, z: f32) bool {
    const a = @sqrt(x * x + z * z) < 620 + 130 * @sin(std.math.atan2(z, x) * 3);
    const b = @sqrt((x - 700) * (x - 700) + (z + 640) * (z + 640)) < 150;

    return a or b;
}

fn everywhere(_: f32, _: f32) bool {
    return true;
}

fn eastOnly(x: f32, _: f32) bool {
    return x > 30;
}

const Case = struct { play: f32, dry: Dry };

const cases = [_]Case{ .{ .play = 1000, .dry = island }, .{ .play = 75, .dry = everywhere }, .{ .play = 75, .dry = eastOnly } };

test "circles nest, shrink to nothing and always close on land" {
    var coast: Coast = .{};

    for (cases) |case| {
        coast.survey(case.play, case.dry);

        for (0..200) |seed| {
            var prng = std.Random.DefaultPrng.init(seed);
            const s = Storm.plan(prng.random(), &coast, case.play);

            for (1..s.rings.len) |i| {
                try std.testing.expect(s.rings[i].within(s.rings[i - 1]));
                try std.testing.expect(s.rings[i].r < s.rings[i - 1].r);
            }

            for (s.rings[stages.len - 1 ..]) |last| try std.testing.expect(case.dry(last.x, last.z));

            try std.testing.expectEqual(@as(f32, 0), s.rings[stages.len].r);
            try std.testing.expect(s.rings[0].holds(case.play, case.play));
        }
    }
}

test "a match lasts about twelve minutes on the full island and storm damage only rises" {
    var total: f32 = 0;
    var damage: f32 = 0;

    for (stages) |stage| {
        total += stage.wait + stage.close;

        try std.testing.expect(stage.damage > damage);

        damage = stage.damage;
    }

    try std.testing.expectApproxEqAbs(@as(f32, 1), total, 0.011);
    try std.testing.expectEqual(@as(f32, 720), matchTime(1000));

    var coast: Coast = .{};
    var prng = std.Random.DefaultPrng.init(4);

    coast.survey(1000, island);

    const s = Storm.plan(prng.random(), &coast, 1000);
    var before = s.at(0);
    var t: f32 = 0;

    while (t < 740) : (t += 0.5) {
        const now = s.at(t);

        try std.testing.expect(now.circle.r <= before.circle.r + 0.001);
        try std.testing.expect(now.damage >= before.damage);
        try std.testing.expect(now.next.within(now.circle));

        before = now;
    }

    try std.testing.expect(before.done);
}

test "the plane crosses the map and only opens its door in reach of land" {
    var coast: Coast = .{};

    for (cases) |case| {
        coast.survey(case.play, case.dry);

        for (0..200) |seed| {
            var prng = std.Random.DefaultPrng.init(seed);
            const f = Flight.plan(prng.random(), &coast, case.play, 0);

            try std.testing.expect(f.open <= f.shut and f.open > 0 and f.shut < f.span);
            try std.testing.expect(@max(@abs(f.from.x), @abs(f.from.z)) > case.play);

            for ([_]f32{ f.open, (f.open + f.shut) / 2, f.shut }) |t| {
                const at = f.at(t);

                if (f.shut > f.open and t != (f.open + f.shut) / 2) try std.testing.expect(f.inReach(&coast, t));

                try std.testing.expect(at.y > 100);
            }
        }
    }
}

test "nobody who jumps can come down in the sea, however they steer" {
    var coast: Coast = .{};

    for (cases) |case| {
        coast.survey(case.play, case.dry);

        for (0..120) |seed| {
            var prng = std.Random.DefaultPrng.init(seed);
            const random = prng.random();
            const plane = Flight.plan(random, &coast, case.play, 0);

            for (0..6) |k| {
                const t = plane.open + (plane.shut - plane.open) * @as(f32, @floatFromInt(k)) / 5;

                if (plane.shut > plane.open and !plane.inReach(&coast, t)) continue;

                var f = Fall.leave(plane.at(t), plane.velocity());
                var steer: Steer = .{ .yaw = unit(random) * std.math.tau, .forward = 1, .open = k % 2 == 0 };
                var ticks: usize = 0;

                while (f.pos.y > 0 and ticks < 60 * 120) : (ticks += 1) {
                    if (ticks % 200 == 0 and k > 2) steer.yaw = unit(random) * std.math.tau;

                    f.step(&coast, 0, steer, 1.0 / 60.0);
                }

                try std.testing.expect(ticks < 60 * 120);
                try std.testing.expect(case.dry(f.pos.x, f.pos.z));
                try std.testing.expect(@max(@abs(f.pos.x), @abs(f.pos.z)) < case.play);
                try std.testing.expect(f.vel.y > -7);
            }
        }
    }
}

test "riskier places hold better guns" {
    const power = struct {
        fn mean(danger: f32) f32 {
            var prng = std.Random.DefaultPrng.init(9);
            var sum: f32 = 0;

            for (0..4000) |_| {
                const item = rollGun(prng.random(), danger);
                const tier: f32 = if (std.mem.indexOfScalar(u8, &light, item.weapon) != null and std.mem.indexOfScalar(u8, &field, item.weapon) == null) 0 else if (std.mem.indexOfScalar(u8, &field, item.weapon) != null) 1 else if (std.mem.indexOfScalar(u8, &heavy, item.weapon) != null) 2 else 3;

                sum += tier + @as(f32, @floatFromInt(@backingInt(item.rarity))) * 0.5;
            }

            return sum / 4000;
        }
    }.mean;

    try std.testing.expect(power(1) > power(0.5) + 0.3);
    try std.testing.expect(power(0.5) > power(0) + 0.3);
    try std.testing.expect(risk(8, 8, 0, 75) > risk(1, 8, 60, 75));
}

test "loot holds every kind and only hand held hitscan guns" {
    var prng = std.Random.DefaultPrng.init(3);
    var seen: [4]u32 = @splat(0);

    for (0..2000) |_| {
        const item = roll(prng.random(), 0.5);

        seen[@backingInt(item.kind)] += 1;

        if (item.kind == .gun) try std.testing.expect(weapons.specs[item.weapon].fire == .hitscan and weapons.specs[item.weapon].cooling == 0);
    }

    for (seen) |n| try std.testing.expect(n > 150);
}

test "armour takes its share until it breaks" {
    var armour: f32 = 50;

    try std.testing.expectApproxEqAbs(@as(f32, 18), soak(&armour, 40), 0.01);
    try std.testing.expectApproxEqAbs(@as(f32, 28), armour, 0.01);
    try std.testing.expectApproxEqAbs(@as(f32, 72), soak(&armour, 100), 0.01);
    try std.testing.expectEqual(@as(f32, 0), armour);
    try std.testing.expectEqual(@as(f32, 30), soak(&armour, 30));
}

test "a reload only uses the rounds you carry" {
    var spare: u16 = 20;

    try std.testing.expectEqual(@as(u16, 30), reloadFrom(30, 14, &spare));
    try std.testing.expectEqual(@as(u16, 4), spare);
    try std.testing.expectEqual(@as(u16, 9), reloadFrom(30, 5, &spare));
    try std.testing.expectEqual(@as(u16, 0), spare);
    try std.testing.expectEqual(@as(u16, 9), reloadFrom(30, 9, &spare));
}

test "solo placing counts down to one winner" {
    var r = Roster.open(fighters, false);
    var prng = std.Random.DefaultPrng.init(1);
    var expected: u8 = fighters;

    while (!r.over()) {
        const slot = prng.random().uintLessThan(usize, fighters);

        if (!r.standing[slot]) continue;

        try std.testing.expect(r.fall(slot, nobody));
        try std.testing.expectEqual(expected, r.place[slot]);

        expected -= 1;
    }

    try std.testing.expectEqual(@as(usize, 1), r.left());
    try std.testing.expect(r.winner() != nobody);

    for (0..fighters) |i| try std.testing.expect(!r.fall(i, nobody));

    var firsts: usize = 0;

    for (r.place) |p| firsts += @intFromBool(p == 1);

    try std.testing.expectEqual(@as(usize, 1), firsts);
}

test "teams of three share a place and win together" {
    var r = Roster.open(fighters, true);

    try std.testing.expectEqual(@as(usize, 6), r.sidesLeft());
    try std.testing.expect(r.mates(15, 14) and r.mates(15, 13) and !r.mates(15, 12));
    try std.testing.expect(r.fall(15, 3));
    try std.testing.expectEqual(@as(u8, 0), r.place[15]);
    try std.testing.expectEqual(@as(u8, 1), r.kills[3]);

    for (0..13) |i| _ = r.fall(i, 14);

    try std.testing.expect(r.over());
    try std.testing.expectEqual(@as(u8, 1), r.place[15]);
    try std.testing.expectEqual(@as(u8, 1), r.place[13]);
    try std.testing.expectEqual(@as(usize, 2), r.left());
}

test "a jump takes under twenty seconds and lands softly" {
    var coast: Coast = .{};

    coast.survey(1000, island);

    for ([_]f32{ 0, 1 }) |push| {
        var f = Fall.leave(.{ .y = 500 }, .{ .x = 60 });
        var chute: f32 = 0;

        while (f.pos.y > 0 and f.time < 60) {
            if (f.canopy) chute += 1.0 / 60.0;

            f.step(&coast, 0, .{ .forward = push }, 1.0 / 60.0);
        }

        try std.testing.expect(f.time < 20);
        try std.testing.expect(chute < 8);
        try std.testing.expect(f.vel.y > -7);
    }
}
