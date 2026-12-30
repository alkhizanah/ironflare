const std = @import("std");
const math = @import("math.zig");
const terrain = @import("terrain.zig");
const vehicle = @import("vehicle.zig");
const world = @import("world.zig");
const ramps = @import("ramps.zig");
pub const route = @import("race_route.zig");
pub const solids = @import("solids.zig");

const Vec3 = math.Vec3;

pub const racer_count = 11;
pub const player_slot = 10;

pub const car_count = blk: {
    var n = 0;

    for (vehicle.specs) |spec| {
        if (spec.open and spec.class == .car) n += 1;
    }

    break :blk n;
};

pub const Difficulty = enum { easy, normal, hard };
pub const Phase = enum { countdown, running, results };

pub const Config = struct {
    player_car: u8 = 0,
    laps: u8 = 3,
    difficulty: Difficulty = .normal,
};

pub const Racer = struct {
    lap: u8 = 0,
    next_gate: u8 = 0,
    hint: u16 = 0,
    progress: f32 = 0,
    route_distance: f32 = 0,
    lateral: f32 = 0,
    current_lap: f32 = 0,
    last_lap: f32 = 0,
    best_lap: f32 = 0,
    total: f32 = 0,
    finish_time: f32 = 0,
    finish_place: u8 = 0,
    reset_pos: Vec3 = .{},
    reset_yaw: f32 = 0,
    reset_cooldown: f32 = 0,
    pinned: f32 = 0,
    lock: f32 = 0,
    wrong_time: f32 = 0,
    wrong_way: bool = false,
    resets: u16 = 0,
    out: f32 = 0,
    crashes: u16 = 0,
    astray: f32 = 0,
    airborne: f32 = 0,
    around: bool = false,
    smashed: bool = false,
};

pub const respawn_time: f32 = 2.5;
pub const respawn_speed: f32 = 12;
pub const rejoin_speed: f32 = 24;
pub const rejoin_back: f32 = 8;
pub const rejoin_fade: f32 = 0.35;
pub const astray_time: f32 = 1;
pub const astray_margin: f32 = 4;
pub const flown_margin: f32 = 12;
const home_inset: f32 = 2.4;
const drown_depth: f32 = 0.6;
const home_turn: f32 = 0.9;
pub const sunk_depth: f32 = 1.5;
pub const flight_limit: f32 = 4;
pub const wall_give: f32 = 0.25;
pub const escape_margin: f32 = 1.5;
pub const escape_fade: f32 = 1;
pub const far_off: f32 = 40;

pub const State = struct {
    config: Config = .{},
    phase: Phase = .countdown,
    countdown: f32 = 3,
    go_timer: f32 = 0,
    clock: f32 = 0,
    racers: [racer_count]Racer = @splat(.{}),
    finish_order: u8 = 0,
    reset_requested: [racer_count]bool = @splat(false),
    reset_notice: bool = false,
    online: bool = false,
    referee: bool = false,
    ignored: [racer_count]bool = @splat(false),
    external: [racer_count]bool = @splat(false),
    escapes: u16 = 0,
    fade: f32 = 0,

    pub fn init(config: Config) State {
        var state: State = .{ .config = config };

        route.load(route.current());

        for (&state.racers, 0..) |*racer, i| {
            const pose = gridPose(i);
            const pr = route.track.locate(pose.pos);

            racer.reset_pos = pose.pos;
            racer.reset_yaw = pose.yaw;
            racer.hint = pr.index;
            racer.progress = -@as(f32, @floatFromInt(i + 1));
        }

        return state;
    }

    pub fn gateCount(s: *const State) usize {
        _ = s;

        return route.track.gate_count;
    }

    pub fn gate(s: *const State, i: usize) route.Gate {
        _ = s;

        return route.track.gates[i];
    }

    pub fn driving(s: *const State) bool {
        return s.racing(player_slot);
    }

    pub fn racing(s: *const State, slot: usize) bool {
        return s.phase == .running and s.racers[slot].finish_place == 0;
    }

    pub fn canDrive(s: *const State, slot: usize) bool {
        return s.phase != .countdown and s.racers[slot].lock <= 0 and s.racers[slot].out <= 0;
    }

    pub fn crash(s: *State, slot: usize) void {
        const racer = &s.racers[slot];

        if (!s.racing(slot) or racer.out > 0) return;

        racer.out = respawn_time;
        racer.crashes += 1;
        racer.wrong_time = 0;
        racer.wrong_way = false;
    }

    pub fn crashed(s: *const State, slot: usize) bool {
        return s.racers[slot].out > 0;
    }

    pub fn requestReset(s: *State) void {
        s.requestResetSlot(player_slot);
    }

    pub fn requestResetSlot(s: *State, slot: usize) void {
        if (s.racing(slot) and s.racers[slot].reset_cooldown <= 0) s.reset_requested[slot] = true;
    }

    fn fence(s: *State, racer: *Racer, car: *vehicle.Vehicle, slot: usize) void {
        const t = &route.track;

        if (t.count == 0) return;

        if (car.over) {
            racer.around = true;

            return;
        }

        var pr = t.project(car.pos, racer.hint, 6);

        if (pr.gap > 144) pr = t.locate(car.pos);

        const wall = route.wallAt(t, pr);
        const reach = route.reachAt(t, pr);
        const side = @abs(pr.lateral);

        if (reach <= 0) {
            racer.around = true;

            return;
        }

        if (side <= reach) racer.around = false;

        if (route.railAt(t, pr)) |rail| {
            if (car.pos.y > rail.crest) return;
        }

        if (side > reach + far_off) return;

        if (side > reach + escape_margin) {
            if (racer.around) return;

            s.escapes += 1;
            std.log.warn("race wall escape: slot {d} at {d:.0} m, {d:.1} m past the wall, pos {d:.1} {d:.1} {d:.1}", .{ slot, pr.distance, side - reach, car.pos.x, car.pos.y, car.pos.z });
            s.putBack(racer, car, slot, pr);

            return;
        }

        if (wall <= 0) return;

        const out = t.at(pr.index).right.scale(std.math.sign(pr.lateral));
        const fwd = car.forward();
        const right = car.right();
        const spec = car.spec();
        const along = @abs(fwd.x * out.x + fwd.z * out.z) * spec.length * 0.5;
        const across = @abs(right.x * out.x + right.z * out.z) * spec.width * 0.5;
        const push = side + along + across - wall - wall_give;

        if (push <= 0) return;

        var vel = fwd.scale(car.speed).add(right.scale(car.side));
        const away = vel.x * out.x + vel.z * out.z;

        car.pos.x -= out.x * push;
        car.pos.z -= out.z * push;

        if (away > 0 and vehicle.jams(car, .{ .x = out.x * away, .z = out.z * away })) return;

        if (away > 0) vel = vel.sub(Vec3{ .x = out.x * away, .z = out.z * away });

        car.speed = vel.dot(fwd);
        car.side = vel.dot(right);
    }

    fn smashing(s: *State, racer: *Racer, car: *vehicle.Vehicle, slot: usize, dt: f32) bool {
        if (!car.smash.on() and !car.smash.spent()) {
            racer.smashed = false;

            return false;
        }

        racer.reset_cooldown = @max(0, racer.reset_cooldown - dt);
        racer.lock = @max(0, racer.lock - dt);
        racer.pinned = 0;
        racer.astray = 0;
        racer.airborne = 0;

        const racing_now = racer.finish_place == 0;

        if (racing_now) {
            racer.current_lap += dt;
            racer.total += dt;
        }

        if (car.smash.on()) {
            if (!racer.smashed) {
                racer.smashed = true;
                racer.out = 0;
                s.crash(slot);
            }

            if (racing_now) racer.out = car.smash.left + dt;

            _ = track(racer, car);

            return true;
        }

        racer.smashed = false;
        racer.out = 0;
        rejoin(racer, car, slot);

        if (slot == player_slot) {
            s.reset_notice = true;
            s.fade = @max(s.fade, rejoin_fade);
        }

        if (racing_now) s.updateProgress(racer, car, slot, dt);

        return true;
    }

    fn putBack(s: *State, racer: *Racer, car: *vehicle.Vehicle, slot: usize, pr: route.Projection) void {
        const t = &route.track;
        const keep_pos = racer.reset_pos;
        const keep_yaw = racer.reset_yaw;

        racer.reset_pos = t.point(pr.distance, 0);
        racer.reset_yaw = t.yawAt(pr.index);
        racer.hint = pr.index;
        resetCar(racer, car, slot);
        racer.reset_pos = keep_pos;
        racer.reset_yaw = keep_yaw;
        racer.astray = 0;
        racer.airborne = 0;

        if (slot == player_slot) {
            s.reset_notice = true;
            s.fade = escape_fade;
        }
    }

    pub fn takeResetNotice(s: *State) bool {
        const noticed = s.reset_notice;

        s.reset_notice = false;

        return noticed;
    }

    pub fn position(s: *const State, slot: usize) u8 {
        const racer = s.racers[slot];
        var place: u8 = 1;

        if (racer.finish_place > 0) return racer.finish_place;

        for (s.racers, 0..) |other, i| {
            if (i == slot) continue;
            if (other.finish_place > 0 or other.progress > racer.progress or (other.progress == racer.progress and i < slot)) place += 1;
        }

        return place;
    }

    pub fn currentLap(s: *const State, slot: usize) u8 {
        return @min(s.config.laps, s.racers[slot].lap + 1);
    }

    pub fn lapsDown(s: *const State, slot: usize, other: usize) u8 {
        if (!s.racing(slot) or s.racers[other].finish_place > 0) return 0;

        return nearbyLapsDown(s.racers[slot].progress, s.racers[other].progress);
    }

    pub fn previewResults(s: *State) void {
        const length = route.track.length;

        s.phase = .results;
        s.countdown = 0;
        s.go_timer = 0;
        s.finish_order = 4;

        for (&s.racers, 0..) |*racer, i| {
            racer.lap = s.config.laps;
            racer.current_lap = 0;
            racer.best_lap = 36.8 + @as(f32, @floatFromInt(i)) * 0.17;

            if (i < 3) {
                racer.finish_place = @intCast(i + 1);
                racer.finish_time = 111.2 + @as(f32, @floatFromInt(i)) * 0.9;
                racer.total = racer.finish_time;
                racer.last_lap = racer.best_lap + 0.4;
            } else {
                racer.lap = s.config.laps - 1;
                racer.progress = length * (@as(f32, @floatFromInt(s.config.laps)) - 0.38 - @as(f32, @floatFromInt(i)) * 0.02);
            }
        }

        const player = &s.racers[player_slot];

        player.lap = s.config.laps;
        player.progress = length * @as(f32, @floatFromInt(s.config.laps));
        player.current_lap = 0;
        player.last_lap = 38.1;
        player.best_lap = 37.8;
        player.total = 114.4;
        player.finish_time = 114.4;
        player.finish_place = 4;
    }

    pub fn step(s: *State, vehicles: []vehicle.Vehicle, dt: f32) void {
        if (s.phase == .countdown) {
            s.countdown -= dt;

            if (s.countdown <= 0) {
                s.phase = .running;
                s.countdown = 0;
                s.go_timer = 1;
            }

            return;
        }

        s.go_timer = @max(0, s.go_timer - dt);
        s.fade = @max(0, s.fade - dt);
        s.clock += dt;

        const n = @min(racer_count, vehicles.len);

        for (s.racers[0..n], vehicles[0..n], 0..) |*racer, *car, slot| {
            if (s.ignored[slot]) continue;

            if (!s.external[slot] and s.smashing(racer, car, slot, dt)) continue;

            if (!s.external[slot]) {
                bringHome(car, dt);
                s.fence(racer, car, slot);
            }

            racer.reset_cooldown = @max(0, racer.reset_cooldown - dt);
            racer.lock = @max(0, racer.lock - dt);

            if (racer.finish_place > 0) {
                _ = track(racer, car);

                continue;
            }

            racer.current_lap += dt;
            racer.total += dt;

            if (s.external[slot]) {
                s.updateProgress(racer, car, slot, dt);

                continue;
            }

            if (racer.out > 0) {
                racer.out -= dt;

                if (racer.out <= 0) {
                    racer.out = 0;
                    resetCar(racer, car, slot);

                    if (slot == player_slot) s.reset_notice = true;
                }

                continue;
            }

            const pinned = (@abs(car.speed) < 1 and terrain.rail(car.pos.x, car.pos.z) < 1.5 + car.spec().length * 0.5) or (terrain.rail(car.pos.x, car.pos.z) < -0.5 and terrain.roadDistance(car.pos.x, car.pos.z) > 9);

            racer.pinned = if (pinned) racer.pinned + dt else 0;

            if (racer.pinned > 3 and racer.reset_cooldown <= 0) {
                racer.pinned = 0;
                s.reset_requested[slot] = true;
            }

            racer.airborne = if (car.grounded) 0 else racer.airborne + dt;
            racer.astray = if (astray(racer, car)) racer.astray + dt else 0;

            if (racer.astray > astray_time or drowned(car)) {
                racer.astray = 0;
                racer.airborne = 0;
                rescue(racer, car, slot);

                if (slot == player_slot) s.reset_notice = true;

                s.updateProgress(racer, car, slot, dt);

                continue;
            }

            if (s.reset_requested[slot]) {
                resetCar(racer, car, slot);

                if (slot == player_slot) s.reset_notice = true;
            }

            s.updateProgress(racer, car, slot, dt);
        }

        s.reset_requested = @splat(false);
    }

    fn updateProgress(s: *State, racer: *Racer, car: *vehicle.Vehicle, slot: usize, dt: f32) void {
        const t = &route.track;
        const next = racer.next_gate;
        const g = t.gates[next];
        const base: f32 = if (next == 0) 0 else t.gates[next - 1].distance;
        const sample = track(racer, car);
        var d = racer.route_distance;

        if (d < base - t.length / 2) d += t.length;
        if (d > g.distance + t.length / 2) d -= t.length;

        racer.progress = @as(f32, @floatFromInt(racer.lap)) * t.length + std.math.clamp(d, base - 60, g.distance);

        const travel = car.pos.sub(car.prev);
        const along = if (dt > 0) travel.dot(sample.tangent) / dt else 0;

        if (@abs(car.speed) > 2 and along < -1.5) {
            racer.wrong_time += dt;
        } else {
            racer.wrong_time = @max(0, racer.wrong_time - dt * 3);
        }

        racer.wrong_way = racer.wrong_time > 1.25;

        if (!crossed(car.prev, car.pos, g)) return;

        racer.reset_pos = g.pos;
        racer.reset_yaw = std.math.atan2(g.tangent.x, g.tangent.z);

        if (next + 1 < t.gate_count) {
            racer.next_gate += 1;
            racer.progress = @as(f32, @floatFromInt(racer.lap)) * t.length + g.distance;

            return;
        }

        racer.lap += 1;
        racer.last_lap = racer.current_lap;
        racer.current_lap = 0;

        if (racer.best_lap == 0 or racer.last_lap < racer.best_lap) racer.best_lap = racer.last_lap;

        racer.next_gate = 0;
        racer.progress = @as(f32, @floatFromInt(racer.lap)) * t.length;

        if (racer.lap < s.config.laps or s.online) return;

        s.finish_order += 1;
        racer.finish_place = s.finish_order;
        racer.finish_time = racer.total;
        racer.progress = @as(f32, @floatFromInt(s.config.laps)) * t.length + @as(f32, @floatFromInt(racer_count - racer.finish_place));

        if (slot == player_slot and !s.referee) s.phase = .results;
    }
};

pub fn nearbyLapsDown(progress: f32, other_progress: f32) u8 {
    const gap = (progress - other_progress) / route.track.length;
    const laps = @round(gap);

    return if (laps >= 1 and laps <= 255 and @abs(gap - laps) <= 0.1) @intFromFloat(laps) else 0;
}

fn track(racer: *Racer, car: *const vehicle.Vehicle) *const route.Sample {
    const t = &route.track;
    var pr = t.project(car.pos, racer.hint, 6);

    if (pr.gap > 144) pr = t.locate(car.pos);

    racer.hint = pr.index;
    racer.route_distance = pr.distance;
    racer.lateral = pr.lateral;

    return t.at(pr.index);
}

pub const GridPose = struct { pos: Vec3, yaw: f32 };

pub fn gridPose(slot: usize) GridPose {
    const g = route.track.grid[slot];

    return .{ .pos = .{ .x = g.x, .y = terrain.height(g.x, g.z), .z = g.z }, .yaw = g.yaw };
}

pub fn kindCount(class: vehicle.Class) usize {
    var n: usize = 0;

    for (vehicle.specs) |spec| {
        if (spec.open and spec.class == class) n += 1;
    }

    return n;
}

pub fn kindOf(class: vehicle.Class, index: usize) u8 {
    var seen: usize = 0;
    const wrap = index % @max(1, kindCount(class));

    for (vehicle.specs, 0..) |spec, i| {
        if (!spec.open or spec.class != class) continue;
        if (seen == wrap) return @intCast(i);

        seen += 1;
    }

    return 0;
}

fn gridStride(class: vehicle.Class) usize {
    const n = kindCount(class);
    var stride: usize = 3;

    while (std.math.gcd(n, stride) != 1) stride += 1;

    return stride;
}

pub fn gridKind(class: vehicle.Class, slot: usize) u8 {
    const step = if (class == .car) comptime gridStride(.car) else comptime gridStride(.bike);

    return kindOf(class, slot * step + 1);
}

pub fn botKind(player_kind: u8, slot: usize) u8 {
    const class = vehicle.specs[player_kind].class;
    const others = @max(1, kindCount(class) - 1);
    var mine: usize = 0;

    for (vehicle.specs[0..player_kind]) |spec| {
        if (spec.open and spec.class == class) mine += 1;
    }

    return kindOf(class, mine + 1 + slot % others);
}

test "bots ride as many different models as the grid allows" {
    for (0..vehicle.count) |player| {
        if (!vehicle.specs[player].open) continue;

        const class = vehicle.specs[player].class;
        var seen: [vehicle.count]bool = @splat(false);
        var distinct: usize = 0;

        for (0..racer_count) |slot| {
            if (slot == player_slot) continue;

            const kind = botKind(@intCast(player), slot);

            try std.testing.expect(kind != player and vehicle.specs[kind].class == class);

            if (!seen[kind]) distinct += 1;

            seen[kind] = true;
        }

        try std.testing.expectEqual(@min(racer_count - 1, kindCount(class) - 1), distinct);
    }
}

pub fn carKind(index: usize) u8 {
    var seen: usize = 0;

    for (vehicle.specs, 0..) |spec, i| {
        if (!spec.open or spec.class != .car) continue;
        if (seen == index) return @intCast(i);

        seen += 1;
    }

    return 0;
}

fn crossed(prev: Vec3, now: Vec3, g: route.Gate) bool {
    const a = prev.sub(g.pos).dot(g.tangent);
    const b = now.sub(g.pos).dot(g.tangent);

    if (a >= 0 or b < 0 or b <= a) return false;

    const at = prev.lerp(now, -a / (b - a));
    const right = g.tangent.cross(math.up);

    return @abs(at.sub(g.pos).dot(right)) <= g.half_width;
}

fn drowned(car: *const vehicle.Vehicle) bool {
    const surface = terrain.waterSurface(car.pos.x, car.pos.z) orelse return false;

    return car.pos.y < surface - drown_depth;
}

fn astray(racer: *Racer, car: *const vehicle.Vehicle) bool {
    if (car.righting > 0) return false;

    if (car.pos.y < terrain.height(car.pos.x, car.pos.z) - sunk_depth) return true;

    if (racer.airborne > flight_limit) return true;

    const landed = car.grounded and car.rush.air == .none;

    if (landed and car.over) return true;

    const margin: f32 = if (landed) astray_margin else flown_margin;
    const t = &route.track;
    const near = t.at(racer.hint);

    if (@max(-racer.lateral - near.left, racer.lateral - near.width_right) <= margin) return false;

    const p = t.locate(car.pos);
    const o = t.at(p.index);

    return @max(-p.lateral - o.left, p.lateral - o.width_right) > margin;
}

fn bringHome(car: *vehicle.Vehicle, dt: f32) void {
    const t = &route.track;
    const time = car.rush.air_left;

    if (t.count == 0 or car.grounded or car.rush.air == .none or time < 0.05) return;

    const flat = car.forward().scale(car.speed).add(car.right().scale(car.side));
    const now = t.project(car.pos, car.rush.hint, 24);
    const window = @as(usize, @intFromFloat(flat.flatLength() * time / t.spacing)) + 8;
    const landing = t.project(car.pos.add(flat.scale(time)), now.index, window);
    const sample = t.at(landing.index);
    const low = @min(-sample.left + home_inset, 0);
    const high = @max(sample.width_right - home_inset, 0);

    if (landing.lateral >= low and landing.lateral <= high) return;

    const to = t.point(landing.distance, std.math.clamp(landing.lateral, low, high)).sub(car.pos);
    const want = std.math.atan2(to.x, to.z);
    const off = std.math.atan2(@sin(want - car.yaw), @cos(want - car.yaw));

    if (@abs(off) > 0.9) return;

    const turn = std.math.clamp(off * 8, -home_turn, home_turn) * dt;

    car.yaw += turn;
    car.rush.heading += turn;
}

fn rejoin(racer: *Racer, car: *vehicle.Vehicle, slot: usize) void {
    var d = racer.route_distance - rejoin_back;

    for (ramps.active()) |ramp| {
        if (d > ramp.distance - 14 and d < ramp.distance + ramp.length + 4) d = ramp.distance - 14;
    }

    racer.route_distance = d;
    rescue(racer, car, slot);
    car.speed = rejoin_speed;
    racer.lock = 0.1;
}

fn rescue(racer: *Racer, car: *vehicle.Vehicle, slot: usize) void {
    const t = &route.track;
    const next = racer.next_gate;
    const base: f32 = if (next == 0) 0 else t.gates[next - 1].distance;
    const end = t.gates[next].distance;
    var d = racer.route_distance;

    if (d < base - t.length / 2) d += t.length;
    if (d > end + t.length / 2) d -= t.length;

    d = std.math.clamp(d, base + 1, @max(base + 1, end - 2));

    const i = t.indexAt(d);
    const keep_pos = racer.reset_pos;
    const keep_yaw = racer.reset_yaw;

    racer.reset_pos = t.point(d, 0);
    racer.reset_yaw = t.yawAt(i);
    racer.hint = @intCast(i);
    resetCar(racer, car, slot);
    racer.reset_pos = keep_pos;
    racer.reset_yaw = keep_yaw;
}

fn resetCar(racer: *Racer, car: *vehicle.Vehicle, slot: usize) void {
    const occupied = car.occupied;
    const tangent = math.flatDir(racer.reset_yaw);
    const right = tangent.cross(math.up);
    const offset: f32 = (@as(f32, @floatFromInt(slot % 3)) - 1) * 3;
    var pos = racer.reset_pos.add(right.scale(offset));

    pos.y = terrain.height(pos.x, pos.z);
    const crash_serial = car.smash.serial;
    car.* = vehicle.spawn(car.kind, pos, racer.reset_yaw);
    car.smash.serial = crash_serial;
    car.occupied = occupied;
    car.racing = true;
    vehicle.settle(car, world.pieces);
    car.speed = respawn_speed;
    racer.reset_cooldown = 2;
    racer.lock = 0.25;
    racer.wrong_time = 0;
    racer.wrong_way = false;
    racer.resets += 1;
}

fn testCars(cars: *[racer_count]vehicle.Vehicle) void {
    for (cars, 0..) |*car, i| car.* = vehicle.spawn(0, gridPose(i).pos, gridPose(i).yaw);
}

fn cross(state: *State, cars: []vehicle.Vehicle, g: route.Gate, sign: f32) void {
    const car = &cars[player_slot];

    car.prev = g.pos.sub(g.tangent.scale(sign));
    car.pos = g.pos.add(g.tangent.scale(sign));
    state.step(cars, 1.0 / 60.0);
}

test "ordered gates reject shortcuts and reverse crossings" {
    terrain.current = .courtyard;

    var state = State.init(.{ .laps = 1 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;
    cross(&state, &cars, state.gate(1), 1);

    try std.testing.expectEqual(@as(u8, 0), state.racers[player_slot].next_gate);

    cross(&state, &cars, state.gate(0), -1);

    try std.testing.expectEqual(@as(u8, 0), state.racers[player_slot].next_gate);

    cross(&state, &cars, state.gate(0), 1);

    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].next_gate);

    cross(&state, &cars, state.gate(0), 1);

    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].next_gate);
}

test "manual reset keeps the last valid gate" {
    terrain.current = .courtyard;

    var state = State.init(.{ .laps = 2 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;

    const g = state.gate(0);

    cross(&state, &cars, g, 1);
    state.requestReset();
    state.step(&cars, 1.0 / 60.0);

    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].next_gate);
    try std.testing.expect(cars[player_slot].pos.sub(g.pos).flatLength() < 3.5);
    try std.testing.expect(state.takeResetNotice());
}

test "sustained reverse travel raises wrong way" {
    terrain.current = .courtyard;

    var state = State.init(.{ .laps = 2 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;

    const car = &cars[player_slot];
    const back = math.flatDir(car.yaw).scale(-0.2);

    car.speed = -5;

    for (0..90) |_| {
        car.prev = car.pos;
        car.pos = car.pos.add(back);
        state.step(&cars, 1.0 / 60.0);
    }

    try std.testing.expect(state.racers[player_slot].wrong_way);
}

test "all gates complete a lap and finish the player" {
    terrain.current = .courtyard;

    var state = State.init(.{ .laps = 1 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;

    for (0..state.gateCount()) |i| cross(&state, &cars, state.gate(i), 1);

    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].lap);
    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].finish_place);
    try std.testing.expectEqual(Phase.results, state.phase);
    try std.testing.expect(state.racers[player_slot].best_lap > 0);
    try std.testing.expectEqual(@as(u8, 1), state.position(player_slot));
}

test "a crash respawns at the last gate after the respawn time" {
    terrain.current = .courtyard;

    var state = State.init(.{ .laps = 2 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;

    const g = state.gate(0);

    cross(&state, &cars, g, 1);
    state.crash(player_slot);

    try std.testing.expect(!state.canDrive(player_slot));

    var t: f32 = 0;

    while (t < respawn_time + 0.1) : (t += 1.0 / 60.0) state.step(&cars, 1.0 / 60.0);

    try std.testing.expect(!state.crashed(player_slot));
    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].next_gate);
    try std.testing.expect(cars[player_slot].pos.sub(g.pos).flatLength() < 3.5);
}

test "grid starts behind the line with the player last" {
    terrain.current = .courtyard;

    const state = State.init(.{});

    try std.testing.expectEqual(@as(u8, 11), state.position(player_slot));
    try std.testing.expectEqual(@as(u8, 1), state.position(0));
}

test "a lapped car ahead on the road does not lead the race" {
    terrain.current = .courtyard;

    var state = State.init(.{});
    state.phase = .running;

    const length = route.track.length;
    state.racers[player_slot].progress = 2 * length + 12;
    state.racers[0].progress = length + 18;

    try std.testing.expectEqual(@as(u8, 1), state.position(player_slot));
    try std.testing.expectEqual(@as(u8, 1), state.lapsDown(player_slot, 0));

    state.racers[0].progress = 2 * length + 18;

    try std.testing.expectEqual(@as(u8, 2), state.position(player_slot));
    try std.testing.expectEqual(@as(u8, 0), state.lapsDown(player_slot, 0));

    state.racers[player_slot].progress = 2 * length + 3;
    state.racers[0].progress = 2 * length - 3;

    try std.testing.expectEqual(@as(u8, 1), state.position(player_slot));
    try std.testing.expectEqual(@as(u8, 0), state.lapsDown(player_slot, 0));
}

test {
    _ = route;
    _ = @import("racebot.zig");
    _ = @import("bends.zig");
    _ = @import("rush.zig");
    _ = @import("ramps.zig");
    _ = @import("raceroom.zig");
}

test "a car that drives around the end of a barrier is not a wall escape" {
    const before = terrain.current;

    defer {
        terrain.current = before;
        route.load(route.current());
    }

    terrain.current = .desert_race;
    route.load(route.current());

    const t = &route.track;
    var open: usize = 0;

    while (open + 1 < t.count and !(t.samples[open].reach_left == 0 and t.samples[open + 1].reach_left > 0)) open += 1;

    try std.testing.expect(open + 1 < t.count);

    var s: State = .{};
    var car = vehicle.spawn(0, t.samples[open].pos, 0);
    const beyond = -(t.samples[open + 1].reach_left + 4);

    for (0..3) |k| {
        const at = t.samples[open + k];

        car.pos = at.pos.add(at.right.scale(beyond));
        s.fence(&s.racers[0], &car, 0);
    }

    try std.testing.expectEqual(@as(u16, 0), s.escapes);

    const walled = t.samples[open + 2];

    car.pos = walled.pos.add(walled.right.scale(-2));
    s.fence(&s.racers[0], &car, 0);
    car.pos = walled.pos.add(walled.right.scale(beyond));
    s.fence(&s.racers[0], &car, 0);

    try std.testing.expectEqual(@as(u16, 1), s.escapes);
}

test "a car stranded off the track is put back on it facing forward" {
    terrain.current = .courtyard;

    var state = State.init(.{ .laps = 2 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;

    const g = state.gate(0);

    cross(&state, &cars, g, 1);

    const car = &cars[player_slot];
    const right = g.tangent.cross(math.up);

    car.pos = g.pos.add(g.tangent.scale(6)).add(right.scale(g.half_width + 20));
    car.prev = car.pos;
    car.grounded = true;
    car.racing = true;

    var t: f32 = 0;

    while (t < astray_time * 0.8) : (t += 1.0 / 60.0) {
        car.prev = car.pos;
        state.step(&cars, 1.0 / 60.0);
    }

    try std.testing.expect(car.pos.sub(g.pos).flatLength() > g.half_width);

    while (t < astray_time + 0.2) : (t += 1.0 / 60.0) {
        car.prev = car.pos;
        state.step(&cars, 1.0 / 60.0);
    }

    const at = route.track.locate(car.pos);
    const yaw = route.track.yawAt(at.index);

    try std.testing.expect(@abs(at.lateral) < 4);
    try std.testing.expect(at.distance > g.distance and at.distance < state.gate(1).distance);
    try std.testing.expect(@abs(std.math.atan2(@sin(car.yaw - yaw), @cos(car.yaw - yaw))) < 0.3);
    try std.testing.expectEqual(@as(u8, 1), state.racers[player_slot].next_gate);
    try std.testing.expect(state.takeResetNotice());
}

fn raceMap(m: terrain.Map) void {
    terrain.current = m;
    terrain.configure();
    world.build(std.heap.page_allocator);
    route.load(route.current());
    ramps.load(m);
    solids.load();
}

fn aimed(distance: f32, side: f32, angle: f32, speed: f32) vehicle.Vehicle {
    const t = &route.track;
    var pos = t.point(distance, 0);

    pos.y = terrain.height(pos.x, pos.z);

    var car = vehicle.spawn(0, pos, t.yawAt(t.indexAt(distance)) - angle * side);

    car.racing = true;
    car.occupied = true;
    vehicle.settle(&car, world.pieces);
    car.speed = speed;

    return car;
}

test "a head-on hit wrecks the car within one step" {
    raceMap(.forest_race);

    var car = aimed(700, 1, 1.4, 60);
    var before = car.speed;

    for (0..120) |_| {
        before = @abs(car.speed);
        vehicle.step(&car, .{ .throttle = 1 }, world.pieces, 1.0 / 60.0);

        if (before - @sqrt(car.speed * car.speed + car.side * car.side) > 8) break;
    }

    try std.testing.expect(car.smash.on());
    try std.testing.expect(car.smash.age == 0);
    try std.testing.expect(car.smash.vel.flatLength() < before * 0.5);
}

test "a car never stops dead without a wreck" {
    raceMap(.desert_race);

    for ([_][3]f32{ .{ 775, 1, 0.79 }, .{ 863, 1, 0.79 }, .{ 775, 1, 1.1 }, .{ 775, -1, 0.45 } }) |run| {
        var car = aimed(run[0], run[1], run[2], 20);

        for (0..200) |_| {
            const before = @sqrt(car.speed * car.speed + car.side * car.side);

            vehicle.step(&car, .{ .throttle = 1 }, world.pieces, 1.0 / 60.0);

            if (car.smash.on()) break;

            const after = @sqrt(car.speed * car.speed + car.side * car.side);

            try std.testing.expect(before < 15 or after > before * 0.4);
        }
    }
}

test "the race wall wrecks a car that hits it hard and only bends a soft hit" {
    raceMap(.forest_race);

    const sample = route.track.samples[40];

    for ([_]f32{ 40, 8 }) |pace| {
        var s: State = .{};
        var car = vehicle.spawn(0, sample.pos.add(sample.right.scale(sample.wall_right - 0.5)), route.track.yawAt(40));

        car.racing = true;
        car.occupied = true;
        car.pos.y = terrain.height(car.pos.x, car.pos.z);

        const heading = sample.right;

        car.yaw = std.math.atan2(heading.x, heading.z);
        car.speed = pace;
        s.racers[0].hint = 40;
        s.fence(&s.racers[0], &car, 0);

        try std.testing.expectEqual(pace > 26, car.smash.on());
        if (!car.smash.on()) try std.testing.expect(@abs(car.speed) < 1);
    }
}

test "a glancing hit scrapes along the rail without a wreck" {
    raceMap(.forest_race);

    var car = aimed(700, 1, 0.12, 60);
    var touched = false;

    for (0..180) |_| {
        vehicle.step(&car, .{ .throttle = 1 }, world.pieces, 1.0 / 60.0);

        if (terrain.rail(car.pos.x, car.pos.z) < car.spec().width) touched = true;

        try std.testing.expect(!car.smash.on());
    }

    try std.testing.expect(touched);
    try std.testing.expect(car.speed > 25);
}

test "no car ends a step inside a rock, trunk or rail at top speed" {
    for ([_]terrain.Map{ .desert_race, .forest_race }) |m| {
        raceMap(m);

        var distance: f32 = 5;

        while (distance < route.track.length) : (distance += 70) {
            for ([_]f32{ -1, 1 }) |side| {
                for ([_]f32{ 0.4, 1.2 }) |angle| {
                    var car = aimed(distance, side, angle, 68);

                    for (0..150) |_| {
                        vehicle.step(&car, .{ .throttle = 1 }, world.pieces, 1.0 / 60.0);

                        const at = if (car.smash.on()) car.smash.at.sub(.{ .y = 0.7 }) else car.pos;
                        const rail = terrain.rail(at.x, at.z);

                        try std.testing.expectEqual(@as(u32, 0), solids.overlap(at, 0.2, 1.1));
                        try std.testing.expect(rail > -0.3 or rail < -60 or car.over or at.y > terrain.height(at.x, at.z) + 0.8);
                    }
                }
            }
        }
    }
}

const Barrier = struct { distance: f32, side: f32 };

fn barrierOf(m: terrain.Map) Barrier {
    return if (m == .desert_race) .{ .distance = 200, .side = -1 } else .{ .distance = 700, .side = 1 };
}

fn leaping(kind: u8, spot: Barrier, inset: f32, lift: f32, out: f32, vy: f32) vehicle.Vehicle {
    const t = &route.track;
    const i = t.indexAt(spot.distance);
    const s = t.at(i);
    const line = if (spot.side < 0) s.line_left else s.line_right;
    const crest = if (spot.side < 0) s.crest_left else s.crest_right;
    var pos = t.point(spot.distance, spot.side * (line - inset));

    pos.y = crest + lift;

    var car = vehicle.spawn(kind, pos, t.yawAt(i));

    car.racing = true;
    car.occupied = true;
    car.grounded = false;
    car.speed = 40;
    car.side = out * spot.side;
    car.vy = vy;

    return car;
}

test "a vehicle above a rail flies over it and one below its top wrecks" {
    for ([_]terrain.Map{ .desert_race, .forest_race }) |m| {
        raceMap(m);

        const spot = barrierOf(m);

        for ([_]u8{ 0, 5, 11, 12 }) |kind| {
            var high = leaping(kind, spot, 4, 0.7, 30, 3);
            var passed = false;

            for (0..20) |_| {
                vehicle.step(&high, .{}, world.pieces, 1.0 / 60.0);

                try std.testing.expect(!high.smash.on());

                if (route.railBeside(&route.track, high.pos)) |rail| passed = passed or rail.past > 1;
                if (passed) break;
            }

            try std.testing.expect(passed);

            var low = leaping(kind, spot, 4, -0.4, 30, 0);

            low.speed = 20;

            for (0..20) |_| {
                vehicle.step(&low, .{}, world.pieces, 1.0 / 60.0);

                if (low.smash.on()) break;
            }

            try std.testing.expect(low.smash.on());
        }
    }
}

test "a vehicle that lands on a rail wrecks or slides off and never sticks" {
    for ([_]terrain.Map{ .desert_race, .forest_race }) |m| {
        raceMap(m);

        const spot = barrierOf(m);

        for ([_]u8{ 0, 5, 11, 12 }) |kind| {
            for ([_]f32{ -0.8, -0.3, 0, 0.3, 0.8 }) |inset| {
                for ([_]f32{ 0, 12 }) |pace| {
                    var car = leaping(kind, spot, inset, 0.3, 0, -4);

                    car.speed = pace;

                    for (0..90) |_| {
                        vehicle.step(&car, .{}, world.pieces, 1.0 / 60.0);

                        if (car.smash.on()) break;
                    }

                    if (car.smash.on()) continue;

                    const rail = route.railBeside(&route.track, car.pos) orelse continue;
                    const box = car.spec();
                    const half = @abs(car.forward().dot(rail.out)) * box.length * 0.5 + @abs(car.right().dot(rail.out)) * box.width * 0.5;

                    try std.testing.expect(rail.past + half < 0.5 or rail.past - half > -0.5);
                }
            }
        }
    }
}

test "a car that jumped a rail is put back on the road after a second on the ground" {
    for ([_]terrain.Map{ .desert_race, .forest_race }) |m| {
        raceMap(m);

        const spot = barrierOf(m);
        var state = State.init(.{ .laps = 2 });
        var cars: [racer_count]vehicle.Vehicle = undefined;

        testCars(&cars);

        state.phase = .running;
        cars[0] = leaping(0, spot, 2, 0.9, 16, 3);
        cars[0].speed = 0;
        state.racers[0].hint = @intCast(route.track.indexAt(spot.distance));

        for (0..360) |_| {
            vehicle.step(&cars[0], .{}, world.pieces, 1.0 / 60.0);
            state.step(&cars, 1.0 / 60.0);

            if (state.racers[0].resets > 0) break;
        }

        try std.testing.expect(state.racers[0].resets > 0 or cars[0].smash.on());
        try std.testing.expect(cars[0].smash.on() or !cars[0].over);
        try std.testing.expect(cars[0].smash.on() or terrain.roadDistance(cars[0].pos.x, cars[0].pos.z) < terrain.road_half);
    }
}

test "a car that goes into the river is put back at once" {
    raceMap(.forest_race);

    const t = &route.track;
    var spot: ?Vec3 = null;
    var distance: f32 = 0;

    while (distance < t.length and spot == null) : (distance += 4) {
        for ([_]f32{ -24, -18, 18, 24 }) |lateral| {
            const p = t.point(distance, lateral);
            const surface = terrain.waterSurface(p.x, p.z) orelse continue;

            if (terrain.height(p.x, p.z) < surface - 2) spot = .{ .x = p.x, .y = surface - 1, .z = p.z };
        }
    }

    var state = State.init(.{ .laps = 2 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);

    state.phase = .running;
    cars[0].pos = spot orelse return error.NoRiver;
    cars[0].grounded = false;
    state.step(&cars, 1.0 / 60.0);

    try std.testing.expectEqual(@as(u32, 1), state.racers[0].resets);
    try std.testing.expect(terrain.roadDistance(cars[0].pos.x, cars[0].pos.z) < terrain.road_half);
}

test "every ramp jump lands on the road before the put back can cut it short" {
    for ([_]terrain.Map{ .desert_race, .forest_race }) |m| {
        raceMap(m);
        ramps.load(m);

        for (ramps.active()) |ramp| {
            for ([_]u8{ 0, 5, 11, 12 }) |kind| {
                for ([_]f32{ 40, 55, 68, 80 }) |pace| {
                    for ([_]bool{ false, true }) |boost| {
                        var state = State.init(.{ .laps = 2 });
                        var cars: [racer_count]vehicle.Vehicle = undefined;

                        testCars(&cars);

                        cars[0] = vehicle.spawn(kind, ramp.point(-14, 0), std.math.atan2(ramp.fwd.x, ramp.fwd.z));
                        cars[0].racing = true;
                        cars[0].occupied = true;
                        cars[0].speed = pace;
                        cars[0].nitro = 1;
                        state.phase = .running;
                        state.racers[0].hint = @intCast(route.track.indexAt(ramp.distance - 14));

                        for (0..300) |k| {
                            vehicle.step(&cars[0], .{ .throttle = 1, .boost = boost and k % 16 == 0 }, world.pieces, 1.0 / 60.0);
                            state.step(&cars, 1.0 / 60.0);

                            try std.testing.expectEqual(@as(u32, 0), state.racers[0].resets);

                            if (cars[0].rush.lands > 0) break;
                        }

                        try std.testing.expect(cars[0].rush.lands > 0);
                        try std.testing.expect(terrain.roadDistance(cars[0].pos.x, cars[0].pos.z) < terrain.road_half + 1.55);
                    }
                }
            }
        }
    }
}

test "a wrecked car is back on the road and moving within three seconds" {
    raceMap(.desert_race);

    var state = State.init(.{ .laps = 2 });
    var cars: [racer_count]vehicle.Vehicle = undefined;

    testCars(&cars);
    state.phase = .running;

    const car = &cars[player_slot];

    car.* = aimed(700, -1, 0.8, 65);
    state.racers[player_slot].hint = @intCast(route.track.indexAt(700));

    var since: f32 = -1;

    for (0..400) |_| {
        const was = car.smash.on();

        vehicle.step(car, .{ .throttle = 1 }, world.pieces, 1.0 / 60.0);
        state.step(&cars, 1.0 / 60.0);

        if (car.smash.on() and !was and since < 0) since = 0;

        if (since < 0) continue;

        since += 1.0 / 60.0;

        if (state.takeResetNotice()) break;
    }

    const at = route.track.locate(car.pos);
    const road = route.track.at(at.index);

    try std.testing.expect(since > 1.5 and since < 3);
    try std.testing.expect(at.lateral > -road.left and at.lateral < road.width_right);
    try std.testing.expect(car.speed > 15);
    try std.testing.expect(!car.smash.on());
    try std.testing.expectEqual(@as(u16, 1), state.racers[player_slot].crashes);
    try std.testing.expectEqual(@as(u8, 1), car.smash.serial);

    vehicle.wreckFrom(car, car.yaw + std.math.pi, 60);
    try std.testing.expect(car.smash.on());
    try std.testing.expectEqual(@as(u8, 2), car.smash.serial);
}

test "closed vehicle slots are never handed to a racer" {
    for ([_]vehicle.Class{ .car, .bike }) |class| {
        for (0..vehicle.count * 2) |i| try std.testing.expect(vehicle.specs[kindOf(class, i)].open);
    }

    for (0..car_count) |i| try std.testing.expect(vehicle.specs[carKind(i)].open);

    for (vehicle.specs, 0..) |spec, kind| {
        if (!spec.open) continue;

        for (0..racer_count) |slot| try std.testing.expect(vehicle.specs[botKind(@intCast(kind), slot)].open);
    }
}
