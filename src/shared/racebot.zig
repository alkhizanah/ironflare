const std = @import("std");
const math = @import("math.zig");
const vehicle = @import("vehicle.zig");
const race = @import("race.zig");
const route = race.route;
const terrain = @import("terrain.zig");
const world = @import("world.zig");
const registry = @import("maps/registry.zig");

const Vec3 = math.Vec3;

const lat_grip: f32 = 22 * 1.6;
const brake_decel: f32 = 24.7;
const crest_g: f32 = 22 * 0.8;
const bike_loose_grip: f32 = 14;

pub fn routeSteer(car: *const vehicle.Vehicle, distance: f32, lateral: f32) f32 {
    const speed = @abs(car.speed);
    const look = std.math.clamp(5 + speed * 0.38, 6, 26);
    const goal = route.track.point(distance + look, lateral);
    const to = goal.sub(car.pos);
    const lx = to.dot(car.right());
    const lz = to.dot(car.forward());

    if (lz < 0) return if (lx >= 0) 1 else -1;

    const d2 = @max(lx * lx + lz * lz, 1);
    const curvature = 2 * lx / d2;

    return std.math.clamp(speed * curvature / @max(car.yawLimit(), 0.05), -1, 1);
}

pub const Tune = struct {
    grip: f32,
    brake: f32,
    pace_lo: f32,
    pace_hi: f32,
    margin: f32,
    react: u8,
    boost: f32,
    aggro: f32,
    decide: f32,
    dodge: f32,
};

pub fn tune(d: race.Difficulty) Tune {
    return switch (d) {
        .easy => .{ .grip = 0.58, .brake = 0.6, .pace_lo = 0.88, .pace_hi = 0.93, .margin = 1.6, .react = 8, .boost = 2, .aggro = 0.35, .decide = 0.6, .dodge = 0.15 },
        .normal => .{ .grip = 0.75, .brake = 0.72, .pace_lo = 0.95, .pace_hi = 0.99, .margin = 1.25, .react = 4, .boost = 0.6, .aggro = 0.6, .decide = 0.35, .dodge = 0.4 },
        .hard => .{ .grip = 0.9, .brake = 0.85, .pace_lo = 0.99, .pace_hi = 1.02, .margin = 1.0, .react = 2, .boost = 0.25, .aggro = 0.85, .decide = 0.2, .dodge = 0.7 },
    };
}

pub const Bot = struct {
    steer: f32 = 0,
    offset: f32 = 0,
    want: f32 = 0,
    home: f32 = 0,
    hold: f32 = 0,
    pace: f32 = 1,
    stuck: f32 = 0,
    reverse: f32 = 0,
    reverse_steer: f32 = 0,
    attempts: u8 = 0,
    best_progress: f32 = -1e9,
    idle: f32 = 0,
    wrong: f32 = 0,
    blocked: bool = false,
    block_lat: f32 = 0,
    block_room: f32 = 0,
    dodge_time: f32 = 0,
    dodge_side: f32 = 0,
    decide: f32 = 0,
    hunting: bool = false,
    target: u8 = no_target,
    target_side: f32 = 0,
    rolls: u32 = 0,
};

pub const no_target: u8 = 255;

pub const Attack = struct { slot: u8, side: f32 };

pub const Field = struct {
    bots: [race.racer_count]Bot = @splat(.{}),
    speed: [route.max_samples]f32 = undefined,
    curve: [route.max_samples]f32 = undefined,
    tuning: Tune = tune(.normal),
    tick: u32 = 0,
    seed: u32 = 0,

    pub fn init(f: *Field, config: race.Config) void {
        const t = &route.track;
        const k = tune(config.difficulty);
        var rng = std.Random.DefaultPrng.init(0x5eed_0000 + @as(u64, @backingInt(config.difficulty)) * 977 + config.laps);
        const r = rng.random();

        f.* = .{ .tuning = k, .seed = 0x5eed + @as(u32, @backingInt(config.difficulty)) * 977 + config.laps };

        for (&f.bots, 0..) |*b, slot| {
            const side: f32 = if (slot % 2 == 0) -1 else 1;

            b.* = .{
                .pace = k.pace_lo + (k.pace_hi - k.pace_lo) * r.float(f32),
                .home = side * (0.4 + r.float(f32) * 0.9),
            };
            const g = route.track.grid[slot];
            const pr = route.track.locate(.{ .x = g.x, .z = g.z });

            b.offset = pr.lateral;
            b.want = pr.lateral;
            b.hold = 2.5 + @as(f32, @floatFromInt(slot)) * 0.15;
        }

        const n = t.count;
        const crest_span: f32 = 4 * t.spacing;

        for (0..n) |i| {
            var sum: f32 = 0;

            for (0..5) |w| sum += @abs(t.samples[(i + n + w - 2) % n].curve);

            const curve = @max(@max(sum / 5, @abs(t.samples[i].curve) * 0.85), 1e-4);
            const lo = t.level(i + n - 4);
            const mid = t.level(i);
            const hi = t.level(i + 4);
            const bend = (2 * mid - lo - hi) / (crest_span * crest_span);

            f.curve[i] = curve;
            f.speed[i] = @min(92, @sqrt(lat_grip * k.grip / curve));

            if (bend > 1e-3) f.speed[i] = @min(f.speed[i], @sqrt(crest_g / bend));
        }

        const decel = brake_decel * k.brake;

        for (0..2) |_| {
            var i: usize = t.count;

            while (i > 0) {
                i -= 1;

                const next = f.speed[(i + 1) % t.count];
                const reach = @sqrt(next * next + 2 * decel * t.spacing);

                f.speed[i] = @min(f.speed[i], reach);
            }
        }
    }

    // The route plan is shared. Scale its corner and braking speeds by
    // the more restrictive of tyre grip and stopping power for this model.
    pub fn plannedSpeed(f: *const Field, kind: u8, index: usize) f32 {
        const scales = comptime blk: {
            var values: [vehicle.count]f32 = undefined;
            for (vehicle.race_setups, &values) |setup, *scale| {
                scale.* = @sqrt(@min(setup.grip / 1.6, setup.brake / brake_decel));
            }
            break :blk values;
        };
        return f.speed[index] * scales[kind];
    }

    pub fn drive(f: *Field, state: *race.State, cars: []const vehicle.Vehicle, slot: usize, dt: f32) vehicle.Input {
        const b = &f.bots[slot];
        const racer = state.racers[slot];
        const car = cars[slot];
        const t = &route.track;
        const k = f.tuning;

        if (!state.canDrive(slot)) return .{};

        if (car.down > 0 or car.righting > 0) {
            b.stuck = 0;
            b.idle = 0;
            b.reverse = 0;
            b.dodge_time = 0;

            return .{};
        }

        if (racer.finish_place > 0) return f.cruise(slot, car, racer);

        const s = car.spec();
        const v = car.speed;
        const bike = s.class == .bike;
        const avg_w = s.width + 0.6;

        b.hold = @max(0, b.hold - dt);

        if ((f.tick + @as(u32, @intCast(slot))) % k.react == 0) f.plan(state, cars, slot);

        var limit: f32 = 1e9;
        var ahead_gap: f32 = 1e9;
        var block_speed: f32 = 1e9;
        var crowd: f32 = 0;

        for (cars[0..race.racer_count], 0..) |other, j| {
            if (j == slot) continue;

            const o = state.racers[j];
            const delta = wrapped(o.route_distance - racer.route_distance, t.length);

            if (@abs(delta) < beside and !person(state, j) and !state.crashed(j)) crowd += elbow(racer.lateral - o.lateral, berthOf(s, other.spec()), slot < j);

            if (delta <= 0 or delta > 30) continue;

            const lat = @abs(o.lateral - (racer.lateral + (b.offset - racer.lateral) * @min(1, delta / 20)));

            if (lat > (avg_w + other.spec().width) * 0.5 + 0.3) continue;

            const gap = delta - (s.length + other.spec().length) * 0.5;

            if (gap < ahead_gap) {
                ahead_gap = gap;
                block_speed = other.speed;
                b.block_lat = o.lateral;
                b.block_room = (s.width + other.spec().width) * 0.5 + 0.8;
            }

            const closing = v - other.speed;
            const room = (s.width + other.spec().width) * 0.5 + 0.5;
            const crawl: f32 = if (@abs(other.speed) < 2 and @abs(b.want - o.lateral) >= room) 4 else 0;

            if (car.rush.landed > 0 and car.paved and closing > 0 and gap >= 2) {
                const reserve = 2 + closing * 0.22 + closing * closing / (2 * brake_decel * k.brake);
                if (gap > reserve and gap > closing * 0.9 * k.margin) continue;
            }

            if (gap < 2) {
                limit = @min(limit, @max(crawl, other.speed - 2));
            } else if (closing > 0 and gap / closing < 1.3 * k.margin) {
                limit = @min(limit, @max(crawl, other.speed + gap * 0.4 - 1));
            }
        }

        b.blocked = limit < 1e8;

        if (b.blocked and ahead_gap < 18 and block_speed < @max(6, v * 0.6) and b.hold > 0.3) {
            b.hold = 0;
            f.plan(state, cars, slot);
        }

        f.hunt(state, cars, slot, dt);

        if (crowd != 0 and b.dodge_time <= 0) {
            b.want = racer.lateral + crowd;
            b.hold = @max(b.hold, 0.3);
        }

        const flying = car.rush.air != .none;

        if (flying) {
            b.dodge_time = 0;
            b.want = racer.lateral;
            b.offset = racer.lateral;
            b.hold = @max(b.hold, landing_hold);
        }

        if (b.dodge_time > 0) {
            b.dodge_time -= dt;
            b.want = racer.lateral + b.dodge_side * 2.5;
            b.hold = @max(b.hold, b.dodge_time);
        }

        b.offset = math.approach(b.offset, b.want, dt * (if (b.dodge_time > 0) @as(f32, 5) else 2.2));

        const left = t.at(racer.hint).left - 1.4;
        const right = t.at(racer.hint).width_right - 1.4;

        b.offset = std.math.clamp(b.offset, -left, right);

        const steer = if (flying) 0 else routeSteer(&car, racer.route_distance, b.offset);

        const ahead_i = t.indexAt(racer.route_distance + @max(0, v) * 0.3 + 2);
        var target = f.plannedSpeed(car.kind, ahead_i) * b.pace;

        const hold = car.handling().grip * car.handling().turn_cap * 22 * 0.9;

        target = @min(target, @max(6, @sqrt(hold / f.curve[ahead_i])));
        if (!car.paved) target *= @sqrt(offroadGrip());
        if (bike and !car.paved and offroadGrip() < 0.9) target = @min(target, @sqrt(bike_loose_grip / @max(f.curve[ahead_i], 1e-4)));
        if (b.dodge_time > 0) target *= 0.9;

        const wide = (b.offset - racer.lateral) * steer;

        if (@abs(steer) > 0.9 and wide > wide_from) target = @min(target, v * (1 - math.clamp01((wide - wide_from) / 4) * 0.2));

        target = @min(target, limit);

        if (@abs(racer.lateral) > @max(t.at(racer.hint).left, t.at(racer.hint).width_right) + 2) target = @min(target, 14);

        var throttle: f32 = 0;
        const err = target - v;

        if (err > 0) {
            throttle = std.math.clamp(err * 0.5 + 0.35, 0, 1);
        } else if (err < -0.8) {
            throttle = std.math.clamp(err * 0.4, -1, 0);
        }

        const boost = k.boost < 1.5 and car.nitro > k.boost and v > 14 and ahead_gap > 25 and @abs(steer) < 0.25 and f.plannedSpeed(car.kind, t.indexAt(racer.route_distance + 50)) > v * 1.25;

        b.steer = math.approach(b.steer, steer, dt * 8);

        var input: vehicle.Input = .{ .throttle = throttle, .steer = b.steer, .boost = boost };

        f.recover(state, slot, car, racer, &input, dt);

        return input;
    }

    fn cruise(f: *Field, slot: usize, car: vehicle.Vehicle, racer: race.Racer) vehicle.Input {
        const b = &f.bots[slot];
        const t = &route.track;
        const goal = t.point(racer.route_distance + 10, b.home);
        const to = goal.sub(car.pos);
        const lx = to.dot(car.right());
        const steer = std.math.clamp(lx * 0.2, -1, 1);

        return .{ .throttle = if (car.speed > 12) -0.3 else if (car.speed < 9) 0.4 else 0, .steer = steer };
    }

    fn plan(f: *Field, state: *const race.State, cars: []const vehicle.Vehicle, slot: usize) void {
        const b = &f.bots[slot];
        const racer = state.racers[slot];
        const t = &route.track;
        const sample = t.at(racer.hint);
        const lo = -(sample.left - 1.4);
        const hi = sample.width_right - 1.4;
        const width = cars[slot].spec().width;

        if (b.hold > 0) return;

        const candidates = [_]f32{ b.home, racer.lateral, racer.lateral - 3.2, racer.lateral + 3.2, lo + 0.6, hi - 0.6, b.block_lat - b.block_room, b.block_lat + b.block_room };
        var best = b.want;
        var best_score: f32 = -1e9;

        for (candidates, 0..) |c0, ci| {
            const c = std.math.clamp(c0, lo, hi);
            var score: f32 = -@abs(c - racer.lateral) * 0.4 - @abs(c - b.home) * 0.15;

            if (ci == 0) score += 0.5;
            if (ci >= 6 and !b.blocked) continue;

            for (cars[0..race.racer_count], 0..) |other, j| {
                if (j == slot) continue;

                const o = state.racers[j];
                const delta = wrapped(o.route_distance - racer.route_distance, t.length);

                if (delta < -6 or delta > 35) continue;

                const room = if (person(state, j)) (width + other.spec().width) * 0.5 + 0.7 else berthOf(cars[slot].spec(), other.spec());
                const lat = @abs(o.lateral - c);

                if (lat < room) score -= if (delta > 0) 8 - delta * 0.15 else 6;
            }

            if (score > best_score) {
                best_score = score;
                best = c;
            }
        }

        if (@abs(best - b.want) > 0.6) {
            b.want = best;
            b.hold = if (best == b.home) 0.5 else 1.8;
        }
    }

    fn recover(f: *Field, state: *race.State, slot: usize, car: vehicle.Vehicle, racer: race.Racer, input: *vehicle.Input, dt: f32) void {
        const b = &f.bots[slot];

        if (racer.progress > b.best_progress + 2.5) {
            b.best_progress = racer.progress;
            b.idle = 0;
            b.attempts = 0;
        } else {
            b.idle += dt;
        }

        b.wrong = if (racer.wrong_way) b.wrong + dt else 0;

        if (b.reverse > 0) {
            b.reverse -= dt;
            input.* = .{ .throttle = -1, .steer = b.reverse_steer };

            return;
        }

        if (@abs(car.speed) < 1.5 and (input.throttle > 0.2 or b.blocked)) b.stuck += dt else b.stuck = @max(0, b.stuck - dt * 2);

        if (b.idle > 8 or b.wrong > 2.5) {
            state.requestResetSlot(slot);
            b.idle = 0;
            b.wrong = 0;
            b.stuck = 0;
            b.attempts = 0;
            b.best_progress = racer.progress;
            b.offset = b.home;

            return;
        }

        if (b.stuck > 1.2) {
            b.stuck = 0;
            b.attempts += 1;
            b.reverse = 1.1;
            b.hold = 2.5;

            if (b.blocked) {
                b.reverse_steer = if (b.want > racer.lateral) -1 else 1;
            } else {
                b.reverse_steer = if (input.steer >= 0) -1 else 1;
                b.want = std.math.clamp(racer.lateral - @as(f32, if (racer.lateral >= 0) 2.5 else -2.5), -4, 4);
            }
        }
    }

    fn roll(f: *Field, slot: usize) f32 {
        const b = &f.bots[slot];
        var x: u32 = @as(u32, @intCast(slot)) *% 0x9e3779b1 +% b.rolls *% 0x85ebca6b +% f.seed;

        b.rolls +%= 1;
        x ^= x >> 16;
        x *%= 0x7feb352d;
        x ^= x >> 15;
        x *%= 0x846ca68b;
        x ^= x >> 16;

        return @as(f32, @floatFromInt(x >> 8)) / 16777216.0;
    }

    fn straightAhead(f: *const Field, distance: f32) bool {
        const t = &route.track;
        var d: f32 = 0;

        while (d <= 60) : (d += 10) {
            if (f.curve[t.indexAt(distance + d)] > 0.012) return false;
        }

        return true;
    }

    fn fits(f: *const Field, state: *const race.State, cars: []const vehicle.Vehicle, slot: usize, j: usize) ?f32 {
        const car = cars[slot];
        const other = cars[j];

        if (j == slot or !other.alive() or other.down > 0 or state.crashed(j)) return null;

        const rel = other.pos.sub(car.pos);
        const fz = rel.dot(car.forward());
        const fx = rel.dot(car.right());
        const side: f32 = if (fx >= 0) 1 else -1;

        if (car.spec().class == .bike) {
            if (@abs(fz) < 1.4 and @abs(fx) < 2.4 and @abs(rel.y) < 1.5) return side;

            return null;
        }

        const d2 = fz * fz + fx * fx;

        if (d2 > 25 * 25 or car.speed < 12 or !f.straightAhead(state.racers[slot].route_distance)) return null;

        const angle = std.math.atan2(@abs(fx), fz);

        if (angle < std.math.degreesToRadians(30) or angle > std.math.degreesToRadians(110)) return null;

        return side;
    }

    fn hunt(f: *Field, state: *const race.State, cars: []const vehicle.Vehicle, slot: usize, dt: f32) void {
        const b = &f.bots[slot];
        const racer = state.racers[slot];
        const t = &route.track;

        if (b.target != no_target) {
            if (f.fits(state, cars, slot, b.target)) |side| b.target_side = side else b.target = no_target;
        }

        b.decide -= dt;

        if (b.decide > 0) return;

        b.decide = f.tuning.decide;
        b.hunting = f.roll(slot) < f.tuning.aggro;

        if (!b.hunting or state.crashed(slot) or cars[slot].down > 0) {
            b.target = no_target;

            return;
        }

        const mine = state.position(slot);
        var best: u8 = no_target;
        var best_score: f32 = 1e9;
        var chase: u8 = no_target;
        var chase_gap: f32 = 1e9;

        for (0..race.racer_count) |j| {
            if (j == slot) continue;

            if (f.fits(state, cars, slot, j) != null) {
                const theirs = state.position(j);
                const score: f32 = if (theirs < mine) @as(f32, @floatFromInt(mine - theirs)) else 20 + @as(f32, @floatFromInt(theirs - mine));

                if (score < best_score) {
                    best_score = score;
                    best = @intCast(j);
                }
            }

            const delta = wrapped(state.racers[j].route_distance - racer.route_distance, t.length);

            if (delta > -4 and delta < 14 and @abs(delta) < chase_gap and !state.crashed(j)) {
                chase_gap = @abs(delta);
                chase = @intCast(j);
            }
        }

        b.target = best;

        if (best != no_target) b.target_side = f.fits(state, cars, slot, best).?;

        if (cars[slot].spec().class != .bike or chase == no_target or !person(state, chase) or b.blocked or b.dodge_time > 0) return;

        const o = state.racers[chase];
        const side: f32 = if (racer.lateral >= o.lateral) 1 else -1;
        const sample = t.at(racer.hint);

        b.want = std.math.clamp(o.lateral + side * 1.6, -(sample.left - 1.4), sample.width_right - 1.4);
        b.hold = @max(b.hold, f.tuning.decide);
    }

    pub fn attackWant(f: *const Field, state: *const race.State, cars: []const vehicle.Vehicle, slot: usize) ?Attack {
        const b = f.bots[slot];

        if (person(state, slot) or b.target == no_target or !state.racing(slot) or state.crashed(slot) or cars[slot].down > 0) return null;
        if (f.fits(state, cars, slot, b.target) == null) return null;

        return .{ .slot = b.target, .side = b.target_side };
    }

    pub fn aim(f: *const Field, slot: usize) f32 {
        const b = f.bots[slot];

        return if (b.target == no_target) 0 else b.target_side;
    }

    pub fn dodge(f: *Field, slot: usize, side: f32, seconds: f32) void {
        if (slot == race.player_slot or f.bots[slot].dodge_time > 0) return;
        if (f.roll(slot) >= f.tuning.dodge) return;

        f.bots[slot].dodge_time = seconds;
        f.bots[slot].dodge_side = if (side >= 0) 1 else -1;
    }

    pub fn seek(f: *Field, slot: usize, lateral: f32, seconds: f32) void {
        const b = &f.bots[slot];

        if (slot == race.player_slot or b.blocked or b.dodge_time > 0) return;

        b.want = lateral;
        b.hold = @max(b.hold, seconds);
    }

    pub fn step(f: *Field) void {
        f.tick +%= 1;
    }
};

fn person(state: *const race.State, slot: usize) bool {
    return if (state.referee) state.external[slot] else slot == race.player_slot;
}

const beside: f32 = 6;
const wide_from: f32 = 2;
const landing_hold: f32 = 0.4;

fn berthOf(a: vehicle.Spec, b: vehicle.Spec) f32 {
    return @max((a.width + b.width) * 0.5 + 0.7, 4);
}

fn elbow(gap: f32, room: f32, first: bool) f32 {
    if (@abs(gap) >= room) return 0;

    const side: f32 = if (gap > 0 or (gap == 0 and first)) 1 else -1;

    return side * (room - @abs(gap));
}

fn offroadGrip() f32 {
    if (registry.current()) |d| return d.grip;

    return 0.84;
}

fn wrapped(d: f32, length: f32) f32 {
    var x = d;

    if (x > length / 2) x -= length;
    if (x < -length / 2) x += length;

    return x;
}

pub const Soak = struct { finished: u8, resets: u32, worst_lap: f32, best_lap: f32 };

pub fn soak(difficulty: race.Difficulty, laps: u8, max_time: f32) Soak {
    terrain.current = .courtyard;

    var state = race.State.init(.{ .laps = laps, .difficulty = difficulty });
    var field: Field = .{};
    var cars: [race.racer_count]vehicle.Vehicle = undefined;
    const dt: f32 = 1.0 / 60.0;

    field.init(state.config);

    for (&cars, 0..) |*car, i| {
        const pose = race.gridPose(i);

        car.* = vehicle.spawn(race.carKind((i * 5 + 2) % race.car_count), pose.pos, pose.yaw);
        car.occupied = true;
        car.racing = true;
    }

    var time: f32 = 0;

    while (time < max_time) : (time += dt) {
        for (&cars, 0..) |*car, slot| {
            const input = field.drive(&state, &cars, slot, dt);

            vehicle.step(car, input, world.pieces, dt);
        }

        field.step();
        state.step(&cars, dt);

        var done = true;

        for (state.racers) |r| {
            if (r.finish_place == 0) done = false;
        }

        if (done) break;
    }

    var out: Soak = .{ .finished = 0, .resets = 0, .worst_lap = 0, .best_lap = 1e9 };

    for (state.racers) |r| {
        if (r.finish_place > 0) out.finished += 1;

        out.resets += r.resets;

        if (r.best_lap > 0) {
            out.best_lap = @min(out.best_lap, r.best_lap);
            out.worst_lap = @max(out.worst_lap, r.best_lap);
        }
    }

    return out;
}

pub fn soloLap(map: terrain.Map, kind: u8) !f32 {
    terrain.current = map;
    terrain.configure();
    terrain.bakeHeights(std.heap.page_allocator);
    world.build(std.heap.page_allocator);

    var state = race.State.init(.{ .laps = 2, .difficulty = .hard });
    var field: Field = .{};
    var cars: [race.racer_count]vehicle.Vehicle = undefined;
    const dt: f32 = 1.0 / 60.0;

    field.init(state.config);

    for (&cars, 0..) |*car, i| {
        const pose = race.gridPose(i);

        car.* = vehicle.spawn(kind, pose.pos, pose.yaw);
        car.occupied = true;
        car.racing = true;
    }

    for (cars[1..], 1..) |*car, i| {
        car.pos = .{ .x = 4000 + @as(f32, @floatFromInt(i)) * 20, .z = 4000 };
        car.prev = car.pos;
    }

    var time: f32 = 0;

    while (time < 600 and state.racers[0].finish_place == 0) : (time += dt) {
        for (state.racers[1..]) |*other| other.route_distance = state.racers[0].route_distance - 100;

        const input = field.drive(&state, &cars, 0, dt);

        vehicle.step(&cars[0], input, world.pieces, dt);
        field.step();
        state.step(&cars, dt);
    }

    if (state.racers[0].finish_place == 0 or state.racers[0].resets > 0) return error.LapFailed;

    return state.racers[0].best_lap;
}

fn speedAfter(kind: u8, map: terrain.Map, x: f32, input: vehicle.Input) f32 {
    terrain.current = map;
    terrain.configure();

    var car = vehicle.spawn(kind, .{ .x = x, .y = terrain.height(x, -20), .z = -20 }, 0);

    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, &.{});
    car.speed = car.topSpeed();

    for (0..90) |_| vehicle.step(&car, input, &.{}, 1.0 / 60.0);

    return @sqrt(car.speed * car.speed + car.side * car.side);
}

test "race vehicles reach their own speed limit and lose speed on grass and through corners" {
    for (vehicle.race_setups, 0..) |setup, i| {
        const kind: u8 = @intCast(i);
        const clean = speedAfter(kind, .facility, 0, .{ .throttle = 1 });
        const drift = speedAfter(kind, .facility, 0, .{ .throttle = 1, .steer = 1, .brake = true });
        const hard = speedAfter(kind, .facility, 0, .{ .throttle = 1, .steer = 1 });
        const grass = speedAfter(kind, .desert, 60, .{ .throttle = 1 });

        try std.testing.expectApproxEqAbs(setup.top, clean, 0.1);
        try std.testing.expect(drift > setup.top * 0.8 and drift < setup.top * 0.9);
        try std.testing.expect(hard < clean - 1);
        try std.testing.expect(grass < setup.top * (setup.loose + 0.05));
    }
}

const Spin = struct { worst: f32, after: f32 };

fn spinRun(kind: u8, dial: f32, input: vehicle.Input, flip: f32) Spin {
    terrain.current = .facility;
    terrain.configure();

    var car = vehicle.spawn(kind, .{ .z = -20 }, 0);
    var out: Spin = .{ .worst = 0, .after = 0 };
    var t: f32 = 0;
    const dt: f32 = 1.0 / 60.0;

    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, &.{});
    car.speed = dial / 4.68;
    car.nitro = 1;

    while (t < 3.5) : (t += dt) {
        var in: vehicle.Input = if (t < 2) input else .{ .throttle = 1 };

        if (flip > 0 and t < 2 and @mod(t, flip * 2) >= flip) in.steer = -in.steer;

        vehicle.step(&car, in, &.{}, dt);

        const slip = std.math.atan2(@abs(car.side), car.speed);

        if (@sqrt(car.speed * car.speed + car.side * car.side) > 8) out.worst = @max(out.worst, slip);

        out.after = slip;
    }

    return out;
}

test "no spin outs: full lock, drift and nitro stay under fifty degrees and straighten after release" {
    const limit = std.math.degreesToRadians(@as(f32, 50));
    const straight = std.math.degreesToRadians(@as(f32, 10));

    for (0..vehicle.count) |index| {
        const kind: u8 = @intCast(index);
        for ([_]f32{ 100, 180, 230 }) |dial| {
            for ([_]vehicle.Input{
                .{ .throttle = 1, .steer = 1 },
                .{ .throttle = 1, .steer = 1, .brake = true },
                .{ .throttle = 0, .steer = 1, .brake = true },
                .{ .throttle = 1, .steer = 1, .boost = true },
                .{ .throttle = 1, .steer = 1, .boost = true, .brake = true },
            }) |input| {
                for ([_]f32{ 0, 0.5 }) |flip| {
                    const r = spinRun(kind, dial, input, flip);

                    try std.testing.expect(r.worst < limit);
                    try std.testing.expect(r.after < straight);
                }
            }
        }
    }
}

const Corner = struct { entry: f32 = 0, low: f32 = 1e9, exit: f32 = 0, peak: f32 = 0, turned: f32 = 0, took: f32 = 0, fill: f32 = 0, settled: f32 = 0, depth: f32 = 0 };

const DriftHand = enum { hold, tap, pedal, pedal_tap };

fn wrapAngle(a: f32) f32 {
    return std.math.atan2(@sin(a), @cos(a));
}

fn driftCorner(kind: u8, entry: f32, tier: @import("rush.zig").Tier, hand: DriftHand, log: bool) Corner {
    terrain.current = .facility;
    terrain.configure();

    var car = vehicle.spawn(kind, .{ .z = -200 }, 0);
    var out: Corner = .{};
    var t: f32 = 0;
    var drift_at: f32 = -1;
    var exit_at: f32 = -1;
    var sample: f32 = 0;
    const dt: f32 = 1.0 / 60.0;

    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, &.{});
    car.speed = entry;
    car.nitro = 0.5;
    car.rush.tier = tier;

    const course0 = car.yaw;
    const goal = car.yaw - std.math.pi / 2.0;

    out.entry = entry;

    while (t < 7) : (t += dt) {
        const vel = car.forward().scale(car.speed).add(car.right().scale(car.side));
        const course = std.math.atan2(vel.x, vel.z);
        const turned = wrapAngle(course0 - course);
        const mag = @sqrt(car.speed * car.speed + car.side * car.side);
        const slip = std.math.atan2(@abs(car.side), @max(@abs(car.speed), 4));
        var in: vehicle.Input = .{ .throttle = 1 };

        if (t >= 0.4 and drift_at < 0) drift_at = t;

        if (drift_at >= 0 and exit_at < 0 and turned >= std.math.degreesToRadians(@as(f32, 78))) exit_at = t;

        if (log and drift_at >= 0) std.debug.print("LINE {s} {d:.4} {d:.3} {d:.3} {d:.3} {d:.4} {d:.4}\n", .{ @tagName(hand), t - drift_at, -car.pos.x, car.pos.z, mag, -car.yaw, turned });

        if (drift_at >= 0 and exit_at < 0) {
            in.steer = 1;
            const held = t - drift_at < 0.25;
            in.brake = hand == .hold or (hand == .tap and held);
            if (hand == .pedal or (hand == .pedal_tap and held)) {
                in.throttle = -1;
                in.racePedal(&car, in.steer);
            }
        } else if (exit_at >= 0) {
            in.steer = std.math.clamp(wrapAngle(car.yaw - goal) * 2.5, -1, 1);
        }

        if (tier != .off) car.nitro = @max(car.nitro, 0.5);

        vehicle.step(&car, in, &.{}, dt);

        out.fill += dt * @import("rush.zig").slideCharge(car);

        if (drift_at >= 0) {
            out.low = @min(out.low, mag);
            out.peak = @max(out.peak, slip);
            out.turned = turned;
        }

        if (out.took == 0 and turned >= std.math.pi / 2.0 - 0.02) {
            out.took = t - drift_at;
            out.depth = car.pos.z;
        }

        if (exit_at >= 0 and out.settled == 0 and slip < 0.05 and t > exit_at + 0.1) out.settled = t - exit_at;

        sample += dt;

        if (log and sample >= 0.1 - 1e-4) {
            sample = 0;
            std.debug.print("DRIFT t={d:.2} speed={d:.1} slip={d:.3} turned={d:.1} drifting={} held={d:.2} ends={d} clean={}\n", .{ t, mag, slip, std.math.radiansToDegrees(turned), car.drift_dir != 0, car.drift_time, car.drifts, car.drift_clean });
        }

        if (exit_at >= 0 and t > exit_at + 1.5) break;
    }

    out.exit = @sqrt(car.speed * car.speed + car.side * car.side);

    return out;
}

test "drift corner report" {
    const log = std.c.getenv("DF_DRIFTLOG") != null;
    const car = race.carKind(0);
    const runs = [_]struct { name: []const u8, entry: f32, tier: @import("rush.zig").Tier, hand: DriftHand }{
        .{ .name = "50 m/s orange nitro, hold", .entry = 50, .tier = .orange, .hand = .hold },
        .{ .name = "50 m/s orange nitro, tap", .entry = 50, .tier = .orange, .hand = .tap },
        .{ .name = "50 m/s no nitro, hold", .entry = 50, .tier = .off, .hand = .hold },
        .{ .name = "40 m/s no nitro, hold", .entry = 40, .tier = .off, .hand = .hold },
        .{ .name = "40 m/s no nitro, tap", .entry = 40, .tier = .off, .hand = .tap },
    };

    for (runs) |r| {
        if (log) std.debug.print("DRIFT run {s}\n", .{r.name});

        const c = driftCorner(car, r.entry, r.tier, r.hand, log);

        const top = vehicle.race_setups[car].top * @import("rush.zig").tune(r.tier).top;

        try std.testing.expect(c.low > @min(c.entry, top) * 0.85);
        try std.testing.expect(c.peak < 0.8 and c.peak > 0.4);
        try std.testing.expect(c.took > 0 and c.took < 3.5);
        try std.testing.expect(c.settled > 0 and c.settled < 1);

        if (r.tier == .off) try std.testing.expect(c.fill > 0.2);

        if (log) std.debug.print("DRIFT sum {s}: entry={d:.1} min={d:.1} exit={d:.1} loss={d:.1}% peak_slip={d:.2} turned={d:.0}deg reach90={d:.2}s settle={d:.2}s nitro_fill={d:.2}\n", .{ r.name, c.entry, c.low, c.exit, (1 - c.low / c.entry) * 100, c.peak, std.math.radiansToDegrees(c.turned), c.took, c.settled, c.fill });
    }
}

test "the race brake tightens a drift while the handbrake preserves momentum" {
    const kind = race.carKind(0);
    const log = std.c.getenv("DF_DRIFTLOG") != null;
    const powered = driftCorner(kind, 40, .off, .hold, log);
    const tap = driftCorner(kind, 40, .off, .pedal_tap, log);
    const brake = driftCorner(kind, 40, .off, .pedal, log);

    if (log) std.debug.print("BRAKE powered={d:.2} tap={d:.2} hold={d:.2} turn={d:.2}s settle={d:.2}s peak={d:.2} exit={d:.2}\n", .{ powered.low, tap.low, brake.low, brake.took, brake.settled, brake.peak, brake.exit });
    try std.testing.expect(tap.low > powered.low - 4.2 and tap.low < powered.low);
    try std.testing.expect(brake.low < tap.low - 5 and brake.low > vehicle.racephys.drift_entry);
    try std.testing.expect(brake.took > 0 and brake.took < powered.took);
    try std.testing.expect(brake.depth < powered.depth - 4);
    try std.testing.expect(brake.peak > 0.4 and brake.peak < 0.8);
    try std.testing.expect(brake.settled > 0 and brake.settled < 1);
    try std.testing.expect(brake.exit > brake.low);
}

test "braking through drift exit cuts boost and cannot kick the car forward" {
    terrain.current = .facility;
    terrain.configure();
    var car = vehicle.spawn(race.carKind(0), .{ .z = -200 }, 0);
    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, &.{});
    car.speed = 38;
    car.nitro = 1;
    car.rush.tier = .orange;
    const dt = 1.0 / 60.0;

    for (0..60) |_| {
        var input: vehicle.Input = .{ .steer = -1, .throttle = -1 };
        input.racePedal(&car, -1);
        vehicle.step(&car, input, &.{}, dt);
        try std.testing.expect(!car.boosting);
    }
    try std.testing.expect(car.drift_dir < 0);
    for (0..20) |_| {
        const before = car.speed * car.speed + car.side * car.side;
        var input: vehicle.Input = .{ .throttle = -1 };
        input.racePedal(&car, 0);
        try std.testing.expect(!input.brake);
        vehicle.step(&car, input, &.{}, dt);
        try std.testing.expect(car.speed * car.speed + car.side * car.side <= before);
    }
    try std.testing.expect(car.drift_dir == 0 and car.drift_clean);
}

test "letting go of the steering ends a tapped drift and the car straightens" {
    terrain.current = .facility;
    terrain.configure();

    var car = vehicle.spawn(race.carKind(0), .{ .z = -200 }, 0);
    const dt: f32 = 1.0 / 60.0;
    var t: f32 = 0;

    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, &.{});
    car.speed = 38;

    while (t < 1.2) : (t += dt) vehicle.step(&car, .{ .throttle = 1, .steer = 1, .brake = t < 0.2 }, &.{}, dt);

    try std.testing.expect(car.drift_dir != 0);
    try std.testing.expect(std.math.atan2(@abs(car.side), car.speed) > 0.4);

    t = 0;

    while (t < 0.25) : (t += dt) vehicle.step(&car, .{ .throttle = 1 }, &.{}, dt);

    try std.testing.expect(car.drift_dir == 0);
    try std.testing.expect(car.drift_clean);

    while (t < 1.2) : (t += dt) vehicle.step(&car, .{ .throttle = 1 }, &.{}, dt);

    try std.testing.expect(std.math.atan2(@abs(car.side), car.speed) < 0.05);
    try std.testing.expect(car.speed > 34);
}

test "bike lean eases and stays under its limit at full lock" {
    terrain.current = .facility;
    terrain.configure();

    const dt: f32 = 1.0 / 60.0;

    for (vehicle.specs, 0..) |s, kind| {
        if (s.class != .bike) continue;

        try std.testing.expect(s.tilt <= vehicle.lean_cap);

        for ([_]f32{ 3, 10, 20, 34 }) |pace| {
            var bike = vehicle.spawn(@intCast(kind), .{ .z = -20 }, 0);
            var deepest: f32 = 0;

            bike.racing = true;
            bike.occupied = true;
            vehicle.settle(&bike, &.{});

            for (0..150) |tick| {
                const before = bike.lean;

                bike.speed = pace;
                vehicle.step(&bike, .{ .steer = if (tick / 50 == 1) -1 else 1 }, &.{}, dt);
                deepest = @max(deepest, @abs(bike.lean));

                try std.testing.expect(bike.down <= 0);
                try std.testing.expect(@abs(bike.lean - before) <= vehicle.rideOf(@intCast(kind)).roll_in * dt + 1e-4);
                try std.testing.expect(@abs(bike.lean) <= vehicle.leanLimit(s, pace + 0.5) + 1e-3);
            }

            try std.testing.expect(deepest > 0.05);
            try std.testing.expect(bike.lean > 0);

            if (pace < 5) try std.testing.expect(deepest < 0.3);
        }
    }
}

test "every bike has its own top speed, turn in and suspension" {
    terrain.current = .facility;
    terrain.configure();

    var turned: [vehicle.race_setups.len]f32 = undefined;

    for (vehicle.race_setups, 0..) |setup, i| {
        if (vehicle.specs[i].class != .bike) continue;

        var car = vehicle.spawn(@intCast(i), .{ .z = -20 }, 0);

        car.racing = true;
        car.occupied = true;
        vehicle.settle(&car, &.{});
        car.speed = 25;

        for (0..15) |_| vehicle.step(&car, .{ .throttle = 1, .steer = 1 }, &.{}, 1.0 / 60.0);

        turned[i] = @abs(car.lean);

        const ride = vehicle.rideOf(@intCast(i));

        for (0..i) |j| {
            if (vehicle.specs[j].class != .bike) continue;

            const other = vehicle.rideOf(@intCast(j));

            try std.testing.expect(setup.top != vehicle.race_setups[j].top);
            try std.testing.expect(@abs(turned[i] - turned[j]) > 1e-3);
            try std.testing.expect(ride.front != other.front or ride.front_rate != other.front_rate);
            try std.testing.expect(ride.rear != other.rear or ride.rear_rate != other.rear_rate);
        }
    }

    try std.testing.expect(turned[11] > turned[17] * 1.3);
}

test "bots finish a race on every difficulty without cutting gates" {
    for ([_]race.Difficulty{ .easy, .normal, .hard }) |d| {
        const r = soak(d, 2, 400);

        try std.testing.expectEqual(@as(u8, race.racer_count), r.finished);
    }
}

test "bot races are deterministic" {
    const a = soak(.normal, 1, 200);
    const b = soak(.normal, 1, 200);

    try std.testing.expectEqual(a.best_lap, b.best_lap);
    try std.testing.expectEqual(a.worst_lap, b.worst_lap);
}

test "route steering corrects back toward the road center" {
    terrain.current = .courtyard;
    route.load(route.current());

    const t = &route.track;
    const sample = t.at(t.indexAt(10));
    var car = vehicle.spawn(race.carKind(0), sample.pos, t.yawAt(t.indexAt(sample.distance)));
    car.racing = true;
    car.speed = 10;

    car.pos = sample.pos.add(sample.right.scale(4));
    try std.testing.expect(routeSteer(&car, sample.distance, 0) < 0);

    car.pos = sample.pos.add(sample.right.scale(-4));
    try std.testing.expect(routeSteer(&car, sample.distance, 0) > 0);
}
