const std = @import("std");
const math = @import("math.zig");
const geom = @import("geom.zig");
const grid = @import("grid.zig");
const world = @import("world.zig");
const terrain = @import("terrain.zig");
const dronebot = @import("dronebot.zig");
const registry = @import("maps/registry.zig");

const Vec3 = math.Vec3;

pub const Kind = enum(u8) { truck, apc, tank, aa, artillery, fuel };
pub const kind_count = 6;

pub const Spec = struct {
    hp: f32,
    points: u16,
    radius: f32,
    center: f32,
    convoy: bool = false,
    range: f32 = 0,
    gap: f32 = 0,
    burst: u8 = 0,
    reload: f32 = 0,
    damage: f32 = 0,
    spread: f32 = 0.04,
    shell: bool = false,
    shell_speed: f32 = 0,
    splash: f32 = 0,
    chain: f32 = 0,
    chain_damage: f32 = 0,
    turn: f32 = 2,
    label: [:0]const u8,
};

pub const specs = [kind_count]Spec{
    .{ .hp = 120, .points = 100, .radius = 2.6, .center = 1.4, .convoy = true, .label = "Truck" },
    .{ .hp = 260, .points = 200, .radius = 2.8, .center = 1.4, .convoy = true, .range = 55, .gap = 0.14, .burst = 7, .reload = 2.2, .damage = 2.5, .spread = 0.05, .turn = 2.2, .label = "APC" },
    .{ .hp = 520, .points = 350, .radius = 3.4, .center = 1.4, .convoy = true, .range = 70, .gap = 0.1, .burst = 1, .reload = 4.5, .damage = 38, .spread = 0.025, .shell = true, .shell_speed = 85, .splash = 3.5, .turn = 0.9, .label = "Tank" },
    .{ .hp = 180, .points = 250, .radius = 2.2, .center = 1.2, .range = 85, .gap = 0.085, .burst = 12, .reload = 2.4, .damage = 2.6, .spread = 0.035, .turn = 2.6, .label = "AA gun" },
    .{ .hp = 220, .points = 200, .radius = 2.6, .center = 1.2, .range = 150, .gap = 0.1, .burst = 1, .reload = 5, .damage = 45, .spread = 0.05, .shell = true, .shell_speed = 55, .splash = 6, .turn = 0.6, .label = "Artillery" },
    .{ .hp = 90, .points = 75, .radius = 2.2, .center = 1.6, .chain = 13, .chain_damage = 260, .label = "Fuel tank" },
};

pub fn spec(k: Kind) Spec {
    return specs[@backingInt(k)];
}

pub const max_targets = 32;
pub const max_route = 200;
pub const max_shells = 16;
pub const max_events = 64;
pub const convoy_speed: f32 = 6;
pub const convoy_gap: f32 = 12;
pub const convoy_delay: f32 = 4;
pub const chain_share: f32 = 0.4;
pub const convoy_crawl: f32 = 1.4;
pub const convoy_share: f32 = 0.55;
pub const convoy_pace: f32 = 2.2;
pub const convoy_lead: f32 = 15;
pub const bypass: f32 = 3.6;
pub const disable_at: f32 = 0.35;
pub const flyer_radius: f32 = 0.9;
pub const burn_time: f32 = 40;
pub const gravity: f32 = 9.81;

pub const Target = struct {
    used: bool = false,
    kind: Kind = .truck,
    hp: f32 = 0,
    pos: Vec3 = .{},
    yaw: f32 = 0,
    aim_yaw: f32 = 0,
    aim_pitch: f32 = 0,
    along: f32 = 0,
    lane: f32 = 0,
    lane_want: f32 = 0,
    wait: f32 = 0,
    moving: bool = false,
    dead: bool = false,
    disabled: bool = false,
    escaped: bool = false,
    burn: f32 = 0,
    cool: f32 = 0,
    left: u8 = 0,
    flash: f32 = 0,
    seen: f32 = 0,

    pub fn center(t: *const Target) Vec3 {
        return t.pos.add(.{ .y = spec(t.kind).center });
    }

    pub fn active(t: *const Target) bool {
        return t.used and !t.dead and !t.escaped;
    }

    pub fn muzzle(t: *const Target) Vec3 {
        const s = spec(t.kind);

        return t.pos.add(.{ .y = s.center + 0.6 }).add(math.lookDir(t.aim_yaw, t.aim_pitch).scale(s.radius * 0.8));
    }

    pub fn lift(t: *const Target) f32 {
        return if (t.kind == .tank) @min(t.aim_pitch, 0.6) else t.aim_pitch;
    }

    pub fn barrel(t: *const Target) Vec3 {
        const Mount = struct { ring: f32, high: f32, ahead: f32, long: f32 };
        const m: Mount = switch (t.kind) {
            .tank => .{ .ring = -0.65, .high = 1.98, .ahead = 1.76, .long = 3.7 },
            .aa => .{ .ring = -0.52, .high = 0.95, .ahead = -0.12, .long = 2.3 },
            .artillery => .{ .ring = -1, .high = 1.2, .ahead = 0, .long = 4.85 },
            .apc => .{ .ring = 1.3, .high = 2.25, .ahead = 0, .long = 0.6 },
            .truck, .fuel => return t.muzzle(),
        };

        return t.pos.add(.{ .y = m.high }).add(math.lookDir(t.yaw, 0).scale(m.ring)).add(math.lookDir(t.aim_yaw, 0).scale(m.ahead)).add(math.lookDir(t.aim_yaw, t.lift()).scale(m.long));
    }

    fn clearMouth(t: *const Target, from: Vec3) Vec3 {
        const tip = t.barrel();
        const gap = tip.sub(from);
        const d = gap.length();

        if (d < 1e-3 or dronebot.clearance(from, gap.scale(1 / d), d) < d) return from;

        return tip;
    }
};

pub const Flyer = struct {
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    alive: bool = false,
    hostile: bool = false,
};

pub const EventKind = enum(u8) { tracer, shell, blast, wreck, disabled, escape, hit };

pub const Event = struct {
    kind: EventKind = .tracer,
    target: u8 = 0,
    victim: u8 = 255,
    from: Vec3 = .{},
    to: Vec3 = .{},
    damage: f32 = 0,
    radius: f32 = 0,
    by: u8 = 255,
};

pub const Shell = struct {
    active: bool = false,
    from: u8 = 0,
    pos: Vec3 = .{},
    vel: Vec3 = .{},
    arc: bool = false,
    life: f32 = 0,
};

pub const Route = struct {
    pts: [max_route]Vec3 = @splat(.{}),
    acc: [max_route]f32 = @splat(0),
    n: usize = 0,
    len: f32 = 0,

    pub const Spot = struct { pos: Vec3, dir: Vec3 };

    pub fn at(r: *const Route, d: f32) Spot {
        if (r.n == 0) return .{ .pos = .{}, .dir = .{ .z = 1 } };

        if (r.n == 1 or d <= 0) return .{ .pos = r.pts[0], .dir = r.dirAt(0) };

        var i: usize = 1;

        while (i < r.n - 1 and r.acc[i] < d) i += 1;

        const a = r.pts[i - 1];
        const b = r.pts[i];
        const span = @max(r.acc[i] - r.acc[i - 1], 1e-3);
        const k = std.math.clamp((d - r.acc[i - 1]) / span, 0, 1);

        return .{ .pos = a.lerp(b, k), .dir = r.dirAt(i - 1) };
    }

    fn dirAt(r: *const Route, i: usize) Vec3 {
        if (r.n < 2) return .{ .z = 1 };

        const j = @min(i, r.n - 2);
        const d = r.pts[j + 1].sub(r.pts[j]);
        const flat: Vec3 = .{ .x = d.x, .z = d.z };
        const l = flat.length();

        return if (l < 1e-4) Vec3{ .z = 1 } else flat.scale(1 / l);
    }

    fn push(r: *Route, p: Vec3) void {
        if (r.n >= max_route) return;

        r.acc[r.n] = if (r.n == 0) 0 else r.acc[r.n - 1] + p.sub(r.pts[r.n - 1]).flatLength();
        r.pts[r.n] = p;
        r.n += 1;
        r.len = r.acc[r.n - 1];
    }
};

pub const Field = struct {
    targets: [max_targets]Target = @splat(.{}),
    count: usize = 0,
    route: Route = .{},
    shells: [max_shells]Shell = @splat(.{}),
    events: [max_events]Event = @splat(.{}),
    event_count: usize = 0,
    destroyed: [kind_count]u16 = @splat(0),
    placed: [kind_count]u16 = @splat(0),
    escaped: u16 = 0,
    score: u32 = 0,
    clock: f32 = 0,
    speed: f32 = convoy_speed,
    depart: f32 = convoy_delay,
    focus: Vec3 = .{},
    prng: std.Random.DefaultPrng = std.Random.DefaultPrng.init(3),

    pub fn clear(f: *Field, seed: u64) void {
        f.* = .{ .prng = std.Random.DefaultPrng.init(seed) };
    }

    fn rand(f: *Field) f32 {
        return f.prng.random().float(f32);
    }

    fn emit(f: *Field, e: Event) void {
        if (f.event_count >= max_events) return;

        f.events[f.event_count] = e;
        f.event_count += 1;
    }

    pub fn drain(f: *Field) []const Event {
        const out = f.events[0..f.event_count];

        f.event_count = 0;

        return out;
    }

    pub fn add(f: *Field, kind: Kind, pos: Vec3, yaw: f32) ?usize {
        if (f.count >= max_targets) return null;

        const i = f.count;

        f.targets[i] = .{ .used = true, .kind = kind, .hp = spec(kind).hp, .pos = pos, .yaw = yaw, .aim_yaw = yaw, .cool = 1 + @as(f32, @floatFromInt(i % 5)) * 0.4 };
        f.count += 1;
        f.placed[@backingInt(kind)] += 1;

        return i;
    }

    pub fn addConvoy(f: *Field, kind: Kind, along: f32) ?usize {
        const spot = f.route.at(along);
        const i = f.add(kind, ground(spot.pos), std.math.atan2(spot.dir.x, spot.dir.z)) orelse return null;

        f.targets[i].along = along;

        return i;
    }

    pub fn left(f: *const Field, kind: Kind) u16 {
        var n: u16 = 0;

        for (f.targets[0..f.count]) |*t| {
            if (t.kind == kind and t.active()) n += 1;
        }

        return n;
    }

    pub const Hit = struct { i: usize, t: f32 };

    pub fn ray(f: *const Field, from: Vec3, dir: Vec3, len: f32) ?Hit {
        var best: ?Hit = null;
        var reach = len;

        for (f.targets[0..f.count], 0..) |*t, i| {
            if (!t.used or t.escaped) continue;

            const s = spec(t.kind);
            const hit = geom.raySphere(from, dir, reach, t.center(), s.radius * (if (t.dead) @as(f32, 0.7) else 1)) orelse continue;

            reach = hit;
            best = .{ .i = i, .t = hit };
        }

        return best;
    }

    pub fn near(f: *const Field, at: Vec3, pad: f32) ?usize {
        for (f.targets[0..f.count], 0..) |*t, i| {
            if (!t.active()) continue;

            if (t.center().sub(at).length() < spec(t.kind).radius + pad) return i;
        }

        return null;
    }

    pub fn damage(f: *Field, i: usize, amount: f32, by: u8) bool {
        const t = &f.targets[i];

        if (!t.active() or amount <= 0) return false;

        const s = spec(t.kind);

        t.hp -= amount;
        t.flash = 0.12;

        if (s.convoy and !t.disabled and t.hp < s.hp * disable_at and t.hp > 0) {
            t.disabled = true;
            t.moving = false;
            f.emit(.{ .kind = .disabled, .target = @intCast(i), .from = t.center(), .to = t.center(), .by = by });
        }

        if (t.hp > 0) return false;

        t.hp = 0;
        t.dead = true;
        t.moving = false;
        t.burn = 0;
        f.destroyed[@backingInt(t.kind)] += 1;
        f.score += s.points;
        f.emit(.{ .kind = .wreck, .target = @intCast(i), .from = t.center(), .to = t.center(), .radius = s.radius, .by = by });

        if (s.chain > 0) {
            f.emit(.{ .kind = .blast, .target = @intCast(i), .from = t.center(), .to = t.center(), .damage = s.chain_damage * 0.35, .radius = s.chain, .by = by });
            f.chainSplash(t.center(), s.chain, s.chain_damage, by);
        }

        return true;
    }

    fn chainSplash(f: *Field, at: Vec3, radius: f32, amount: f32, by: u8) void {
        for (0..f.count) |k| {
            const t = &f.targets[k];

            if (!t.active()) continue;

            const d = @max(0, t.center().sub(at).length() - spec(t.kind).radius * 0.6);

            if (d >= radius) continue;

            const share: f32 = if (t.kind == .fuel) 1 else chain_share;

            _ = f.damage(k, amount * share * (1 - 0.6 * d / radius), by);
        }
    }

    pub fn splash(f: *Field, at: Vec3, radius: f32, amount: f32, by: u8) void {
        for (0..f.count) |k| {
            const t = &f.targets[k];

            if (!t.active()) continue;

            const d = @max(0, t.center().sub(at).length() - spec(t.kind).radius * 0.6);

            if (d >= radius) continue;

            _ = f.damage(k, amount * (1 - 0.6 * d / radius), by);
        }
    }

    fn blocked(f: *const Field, i: usize) ?*const Target {
        const me = &f.targets[i];

        for (f.targets[0..f.count], 0..) |*o, k| {
            if (k == i or !o.used or o.escaped or !spec(o.kind).convoy) continue;

            const ahead = o.along - me.along;

            if (ahead <= 0 or ahead > convoy_gap - 1) continue;
            if (@abs(o.lane - me.lane) > 2.6) continue;

            return o;
        }

        return null;
    }

    fn laneClear(f: *const Field, along: f32, lane: f32) bool {
        const spot = f.route.at(along + 6);
        const side = spot.dir.cross(math.up).normalize();
        const p = spot.pos.add(side.scale(lane));

        return open(p.x, p.z) and @abs(terrain.height(p.x, p.z) - terrain.height(spot.pos.x, spot.pos.z)) < 1.6;
    }

    fn passing(f: *const Field, i: usize) bool {
        const me = &f.targets[i];

        for (f.targets[0..f.count], 0..) |*o, k| {
            if (k == i or !o.used or o.escaped or !spec(o.kind).convoy) continue;
            if (!o.dead and !o.disabled) continue;

            const d = o.along - me.along;

            if (d > -7 and d < 16) return true;
        }

        return false;
    }

    fn drive(f: *Field, i: usize, dt: f32) void {
        const t = &f.targets[i];

        if (t.disabled or f.route.n < 2) {
            t.moving = false;

            return;
        }

        if (f.clock < f.depart) return;

        if (f.blocked(i)) |o| {
            t.moving = false;
            t.wait += dt;

            if (t.wait > 2.5 and (o.dead or o.disabled) and t.lane_want == 0) {
                if (f.laneClear(t.along, bypass)) {
                    t.lane_want = bypass;
                } else if (f.laneClear(t.along, -bypass)) {
                    t.lane_want = -bypass;
                }
            }
        } else {
            t.wait = 0;
            t.moving = true;
            t.along += f.speed * dt;
        }

        if (t.lane_want != 0 and !f.passing(i)) t.lane_want = 0;

        const shift = std.math.clamp(t.lane_want - t.lane, -1.8 * dt, 1.8 * dt);

        t.lane += shift;

        if (t.along >= f.route.len) {
            t.escaped = true;
            t.moving = false;
            f.escaped += 1;
            f.emit(.{ .kind = .escape, .target = @intCast(i), .from = t.pos, .to = t.pos });

            return;
        }

        const spot = f.route.at(t.along);
        const side = spot.dir.cross(math.up).normalize();
        const p = spot.pos.add(side.scale(t.lane));
        const want = std.math.atan2(spot.dir.x + side.x * shift * 2, spot.dir.z + side.z * shift * 2);

        t.pos = .{ .x = p.x, .y = terrain.height(p.x, p.z), .z = p.z };
        t.yaw += wrap(want - t.yaw) * @min(1, dt * 4);
    }

    fn pickFlyer(t: *const Target, flyers: []const Flyer, reach: f32) ?usize {
        var best: ?usize = null;
        var near_d = reach;
        const from = t.center();

        for (flyers, 0..) |fl, k| {
            if (!fl.alive or !fl.hostile) continue;

            const d = fl.pos.sub(from).length();

            if (d >= near_d) continue;

            near_d = d;
            best = k;
        }

        return best;
    }

    fn arm(f: *Field, i: usize, flyers: []const Flyer, dt: f32) void {
        const t = &f.targets[i];
        const s = spec(t.kind);

        if (s.range <= 0) return;

        t.cool -= dt;

        const k = pickFlyer(t, flyers, s.range) orelse {
            t.seen = 0;
            t.aim_yaw += wrap(t.yaw - t.aim_yaw) * @min(1, dt * 0.5);

            return;
        };
        const fl = flyers[k];
        const from = t.muzzle();
        const d = fl.pos.sub(from).length();
        const speed = if (s.shell) s.shell_speed else 400;
        const lead = fl.pos.add(fl.vel.scale(d / speed));
        const to = lead.sub(from);
        const want_yaw = std.math.atan2(to.x, to.z);
        const flat = @max(@sqrt(to.x * to.x + to.z * to.z), 0.1);
        var want_pitch = std.math.atan2(to.y, flat);

        if (t.kind == .artillery) want_pitch = std.math.clamp(ballistic(flat, to.y, s.shell_speed) orelse 0.7, 0.05, 1.2);

        want_pitch = std.math.clamp(want_pitch, -0.1, 1.45);
        t.aim_yaw += std.math.clamp(wrap(want_yaw - t.aim_yaw), -s.turn * dt, s.turn * dt);
        t.aim_pitch += std.math.clamp(want_pitch - t.aim_pitch, -s.turn * dt, s.turn * dt);
        t.seen += dt;

        if (t.cool > 0 or t.seen < 0.6) return;
        if (@abs(wrap(want_yaw - t.aim_yaw)) > 0.12) return;

        const dir = to.scale(1 / @max(to.length(), 1e-3));

        if (!s.shell and dronebot.clearance(from, dir, d) < d - 1.2) {
            t.cool = 0.3;

            return;
        }

        if (t.left == 0) t.left = s.burst;

        t.left -= 1;
        t.cool = if (t.left == 0) s.reload else s.gap;

        const fast = fl.vel.length();
        const err = s.spread * (1 + fast / 25);
        const aim = math.lookDir(t.aim_yaw, t.aim_pitch);
        const shot = aim.add(.{ .x = (f.rand() - 0.5) * 2 * err, .y = (f.rand() - 0.5) * 2 * err, .z = (f.rand() - 0.5) * 2 * err }).normalize();

        t.flash = 0.06;

        const mouth = t.clearMouth(from);

        if (s.shell) {
            for (&f.shells) |*sh| {
                if (sh.active) continue;

                sh.* = .{ .active = true, .from = @intCast(i), .pos = mouth, .vel = shot.scale(s.shell_speed), .arc = t.kind == .artillery, .life = 6 };
                f.emit(.{ .kind = .shell, .target = @intCast(i), .from = mouth, .to = mouth.add(shot) });

                break;
            }

            return;
        }

        var reach_t = dronebot.clearance(from, shot, s.range);
        var victim: ?usize = null;

        for (flyers, 0..) |o, n| {
            if (!o.alive or !o.hostile) continue;

            const hit = geom.raySphere(from, shot, reach_t, o.pos, flyer_radius) orelse continue;

            reach_t = hit;
            victim = n;
        }

        const end = from.add(shot.scale(reach_t));

        f.emit(.{ .kind = .tracer, .target = @intCast(i), .from = mouth, .to = end });

        if (victim) |n| f.emit(.{ .kind = .hit, .target = @intCast(i), .victim = @intCast(n), .from = from, .to = end, .damage = s.damage });
    }

    fn flyShells(f: *Field, flyers: []const Flyer, dt: f32) void {
        for (&f.shells) |*sh| {
            if (!sh.active) continue;

            sh.life -= dt;

            if (sh.arc) sh.vel.y -= gravity * dt;

            const step_v = sh.vel.scale(dt);
            const len = step_v.length();
            const dir = step_v.scale(1 / @max(len, 1e-4));
            var t = dronebot.clearance(sh.pos, dir, len);
            var close = false;

            for (flyers) |o| {
                if (!o.alive or !o.hostile) continue;

                if (geom.raySphere(sh.pos, dir, t, o.pos, 1.6)) |hit| {
                    t = hit;
                    close = true;
                }
            }

            if (close or t < len or sh.life <= 0) {
                const at = sh.pos.add(dir.scale(t));
                const s = spec(f.targets[sh.from].kind);

                sh.active = false;
                f.emit(.{ .kind = .blast, .target = sh.from, .from = at, .to = at, .damage = s.damage, .radius = s.splash });

                continue;
            }

            sh.pos = sh.pos.add(step_v);
        }
    }

    pub fn step(f: *Field, dt: f32, flyers: []const Flyer) void {
        f.clock += dt;

        for (0..f.count) |i| {
            const t = &f.targets[i];

            if (!t.used) continue;

            t.flash = @max(0, t.flash - dt);

            if (t.dead) {
                t.burn += dt;

                continue;
            }

            if (t.escaped) continue;

            if (spec(t.kind).convoy) f.drive(i, dt);

            if (!t.escaped) f.arm(i, flyers, dt);
        }

        f.flyShells(flyers, dt);
    }

    pub fn shellsLive(f: *const Field) []const Shell {
        return &f.shells;
    }
};

fn ballistic(flat: f32, rise: f32, v: f32) ?f32 {
    const v2 = v * v;
    const disc = v2 * v2 - gravity * (gravity * flat * flat + 2 * rise * v2);

    if (disc < 0) return null;

    return std.math.atan((v2 + @sqrt(disc)) / (gravity * flat));
}

fn wrap(a: f32) f32 {
    return @mod(a + std.math.pi, 2 * std.math.pi) - std.math.pi;
}

pub const cell: f32 = 4;

pub fn open(x: f32, z: f32) bool {
    const edge = terrain.play - 6;

    if (@abs(x) > edge or @abs(z) > edge) return false;

    const h = terrain.height(x, z);

    if (registry.current()) |d| {
        if (d.water) |wet| {
            if (wet(x, z)) return false;
        }

        if (d.sea) |sea| {
            if (if (sea.open) h < sea.top + 0.2 else sea.offshore(x, z) > -3) return false;
        }
    }

    const r: geom.Rect = .{ .min_x = x - cell * 0.5, .max_x = x + cell * 0.5, .min_z = z - cell * 0.5, .max_z = z + cell * 0.5 };
    var it = grid.rect(world.pieces, r);

    while (it.next()) |piece| {
        const b = piece.shape.bounds();

        if (b.max.x < r.min_x or b.min.x > r.max_x or b.max.z < r.min_z or b.min.z > r.max_z) continue;
        if (b.max.y > h + 0.5 and b.min.y < h + 3.4) return false;
    }

    return true;
}

const Grid = struct {
    side: usize,
    origin: f32,
    free: []bool,
    height: []f32,

    fn index(g: *const Grid, x: f32, z: f32) ?usize {
        const cx = @round((x - g.origin) / cell);
        const cz = @round((z - g.origin) / cell);

        if (cx < 0 or cz < 0) return null;

        const ix: usize = @intFromFloat(cx);
        const iz: usize = @intFromFloat(cz);

        if (ix >= g.side or iz >= g.side) return null;

        return iz * g.side + ix;
    }

    fn pos(g: *const Grid, i: usize) Vec3 {
        const x = g.origin + @as(f32, @floatFromInt(i % g.side)) * cell;
        const z = g.origin + @as(f32, @floatFromInt(i / g.side)) * cell;

        return .{ .x = x, .y = g.height[i], .z = z };
    }

    fn roomy(g: *const Grid, i: usize) bool {
        if (!g.free[i]) return false;

        const x = i % g.side;
        const z = i / g.side;

        if (x == 0 or z == 0 or x + 1 >= g.side or z + 1 >= g.side) return false;

        for ([_]isize{ -1, 0, 1 }) |dz| {
            for ([_]isize{ -1, 0, 1 }) |dx| {
                const k: usize = @intCast(@as(isize, @intCast(i)) + dz * @as(isize, @intCast(g.side)) + dx);

                if (!g.free[k] or @abs(g.height[k] - g.height[i]) > 1.2) return false;
            }
        }

        return true;
    }
};

fn build(gpa: std.mem.Allocator) ?Grid {
    const edge = terrain.play - 6;
    const side: usize = @intFromFloat(@floor(edge * 2 / cell) + 1);
    const n = side * side;
    const free = gpa.alloc(bool, n) catch return null;
    const height = gpa.alloc(f32, n) catch {
        gpa.free(free);

        return null;
    };
    const g: Grid = .{ .side = side, .origin = -edge, .free = free, .height = height };

    grid.prepare(world.pieces);

    for (0..n) |i| {
        const x = g.origin + @as(f32, @floatFromInt(i % side)) * cell;
        const z = g.origin + @as(f32, @floatFromInt(i / side)) * cell;

        height[i] = terrain.height(x, z);
        free[i] = open(x, z);
    }

    return g;
}

fn release(gpa: std.mem.Allocator, g: Grid) void {
    gpa.free(g.free);
    gpa.free(g.height);
}

const Node = struct { i: u32, f: f32 };

fn lessThan(_: void, a: Node, b: Node) std.math.Order {
    return std.math.order(a.f, b.f);
}

fn offRoad(p: Vec3) f32 {
    return std.math.clamp((terrain.roadDistance(p.x, p.z) - terrain.road_half) / 15, 0, 1);
}

fn search(gpa: std.mem.Allocator, g: *const Grid, from: usize, to: usize, out: []u32) usize {
    const n = g.side * g.side;
    const cost = gpa.alloc(f32, n) catch return 0;

    defer gpa.free(cost);

    const came = gpa.alloc(u32, n) catch return 0;

    defer gpa.free(came);

    @memset(cost, std.math.inf(f32));
    @memset(came, std.math.maxInt(u32));

    var open_set = std.PriorityQueue(Node, void, lessThan).initContext({});

    defer open_set.deinit(gpa);

    const goal = g.pos(to);

    cost[from] = 0;
    open_set.push(gpa, .{ .i = @intCast(from), .f = g.pos(from).sub(goal).flatLength() }) catch return 0;

    const side: isize = @intCast(g.side);
    var reached = false;

    while (open_set.pop()) |node| {
        const i: usize = node.i;

        if (i == to) {
            reached = true;

            break;
        }

        const here = g.pos(i);

        if (node.f > cost[i] + here.sub(goal).flatLength() + 1e-3) continue;

        const x: isize = @intCast(i % g.side);
        const z: isize = @intCast(i / g.side);

        for ([_]isize{ -1, 0, 1 }) |dz| {
            for ([_]isize{ -1, 0, 1 }) |dx| {
                if (dx == 0 and dz == 0) continue;

                const nx = x + dx;
                const nz = z + dz;

                if (nx < 0 or nz < 0 or nx >= side or nz >= side) continue;

                const k: usize = @intCast(nz * side + nx);

                if (!g.free[k]) continue;
                if (dx != 0 and dz != 0 and (!g.free[@intCast(z * side + nx)] or !g.free[@intCast(nz * side + x)])) continue;
                if (@abs(g.height[k] - g.height[i]) > 1.8) continue;

                const there = g.pos(k);
                const step_len = there.sub(here).flatLength();
                const c = cost[i] + step_len * (1 + 2.5 * offRoad(there));

                if (c >= cost[k]) continue;

                cost[k] = c;
                came[k] = @intCast(i);
                open_set.push(gpa, .{ .i = @intCast(k), .f = c + there.sub(goal).flatLength() }) catch return 0;
            }
        }
    }

    if (!reached) return 0;

    var len: usize = 0;
    var at: u32 = @intCast(to);

    while (at != std.math.maxInt(u32) and len < out.len) {
        out[len] = at;
        len += 1;

        if (at == from) break;

        at = came[at];
    }

    std.mem.reverse(u32, out[0..len]);

    return len;
}

fn lineClear(g: *const Grid, a: Vec3, b: Vec3) bool {
    const d = b.sub(a);
    const l = d.flatLength();
    const steps: usize = @intFromFloat(@ceil(l / 2) + 1);
    var last = a.y;

    for (0..steps + 1) |s| {
        const k = @as(f32, @floatFromInt(s)) / @as(f32, @floatFromInt(steps));
        const p = a.lerp(b, k);
        const i = g.index(p.x, p.z) orelse return false;

        if (!g.free[i]) return false;

        const h = terrain.height(p.x, p.z);

        if (@abs(h - last) > 1) return false;

        last = h;
    }

    return true;
}

pub fn plan(gpa: std.mem.Allocator, from: Vec3, to: Vec3, out: *Route) bool {
    const g = build(gpa) orelse return false;

    defer release(gpa, g);

    return planOn(gpa, &g, from, to, out);
}

fn nearestFree(g: *const Grid, p: Vec3) ?usize {
    const start = g.index(p.x, p.z) orelse return null;

    if (g.free[start]) return start;

    var best: ?usize = null;
    var near_d: f32 = 24;

    for (g.free, 0..) |ok, i| {
        if (!ok) continue;

        const d = g.pos(i).sub(p).flatLength();

        if (d >= near_d) continue;

        near_d = d;
        best = i;
    }

    return best;
}

fn planOn(gpa: std.mem.Allocator, g: *const Grid, from: Vec3, to: Vec3, out: *Route) bool {
    const a = nearestFree(g, from) orelse return false;
    const b = nearestFree(g, to) orelse return false;
    var cells: [2048]u32 = undefined;
    const n = search(gpa, g, a, b, &cells);

    if (n < 2) return false;

    var keep: [512]Vec3 = undefined;
    var kept: usize = 0;
    var at: usize = 0;

    keep[0] = g.pos(cells[0]);
    kept = 1;

    while (at < n - 1 and kept < keep.len - 1) {
        var next = at + 1;
        var probe = n - 1;

        while (probe > at + 1) : (probe -= 1) {
            if (lineClear(g, g.pos(cells[at]), g.pos(cells[probe]))) {
                next = probe;

                break;
            }
        }

        keep[kept] = g.pos(cells[next]);
        kept += 1;
        at = next;
    }

    var smooth: [1024]Vec3 = undefined;
    var sn: usize = 0;

    smooth[0] = keep[0];
    sn = 1;

    for (0..kept - 1) |k| {
        const p = keep[k];
        const q = keep[k + 1];

        if (k > 0 and sn < smooth.len) {
            smooth[sn] = p.lerp(q, 0.25);
            sn += 1;
        }

        if (k + 2 < kept and sn < smooth.len) {
            smooth[sn] = p.lerp(q, 0.75);
            sn += 1;
        }
    }

    if (sn < smooth.len) {
        smooth[sn] = keep[kept - 1];
        sn += 1;
    }

    out.* = .{};

    const spacing: f32 = 5;
    var carry: f32 = 0;

    out.push(ground(smooth[0]));

    for (0..sn - 1) |k| {
        const p = smooth[k];
        const q = smooth[k + 1];
        const seg = q.sub(p).flatLength();
        var d = spacing - carry;

        while (d < seg) : (d += spacing) out.push(ground(p.lerp(q, d / seg)));

        carry = seg - (d - spacing);
    }

    out.push(ground(smooth[sn - 1]));

    return out.len > convoy_gap * 3;
}

fn ground(p: Vec3) Vec3 {
    return .{ .x = p.x, .y = terrain.height(p.x, p.z), .z = p.z };
}

pub const Layout = enum { convoy, defense, depot, artillery };

pub const Order = struct {
    layout: Layout,
    vehicles: u8 = 0,
    tanks: u8 = 0,
    sites: u8 = 0,
    fuel: u8 = 0,
    guards: u8 = 0,
    seed: u64 = 1,
    seconds: f32 = 0,
};

fn groundSpawns(out: []Vec3) usize {
    var n: usize = 0;

    for (world.spawns) |s| {
        if (n >= out.len) break;

        if (s.y - terrain.height(s.x, s.z) > 1.5) continue;

        out[n] = s;
        n += 1;
    }

    if (n >= 2) return n;

    n = 0;

    for (world.spawns) |s| {
        if (n >= out.len) break;

        out[n] = ground(s);
        n += 1;
    }

    return n;
}

fn sites(g: *const Grid, f: *Field, want: usize, out: []Vec3, avoid_route: bool, spacing: f32) usize {
    var picks: usize = 0;
    var tries: usize = 0;

    while (picks < want and tries < 4000) : (tries += 1) {
        const i: usize = @intFromFloat(f.rand() * @as(f32, @floatFromInt(g.free.len - 1)));

        if (!g.roomy(i)) continue;

        const p = g.pos(i);
        var ok = true;

        for (out[0..picks]) |q| {
            if (q.sub(p).flatLength() < spacing) ok = false;
        }

        for (f.targets[0..f.count]) |*t| {
            if (t.pos.sub(p).flatLength() < 9) ok = false;
        }

        if (avoid_route) {
            var k: usize = 0;

            while (k < f.route.n) : (k += 3) {
                if (f.route.pts[k].sub(p).flatLength() < 12) ok = false;
            }
        }

        if (!ok) continue;

        out[picks] = p;
        picks += 1;
    }

    return picks;
}

fn around(g: *const Grid, f: *Field, center: Vec3, r0: f32, r1: f32, gap: f32) ?Vec3 {
    var tries: usize = 0;

    while (tries < 600) : (tries += 1) {
        const strict = tries < 400;
        const a = f.rand() * std.math.tau;
        const r = r0 + (r1 - r0) * f.rand();
        const p: Vec3 = .{ .x = center.x + @cos(a) * r, .z = center.z + @sin(a) * r };
        const i = g.index(p.x, p.z) orelse continue;

        if (!g.free[i] or (strict and !g.roomy(i))) continue;

        const apart = if (strict) gap else 5.5;
        var ok = true;

        for (f.targets[0..f.count]) |*t| {
            if (t.pos.sub(p).flatLength() < apart) ok = false;
        }

        if (!ok) continue;

        return ground(p);
    }

    return null;
}

fn retraces(route: *const Route, leg: *const Route, head: f32) bool {
    var close: usize = 0;

    for (leg.pts[0..leg.n], leg.acc[0..leg.n]) |p, along| {
        for (route.pts[0..route.n], route.acc[0..route.n]) |q, passed| {
            const lag = route.len + along - passed;

            if (lag < 20 or lag > head or q.sub(p).flatLength() > 6) continue;

            close += 1;

            break;
        }
    }

    return close > 3;
}

fn joined(first: *const Route, second: *const Route, head: f32) ?Route {
    if (first.n < 2 or second.n < 2) return null;

    const heading = first.dirAt(first.n - 2);

    if (second.at(12).pos.sub(second.pts[0]).dot(heading) < -4 or retraces(first, second, head)) return null;

    var out = first.*;

    for (second.pts[1..second.n]) |p| out.push(p);

    return out;
}

fn detour(gpa: std.mem.Allocator, g: *const Grid, route: *const Route, spots: []const Vec3, head: f32) Route {
    const from = route.pts[0];
    const to = route.pts[route.n - 1];
    var best = route.*;

    for (spots) |spot| {
        if (spot.sub(from).flatLength() < 20 or spot.sub(to).flatLength() < 20) continue;

        var first: Route = .{};
        var second: Route = .{};

        if (!planOn(gpa, g, from, spot, &first) or !planOn(gpa, g, first.pts[first.n - 1], to, &second)) continue;

        const out = joined(&first, &second, head) orelse continue;

        if (out.len > best.len) best = out;
    }

    return best;
}

fn facing(f: *Field) f32 {
    return f.rand() * std.math.tau;
}

pub fn setup(gpa: std.mem.Allocator, f: *Field, order: Order) void {
    f.clear(order.seed);

    const g = build(gpa) orelse return;

    defer release(gpa, g);

    switch (order.layout) {
        .convoy => {
            var spots: [64]Vec3 = undefined;
            const n = groundSpawns(&spots);
            var pairs: [8][2]usize = undefined;
            var pair_n: usize = 0;
            var longest: Route = .{};

            for (0..8) |_| {
                var a: usize = 0;
                var b: usize = 0;
                var far: f32 = -1;

                for (0..n) |i| {
                    for (i + 1..n) |j| {
                        var used = false;

                        for (pairs[0..pair_n]) |p| {
                            if ((p[0] == i and p[1] == j)) used = true;
                        }

                        if (used) continue;

                        const d = spots[i].sub(spots[j]).flatLength() + f.rand() * 20;

                        if (d <= far) continue;

                        far = d;
                        a = i;
                        b = j;
                    }
                }

                if (far < 0) break;

                pairs[pair_n] = .{ a, b };
                pair_n += 1;

                if (planOn(gpa, &g, spots[a], spots[b], &f.route) and f.route.len > longest.len) longest = f.route;
            }

            f.route = longest;

            const head = @as(f32, @floatFromInt(order.vehicles)) * convoy_gap;

            if (longest.n >= 2 and longest.len < head + order.seconds * convoy_share * convoy_pace) f.route = detour(gpa, &g, &longest, spots[0..n], head);

            if (f.route.n < 2 and n >= 2) {
                f.route = .{};
                f.route.push(ground(spots[0]));
                f.route.push(ground(spots[n - 1]));
            }

            if (order.seconds > 0) {
                f.speed = std.math.clamp((f.route.len - head) / (order.seconds * convoy_share), convoy_crawl, convoy_speed);

                const travel = @max(0, f.route.len - head * 0.7) / f.speed;

                f.depart = std.math.clamp(order.seconds * 0.45 - travel, convoy_lead, convoy_lead * 4);
            }

            const total = @as(usize, order.vehicles);
            const every = @max(1, total / @max(1, @as(usize, order.tanks)));
            var along: f32 = @as(f32, @floatFromInt(total)) * convoy_gap;
            var tanks: usize = 0;

            for (0..total) |k| {
                const tank = tanks < order.tanks and k % every == 1 % every;
                const kind: Kind = if (tank) .tank else if (k % 3 == 0) .apc else .truck;

                if (tank) tanks += 1;

                _ = f.addConvoy(kind, along);
                along -= convoy_gap;
            }

            var guards: [4]Vec3 = undefined;
            const gn = sites(&g, f, order.guards, &guards, true, 40);

            for (guards[0..gn]) |p| _ = f.add(.aa, p, facing(f));

            f.focus = f.route.at(f.route.len * 0.5).pos;
        },
        .defense => {
            var spots: [8]Vec3 = undefined;
            const n = sites(&g, f, @min(order.sites, spots.len), &spots, false, 34);
            var mid: Vec3 = .{};

            for (spots[0..n]) |p| {
                _ = f.add(.aa, p, facing(f));
                mid = mid.add(p.scale(1 / @as(f32, @floatFromInt(n))));
            }

            f.focus = mid;
        },
        .depot => {
            var hub: [1]Vec3 = undefined;

            if (sites(&g, f, 1, &hub, false, 0) == 0) return;

            const c = hub[0];

            for (0..order.fuel) |_| {
                if (around(&g, f, c, 11, 26, 7)) |p| _ = f.add(.fuel, p, facing(f));
            }

            for (0..order.guards) |_| {
                if (around(&g, f, c, 22, 34, 8)) |p| _ = f.add(.aa, p, facing(f));
            }

            f.focus = c;
        },
        .artillery => {
            var hub: [1]Vec3 = undefined;

            if (sites(&g, f, 1, &hub, false, 0) == 0) return;

            const c = hub[0];
            const yaw = facing(f);

            for (0..order.sites) |_| {
                if (around(&g, f, c, 4, 16, 8.5)) |p| _ = f.add(.artillery, p, yaw + (f.rand() - 0.5) * 0.4);
            }

            for (0..order.guards) |_| {
                if (around(&g, f, c, 20, 32, 8)) |p| _ = f.add(.aa, p, facing(f));
            }

            f.focus = c;
        },
    }
}

pub const NetTarget = struct {
    kind: u8 = 0,
    flags: u8 = 0,
    hp: u8 = 0,
    x: i16 = 0,
    y: i16 = 0,
    z: i16 = 0,
    yaw: u8 = 0,
    aim_yaw: u8 = 0,
    aim_pitch: i8 = 0,

    pub const used_bit: u8 = 1;
    pub const dead_bit: u8 = 2;
    pub const disabled_bit: u8 = 4;
    pub const escaped_bit: u8 = 8;
    pub const moving_bit: u8 = 16;
    pub const flash_bit: u8 = 32;
};

fn qangle(a: f32) u8 {
    return @intFromFloat(@mod(@round(@mod(a, std.math.tau) / std.math.tau * 256), 256));
}

fn dangle(a: u8) f32 {
    return @as(f32, @floatFromInt(a)) / 256 * std.math.tau;
}

fn qpos(v: f32) i16 {
    return @intFromFloat(std.math.clamp(@round(v * 10), -32767, 32767));
}

pub fn pack(t: *const Target) NetTarget {
    var flags: u8 = 0;

    if (t.used) flags |= NetTarget.used_bit;
    if (t.dead) flags |= NetTarget.dead_bit;
    if (t.disabled) flags |= NetTarget.disabled_bit;
    if (t.escaped) flags |= NetTarget.escaped_bit;
    if (t.moving) flags |= NetTarget.moving_bit;
    if (t.flash > 0) flags |= NetTarget.flash_bit;

    return .{
        .kind = @backingInt(t.kind),
        .flags = flags,
        .hp = @intFromFloat(std.math.clamp(t.hp / spec(t.kind).hp * 255, 0, 255)),
        .x = qpos(t.pos.x),
        .y = qpos(t.pos.y),
        .z = qpos(t.pos.z),
        .yaw = qangle(t.yaw),
        .aim_yaw = qangle(t.aim_yaw),
        .aim_pitch = @intFromFloat(std.math.clamp(@round(t.aim_pitch * 80), -127, 127)),
    };
}

pub fn unpack(n: NetTarget, t: *Target) void {
    const kind: Kind = if (n.kind < kind_count) @fromBackingInt(@intCast(n.kind)) else .truck;

    t.used = n.flags & NetTarget.used_bit != 0;
    t.kind = kind;
    t.dead = n.flags & NetTarget.dead_bit != 0;
    t.disabled = n.flags & NetTarget.disabled_bit != 0;
    t.escaped = n.flags & NetTarget.escaped_bit != 0;
    t.moving = n.flags & NetTarget.moving_bit != 0;
    t.hp = @as(f32, @floatFromInt(n.hp)) / 255 * spec(kind).hp;
    t.pos = .{ .x = @as(f32, @floatFromInt(n.x)) / 10, .y = @as(f32, @floatFromInt(n.y)) / 10, .z = @as(f32, @floatFromInt(n.z)) / 10 };
    t.yaw = dangle(n.yaw);
    t.aim_yaw = dangle(n.aim_yaw);
    t.aim_pitch = @as(f32, @floatFromInt(n.aim_pitch)) / 80;

    if (n.flags & NetTarget.flash_bit != 0) t.flash = 0.06;
}

const testing = std.testing;

test "fuel tanks chain explode and score every target" {
    var f: Field = .{};

    _ = f.add(.fuel, .{ .x = 0 }, 0);
    _ = f.add(.fuel, .{ .x = 8 }, 0);
    _ = f.add(.tank, .{ .x = 14 }, 0);
    _ = f.add(.truck, .{ .x = 60 }, 0);

    try testing.expect(f.damage(0, 500, 0));
    try testing.expect(f.targets[1].dead);
    try testing.expect(f.targets[2].hp < spec(.tank).hp);
    try testing.expect(!f.targets[3].dead);
    try testing.expectEqual(@as(u16, 2), f.destroyed[@backingInt(Kind.fuel)]);
    try testing.expect(f.score >= 150);
}

test "a convoy drives the route, stops behind a wreck and escapes at the end" {
    terrain.current = .facility;

    const saved = world.pieces;

    world.pieces = &.{};
    defer world.pieces = saved;

    var f: Field = .{};

    f.route.push(.{ .x = -60, .z = 0 });
    f.route.push(.{ .x = 60, .z = 0 });

    const lead = f.addConvoy(.truck, 30).?;
    const tail = f.addConvoy(.truck, 18).?;

    for (0..60 * 6) |_| f.step(1.0 / 60.0, &.{});

    try testing.expect(f.targets[lead].along > 40);

    _ = f.damage(lead, 1000, 0);

    const stuck = f.targets[lead].along;

    for (0..60 * 2) |_| f.step(1.0 / 60.0, &.{});

    try testing.expect(f.targets[tail].along < stuck);
    try testing.expect(!f.targets[tail].moving);

    for (0..60 * 40) |_| f.step(1.0 / 60.0, &.{});

    try testing.expect(f.targets[tail].escaped);
    try testing.expectEqual(@as(u16, 1), f.escaped);
}

test "an AA gun opens fire on a drone in range and never on a friendly" {
    terrain.current = .facility;

    const saved = world.pieces;

    world.pieces = &.{};
    defer world.pieces = saved;

    var f: Field = .{};
    const ground_y = terrain.height(0, 0);

    _ = f.add(.aa, .{ .y = ground_y }, 0);

    const near_pos: Vec3 = .{ .x = 10, .y = ground_y + 30, .z = 20 };
    const flyers = [_]Flyer{ .{ .pos = near_pos, .alive = true, .hostile = false }, .{ .pos = near_pos.add(.{ .x = 4 }), .alive = true, .hostile = true } };
    var hits: usize = 0;
    var tracers: usize = 0;

    for (0..60 * 5) |_| {
        f.step(1.0 / 60.0, &flyers);

        for (f.drain()) |e| {
            if (e.kind == .tracer) tracers += 1;
            if (e.kind == .hit) {
                hits += 1;

                try testing.expectEqual(@as(u8, 1), e.victim);
            }
        }
    }

    try testing.expect(tracers > 5);
    try testing.expect(hits > 0);
}

test "net targets round trip" {
    var t: Target = .{ .used = true, .kind = .tank, .hp = 260, .pos = .{ .x = 12.3, .y = 4.5, .z = -80.2 }, .yaw = 1.2, .aim_yaw = 2.5, .aim_pitch = 0.4, .dead = false, .moving = true };
    var out: Target = .{};

    unpack(pack(&t), &out);

    try testing.expectEqual(Kind.tank, out.kind);
    try testing.expect(out.moving);
    try testing.expectApproxEqAbs(@as(f32, 12.3), out.pos.x, 0.06);
    try testing.expectApproxEqAbs(@as(f32, 260), out.hp, 2);
    try testing.expectApproxEqAbs(@as(f32, 2.5), out.aim_yaw, 0.03);
}
