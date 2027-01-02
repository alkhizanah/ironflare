// Ironflare movement V8.6, adapted from crocodilette/godot-movement-for-ironflare
// (prototype_player_fps_v8_6.gd). All timers use physics time.
const std = @import("std");
const math = @import("math.zig");
const grid = @import("grid.zig");
const terrain = @import("terrain.zig");
const move = @import("movement.zig");
const Piece = @import("map.zig").Piece;
const Vec = math.Vec3;
const Player = move.Player;
const Input = move.Input;
const dt = move.dt;
const speed = 7.0;
pub const sprint_speed = 8.8;
const slide_gain = 1.7;
const limit = speed + slide_gain;
const jump_speed = 5.3;
const pull_duration = 0.32;
const window = 0.4;
const lurch_impulse = 2.65;
const air_cap = 0.85;
const air_gain = 12 * speed;
const air_turn = 0.7;
const air_turn_rate = 170 * rad;
const cling_time = 1.2;
const climb_gain = 9.0;
const climb_top = 3.8;
const slip_gain = 10.0;
const wall_rest = 0.32;
const wall_lock = 0.14;
const bounce_out = 6.5;
const green_half = 0.5;
const green_low = 7.0;
const green_high = 5.0;
const mini_bounce = 2.5;
const high_bounce = 3.0;
const effort_out = 1.65;
const effort_up = 1.25;
const rad = std.math.pi / 180.0;

pub const Mode = enum { ground, air, slide, climb, hang, mantle };

const Face = struct { point: Vec = .{}, normal: Vec = .{} };

pub const State = struct {
    mode: Mode = .ground,
    elapsed: f32 = 0,
    cling: f32 = 0,
    flight: f32 = 0,
    recovery: f32 = 1,
    lock: f32 = 0,
    bounce_allowed: bool = false,
    rest: f32 = 0,
    jump_age: f32 = 1,
    crouch_age: f32 = 1,
    crouched: bool = false,
    auto_block: bool = false,
    boost_used: bool = false,
    queued: bool = false,
    tucked: bool = false,
    effort: bool = false,
    takeoff: f32 = 0,
    entry: f32 = 0,
    attach_y: f32 = 0,
    normal: Vec = .{},
    shield: Vec = .{},
    inward: f32 = 0,
    contact: Vec = .{},
    origin: Vec = .{},
    top: Vec = .{},
    lurch: f32 = 0,
    course: Vec = .{},
    held: [2]f32 = @splat(0),
    keys: u8 = 0,
    yaw: ?f32 = null,
    glide: f32 = 0,
    faces: [8]Face = @splat(.{}),
    face_count: u8 = 0,

    pub fn attached(s: State) bool {
        return switch (s.mode) {
            .climb, .hang, .mantle => true,
            else => false,
        };
    }

    pub fn land(s: *State) void {
        if (!s.attached()) return;

        s.mode = .ground;
        s.rest = wall_rest;
        s.effort = false;
    }

    fn set(s: *State, mode: Mode) void {
        if (s.mode != mode) s.elapsed = 0;
        s.mode = mode;
    }

    fn climbed(s: *const State, hit: Wall) bool {
        for (s.faces[0..@min(s.face_count, s.faces.len)]) |f| {
            if (f.normal.dot(hit.normal) > 0.98 and @abs(f.normal.dot(hit.point.sub(f.point))) < 0.1) return true;
        }

        return false;
    }

    fn remember(s: *State, hit: Wall) void {
        s.faces[s.face_count % s.faces.len] = .{ .point = hit.point, .normal = hit.normal };
        s.face_count = if (s.face_count + 1 >= 2 * s.faces.len) s.faces.len else s.face_count + 1;
    }
};

// Polling can run many times per tick. Keep the heading at each press and
// consume the queue only once, even when a frame advances several ticks.
pub const Taps = struct {
    pub const Kind = enum { forward, back, left, right, wheel };
    events: [24]Vec = undefined,
    count: u8 = 0,
    wheel: u8 = 0,
    jump: bool = false,
    jump_after: u8 = 0,
    crouch: bool = false,
    crouch_last: bool = false,
    keys: u8 = 0,

    pub fn press(q: *Taps, kind: Kind, yaw: f32, forward: f32, right: f32) void {
        if (q.count >= q.events.len) return;

        if (kind == .wheel) {
            if (q.wheel == 5) return;

            q.wheel += 1;
        } else q.keys |= @as(u8, 1) << @intCast(@backingInt(kind));

        const dir = switch (kind) {
            .forward, .wheel => heading(yaw, 1 + @min(0, forward), right),
            .back => heading(yaw, @max(0, forward) - 1, right),
            .left => heading(yaw, forward, @max(0, right) - 1),
            .right => heading(yaw, forward, 1 + @min(0, right)),
        };

        if (dir.dot(dir) < 0.01) return;

        q.events[q.count] = dir;
        q.count += 1;
    }

    pub fn leap(q: *Taps) void {
        q.jump = true;
        q.jump_after = q.count;
        q.crouch_last = false;
    }

    pub fn duck(q: *Taps) void {
        q.crouch = true;
        q.crouch_last = true;
    }
};

fn heading(yaw: f32, forward: f32, right: f32) Vec {
    const f = math.flatDir(yaw);

    return f.scale(forward).add(f.cross(math.up).scale(right)).normalize();
}

fn flat(v: Vec) Vec {
    return .{ .x = v.x, .z = v.z };
}

fn horizontal(p: *Player, v: Vec) void {
    p.vel.x = v.x;
    p.vel.z = v.z;
}

fn tangent(v: Vec, n: Vec) Vec {
    return v.sub(n.scale(v.dot(n)));
}

fn accelerate(p: *Player, dir: Vec, cap: f32, amount: f32) void {
    const v = flat(p.vel);
    const room = cap - v.dot(dir);
    if (room <= 0) return;
    const next = v.add(dir.scale(@min(room, amount)));
    const max_speed = @max(limit, cap, v.length());
    horizontal(p, next.scale(@min(1, max_speed / @max(0.0001, next.length()))));
}

fn launch(p: *Player, up: f32) void {
    const s = &p.parkour;

    s.set(.air);
    s.lurch = window;
    s.jump_age = 1;
    p.vel.y = up;
    p.buffer = 0;
    p.coyote = 0;
    p.slide = false;
    p.gripping = false;
}

fn shorten(v: Vec, most: f32) Vec {
    return v.scale(@min(1, most / @max(0.0001, v.length())));
}

fn air(p: *Player, input: Input, dir: Vec, strength: f32, turned: f32, q: *const Taps) void {
    const s = &p.parkour;

    if (s.effort and s.rest <= 0) {
        s.effort = false;
        s.shield = .{};
    }

    var amount: f32 = air_gain * dt;

    if (s.shield.dot(s.shield) > 0) {
        if (s.course.dot(s.shield) < -0.01) {
            amount = @min(amount, s.inward);
            s.inward -= amount;
        } else if (s.lurch <= 0) s.shield = .{};
    }

    if (input.stick) {
        const ceiling = @max(speed, p.vel.flatLength());

        accelerate(p, dir, speed * strength, amount * strength);
        horizontal(p, shorten(flat(p.vel), ceiling));

        return;
    }

    const side = math.flatDir(input.yaw).cross(math.up);

    if (s.course.dot(dir) > 0 and s.course.dot(side) * input.right >= 0) accelerate(p, s.course, air_cap, amount);

    if (q.count == 0 and turned * input.right < 0) {
        const angle = std.math.clamp(turned * air_turn, -air_turn_rate * dt, air_turn_rate * dt);
        const v = flat(p.vel);
        const bent: Vec = .{ .x = v.x * @cos(angle) + v.z * @sin(angle), .z = v.z * @cos(angle) - v.x * @sin(angle) };

        if (bent.sub(v).dot(side) * input.right > 0) horizontal(p, bent);
    }

    redirect(p, q, 0);
}

fn redirect(p: *Player, q: *const Taps, first: u8) void {
    const s = &p.parkour;

    if (s.lurch <= 0 or first >= q.count) return;

    const strength = @min(1, 2 * s.lurch / window);
    var v = flat(p.vel);

    for (q.events[first..q.count]) |dir| v = shorten(v.add(dir.scale(lurch_impulse * strength)), @max(air_cap, v.length()));

    horizontal(p, v);
}

fn ground(p: *Player, input: Input, wish: Vec, landed: bool, jump: bool) void {
    const s = &p.parkour;
    const top = speed * move.backing(input);
    const sprinting = input.sprint and input.forward > 0.3 and !input.aiming;
    const fastest: f32 = if (sprinting) sprint_speed + slide_gain else limit;
    var pace = p.vel.flatLength();
    const threshold: f32 = if (landed) speed * 0.46 else top * 0.90;
    if (landed and p.low and s.contact.dot(s.contact) == 0 and pace < threshold and s.takeoff >= threshold and wish.length() > 0) {
        const carry = @min(s.takeoff, speed) * 0.72;
        if (carry >= threshold) {
            horizontal(p, wish.normalize().scale(carry));
            pace = carry;
        }
    }
    s.takeoff = 0;
    const already = p.slide and p.low and pace > 2.576;
    p.slide = already or (p.low and pace >= threshold);
    if (!already and p.slide and !s.boost_used) {
        s.boost_used = true;
        if (p.slide_wait <= 0 and (landed or s.crouch_age < 0.32)) {
            horizontal(p, flat(p.vel).scale(1 + std.math.clamp(fastest - pace, 0, slide_gain) / pace));
            p.slide_wait = 1.15;
        }
    }
    s.set(if (p.slide) .slide else .ground);
    if (jump) {
        s.lock = wall_lock;
        s.takeoff = p.vel.flatLength();
        launch(p, jump_speed * @sqrt(0.31 + 0.69 * math.clamp01((s.recovery - 0.15) / 0.65)));
        return;
    }
    if (p.slide) {
        const on_slope = 9.8 * p.slope / (1 + p.slope * p.slope);
        horizontal(p, flat(p.vel).scale(@max(0, @exp(-0.68 * dt) - on_slope * dt / pace)));
        accelerate(p, wish, 2, 3 * dt);
        return;
    }
    const base: f32 = if (p.low) 2.6 else if (input.aiming or input.walk) 4.6 else if (sprinting) sprint_speed else speed;
    const target = base * move.backing(input) * @min(1, wish.length());
    horizontal(p, flat(p.vel).scale(@max(0, 1 - @max(2, pace) * 6 * dt / @max(0.001, pace))));
    accelerate(p, wish.normalize(), target, target * 14 * dt);
}

const Wall = struct { point: Vec, normal: Vec };

fn wall(p: *const Player, dir: Vec, pieces: []const Piece) ?Wall {
    // Test the torso, chest and feet against a single local grid query.
    const reach = move.radius + 0.21;
    var near = grid.ray(pieces, p.pos, dir, reach);
    var result: ?Wall = null;
    var best: f32 = reach;
    while (near.next()) |piece| {
        if (piece.shape.bottom() > p.pos.y + move.height) continue;
        for ([_]f32{ 0.32, 0.66, 0.09 }) |fraction| {
            const start = p.pos.add(.{ .y = move.height * fraction });
            const hit = piece.shape.raycast(start, dir, best) orelse continue;
            if (hit.t <= 0 or @abs(hit.normal.y) >= 0.24 or hit.normal.dot(dir) >= 0) continue;
            best = hit.t;
            result = .{ .point = start.add(dir.scale(hit.t)), .normal = flat(hit.normal).normalize() };
            break;
        }
    }
    return result;
}

fn clear(pieces: []const Piece, at: Vec) bool {
    if (@max(@abs(at.x), @abs(at.z)) >= terrain.half - move.radius) return false;
    return terrain.height(at.x, at.z) <= at.y + 0.002 and !move.solidAt(pieces, at);
}

fn ledge(p: *const Player, hit: Wall, pieces: []const Piece) ?Vec {
    var above = hit.point.sub(hit.normal.scale(move.radius + 0.08));
    above.y = p.pos.y + move.height + 0.15;
    const floor = move.raycast(pieces, above, .{ .y = -1 }, move.height + 0.10) orelse return null;
    if (floor.normal.y < 0.707 or floor.t <= 0) return null;
    const dest = above.sub(.{ .y = floor.t - 0.018 });
    if (dest.y + move.height > move.ceilingAbove(pieces, p.pos, move.height)) return null;
    var apex = p.pos;
    apex.y = dest.y;
    // Sample the whole crossing at less than half a body width. An empty
    // destination alone isn't sufficient under overhangs or behind a lip.
    for (1..5) |n| {
        if (!clear(pieces, apex.lerp(dest, @as(f32, @floatFromInt(n)) * 0.25))) return null;
    }

    return dest;
}

fn hang(p: *Player, dest: Vec) void {
    const s = &p.parkour;

    s.top = dest;
    s.origin = p.pos;
    s.set(.hang);
    s.jump_age = 1;
    p.vel = .{};
    p.buffer = 0;
}

fn rest(p: *Player) void {
    p.parkour.rest = wall_rest;
    p.parkour.effort = false;
    p.parkour.queued = false;
    p.gripping = false;
}

fn drop(p: *Player) void {
    rest(p);
    p.parkour.set(.air);
}

fn bounceSpeed(rise: f32) f32 {
    if (rise < -green_half) return mini_bounce;
    if (rise > green_half) return high_bounce;

    return std.math.lerp(green_low, green_high, 0.5 + 0.5 * rise / green_half);
}

fn bounce(p: *Player, q: *const Taps) void {
    const s = &p.parkour;

    rest(p);
    s.takeoff = 0;
    horizontal(p, tangent(flat(p.vel), s.normal).add(s.normal.scale(bounce_out)));
    s.shield = s.normal;
    s.inward = 0;
    p.wall_jumped = true;
    launch(p, bounceSpeed(p.pos.y - s.attach_y));
    redirect(p, q, q.jump_after);
}

fn lastEffort(p: *Player) void {
    const s = &p.parkour;

    rest(p);
    s.takeoff = 0;
    horizontal(p, tangent(flat(p.vel), s.normal).add(s.normal.scale(effort_out)));
    s.effort = true;
    s.shield = s.normal;
    s.inward = 0;
    launch(p, p.vel.y + effort_up);
}

fn wallPace(p: *Player, dir: Vec, pushing: bool) void {
    const s = &p.parkour;
    const side = math.up.cross(s.normal);
    const steer = dir.dot(side);
    const toward = std.math.copysign(@as(f32, 1), steer);
    var lateral = p.vel.dot(side) * @exp(-1.1 * dt);

    if (@abs(steer) > 0.01 and lateral * toward < 3) lateral += std.math.clamp(toward * 3 - lateral, -9 * dt * @abs(steer), 9 * dt * @abs(steer));

    horizontal(p, side.scale(lateral));
    p.vel.y = if (pushing) @min(p.vel.y + climb_gain * dt, climb_top) else @max(p.vel.y - slip_gain * dt, -move.max_fall);
}

fn nearby(p: *const Player, facing: Vec, pieces: []const Piece) ?Wall {
    const s = &p.parkour;
    const dir = flat(p.vel).normalize();
    const look = dir.dot(dir) < 0.01 or dir.dot(facing) > 0.7;

    if (wall(p, if (look) facing else dir, pieces)) |hit| return hit;
    if (!look) if (wall(p, facing, pieces)) |hit| return hit;
    if (s.contact.dot(s.contact) > 0) return wall(p, s.contact.neg(), pieces);

    return null;
}

fn catchWall(p: *Player, input: Input, dir: Vec, facing: Vec, leap: bool, q: *const Taps, pieces: []const Piece) bool {
    const s = &p.parkour;
    const forward = input.forward > 0.1;

    if (s.rest > 0 or p.low or input.crouch or !(forward or leap)) return false;

    const hit = nearby(p, facing, pieces) orelse return false;

    if (leap) {
        s.normal = hit.normal;
        s.attach_y = p.pos.y;
        bounce(p, q);

        return true;
    }

    if (dir.dot(hit.normal) > -0.25 or facing.dot(hit.normal) > -0.25) return false;

    const again = s.climbed(hit);

    if (again and ledge(p, hit, pieces) == null) return false;

    const gap = p.pos.sub(hit.point).dot(hit.normal) - move.radius - 0.003;
    const contact = p.pos.sub(hit.normal.scale(@max(0, gap)));

    if (!clear(pieces, contact)) return false;

    p.pos = contact;
    s.normal = hit.normal;
    s.attach_y = p.pos.y;
    s.takeoff = 0;
    s.entry = p.vel.flatLength();
    s.cling = cling_time;
    s.shield = .{};
    s.lurch = 0;
    p.gripping = true;
    p.coyote = 0;

    if (ledge(p, hit, pieces)) |dest| {
        hang(p, dest);

        return true;
    }

    if (again) {
        drop(p);

        return true;
    }

    s.remember(hit);
    s.set(.climb);
    wallPace(p, dir, true);

    return true;
}

fn pull(p: *Player, input: Input, wish: Vec, pieces: []const Piece) bool {
    const s = &p.parkour;
    if (input.crouch and (input.jump or p.buffer > 0)) s.queued = true;
    const t = s.elapsed / pull_duration;
    var target = s.origin.lerp(s.top, terrain.smooth(0.53, 1, t));
    target.y = s.origin.y + (s.top.y - s.origin.y) * terrain.smooth(0, 0.53, t);
    if (!clear(pieces, target) or p.pos.distance(target) > 0.4) {
        drop(p);
        return false;
    }
    p.pos = target;
    if (t < 1) return true;
    const dir = if (wish.length() > 0.01) wish.normalize() else s.normal.neg();
    const queued = s.queued;
    rest(p);
    const paired = @max(s.jump_age, s.crouch_age) <= 0.45 and @abs(s.jump_age - s.crouch_age) <= 0.40;
    if (queued or paired) {
        p.vel = dir.scale(@max(12.4, s.entry));
        launch(p, 3.4);
        s.glide = 0.35;
        p.low = true;
    } else if (p.buffer > 0) {
        p.vel = dir.scale(speed);
        launch(p, jump_speed);
    } else {
        p.vel = wish.scale(speed);
        p.vel.y = -0.5;
        s.flight = 0;
        s.auto_block = true;
        s.set(.ground);
        p.pos.y -= 0.018;
        p.grounded = true;
    }
    return false;
}

fn traverse(p: *Player, input: Input, wish: Vec, pieces: []const Piece, leap: bool, q: *const Taps) bool {
    const s = &p.parkour;

    if (s.mode == .mantle) return pull(p, input, wish, pieces);

    const dir = wish.normalize();
    const forward = input.forward > 0.1;
    const pushing = forward and dir.dot(s.normal) < -0.20;
    const assist = s.mode == .hang and forward and input.crouch and (input.jump or leap);

    if (leap and !assist) {
        bounce(p, q);
    } else if ((input.crouch and !assist) or dir.dot(s.normal) > 0.25) {
        drop(p);
    } else if (s.cling <= 0) {
        if (pushing) lastEffort(p) else drop(p);
    } else if (s.mode == .hang) {
        if (forward and (s.elapsed >= 0.055 or assist)) {
            s.set(.mantle);
            s.queued = assist;
            s.jump_age = 1;
            s.crouch_age = 1;
            p.buffer = 0;
        }

        return true;
    } else {
        const hit = wall(p, s.normal.neg(), pieces);

        if (hit == null or hit.?.normal.dot(s.normal) < 0.8) {
            drop(p);
        } else if (if (pushing) ledge(p, hit.?, pieces) else null) |dest| {
            hang(p, dest);

            return true;
        } else wallPace(p, dir, pushing);
    }

    return false;
}

fn stance(p: *Player, crouch: bool, pieces: []const Piece) void {
    const s = &p.parkour;
    const change = move.height - move.low_height;
    if (p.grounded) s.tucked = false;
    if (crouch and !p.low) {
        p.low = true;
        if (!p.grounded and s.flight > 0.025) {
            p.pos.y += change;
            s.tucked = true;
        }
    } else if (!crouch and p.low) {
        var stand = p.pos;
        if (s.tucked) stand.y -= change;
        if (clear(pieces, stand)) {
            p.pos = stand;
            p.low = false;
            s.tucked = false;
        }
    }
    if (!crouch or !p.grounded) p.slide = false;
}

// Return true while hanging or pulling. All other ticks use Ironflare's
// normal collision, water support, jump pad and floor resolution.
pub fn step(p: *Player, input: Input, facing: Vec, wish: Vec, pieces: []const Piece) bool {
    const s = &p.parkour;
    const dir = wish.normalize();
    const turned = if (s.yaw) |was| std.math.atan2(@sin(input.yaw - was), @cos(input.yaw - was)) else 0;

    s.yaw = input.yaw;
    s.elapsed += dt;
    s.lock = @max(0, s.lock - dt);
    s.rest = @max(0, s.rest - dt);
    s.cling = @max(0, s.cling - dt);
    s.lurch = @max(0, s.lurch - dt);
    s.glide = @max(0, s.glide - dt);
    s.recovery = @min(1, s.recovery + dt);
    s.jump_age = @min(1, s.jump_age + dt);
    s.crouch_age = @min(1, s.crouch_age + dt);

    var q = if (input.taps) |t| t.* else Taps{};

    if (q.jump or (input.jump and !p.jump_held)) {
        // A wheel notch during takeoff lockout cannot turn into a wall jump later.
        s.bounce_allowed = s.lock <= 0;
        s.jump_age = 0;
        p.buffer = 0.105;
    } else p.buffer = @max(0, p.buffer - dt);

    if (q.crouch or (input.crouch and !s.crouched)) {
        s.crouch_age = 0;
        s.boost_used = false;
    }

    s.crouched = input.crouch;

    if (!input.jump) s.auto_block = false;

    p.jump_held = input.jump;

    var keys: u8 = 0;

    for ([_]f32{ input.forward, -input.forward, -input.right, input.right }, 0..) |level, i| {
        const bit = @as(u8, 1) << @intCast(i);

        if (level <= 0.5) continue;

        keys |= bit;

        if (!input.stick and (s.keys | q.keys) & bit == 0) q.press(@fromBackingInt(@intCast(i)), input.yaw, input.forward, input.right);
    }

    s.keys = keys;

    if (input.stick) q.count = 0;
    if (!q.jump) q.jump_after = q.count;

    const moved = input.forward != s.held[0] or input.right != s.held[1];

    if (input.stick or s.mode != .air or moved or q.count > 0) s.course = dir;
    if (moved and (!input.stick or (s.held[0] == 0 and s.held[1] == 0))) s.inward = air_cap;

    s.held = .{ input.forward, input.right };

    const leap = p.buffer > 0 and s.bounce_allowed;

    if (!p.grounded and s.attached()) {
        s.flight += dt;

        return traverse(p, input, wish, pieces, leap, &q);
    }

    p.gripping = false;

    const landed = p.grounded and s.flight >= 0.06;

    if (p.grounded) {
        if (landed) {
            s.recovery = 0;

            if (input.crouch and input.jump) s.auto_block = true;
        }

        s.face_count = 0;
        s.shield = .{};
        s.flight = 0;
        s.lurch = 0;
    } else s.flight += dt;

    stance(p, input.crouch and !p.crouch_off, pieces);

    if (!input.crouch) p.crouch_off = false;

    const jump = (p.buffer > 0 or (input.jump and !s.auto_block)) and (p.grounded or p.coyote > 0) and p.vel.y <= 0.001;

    if (p.grounded or jump) {
        ground(p, input, wish, landed, jump);

        if (jump) redirect(p, &q, q.jump_after);

        return false;
    }

    if (s.contact.dot(s.contact) > 0) s.takeoff = 0;

    s.set(.air);

    if (catchWall(p, input, dir, facing, leap, &q, pieces)) return s.mode == .hang;

    p.vel.y = @max(-move.max_fall, p.vel.y - 9.8 * dt);
    air(p, input, dir, @min(1, wish.length()), turned, &q);

    return false;
}
