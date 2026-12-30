const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");
const jetflight = @import("jetflight.zig");
const jetpilot = @import("jetpilot.zig");
const shapes = @import("jetshapes.zig").all;

const Vec3 = math.Vec3;
const vec = math.vec;

pub const seats = 16;
pub const you = 0;
pub const missile_cap = 48;
pub const flare_cap = 96;
pub const bullet_cap = 256;
pub const event_cap = 96;
pub const tick: f32 = 1.0 / 60.0;

pub const Jet = struct {
    flight: jetflight.Make,
    hp: f32 = 100,
    racks: u8 = 4,
    flares: u8 = 4,
};

fn rated(make: jetflight.Make) jetflight.Make {
    var combat = make;
    // Leave the high-speed envelope for the burner and open near turning speed.
    combat.cruise *= 0.58;

    return jetflight.rated(combat);
}

pub const jets = [_]Jet{
    .{ .flight = rated(.{ .mass = 11.4, .wing = 28, .wet = 124, .roll = 1.08 }), .racks = 4 },
    .{ .flight = rated(.{ .mass = 10.6, .wing = 23, .wet = 134, .limit = 8.5, .slender = 0.155, .whip = 0.2, .roll = 1.15, .burn = 610, .cruise = 440, .burner = 13 }), .hp = 92, .racks = 3, .flares = 5 },
    .{ .flight = rated(.{ .mass = 9.2, .wing = 26, .wet = 92, .slender = 0.135, .whip = 0.5, .roll = 1.12, .burn = 540 }), .hp = 94, .racks = 4 },
    .{ .flight = rated(.{ .mass = 13.6, .wing = 33, .wet = 138, .slender = 0.11, .burn = 555 }), .hp = 104, .racks = 5 },
    .{ .flight = rated(.{ .mass = 15.2, .wing = 41, .wet = 176, .slender = 0.13, .whip = 0.6, .roll = 1.08, .burn = 590 }), .racks = 5 },
    .{ .flight = rated(.{ .mass = 11.8, .wing = 31, .wet = 126, .slender = 0.115, .roll = 1.2, .burn = 550 }), .hp = 98, .racks = 3, .flares = 5 },
    .{ .flight = rated(.{ .mass = 19.5, .wing = 59, .wet = 236, .slender = 0.105, .whip = 1, .roll = 1.02, .burn = 575 }), .hp = 110, .racks = 6 },
    .{ .flight = rated(.{ .mass = 17, .wing = 46, .wet = 172, .limit = 7.6, .slender = 0.105, .whip = 0.7, .roll = 0.95, .burn = 550 }), .hp = 112, .racks = 5 },
    .{ .flight = rated(.{ .mass = 21, .wing = 56, .wet = 290, .slender = 0.14, .whip = 0.85, .roll = 1.1, .burn = 640, .cruise = 455, .burner = 14 }), .racks = 3 },
    .{ .flight = rated(.{ .mass = 39, .wing = 104, .wet = 260, .limit = 5.6, .slender = 0.075, .whip = 0, .roll = 0.62, .burn = 500, .cruise = 385 }), .hp = 180, .racks = 7, .flares = 6 },
};

pub const Level = enum { easy, normal, hard };

pub const Order = struct {
    in: jetflight.Input = .{},
    gun: bool = false,
    missile: bool = false,
    flare: bool = false,
    next: bool = false,
};

pub const Fighter = struct {
    active: bool = false,
    bot: bool = true,
    alive: bool = false,
    side: u1 = 0,
    kind: u8 = 0,
    fly: jetflight.State = .{},
    order: Order = .{},
    hp: f32 = 100,
    racks: u8 = 4,
    rack_wait: f32 = 0,
    launch_wait: f32 = 0,
    second: f32 = 0,
    wing: bool = false,
    flares: u8 = 4,
    flare_wait: f32 = 0,
    flare_fill: f32 = 0,
    gun_wait: f32 = 0,
    heat: f32 = 0,
    jammed: bool = false,
    want: ?u8 = null,
    reacquire: f32 = 0,
    lock: guided.Lock = .{},
    down_for: f32 = 0,
    since_spawn: f32 = 0,
    since_hurt: f32 = 99,
    hurt_by: ?u8 = null,
    hit_mark: f32 = 0,
    kills: u16 = 0,
    deaths: u16 = 0,
    outside: f32 = 0,
    mind: jetpilot.Mind = .{},

    pub fn jet(f: Fighter) Jet {
        return jets[f.kind];
    }

    pub fn health(f: Fighter) f32 {
        return math.clamp01(f.hp / f.jet().hp);
    }

    pub fn smoking(f: Fighter) bool {
        return f.alive and f.health() < 0.55;
    }

    pub fn aflame(f: Fighter) bool {
        return f.alive and f.health() < 0.28;
    }

    pub fn safe(f: Fighter) bool {
        return f.since_spawn < spawn_guard;
    }
};

pub const Bullet = struct {
    active: bool = false,
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    vel: Vec3 = .{},
    life: f32 = 0,
    owner: u8 = 0,
};

pub const Wreck = struct {
    active: bool = false,
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    vel: Vec3 = .{},
    fwd: Vec3 = .{ .z = 1 },
    up: Vec3 = .{ .y = 1 },
    axis: Vec3 = .{ .z = 1 },
    spin: f32 = 0,
    lived: f32 = 0,
    kind: u8 = 0,
    who: u8 = 0,
    torn: bool = false,
    breaks_at: f32 = 0,
    seed: u32 = 0,
};

pub const What = enum { launch, hit, blast, fizzle, kill, flare, splash, tear, respawn, over };

pub const Event = struct {
    what: What,
    at: Vec3 = .{},
    vel: Vec3 = .{},
    who: u8 = 0,
    by: ?u8 = null,
    slot: u8 = 0,
    gun: bool = false,
    crashed: bool = false,
};

pub const Setup = struct {
    per_side: u8 = 4,
    goal: u16 = 20,
    seconds: f32 = 600,
    level: Level = .normal,
    kind: u8 = fleet[0],
    seed: u32 = 7,
    human: bool = true,
    roster: [2][2]u8 = rosterFor(7),
};

pub const fleet = @import("hangar.zig").fleet;

pub fn rosterFor(seed: u32) [2][2]u8 {
    return rosterOf(&fleet, seed);
}

fn heavy(kind: u8) bool {
    return jets[kind].flight.turn < 0.8;
}

fn rosterOf(from: []const u8, seed: u32) [2][2]u8 {
    var light: [jets.len]u8 = undefined;
    var n: usize = 0;

    for (from) |k| {
        if (heavy(k)) continue;

        light[n] = k;
        n += 1;
    }

    const pick = if (n > 0) light[0..n] else from;
    const at = (seed *% 2654435769 >> 8) % pick.len;

    return .{
        .{ pick[at], pick[(at + 1) % pick.len] },
        .{ pick[(at + 2) % pick.len], pick[(at + 3) % pick.len] },
    };
}

pub const Threat = struct {
    index: usize,
    distance: f32,
    seconds: f32,
};

pub const gun_speed: f32 = 1080;
pub const gun_reach: f32 = 1500;
pub const gun_every: f32 = 0.05;
pub const lock_reach: f32 = 3400;
pub const lock_cone: f32 = 0.42;
pub const help_cone: f32 = 0.07;
const help_bend: f32 = 0.05;
pub const respawn_after: f32 = 5;
pub const field: f32 = 9000;
pub const spawn_guard: f32 = 3;
const spawn_apart: f32 = 3400;
const opening_clearance: f32 = 190;
const gun_life: f32 = 1.35;
const gun_hurt: f32 = 5.2;
const gun_size: f32 = 8.5;
const human_help: f32 = 3.2;
const gun_heat: f32 = 0.019;
const gun_cool: f32 = 0.3;
const missile_hurt: f32 = 58;
const missile_size: f32 = 4;
pub const rack_time: f32 = 7;
const pair_gap: f32 = 0.09;
const launch_gap: f32 = 0.7;
const flare_time: f32 = 14;
const flare_burst = 6;
const crash_height: f32 = 5;
const canopy: f32 = 18;
const wreck_life: f32 = 16;
const credit: f32 = 9;

fn seaLevel(_: f32, _: f32) f32 {
    return 0;
}

fn clear(_: Vec3) f32 {
    return 0;
}

pub const Fight = struct {
    setup: Setup = .{},
    fighters: [seats]Fighter = @splat(.{}),
    missiles: [missile_cap]guided.Missile = @splat(.{}),
    flares: [flare_cap]guided.Flare = @splat(.{}),
    bullets: [bullet_cap]Bullet = @splat(.{}),
    wrecks: [seats]Wreck = @splat(.{}),
    events: [event_cap]Event = undefined,
    event_count: usize = 0,
    flare_next: usize = 0,
    bullet_next: usize = 0,
    score: [2]u16 = .{ 0, 0 },
    clock: f32 = 0,
    over: bool = false,
    over_for: f32 = 0,
    dice: u32 = 7,
    ground: *const fn (x: f32, z: f32) f32 = seaLevel,
    cloud: *const fn (at: Vec3) f32 = clear,
    trees: ?*const fn (at: Vec3) bool = null,
    grip: ?*const fn (slot: u8) bool = null,

    pub fn begin(f: *Fight, setup: Setup) void {
        const ground = f.ground;
        const cloud = f.cloud;
        const trees = f.trees;
        const grip = f.grip;

        f.* = .{ .setup = setup, .dice = (setup.seed *% 2654435769) | 1, .ground = ground, .cloud = cloud, .trees = trees, .grip = grip };

        const n: usize = @min(@as(usize, setup.per_side), seats / 2);

        for (0..n * 2) |i| {
            const p = &f.fighters[i];

            p.active = true;
            p.side = @intCast(i % 2);
            p.bot = !(setup.human and i == you);
            p.kind = if (i == you) setup.kind else setup.roster[i % 2][(i / 2) % 2];
            p.mind = jetpilot.Mind.init(setup.level, f.roll());
            f.spawn(i, true);
        }

        f.event_count = 0;
    }

    pub fn roll(f: *Fight) f32 {
        f.dice ^= f.dice << 13;
        f.dice ^= f.dice >> 17;
        f.dice ^= f.dice << 5;

        return @as(f32, @floatFromInt(f.dice >> 8)) / 16777216;
    }

    // A human takes a bot's place only after loading and choosing an aircraft.
    // Retire the previous pilot's ordnance before reusing the seat.
    pub fn pilot(f: *Fight, i: usize, kind: ?u8) void {
        for (&f.bullets) |*b| {
            if (b.owner == i) b.active = false;
        }
        for (&f.missiles) |*m| {
            if (m.owner == i) m.active = false;
            if (guided.same(m.target, .{ .jet = @intCast(i) })) m.target = .none;
        }
        f.wrecks[i] = .{};
        f.fighters[i] = .{
            .active = true,
            .side = @intCast(i % 2),
            .kind = kind orelse f.setup.roster[i % 2][(i / 2) % 2],
            .bot = kind == null,
            .mind = jetpilot.Mind.init(f.setup.level, f.roll()),
        };
        f.spawn(i, f.clock == 0);
    }

    pub fn emit(f: *Fight, e: Event) void {
        if (f.event_count == event_cap) return;

        f.events[f.event_count] = e;
        f.event_count += 1;
    }

    fn inTrees(f: *const Fight, fly: jetflight.State) bool {
        const hit = f.trees orelse return false;

        return hit(fly.pos) or hit(fly.prev.lerp(fly.pos, 0.5));
    }

    pub fn floorAt(f: *const Fight, p: Vec3) f32 {
        return @max(0, f.ground(p.x, p.z));
    }

    pub fn terrainAhead(f: *const Fight, pos: Vec3, velocity: Vec3) bool {
        const floor = f.floorAt(pos);
        for ([_]f32{ 0.35, 0.70, 1.05, 1.4, 1.75, 2.1 }) |seconds| {
            const ahead = pos.add(velocity.scale(seconds));
            const ground = f.floorAt(ahead);
            if (ahead.y < ground + 36 and (velocity.y < -4 or ground > floor + 24)) return true;
        }
        return false;
    }

    fn spawn(f: *Fight, i: usize, first: bool) void {
        const p = &f.fighters[i];
        const way: f32 = if (p.side == 0) -1 else 1;
        const row: f32 = @floatFromInt(i / 2);
        var hub: Vec3 = .{};

        if (!first) hub = f.middle().scale(0.45);

        const wide = (row - @as(f32, @floatFromInt(f.setup.per_side - 1)) / 2) * 170;
        const back = if (first) spawn_apart * 0.5 + @mod(row, 2) * 120 else spawn_apart * 0.62;
        // Start over the runway with nearby terrain for speed cues. Keep
        // both formations at the same height. Re-entry can be over a ridge.
        const offset: f32 = if (first) 0 else (f.roll() - 0.5) * 900;
        const height: f32 = if (first) 325 else 740 + f.roll() * 360;
        var pos = vec(hub.x + wide + offset, height + row * 45, hub.z + way * back);
        const face = if (first) vec(0, 0, -way) else hub.sub(pos).mul(vec(1, 0, 1)).normalize();
        const clearance = if (first) opening_clearance else 260;

        for (0..9) |k| {
            const ahead = pos.add(face.scale(@as(f32, @floatFromInt(k)) * 250));
            pos.y = @max(pos.y, f.floorAt(ahead) + clearance);
        }
        p.fly = jetflight.place(pos, face, p.jet().flight.cruise);
        p.alive = true;
        p.hp = p.jet().hp;
        p.racks = p.jet().racks;
        p.flares = p.jet().flares;
        p.rack_wait = 0;
        p.launch_wait = 1.5;
        p.second = 0;
        p.heat = 0;
        p.jammed = false;
        p.want = null;
        p.reacquire = 0;
        p.lock = .{};
        p.down_for = 0;
        p.since_spawn = 0;
        p.since_hurt = 99;
        p.hurt_by = null;
        p.order = .{};
        p.outside = 0;
        p.mind.fresh(f.roll());
        f.emit(.{ .what = .respawn, .at = pos, .who = @intCast(i) });
    }

    fn middle(f: *const Fight) Vec3 {
        var sum: Vec3 = .{};
        var n: f32 = 0;

        for (f.fighters) |p| {
            if (!p.active or !p.alive) continue;

            sum = sum.add(p.fly.pos);
            n += 1;
        }

        return if (n > 0) vec(sum.x / n, 0, sum.z / n) else .{};
    }

    pub fn step(f: *Fight, dt: f32) void {
        f.clock += dt;

        if (f.over) f.over_for += dt;

        for (&f.fighters, 0..) |*p, i| {
            if (!p.active) continue;

            p.hit_mark = @max(0, p.hit_mark - dt);

            if (!p.alive) {
                p.down_for += dt;

                if (p.down_for >= respawn_after and !f.over) f.spawn(i, false);

                continue;
            }

            if (p.bot) p.order = jetpilot.think(f, i, dt);

            f.live(i, dt);
        }

        f.shots(dt);
        f.chase(dt);

        for (&f.flares) |*fl| guided.flareStep(fl, dt);

        f.fall(dt);

        if (!f.over and f.setup.seconds > 0 and f.clock >= f.setup.seconds) f.finish();
    }

    fn live(f: *Fight, i: usize, dt: f32) void {
        const p = &f.fighters[i];
        const jet = p.jet();

        p.since_spawn += dt;
        p.since_hurt += dt;
        p.gun_wait = @max(0, p.gun_wait - dt);
        p.launch_wait = @max(0, p.launch_wait - dt);
        p.flare_wait = @max(0, p.flare_wait - dt);
        p.heat = @max(0, p.heat - gun_cool * dt);

        if (p.jammed and p.heat < 0.25) p.jammed = false;

        if (p.racks < jet.racks) {
            p.rack_wait += dt;

            if (p.rack_wait >= rack_time) {
                p.rack_wait = 0;
                p.racks += 1;
            }
        }

        if (p.flares < jet.flares) {
            p.flare_fill += dt;

            if (p.flare_fill >= flare_time) {
                p.flare_fill = 0;
                p.flares += 1;
            }
        }

        var in = p.order.in;

        f.fence(p, &in, dt);
        jetflight.step(&p.fly, in, jet.flight, dt);
        f.aim(i, dt);

        if (!f.over) {
            if (p.order.gun) f.gun(i);
            if (p.order.missile and p.launch_wait <= 0 and p.racks > 0) f.pair(i);
            if (p.second > 0) {
                p.second -= dt;

                if (p.second <= 0) f.launch(i);
            }
            if (p.order.flare) f.flare(i);
        }

        const floor = f.floorAt(p.fly.pos);

        const low = p.fly.pos.y < floor + crash_height;

        if (low or (i == you and p.fly.pos.y < floor + canopy and f.inTrees(p.fly))) {
            if (low) p.fly.pos.y = floor + crash_height;

            f.kill(i, if (p.since_hurt < credit) p.hurt_by else null, false, true);
        }
    }

    fn fence(f: *Fight, p: *Fighter, in: *jetflight.Input, dt: f32) void {
        _ = f;

        const far = p.fly.pos.flatLength();

        if (far < field) {
            p.outside = 0;

            return;
        }

        const leaving = p.fly.path.x * p.fly.pos.x + p.fly.path.z * p.fly.pos.z > 0;

        p.outside += dt;

        if (far < field * 1.18 or !leaving) return;

        const home = vec(-p.fly.pos.x / far, 0.05, -p.fly.pos.z / far).normalize();
        const push = in.push;

        in.* = jetflight.toward(p.fly, home, 1);
        in.push = push;
    }

    pub fn cone(f: *const Fight, i: usize, k: usize) ?f32 {
        const p = &f.fighters[i];
        const o = &f.fighters[k];

        if (!o.active or !o.alive or o.side == p.side) return null;

        const to = o.fly.pos.sub(p.fly.pos);

        if (to.length() > lock_reach) return null;

        return guided.angle(p.fly.fwd, to);
    }

    fn best(f: *const Fight, i: usize, skip: ?u8, facing: bool) ?u8 {
        const p = &f.fighters[i];
        var least: f32 = 1e9;
        var pick: ?u8 = null;

        for (f.fighters, 0..) |o, k| {
            if (!o.active or !o.alive or o.side == p.side or skip == @as(u8, @intCast(k))) continue;

            const to = o.fly.pos.sub(p.fly.pos);
            const distance = to.length();
            if (facing and (distance >= 2300 or to.dot(p.fly.fwd) <= 0.78 * distance)) continue;
            const cost = distance * (0.4 + guided.angle(p.fly.fwd, to));

            if (cost < least) {
                least = cost;
                pick = @intCast(k);
            }
        }

        return pick;
    }

    fn nextContact(f: *const Fight, i: usize, from: u8) ?u8 {
        for (1..seats) |offset| {
            const k = (from + offset) % seats;
            const other = &f.fighters[k];
            if (other.active and other.alive and other.side != f.fighters[i].side) return @intCast(k);
        }
        return null;
    }

    fn rejoinContact(f: *const Fight, i: usize, selected: u8) ?u8 {
        const p = &f.fighters[i];
        const old = f.fighters[selected].fly.pos.sub(p.fly.pos);
        if (old.length() < lock_reach and p.fly.fwd.dot(old) > 0) return null;
        return f.best(i, selected, true);
    }

    fn aim(f: *Fight, i: usize, dt: f32) void {
        const p = &f.fighters[i];

        if (p.want) |k| {
            if (!f.fighters[k].alive) p.want = null;
        }

        if (!p.bot) {
            p.reacquire = @max(0, p.reacquire - dt);
            if (p.want) |k| {
                if (p.order.next) {
                    p.want = f.nextContact(i, k) orelse k;
                    p.reacquire = 4;
                } else if (p.reacquire == 0 and !p.lock.full and !p.order.gun and !p.order.missile) {
                    if (f.rejoinContact(i, k)) |next| p.want = next;
                    p.reacquire = 0.65;
                }
            } else {
                p.want = f.best(i, null, false);
            }
        }

        const k = p.want orelse {
            guided.lockStep(&p.lock, null, 1, dt);

            return;
        };

        const off = f.cone(i, k);
        const seen = off != null and off.? < lock_cone and f.cloud(f.fighters[k].fly.pos) < 0.6;
        const need = if (p.bot) p.mind.lockTime() else 0.85;

        guided.lockStep(&p.lock, if (seen) .{ .jet = k } else null, need, dt);
    }

    fn gun(f: *Fight, i: usize) void {
        const p = &f.fighters[i];

        if (p.gun_wait > 0 or p.jammed) return;

        p.gun_wait = gun_every;
        p.heat += gun_heat + gun_cool * gun_every;

        if (p.heat >= 1) p.jammed = true;

        const spread: f32 = if (p.bot) p.mind.spread() else 0.0022;
        const s = p.fly;
        const line = if (p.bot) s.fwd else f.bent(i);
        const dir = line.add(s.up.scale((f.roll() - 0.5) * 2 * spread)).add(s.right().scale((f.roll() - 0.5) * 2 * spread)).normalize();
        const from = s.pos.add(s.fwd.scale(shapes[p.kind].front() * 0.92)).sub(s.up.scale(0.6));

        f.bullets[f.bullet_next] = .{ .active = true, .pos = from, .prev = from, .vel = s.vel().add(dir.scale(gun_speed)), .life = gun_life, .owner = @intCast(i) };
        f.bullet_next = (f.bullet_next + 1) % bullet_cap;
    }

    fn bent(f: *const Fight, i: usize) Vec3 {
        const p = &f.fighters[i];
        const at = f.lead(i, p.want orelse return p.fly.fwd) orelse return p.fly.fwd;
        const to = at.sub(p.fly.pos);

        if (guided.angle(p.fly.fwd, to) > help_cone) return p.fly.fwd;

        return guided.turned(p.fly.fwd, to.normalize(), help_bend);
    }

    fn pair(f: *Fight, i: usize) void {
        const p = &f.fighters[i];

        p.racks -= 1;
        p.launch_wait = launch_gap;
        p.second = if (!p.bot or p.mind.pairs(f.roll())) pair_gap else 0;
        f.launch(i);
    }

    fn launch(f: *Fight, i: usize) void {
        const p = &f.fighters[i];
        const s = p.fly;
        const way: f32 = if (p.wing) 1 else -1;

        p.wing = !p.wing;

        for (&f.missiles, 0..) |*m, slot| {
            if (m.active) continue;

            const from = s.pos.add(s.right().scale(way * shapes[p.kind].span() * 0.55)).sub(s.up.scale(0.9));
            const kick = s.right().scale(way * 26).sub(s.up.scale(10));

            m.* = guided.launch(.air, from, s.vel().add(s.fwd.scale(60)).add(kick), @intCast(i), if (p.lock.full) p.lock.target else .none);
            f.emit(.{ .what = .launch, .at = from, .vel = m.vel, .who = @intCast(i), .slot = @intCast(slot) });

            return;
        }
    }

    fn flare(f: *Fight, i: usize) void {
        const p = &f.fighters[i];

        if (p.flares == 0 or p.flare_wait > 0) return;

        p.flares -= 1;
        p.flare_wait = 1.2;
        f.burst(p.fly);
        f.emit(.{ .what = .flare, .at = p.fly.pos, .vel = p.fly.vel(), .who = @intCast(i) });
    }

    fn burst(f: *Fight, s: jetflight.State) void {
        for (0..flare_burst) |n| {
            const k: f32 = @floatFromInt(n);
            const way: f32 = if (n % 2 == 0) 1 else -1;
            const out = s.right().scale(way * (24 + k * 7)).sub(s.up.scale(30 - k * 6)).sub(s.fwd.scale(20 + k * 14));

            f.flares[f.flare_next] = guided.dropFlare(s.pos.sub(s.fwd.scale(4 + k * 2)), s.vel().scale(0.72).add(out));
            f.flare_next = (f.flare_next + 1) % flare_cap;
        }
    }

    fn shots(f: *Fight, dt: f32) void {
        for (&f.bullets) |*b| {
            if (!b.active) continue;

            b.life -= dt;
            b.prev = b.pos;
            b.pos = b.pos.add(b.vel.scale(dt));

            if (b.life <= 0 or b.pos.y < 0) {
                b.active = false;

                continue;
            }

            const human = !f.fighters[b.owner].bot;
            const side = f.fighters[b.owner].side;

            for (&f.fighters, 0..) |*o, k| {
                if (!o.active or !o.alive or o.side == side) continue;

                const rel = b.pos.sub(o.fly.pos);

                if (rel.dot(rel) > 90 * 90) continue;

                const back = b.vel.sub(o.fly.vel()).scale(-dt);
                const t = math.clamp01(-rel.dot(back) / @max(1e-3, back.dot(back)));

                if (rel.add(back.scale(t)).length() > gun_size + (if (human) human_help else 0)) continue;

                b.active = false;
                f.emit(.{ .what = .hit, .at = o.fly.pos.add(rel.add(back.scale(t)).scale(0.4)), .vel = o.fly.vel(), .who = @intCast(k), .by = b.owner, .gun = true });
                f.hurt(k, gun_hurt, b.owner, true);

                break;
            }
        }
    }

    pub fn targetOf(f: *const Fight, t: guided.Target) ?*const Fighter {
        return switch (t) {
            .jet => |k| if (f.fighters[k].active and f.fighters[k].alive) &f.fighters[k] else null,
            else => null,
        };
    }

    fn chase(f: *Fight, dt: f32) void {
        for (&f.missiles, 0..) |*m, slot| {
            if (!m.active) continue;

            var at: ?Vec3 = null;
            var moving: Vec3 = .{};

            if (f.targetOf(m.target)) |t| {
                at = t.fly.pos;
                moving = t.fly.vel();

                if (guided.fooled(m.*, &f.flares, t.fly.pos)) |i| {
                    m.fooled = true;
                    m.target = .{ .point = f.flares[i].pos };
                }
            }

            if (m.fooled) {
                at = null;

                switch (m.target) {
                    .point => |spot| at = spot,
                    else => {},
                }
            }

            guided.step(m, at, moving, dt);

            if (m.active and m.fooled and at != null and guided.passed(m.*, at.?, .{}, dt) < 14) {
                m.active = false;
                f.emit(.{ .what = .fizzle, .at = m.pos, .vel = m.vel, .slot = @intCast(slot), .who = m.owner });

                continue;
            }

            if (!m.active or m.pos.y < f.floorAt(m.pos)) {
                m.active = false;
                f.emit(.{ .what = .fizzle, .at = m.pos, .vel = m.vel, .slot = @intCast(slot), .who = m.owner });

                continue;
            }

            const side = f.fighters[m.owner].side;

            for (f.fighters, 0..) |o, k| {
                if (!o.active or !o.alive or o.side == side or m.lived < 0.12) continue;

                if (!guided.struck(m.*, o.fly.pos, o.fly.vel(), missile_size, dt)) continue;

                if (k == you and !f.over and !o.safe() and o.hp <= missile_hurt) {
                    if (f.grip) |grip| _ = grip(@intCast(slot));
                }

                f.connect(m, @intCast(slot), k);

                break;
            }
        }
    }

    fn connect(f: *Fight, m: *guided.Missile, slot: u8, k: usize) void {
        const o = &f.fighters[k];

        m.active = false;
        f.emit(.{ .what = .blast, .at = o.fly.pos.lerp(m.pos, 0.3), .vel = o.fly.vel(), .who = @intCast(k), .by = m.owner, .slot = slot });
        f.hurt(k, missile_hurt, m.owner, false);
    }

    pub fn hurt(f: *Fight, k: usize, amount: f32, by: u8, bullet: bool) void {
        const o = &f.fighters[k];

        if (!o.alive or o.safe() or f.over) return;

        o.hp -= amount;
        o.since_hurt = 0;
        o.hurt_by = by;
        f.fighters[by].hit_mark = 0.18;

        if (o.hp <= 0) f.kill(k, by, bullet, false);
    }

    fn kill(f: *Fight, k: usize, by: ?u8, bullet: bool, crashed: bool) void {
        const o = &f.fighters[k];

        o.alive = false;
        o.hp = 0;
        o.down_for = 0;
        o.deaths += 1;
        o.lock = .{};

        for (&f.missiles) |*m| {
            if (guided.same(m.target, .{ .jet = @intCast(k) })) m.target = .none;
        }

        if (by) |b| {
            f.fighters[b].kills += 1;
            f.fighters[b].hit_mark = 0.4;
        }

        if (!f.over) {
            f.score[1 - o.side] += 1;

            if (f.score[1 - o.side] >= f.setup.goal) f.finish();
        }

        f.emit(.{ .what = .kill, .at = o.fly.pos, .vel = o.fly.vel(), .who = @intCast(k), .by = by, .gun = bullet, .crashed = crashed });

        if (crashed) {
            if (f.floorAt(o.fly.pos) <= 1) f.emit(.{ .what = .splash, .at = o.fly.pos, .vel = o.fly.vel(), .who = @intCast(k) });

            return;
        }

        f.wreck(k, bullet);
    }

    fn wreck(f: *Fight, k: usize, bullet: bool) void {
        const o = &f.fighters[k];
        const lean = vec(f.roll() - 0.5, f.roll() - 0.5, f.roll() - 0.5);

        f.wrecks[k] = .{
            .active = true,
            .pos = o.fly.pos,
            .prev = o.fly.prev,
            .vel = o.fly.vel(),
            .fwd = o.fly.fwd,
            .up = o.fly.up,
            .axis = o.fly.fwd.add(lean.scale(1.1)).normalize(),
            .spin = (if (f.roll() < 0.5) @as(f32, -1) else 1) * (1.4 + f.roll() * 2.4),
            .kind = o.kind,
            .who = @intCast(k),
            .breaks_at = if (bullet) 1.1 + f.roll() * 1.4 else 0.12 + f.roll() * 0.5,
            .seed = f.dice,
        };
    }

    // Client-only motion and tracers. Damage, lock-on, ammo and scores arrive
    // from the worker. No AI or hit detection runs on a network replica.
    pub fn present(f: *Fight, dt: f32) void {
        for (&f.fighters, 0..) |*p, i| {
            if (!p.active or !p.alive) continue;
            const s = &p.fly;
            if (i == you) {
                var in = p.order.in;
                f.fence(p, &in, dt);
                jetflight.step(s, in, p.jet().flight, dt);
            } else {
                s.prev = s.pos;
                s.fwd_prev = s.fwd;
                s.up_prev = s.up;
                s.pos = s.pos.add(s.vel().scale(dt));
            }
            p.gun_wait = @max(0, p.gun_wait - dt);
            if (p.order.gun and !p.jammed and !f.over) {
                const heat = p.heat;
                f.gun(i);
                p.heat = heat;
                p.jammed = false;
            }
        }
        for (&f.bullets) |*b| {
            if (!b.active) continue;
            b.prev = b.pos;
            b.pos = b.pos.add(b.vel.scale(dt));
            b.life -= dt;
            if (b.life <= 0) b.active = false;
        }
        for (&f.missiles) |*m| {
            if (!m.active) continue;
            m.pos = m.pos.add(m.vel.scale(dt));
            m.fuel -= dt;
        }
        for (&f.flares) |*fl| guided.flareStep(fl, dt);
        const count = f.event_count;
        f.fall(dt);
        f.event_count = count;
    }

    pub fn presentEvent(f: *Fight, e: Event) void {
        switch (e.what) {
            .launch => f.missiles[e.slot] = guided.launch(.air, e.at, e.vel, e.who, .none),
            .kill => if (!e.crashed) f.wreck(e.who, e.gun),
            .splash => f.wrecks[e.who].active = false,
            .flare => f.burst(f.fighters[e.who].fly),
            .blast, .fizzle => f.missiles[e.slot].active = false,
            else => {},
        }
        f.emit(e);
    }

    fn fall(f: *Fight, dt: f32) void {
        for (&f.wrecks) |*w| {
            if (!w.active) continue;

            w.lived += dt;
            w.prev = w.pos;
            w.vel = w.vel.scale(@max(0, 1 - 0.32 * dt));
            w.vel.y -= 26 * dt;
            w.pos = w.pos.add(w.vel.scale(dt));

            const c = @cos(w.spin * dt);
            const s = @sin(w.spin * dt);

            for ([_]*Vec3{ &w.fwd, &w.up }) |v| v.* = v.scale(c).add(w.axis.cross(v.*).scale(s)).add(w.axis.scale(w.axis.dot(v.*) * (1 - c))).normalize();

            if (!w.torn and w.lived >= w.breaks_at) {
                w.torn = true;
                f.emit(.{ .what = .tear, .at = w.pos, .vel = w.vel, .who = w.who });
            }

            if (w.pos.y <= f.floorAt(w.pos)) {
                w.active = false;
                f.emit(.{ .what = .splash, .at = w.pos, .vel = w.vel, .who = w.who });
            } else if (w.lived > wreck_life) w.active = false;
        }
    }

    fn finish(f: *Fight) void {
        f.over = true;
        f.over_for = 0;
        f.emit(.{ .what = .over });
    }

    pub fn winner(f: *const Fight) ?u1 {
        if (f.score[0] == f.score[1]) return null;

        return if (f.score[0] > f.score[1]) 0 else 1;
    }

    pub fn threat(f: *const Fight, i: usize) ?Threat {
        const p = &f.fighters[i];
        var nearest: ?Threat = null;

        for (f.missiles, 0..) |m, k| {
            if (!m.active or m.fooled or !guided.same(m.target, .{ .jet = @intCast(i) })) continue;

            const to = p.fly.pos.sub(m.pos);
            const d = to.length();
            const closing = @max(60, m.vel.sub(p.fly.vel()).dot(to.scale(1 / @max(1, d))));

            if (guided.angle(m.vel, to) > 1.3) continue;

            if (nearest == null or d < nearest.?.distance) nearest = .{ .index = k, .distance = d, .seconds = d / closing };
        }

        return nearest;
    }

    pub fn lockingPilot(f: *const Fight, i: usize) ?u8 {
        var strongest: f32 = 0.4;
        var pilot_index: ?u8 = null;

        for (f.fighters, 0..) |o, k| {
            if (!o.active or !o.alive or o.lock.held <= strongest or !guided.same(o.lock.target, .{ .jet = @intCast(i) })) continue;

            strongest = o.lock.held;
            pilot_index = @intCast(k);
        }

        return pilot_index;
    }

    pub fn lead(f: *const Fight, i: usize, k: usize) ?Vec3 {
        const p = f.fighters[i].fly;
        const o = f.fighters[k].fly;
        const t = jetflight.leadTime(p.pos, p.vel(), gun_speed, o.pos, o.vel()) orelse return null;

        if (t > gun_life) return null;

        return o.pos.add(o.vel().sub(p.vel()).scale(t));
    }
};

fn woods(_: Vec3) bool {
    return true;
}

test "low opening pass clears terrain ahead for both formations" {
    const Ridge = struct {
        fn ground(_: f32, z: f32) f32 {
            return if (@abs(@abs(z) - (spawn_apart * 0.5 - 1000)) < 50) 900 else 0;
        }
    };
    var f = Fight{};
    f.begin(.{ .per_side = 1 });
    try std.testing.expect(f.fighters[0].fly.pos.y < 700);
    try std.testing.expectEqual(f.fighters[0].fly.pos.y, f.fighters[1].fly.pos.y);
    f.ground = Ridge.ground;
    f.begin(.{ .per_side = 1 });
    for (f.fighters[0..2]) |pilot| try std.testing.expect(pilot.fly.pos.y >= 900 + opening_clearance);
}

test "jet matches open at maneuvering speed and still accelerate under burner" {
    var f = Fight{};
    f.begin(.{ .per_side = 1 });
    var s = f.fighters[you].fly;
    const make = f.fighters[you].jet().flight;

    for (0..60) |_| jetflight.step(&s, jetflight.stick(s, 0, 0), make, 1.0 / 60.0);
    const opening = s.speed * jetflight.kmh;
    try std.testing.expect(opening > 780 and opening < 990);

    for (0..120) |_| jetflight.step(&s, .{ .push = 1 }, make, 1.0 / 60.0);
    try std.testing.expect(s.speed * jetflight.kmh > opening + 170);
}

test "only a player's jet close to the ground is stopped by trees" {
    const Case = struct { seat: usize, high: f32, alive: bool };

    for ([_]Case{ .{ .seat = you, .high = 14, .alive = false }, .{ .seat = you, .high = 40, .alive = true }, .{ .seat = you + 1, .high = 14, .alive = true } }) |c| {
        var f = Fight{ .trees = woods };

        f.begin(.{ .per_side = 1, .seed = 3 });

        const p = &f.fighters[c.seat];

        p.fly.pos.y = c.high;
        p.fly.path = .{ .z = 1 };
        f.step(1.0 / 60.0);

        try std.testing.expectEqual(c.alive, p.alive);
    }
}

test "a missile replay cannot delay or repeat a lethal hit" {
    const Hand = struct {
        var asked: u32 = 0;

        fn hold(slot: u8) bool {
            std.debug.assert(slot == 2);
            asked += 1;

            return true;
        }
    };

    for ([_]f32{ 40, missile_hurt, 100 }) |hp| {
        var f = Fight{ .grip = Hand.hold };

        f.begin(.{ .per_side = 1, .seed = 3 });
        Hand.asked = 0;

        const p = &f.fighters[you];

        p.hp = hp;
        p.since_spawn = 60;

        const spot = p.fly.pos.sub(p.fly.vel().normalize().scale(40));

        f.missiles[2] = guided.launch(.air, spot, p.fly.vel().normalize().scale(700), you + 1, .{ .jet = you });
        f.missiles[2].lived = 0.5;

        for (0..12) |_| {
            f.chase(tick);
            if (Hand.asked != 0 or !f.missiles[2].active) break;
        }

        try std.testing.expect(!f.missiles[2].active);
        try std.testing.expect(f.event_count > 0 and f.events[0].what == .blast);

        if (hp > missile_hurt) {
            try std.testing.expect(Hand.asked == 0 and p.alive and p.hp == hp - missile_hurt);

            continue;
        }

        try std.testing.expect(!p.alive and p.hp == 0 and p.deaths == 1 and f.wrecks[you].active);
        try std.testing.expect(f.event_count == 2 and f.events[1].what == .kill);
        for (0..12) |_| f.chase(tick);
        try std.testing.expect(Hand.asked == 1 and p.deaths == 1 and f.fighters[you + 1].kills == 1 and f.score[1] == 1);
    }
}

test "flight warning samples the ground ahead and ignores level flight over open water" {
    const Ridge = struct {
        fn ground(_: f32, z: f32) f32 {
            return if (z > 190) 530 else 0;
        }
    };
    const at = vec(0, 550, 0);
    const vel = vec(0, 0, 180);
    const f: Fight = .{ .ground = Ridge.ground };
    try std.testing.expect(f.terrainAhead(at, vel));
    try std.testing.expect(!f.terrainAhead(at, vel.neg()));
    try std.testing.expect(!f.terrainAhead(at.add(.{ .y = 80 }), vel));
    try std.testing.expect(f.terrainAhead(vec(0, 140, -500), vec(0, -70, 130)));
}

test "manual target cycling covers each enemy and keeps the chosen target through a pass" {
    var f: Fight = .{};
    f.begin(.{ .per_side = 3 });
    const p = &f.fighters[0];
    p.fly.pos = vec(0, 500, 0);
    p.fly.fwd = vec(0, 0, 1);
    for ([_]u8{ 1, 3, 5 }, [_]f32{ -800, 650, 900 }) |k, z| f.fighters[k].fly.pos = vec(0, 500, z);

    p.want = 5;
    p.order.next = true;
    for ([_]u8{ 1, 3, 5, 1 }) |k| {
        f.aim(0, tick);
        try std.testing.expectEqual(@as(?u8, k), p.want);
    }

    p.order.next = false;
    f.aim(0, tick);
    try std.testing.expectEqual(@as(?u8, 1), p.want);
    p.reacquire = 0;
    f.fighters[5].fly.pos = vec(0, 500, -10);
    f.aim(0, tick);
    try std.testing.expectEqual(@as(?u8, 3), p.want);
}

test "bots only fly jets from the list, however short it is" {
    var all: [jets.len]u8 = undefined;

    for (&all, 0..) |*k, i| k.* = @intCast(i);

    for (0..all.len) |from| {
        for (from + 1..all.len + 1) |to| {
            const list = all[from..to];
            var light = false;

            for (list) |k| light = light or !heavy(k);

            for (0..20) |seed| {
                for (rosterOf(list, @intCast(seed))) |pair| {
                    for (pair) |k| {
                        try std.testing.expect(std.mem.indexOfScalar(u8, list, k) != null);
                        try std.testing.expect(!light or !heavy(k));
                    }
                }
            }
        }
    }
}
