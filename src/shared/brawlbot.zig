const std = @import("std");
const brawl = @import("brawl.zig");
const race = @import("race.zig");
const racebot = @import("racebot.zig");
const vehicle = @import("vehicle.zig");

const route = race.route;

pub const gun_warmup: f32 = 9;

pub const Bot = struct { cool: f32 = 0, burst: f32 = 0, rest: f32 = 0, threat: bool = false, heavy: f32 = 0, block: f32 = 0, gun: f32 = 0, low: bool = false, draw: ?brawl.Tool = null, mark: u8 = 0 };

pub const Scene = struct {
    state: *const race.State,
    cars: []const vehicle.Vehicle,
    drivers: *racebot.Field,
    field: *const brawl.Field,
};

pub const Mind = struct {
    bots: [brawl.slots]Bot = @splat(.{}),
    tick: u32 = 0,

    pub fn step(m: *Mind) void {
        m.tick +%= 1;
    }

    pub fn roll(m: *const Mind, i: usize, k: u32) f32 {
        var x: u32 = @as(u32, @intCast(i)) *% 0x9E3779B1 ^ m.tick *% 0x85EBCA77 ^ k *% 0xC2B2AE35;

        x ^= x >> 15;
        x *%= 0x2C1B3C6D;
        x ^= x >> 13;

        return @as(f32, @floatFromInt(x & 0xFFFF)) / 65535.0;
    }

    pub fn think(m: *Mind, c: Scene, i: usize, in: *brawl.Intent, dt: f32) void {
        const b = &m.bots[i];
        const car = c.cars[i];
        const f = c.field.fighters[i];

        in.* = .{};

        b.cool = @max(0, b.cool - dt);
        b.burst = @max(0, b.burst - dt);
        b.rest = @max(0, b.rest - dt);

        if (b.block > 0) {
            b.block -= dt;

            if (b.block <= 0) in.block = true;
        }

        const want = c.drivers.attackWant(c.state, c.cars, i);

        if (car.twoWheeled() and (want == null or f.tool == .fists)) seekWeapon(c, i, f.melee);

        if (car.twoWheeled() and m.gunIntent(c, i, in, want != null, dt)) return;

        if (!car.twoWheeled()) {
            if (b.burst <= 0 and b.rest <= 0 and c.state.clock >= gun_warmup) {
                if (if (want) |a| @as(u8, @intCast(a.slot)) else m.driveBy(c, i)) |mark| {
                    b.mark = mark;
                    b.burst = 1.2 + m.roll(i, 3) * 1.3;
                    m.choose(c, i, c.cars[mark].pos.distance(car.pos));
                }
            }

            if (b.draw) |tool| in.draw = tool;

            if (b.burst <= 0) return;

            const rel = c.cars[b.mark].center().sub(brawl.windowMuzzle(car));
            const flat = @sqrt(rel.x * rel.x + rel.z * rel.z);

            in.aim_yaw = std.math.atan2(rel.x, rel.z) - car.yaw + (m.roll(i, 4) - 0.5) * 0.12;
            in.aim_pitch = std.math.atan2(rel.y, @max(flat, 0.1)) - (if (b.low) @as(f32, 0.12) else 0);
            in.lean = true;
            in.fire = f.lean > 0.85 and (f.target != brawl.none or f.lock != brawl.none);

            if (f.tool == b.draw) b.draw = null;

            if (b.burst <= dt) b.rest = (if (f.tool == brawl.boomer) @as(f32, 8) else 1.5) + m.roll(i, 5) * 2;

            return;
        }

        const a = want orelse return;

        if (b.heavy > 0) {
            b.heavy -= dt;
            in.attack_held = true;
        }

        if (f.held_by != brawl.none) {
            const rate: f32 = switch (c.state.config.difficulty) {
                .easy => 1.6,
                .normal => 2.4,
                .hard => 3.4,
            };

            in.block = m.roll(i, 14) < rate * dt;

            return;
        }

        if (b.cool > 0 or f.busy()) return;

        const pace = switch (c.state.config.difficulty) {
            .easy => @as(f32, 1.3),
            .normal => 0.85,
            .hard => 0.55,
        };

        b.cool = pace * (0.7 + m.roll(i, 1) * 0.6);
        in.side = -a.side;

        const pick = m.roll(i, 2);
        const close = @abs(c.cars[a.slot].pos.sub(car.pos).dot(car.right())) < brawl.kick_reach + 0.3;

        if (close and pick < 0.2) {
            in.kick = true;
        } else if (close and pick < 0.33) {
            in.grab = true;
        } else {
            in.attack = true;

            if (m.roll(i, 8) < 0.3) {
                b.heavy = brawl.spec(f.tool).windup + 0.3 + m.roll(i, 9) * 0.4;
                in.attack_held = true;
            }
        }

        if (f.move == .grab) {
            in.attack = m.roll(i, 6) < 0.3;
            in.grab = m.roll(i, 13) < 0.15;
        }
    }

    fn gunIntent(m: *Mind, c: Scene, i: usize, in: *brawl.Intent, close: bool, dt: f32) bool {
        const b = &m.bots[i];
        const f = c.field.fighters[i];
        const level = c.state.config.difficulty;
        const reaction: f32 = switch (level) {
            .easy => 0.9,
            .normal => 0.55,
            .hard => 0.3,
        };

        if (!f.tool.gun()) {
            b.gun = 0;

            if (close or b.rest > 0 or f.busy() or c.state.clock < gun_warmup) return false;

            const will: f32 = switch (level) {
                .easy => 0.25,
                .normal => 0.45,
                .hard => 0.65,
            };
            const range = prey(c, i) orelse return false;

            b.rest = 2.5;

            if (m.roll(i, 11) > will) return false;

            m.choose(c, i, range);

            const tool = b.draw orelse return false;

            in.draw = tool;

            return true;
        }

        b.gun += dt;

        if (close or b.gun > 7 or !f.loaded(f.tool)) {
            b.rest = 4 + m.roll(i, 12) * 4;
            in.select = @backingInt(brawl.categoryOf(if (f.has(f.melee)) f.melee else .fists));

            return !close;
        }

        const stats = brawl.gunSpec(f.tool);

        in.aim_pitch = if (b.low) -0.4 else 0;

        if (f.lock == brawl.none or f.lock_time < reaction) {
            b.burst = 0;

            return true;
        }

        b.burst += dt;

        const cycle: f32 = switch (level) {
            .easy => 1.9,
            .normal => 1.4,
            .hard => 1.0,
        };

        in.fire = @mod(b.burst, cycle) < 0.5;

        if (stats.rocket and f.shot > 0) b.gun = 8;

        return true;
    }

    fn choose(m: *Mind, c: Scene, i: usize, range: f32) void {
        const b = &m.bots[i];
        const f = c.field.fighters[i];
        const level = c.state.config.difficulty;
        var best: f32 = 0;
        var found: ?brawl.Tool = null;

        for (brawl.gun_list, 0..) |t, k| {
            if (!f.loaded(t)) continue;

            const s = brawl.gunSpec(t);
            var score: f32 = if (range > s.range) 0.05 else if (s.pellets > 1) (if (range < 12) @as(f32, 2.5) else 0.4) else if (s.spread < 0.012) (if (range > 22) @as(f32, 2) else 0.6) else if (t == brawl.pistol) 0.8 else 1.4;

            if (s.rocket) score = if (level != .easy and range > 12 and m.roll(i, 21) < 0.2) 6 else 0;

            score *= 0.6 + m.roll(i, 40 + @as(u32, @intCast(k))) * 0.8;

            if (score > best) {
                best = score;
                found = t;
            }
        }

        b.draw = found;
        b.low = m.roll(i, 22) < switch (level) {
            .easy => @as(f32, 0),
            .normal => 0.15,
            .hard => 0.25,
        };
    }

    fn driveBy(m: *Mind, c: Scene, i: usize) ?u8 {
        const car = c.cars[i];
        const will: f32 = switch (c.state.config.difficulty) {
            .easy => 0.25,
            .normal => 0.45,
            .hard => 0.65,
        };
        var best: f32 = 30;
        var found: ?u8 = null;

        for (c.cars, 0..) |other, j| {
            if (j == i or c.state.crashed(j)) continue;

            const rel = other.pos.sub(car.pos);
            const d = rel.flatLength();
            const yaw = std.math.atan2(rel.x, rel.z) - car.yaw;
            const wrapped = std.math.atan2(@sin(yaw), @cos(yaw));

            if (d < 4 or d >= best or brawl.botArc(wrapped) != wrapped) continue;

            best = d;
            found = @intCast(j);
        }

        if (found == null) return null;

        if (m.roll(i, 24) < will) return found;

        m.bots[i].rest = 3 + m.roll(i, 25) * 3;

        return null;
    }

    fn prey(c: Scene, i: usize) ?f32 {
        const car = c.cars[i];

        for (c.cars, 0..) |other, j| {
            if (j == i or c.state.crashed(j)) continue;

            const rel = other.pos.sub(car.pos);
            const d = rel.flatLength();

            if (d > 5 and d < 40 and rel.dot(car.forward()) > d * 0.5) return d;
        }

        return null;
    }

    fn seekWeapon(c: Scene, i: usize, have: brawl.Tool) void {
        const length = route.track.length;
        const here = c.state.racers[i].route_distance;

        const armed = c.field.fighters[i].guns() > 1;

        for (c.field.onRoad()) |p| {
            if (!p.ready()) continue;
            if (p.tool.gun()) {
                if (armed or c.field.fighters[i].has(p.tool)) continue;
            } else if (have != .fists and brawl.spec(p.tool).damage <= brawl.spec(have).damage) continue;

            const ahead = @mod(p.distance - here, length);

            if (ahead < 4 or ahead > 45) continue;

            return c.drivers.seek(i, p.lateral, 0.4);
        }
    }

    pub fn warn(m: *Mind, c: Scene) void {
        var hit: [brawl.slots]?usize = @splat(null);

        for (c.field.fighters, 0..) |a, i| {
            const marked = if (a.tool.gun()) a.lock else a.target;

            if (marked == brawl.none or marked >= brawl.slots) continue;

            const winding = (a.move == .swing or a.move == .kick) and a.timer < a.contactAt() * 0.55;
            const aiming = a.tool.gun() and (a.lean > 0.5 or (a.shot > 0 and a.lock_time > 0.2));

            if (winding or aiming) hit[marked] = i;
        }

        for (&m.bots, 0..) |*b, t| {
            const from = hit[t] orelse {
                b.threat = false;

                continue;
            };

            if (b.threat) continue;

            b.threat = true;

            const guard: f32 = switch (c.state.config.difficulty) {
                .easy => 0.08,
                .normal => 0.22,
                .hard => 0.42,
            };
            const a = c.field.fighters[from];

            if (c.cars[t].twoWheeled() and a.move != .none and m.roll(t, 7) < guard) {
                b.block = @max(0.02, a.contactAt() - a.timer - 0.16);

                continue;
            }

            const rel = c.cars[from].pos.sub(c.cars[t].pos);
            const side: f32 = if (rel.dot(c.cars[t].right()) >= 0) -1 else 1;

            c.drivers.dodge(t, side, 0.6);
        }
    }
};
