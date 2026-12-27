const std = @import("std");
const math = @import("math.zig");
const guided = @import("guided.zig");
const jetflight = @import("jetflight.zig");
const jetfight = @import("jetfight.zig");

const Vec3 = math.Vec3;
const vec = math.vec;
const Fight = jetfight.Fight;

pub const Move = enum { cruise, chase, guns, dodge, shake, extend, rise };

pub const Mind = struct {
    level: jetfight.Level = .normal,
    move: Move = .cruise,
    held: f32 = 0,
    look_in: f32 = 0,
    launch_in: f32 = 2,
    dodge_way: Vec3 = .{ .x = 1 },
    dodge_in: f32 = 0,
    flare_in: f32 = 0,
    seen_missile: bool = false,
    extend_way: Vec3 = .{ .z = 1 },
    extend_for: f32 = 3,
    tilt: f32 = 0,
    jink: f32 = 0,
    phase: f32 = 0,
    bold: f32 = 0.5,

    pub fn init(level: jetfight.Level, luck: f32) Mind {
        return .{ .level = level, .bold = luck, .phase = luck * 6 };
    }

    pub fn fresh(m: *Mind, luck: f32) void {
        m.* = .{ .level = m.level, .bold = m.bold, .phase = luck * 6, .launch_in = 1.5 + luck * 3 };
    }

    pub fn lockTime(m: Mind) f32 {
        return switch (m.level) {
            .easy => 2.6,
            .normal => 1.7,
            .hard => 1.1,
        };
    }

    pub fn spread(m: Mind) f32 {
        return switch (m.level) {
            .easy => 0.013,
            .normal => 0.0075,
            .hard => 0.0045,
        };
    }

    fn react(m: Mind) f32 {
        return switch (m.level) {
            .easy => 0.75,
            .normal => 0.4,
            .hard => 0.2,
        };
    }

    fn eager(m: Mind) f32 {
        return switch (m.level) {
            .easy => 0.68,
            .normal => 0.86,
            .hard => 1,
        };
    }

    pub fn pairs(m: Mind, luck: f32) bool {
        return luck < switch (m.level) {
            .easy => @as(f32, 0),
            .normal => 0.3,
            .hard => 0.7,
        };
    }

    fn wait(m: Mind) f32 {
        return switch (m.level) {
            .easy => 11,
            .normal => 7.5,
            .hard => 5,
        };
    }

    fn flareLuck(m: Mind) f32 {
        return switch (m.level) {
            .easy => 0.35,
            .normal => 0.62,
            .hard => 0.85,
        };
    }

    fn enter(m: *Mind, move: Move) void {
        if (m.move == move) return;

        m.move = move;
        m.held = 0;
    }
};

const low_air: f32 = 420;
const slow_air: f32 = 118;
const gun_range: f32 = 1000;
const near: f32 = 260;

fn pickTarget(f: *Fight, i: usize) ?u8 {
    const p = &f.fighters[i];
    var least: f32 = 1e9;
    var pick: ?u8 = null;

    for (f.fighters, 0..) |o, k| {
        if (!o.active or !o.alive or o.side == p.side) continue;

        const to = o.fly.pos.sub(p.fly.pos);
        var cost = to.length() * (0.55 + 0.6 * guided.angle(p.fly.fwd, to));

        for (f.fighters, 0..) |mate, j| {
            if (j != i and mate.active and mate.alive and mate.side == p.side and mate.want == @as(u8, @intCast(k))) cost += 900;
        }

        if (p.want == @as(u8, @intCast(k))) cost *= 0.72;
        if (p.hurt_by == @as(u8, @intCast(k)) and p.since_hurt < 6) cost *= 0.7;
        if (f.cloud(o.fly.pos) > 0.6) cost *= 1.8;
        if (o.safe()) cost *= 1.5;

        if (cost < least) {
            least = cost;
            pick = @intCast(k);
        }
    }

    return pick;
}

fn tailed(f: *const Fight, i: usize) ?u8 {
    const p = &f.fighters[i];
    var closest: f32 = 1500;
    var who: ?u8 = null;

    for (f.fighters, 0..) |o, k| {
        if (!o.active or !o.alive or o.side == p.side) continue;

        const to = p.fly.pos.sub(o.fly.pos);
        const d = to.length();

        if (d > closest or guided.angle(o.fly.fwd, to) > 0.4 or guided.angle(p.fly.fwd, to.neg()) < 1.5) continue;

        closest = d;
        who = @intCast(k);
    }

    return who;
}

fn side(dir: Vec3, from: Vec3) Vec3 {
    const off = dir.sub(from.scale(dir.dot(from)));

    return if (off.length() < 1e-3) from.cross(vec(0.3, 1, 0.1)).normalize() else off.normalize();
}

fn decide(f: *Fight, i: usize) void {
    const p = &f.fighters[i];
    const m = &p.mind;

    p.want = pickTarget(f, i);

    const high = p.fly.pos.y - f.floorAt(p.fly.pos);

    if (m.move == .dodge and m.held < 1) return;

    if (f.threat(i)) |t| {
        if (!m.seen_missile) {
            m.seen_missile = true;
            m.dodge_in = m.react() * (0.6 + 0.8 * f.roll());
            m.flare_in = if (f.roll() < m.flareLuck()) @max(0.15, t.seconds - 0.5 - f.roll() * 0.7) else 99;
        }

        if (t.seconds < 3.6 and m.dodge_in <= 0) {
            const coming = f.missiles[t.index].vel.normalize();
            const pull = side(if (high > 900) p.fly.up.add(vec(0, -0.5, 0)) else p.fly.up.add(vec(0, 0.7, 0)), coming);

            if (m.move != .dodge) m.dodge_way = pull;

            m.enter(.dodge);

            return;
        }
    } else m.seen_missile = false;

    if ((m.move == .extend and m.held < m.extend_for and p.fly.speed < 330) or (m.move == .rise and p.fly.pos.y < low_air * 2.2 and high < low_air * 2)) return;

    if (p.fly.speed < slow_air and high > 500) {
        const away = if (p.want) |k| p.fly.pos.sub(f.fighters[k].fly.pos).normalize() else p.fly.fwd;

        m.extend_way = p.fly.fwd.scale(1.2).add(away.scale(0.5)).mul(vec(1, 0, 1)).normalize().add(vec(0, -0.42, 0)).normalize();
        m.extend_for = 3.2;
        m.enter(.extend);

        return;
    }

    if (tailed(f, i)) |k| {
        const d = f.fighters[k].fly.pos.distance(p.fly.pos);

        if (d < 1300 and (m.move != .shake or m.held < 5)) {
            if (m.move != .shake) {
                m.jink = if (f.roll() < 0.5) -1 else 1;
                m.enter(.shake);
            }

            return;
        }
    }

    const k = p.want orelse {
        m.enter(.cruise);

        return;
    };

    const o = &f.fighters[k];
    const to = o.fly.pos.sub(p.fly.pos);

    if (to.length() < near and p.fly.fwd.dot(o.fly.fwd) < 0.2 and to.dot(p.fly.vel().sub(o.fly.vel())) > 0) {
        m.extend_way = p.fly.fwd.add(p.fly.right().scale(if (f.roll() < 0.5) 0.35 else -0.35)).add(vec(0, 0.22, 0)).normalize();
        m.extend_for = 0.45 + f.roll() * 0.65;
        m.tilt = (f.roll() - 0.5) * 0.65;
        m.enter(.extend);

        return;
    }

    m.enter(if (to.length() < gun_range and guided.angle(p.fly.fwd, to) < 0.6) .guns else .chase);
}

pub fn think(f: *Fight, i: usize, dt: f32) jetfight.Order {
    const p = &f.fighters[i];
    const m = &p.mind;
    var order: jetfight.Order = .{};

    m.held += dt;
    m.phase += dt;
    m.look_in -= dt;
    m.launch_in -= dt;
    m.dodge_in -= dt;
    m.flare_in -= dt;

    if (m.look_in <= 0) {
        m.look_in = 0.14 + 0.1 * f.roll();
        decide(f, i);
    }

    const s = p.fly;
    const floor = f.floorAt(s.pos);
    const corner = jetflight.cornerSpeed(p.jet().flight, s.pos.y);
    var dir = s.fwd;
    var push: f32 = 0;
    var hard = false;
    var eager = m.eager();
    const target = if (p.want) |k| (if (f.fighters[k].alive) &f.fighters[k] else null) else null;

    switch (m.move) {
        .cruise => {
            dir = vec(-s.pos.x, (2200 - s.pos.y) * 0.6, -s.pos.z).normalize();

            if (s.pos.flatLength() < 2500) dir = vec(s.fwd.x, (2200 - s.pos.y) / 4000, s.fwd.z).normalize();
        },
        .chase => if (target) |t| {
            const d = t.fly.pos.distance(s.pos);
            const ahead = t.fly.vel().scale(@min(1.6, d / 900));
            const behind = t.fly.fwd.scale(-@min(240, d * 0.18));

            dir = t.fly.pos.add(ahead).add(behind).sub(s.pos).normalize();
            const closing = t.fly.pos.sub(s.pos).normalize().dot(s.vel().sub(t.fly.vel()));
            push = if (d > 1500) 1 else if (d > 700) 0.35 else std.math.clamp((d - 440) / 380 - closing / 420, -0.65, 0.36);

            const off = guided.angle(s.fwd, dir);

            if (off > 1) dir = dir.add(vec(0, m.tilt * math.clamp01((off - 1) * 1.5), 0)).normalize();

            if (off > 1 and s.speed > 210) {
                push = if (s.speed > 290) -0.7 else -0.2;
                hard = m.level != .easy or m.bold > 0.5;
            } else if (off > 0.7) push = @max(push, if (s.speed < 200) @as(f32, 0.8) else 0);
        },
        .guns => if (target) |t| {
            const d = t.fly.pos.distance(s.pos);
            const wobble = (1 - m.eager()) * 22;
            const spot = (f.lead(i, p.want.?) orelse t.fly.pos).add(vec(@sin(m.phase * 1.7) * wobble, @sin(m.phase * 2.3 + 1) * wobble, @cos(m.phase * 1.3) * wobble));

            dir = spot.sub(s.pos).normalize();
            eager = 1.15 * m.eager();
            push = std.math.clamp((d - 380) / 320 + (t.fly.speed - s.speed) / 90, -1, 1);
            hard = m.level == .hard and guided.angle(s.fwd, dir) > 0.35 and s.speed > 170;
            const crossing = if (m.level == .easy) @as(f32, -0.6) else -0.92;
            order.gun = d < gun_range and (t.fly.fwd.dot(dir) > crossing or m.bold > 0.72) and guided.angle(s.fwd, dir) < 0.035 + 7 / d;
        },
        .dodge => {
            dir = side(m.dodge_way, s.path).scale(1.4).add(s.fwd.scale(0.35)).normalize();
            hard = m.level != .easy and s.speed > corner;
            push = if (s.speed < 220) 0.6 else 0;

            if (f.threat(i) == null) m.move = .chase;
        },
        .shake => {
            const turn = s.fwd.cross(math.up).normalize().scale(m.jink);
            const tilt = @sin(m.phase * 0.9) * 0.55;

            dir = turn.add(s.fwd.scale(0.45)).add(vec(0, tilt, 0)).normalize();
            hard = m.level != .easy and s.speed > corner;
            push = if (s.speed < 210) 1 else 0.2;

            if (m.held > 2.6) {
                m.jink = -m.jink;
                m.held = 0;
            }
        },
        .extend => {
            dir = m.extend_way;
            push = if (s.speed < corner) 0.85 else 0;
        },
        .rise => {
            dir = vec(s.fwd.x, 0.5, s.fwd.z).normalize();
            push = 0.6;
        },
    }

    const drift = math.clamp01((s.pos.flatLength() - jetfight.field * 0.72) / (jetfight.field * 0.22));

    if (drift > 0 and s.path.dot(vec(s.pos.x, 0, s.pos.z)) > 0) dir = dir.add(vec(-s.pos.x, 0, -s.pos.z).normalize().scale(drift * 1.6)).normalize();

    const ahead = s.pos.add(s.vel().scale(2.6));
    const ground = @max(floor, f.floorAt(ahead));
    const rate = jetflight.turnRateAt(p.jet().flight, s.pos.y, s.speed);
    const need = if (s.path.y < 0) s.speed * (1 - @cos(@min(1.5, -std.math.asin(std.math.clamp(s.path.y, -1, 1))))) / rate + s.speed * 0.75 * -s.path.y else 0;

    if (s.pos.y - need < ground + 160) {
        dir = vec(s.fwd.x, @max(0.55, dir.y), s.fwd.z).normalize();

        if (s.fwd.y < -0.9) dir = s.up.add(math.up).normalize();

        eager = 1.3;
        hard = s.path.y < -0.25 and s.speed > corner;
        push = if (s.speed > 260) 0 else 0.7;
        order.gun = false;
        m.enter(.rise);
    } else if (ahead.y < ground + 260 and dir.y < 0) {
        dir = vec(dir.x, 0.04, dir.z).normalize();
    } else if (s.pos.y > 5200 and dir.y > 0.1) {
        dir = vec(dir.x, -0.1, dir.z).normalize();
    }

    if (s.speed < 75 and dir.y > -0.1 and s.pos.y > floor + 500) dir.y = -0.35;

    for (f.fighters, 0..) |mate, j| {
        if (j == i or !mate.active or !mate.alive) continue;

        const gap = s.pos.sub(mate.fly.pos);
        const d = gap.length();

        if (d < 90) dir = dir.add(gap.scale(0.9 / @max(20, d))).normalize();
    }

    order.in = jetflight.toward(s, dir.normalize(), eager);
    order.in.pitch *= if (m.level == .easy) 0.85 else 1;
    order.in.push = push;
    order.in.hard = hard;

    if (m.flare_in <= 0 and m.seen_missile) {
        order.flare = true;
        m.flare_in = 99;
    }

    if (target) |t| {
        const d = t.fly.pos.distance(s.pos);
        const tail = t.fly.fwd.dot(t.fly.pos.sub(s.pos).normalize());
        const launch_reach: f32 = switch (m.level) {
            .easy => 950,
            .normal => 1150,
            .hard => 1550,
        };

        if (!order.gun and p.lock.full and m.launch_in <= 0 and d > 380 and tail > -0.7 and d < launch_reach + 220 * math.clamp01(tail) and guided.angle(s.fwd, t.fly.pos.sub(s.pos)) < 0.3 and !t.safe()) {
            order.missile = true;
            m.launch_in = m.wait() * (0.7 + 0.7 * f.roll());
        }
    }

    return order;
}

const Tally = struct {
    crashes: u32 = 0,
    kills: u32 = 0,
    gun: u32 = 0,
    launched: u32 = 0,
    struck: u32 = 0,
    fooled: u32 = 0,
    flares: u32 = 0,
    outside: f32 = 0,
    stalled: f32 = 0,
    alive: f32 = 0,
    speed: f32 = 0,
    moves: [std.enums.values(Move).len]f32 = @splat(0),
};

fn play(f: *Fight, setup: jetfight.Setup) !Tally {
    var t: Tally = .{};

    f.ground = struct {
        fn at(x: f32, z: f32) f32 {
            return 420 * math.clamp01(1 - @sqrt(x * x + z * z) / 1600);
        }
    }.at;
    f.begin(setup);

    var spent: f32 = 0;

    while (spent < setup.seconds + 1 and !f.over) : (spent += jetfight.tick) {
        f.event_count = 0;
        f.step(jetfight.tick);

        for (f.events[0..f.event_count]) |e| switch (e.what) {
            .launch => t.launched += 1,
            .blast => t.struck += 1,
            .flare => t.flares += 1,
            .kill => {
                t.kills += 1;
                if (e.gun) t.gun += 1;
                if (e.by == null) t.crashes += 1;
            },
            else => {},
        };

        for (f.fighters) |p| {
            if (!p.active or !p.alive) continue;

            try std.testing.expect(std.math.isFinite(p.fly.pos.x + p.fly.pos.y + p.fly.pos.z + p.fly.speed));

            t.alive += jetfight.tick;
            t.speed += p.fly.speed * jetfight.tick;
            t.moves[@backingInt(p.mind.move)] += jetfight.tick;

            if (p.fly.stalled) t.stalled += jetfight.tick;
            if (p.outside > 0) t.outside += jetfight.tick;
        }

        for (f.missiles) |m| {
            if (m.active and m.fooled) t.fooled += 1;
        }
    }

    return t;
}

test "jet pilots play whole matches" {
    const show = std.c.getenv("DF_JETSIM") != null;
    var f: Fight = .{};

    for ([_]u8{ 1, 2, 4, 8 }) |size| {
        for (std.enums.values(jetfight.Level)) |level| {
            var kills: u32 = 0;
            var crashes: u32 = 0;

            for (0..2) |round| {
                const t = try play(&f, .{ .per_side = size, .goal = if (size == 1) 5 else 20, .seconds = 600, .level = level, .seed = @intCast(@as(usize, size) * 100 + round * 7 + 1), .human = false });

                kills += t.kills;
                crashes += t.crashes;

                if (show) {
                    std.debug.print("{d}v{d} {s}: {d:.0} s {d}-{d}, kills {d} gun {d} crashes {d}, missiles {d} hit {d} fooled {d} flares {d}, speed {d:.0} stalled {d:.1}% outside {d:.1}% moves", .{ size, size, @tagName(level), f.clock, f.score[0], f.score[1], t.kills, t.gun, t.crashes, t.launched, t.struck, t.fooled, t.flares, t.speed / t.alive * 3.6, t.stalled / t.alive * 100, t.outside / t.alive * 100 });

                    for (std.enums.values(Move)) |mv| std.debug.print(" {s} {d:.0}", .{ @tagName(mv), t.moves[@backingInt(mv)] / t.alive * 100 });

                    std.debug.print("\n", .{});
                }

                try std.testing.expect(t.outside / t.alive < 0.05);
                try std.testing.expect(t.stalled / t.alive < 0.12);
            }

            try std.testing.expect(kills >= 4);
            try std.testing.expect(crashes * 5 <= kills + 4);
        }
    }
}
