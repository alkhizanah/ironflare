// Ironflare movement V4, adapted from crocodilette/godot-movement-for-ironflare
// (78b4a7b, Scripts/prototype_player_fps_v4.gd). All timers use physics time.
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
const limit = speed + 1.7;
const jump_speed = 5.3;
const climb_duration = 0.63;
const pull_duration = 0.32;
const window = 0.4;
const rad = std.math.pi / 180.0;

pub const Mode = enum { ground, air, slide, climb, slip, hang, mantle };
pub const State = struct {
    mode: Mode = .ground,
    elapsed: f32 = 0,
    climb: f32 = 0,
    flight: f32 = 0,
    recovery: f32 = 1,
    lock: f32 = 0,
    bounce_allowed: bool = false,
    detach: f32 = 0,
    jump_age: f32 = 1,
    crouch_age: f32 = 1,
    crouched: bool = false,
    auto_block: bool = false,
    boost_used: bool = false,
    queued: bool = false,
    tucked: bool = false,
    protected: bool = false,
    takeoff: f32 = 0,
    normal: Vec = .{},
    blocked: Vec = .{},
    origin: Vec = .{},
    top: Vec = .{},
    turn_left: f32 = 0,
    lurch: f32 = 0,
    target: Vec = .{},
    pivot: Vec = .{},
    axes: u8 = 0,
    glide: f32 = 0,

    pub fn attached(s: State) bool {
        return switch (s.mode) {
            .climb, .slip, .hang, .mantle => true,
            else => false,
        };
    }

    fn set(s: *State, mode: Mode) void {
        if (s.mode != mode) s.elapsed = 0;
        s.mode = mode;
    }
};

// Polling can run many times per tick. Keep the heading at each press and
// consume the queue only once, even when a frame advances several ticks.
pub const Taps = struct {
    pub const Kind = enum { forward, back, left, right, wheel };
    const Tap = struct { yaw: f32, kind: Kind };
    events: [24]Tap = undefined,
    count: u8 = 0,
    wheel: u8 = 0,
    jump: bool = false,
    crouch: bool = false,
    keys: u8 = 0,

    pub fn add(q: *Taps, kind: Kind, yaw: f32) void {
        if (q.count >= q.events.len) return;
        if (kind == .wheel) {
            if (q.wheel == 5) return;
            q.wheel += 1;
        } else q.keys |= @as(u8, 1) << @intCast(@backingInt(kind));
        q.events[q.count] = .{ .kind = kind, .yaw = yaw };
        q.count += 1;
    }
};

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
    const max_speed = @max(limit, v.length());
    horizontal(p, next.scale(@min(1, max_speed / @max(0.0001, next.length()))));
}

fn launch(p: *Player, up: f32) void {
    const s = &p.parkour;
    s.set(.air);
    s.lurch = window;
    s.turn_left = 14;
    s.target = .{};
    s.pivot = .{};
    s.jump_age = 1;
    p.vel.y = up;
    p.buffer = 0;
    p.coyote = 0;
    p.slide = false;
    p.gripping = false;
}

fn rotate(p: *Player, angle: f32) void {
    const c = @cos(angle);
    const b = @sin(angle);
    const v = p.vel;
    p.vel.x = v.x * c + v.z * b;
    p.vel.z = v.z * c - v.x * b;
}

fn angleTo(v: Vec, to: Vec) f32 {
    return std.math.atan2(v.z * to.x - v.x * to.z, v.x * to.x + v.z * to.z);
}

fn direction(kind: Taps.Kind, yaw: f32) Vec {
    const f = math.flatDir(yaw);
    return switch (kind) {
        .forward, .wheel => f,
        .back => f.neg(),
        .left => math.up.cross(f),
        .right => f.cross(math.up),
    };
}

fn air(p: *Player, wish: Vec, facing: Vec, q: *const Taps, launched: bool) void {
    const s = &p.parkour;
    var steer = wish;
    if (s.protected) {
        if (wish.dot(s.normal) < -0.01) steer = tangent(wish, s.normal) else s.protected = false;
    }
    const taps = q.events[0..q.count];
    if (s.lurch > 0 and !s.protected) {
        for (taps) |e| {
            if (e.kind == .wheel) continue;
            const dir = direction(e.kind, e.yaw);
            if (e.kind == .forward or e.kind == .back) {
                s.pivot = dir;
            } else if (p.vel.dot(dir) <= -2.2) {
                s.target = dir;
                if (s.pivot.dot(s.pivot) == 0) s.pivot = facing;
            } else if (s.target.dot(dir) < 0) s.target = .{};
        }
        if (s.target.dot(s.target) > 0 and p.vel.flatLength() > 0.1) {
            var angle = angleTo(p.vel, s.target);
            if (@abs(angle) > 150 * rad and angleTo(p.vel, s.pivot) * angle < 0)
                angle -= std.math.copysign(@as(f32, std.math.tau), angle);
            const step_angle = 1140 * rad * dt;
            rotate(p, std.math.clamp(angle, -step_angle, step_angle));
            if (@abs(angle) <= step_angle) {
                s.target = .{};
                s.pivot = .{};
            }
            return;
        }
    }
    if (!launched) accelerate(p, steer, 0.85, 12 * speed * dt);
    if (s.lurch <= 0 or taps.len == 0 or p.vel.flatLength() < 0.1) return;
    const strength = math.clamp01(s.lurch / (window * 0.65));
    for (taps) |e| {
        if (s.turn_left <= 0) break;
        const dir = direction(e.kind, e.yaw);
        if (s.protected and dir.dot(s.normal) < 0) continue;
        const max_turn = @min(7 * strength, s.turn_left);
        const applied = std.math.clamp(angleTo(p.vel, dir) / rad, -max_turn, max_turn);
        rotate(p, applied * rad);
        s.turn_left -= @abs(applied);
    }
}

fn ground(p: *Player, input: Input, wish: Vec, landed: bool, jump: bool) void {
    const s = &p.parkour;
    var pace = p.vel.flatLength();
    const threshold: f32 = if (landed) speed * 0.46 else speed * 0.90;
    if (landed and p.low and pace < threshold and s.takeoff >= threshold and wish.length() > 0) {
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
            horizontal(p, flat(p.vel).scale(1 + std.math.clamp(limit - pace, 0, 1.7) / pace));
            p.slide_wait = 1.15;
        }
    }
    s.set(if (p.slide) .slide else .ground);
    if (jump) {
        s.lock = 0.14;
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
    const base: f32 = if (p.low) 2.6 else if (input.aiming or input.walk) 4.6 else speed;
    const target = base * @min(1, wish.length());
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

fn grab(p: *Player, hit: Wall, pieces: []const Piece) bool {
    const s = &p.parkour;
    var above = hit.point.sub(s.normal.scale(move.radius + 0.08));
    above.y = p.pos.y + move.height + 0.15;
    const floor = move.raycast(pieces, above, .{ .y = -1 }, move.height + 0.10) orelse return false;
    if (floor.normal.y < 0.707 or floor.t <= 0) return false;
    const dest = above.sub(.{ .y = floor.t - 0.018 });
    if (dest.y + move.height > move.ceilingAbove(pieces, p.pos, move.height)) return false;
    var apex = p.pos;
    apex.y = dest.y;
    // Sample the whole crossing at less than half a body width. An empty
    // destination alone isn't sufficient under overhangs or behind a lip.
    for (1..5) |n| {
        if (!clear(pieces, apex.lerp(dest, @as(f32, @floatFromInt(n)) * 0.25))) return false;
    }
    s.top = dest;
    s.origin = p.pos;
    s.set(.hang);
    p.vel = .{};
    p.buffer = 0;
    s.jump_age = 1;
    return true;
}

fn detach(p: *Player, bounce: bool) void {
    const s = &p.parkour;
    s.blocked = s.normal;
    s.detach = if (bounce) 0.20 else 0.22;
    s.takeoff = 0;
    s.queued = false;
    p.gripping = false;
    p.vel = tangent(flat(p.vel), s.normal);
    if (bounce) {
        p.vel = p.vel.add(s.normal.scale(6.5));
        p.wall_jumped = true;
        s.protected = true;
        launch(p, 5);
    } else {
        s.set(.air);
        p.vel.y = -0.4;
    }
}

fn catchWall(p: *Player, wish: Vec, facing: Vec, bounce: bool, pieces: []const Piece) bool {
    const s = &p.parkour;
    if (s.detach > 0 or p.low) return false;
    const dir = flat(p.vel).normalize();
    const look = dir.dot(dir) < 0.01 or dir.dot(facing) > 0.7;
    const hit = wall(p, if (look) facing else dir, pieces) orelse
        (if (look) return false else wall(p, facing, pieces) orelse return false);
    if (s.blocked.dot(hit.normal) > 0.94) return false;
    if (bounce) {
        s.normal = hit.normal;
        detach(p, true);
        return true;
    }
    if (p.vel.y < -12 or wish.dot(hit.normal) > -0.25 or facing.dot(hit.normal) > -0.25) return false;
    const gap = p.pos.sub(hit.point).dot(hit.normal) - move.radius - 0.003;
    const contact = p.pos.sub(hit.normal.scale(@max(0, gap)));
    if (!clear(pieces, contact)) return false;
    p.pos = contact;
    s.normal = hit.normal;
    s.takeoff = p.vel.flatLength();
    s.climb = 0;
    s.protected = false;
    s.lurch = 0;
    p.gripping = true;
    p.coyote = 0;
    if (!grab(p, hit, pieces)) {
        s.set(.climb);
        p.vel = tangent(flat(p.vel), s.normal).add(.{ .y = 3.65 });
    }
    return true;
}

fn pull(p: *Player, input: Input, wish: Vec, pieces: []const Piece) bool {
    const s = &p.parkour;
    if (input.crouch and (input.jump or p.buffer > 0)) s.queued = true;
    const t = s.elapsed / pull_duration;
    var target = s.origin.lerp(s.top, terrain.smooth(0.53, 1, t));
    target.y = s.origin.y + (s.top.y - s.origin.y) * terrain.smooth(0, 0.53, t);
    if (!clear(pieces, target) or p.pos.distance(target) > 0.4) {
        detach(p, false);
        return false;
    }
    p.pos = target;
    if (t < 1) return true;
    const dir = if (wish.length() > 0.01) wish.normalize() else s.normal.neg();
    s.detach = 0.2;
    p.gripping = false;
    const paired = @max(s.jump_age, s.crouch_age) <= 0.45 and @abs(s.jump_age - s.crouch_age) <= 0.40;
    if (s.queued or paired) {
        p.vel = dir.scale(@max(12.4, s.takeoff));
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
    s.queued = false;
    return false;
}

fn traverse(p: *Player, input: Input, wish: Vec, pieces: []const Piece, bounce: bool) bool {
    const s = &p.parkour;
    if (s.mode == .mantle) return pull(p, input, wish, pieces);
    const forward = input.forward > 0.1;
    const assist = s.mode == .hang and forward and input.crouch and (input.jump or bounce);
    if (!assist and (bounce or input.crouch or wish.dot(s.normal) > 0.25)) {
        detach(p, bounce);
        return false;
    }
    if (s.mode == .hang) {
        if (forward and (s.elapsed >= 0.055 or assist)) {
            s.set(.mantle);
            s.queued = assist;
            s.jump_age = 1;
            s.crouch_age = 1;
            p.buffer = 0;
        } else if (s.elapsed >= 1.2) {
            detach(p, false);
            return false;
        }
        return true;
    }
    const hit = wall(p, s.normal.neg(), pieces);
    if (hit == null or hit.?.normal.dot(s.normal) < 0.8) {
        detach(p, false);
        return false;
    }
    const pushing = forward and wish.dot(s.normal) < -0.20;
    if (pushing and grab(p, hit.?, pieces)) return true;
    const side = math.up.cross(s.normal);
    var lateral = p.vel.dot(side) * @exp(-1.1 * dt);
    const steer = wish.dot(side);
    if (@abs(steer) > 0.01 and lateral * std.math.copysign(@as(f32, 1), steer) < 3)
        lateral += std.math.clamp(std.math.copysign(@as(f32, 1), steer) * 3 - lateral, -9 * dt * @abs(steer), 9 * dt * @abs(steer));
    horizontal(p, side.scale(lateral));
    if (pushing and s.climb < climb_duration and move.ceilingAbove(pieces, p.pos, move.height) > p.pos.y + move.height + 0.005) {
        s.set(.climb);
        s.climb += dt;
        p.vel.y = 3.65 * (1 - 0.65 * s.climb / climb_duration);
    } else {
        if (s.mode != .slip) p.vel.y = 0;
        s.set(.slip);
        if (s.elapsed >= 0.14) p.vel.y = @max(-1.45, p.vel.y - 4 * dt);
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
    s.elapsed += dt;
    s.lock = @max(0, s.lock - dt);
    s.detach = @max(0, s.detach - dt);
    s.lurch = @max(0, s.lurch - dt);
    s.turn_left = @min(14, s.turn_left + 420 * dt);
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
    var axes: u8 = 0;
    for ([_]f32{ input.forward, -input.forward, -input.right, input.right }, 0..) |level, i| {
        const bit = @as(u8, 1) << @intCast(i);
        if (level > 0.5) {
            axes |= bit;
            if ((s.axes | q.keys) & bit == 0) q.add(@fromBackingInt(@intCast(i)), input.yaw);
        }
    }
    s.axes = axes;
    const bounce = p.buffer > 0 and s.bounce_allowed;
    if (!p.grounded and s.attached()) {
        s.flight += dt;
        return traverse(p, input, wish, pieces, bounce);
    }
    p.gripping = false;
    const landed = p.grounded and s.flight >= 0.06;
    if (p.grounded) {
        if (landed) {
            s.recovery = 0;
            if (input.crouch and input.jump) s.auto_block = true;
        }
        s.blocked = .{};
        s.protected = false;
        s.flight = 0;
        s.lurch = 0;
    } else s.flight += dt;
    stance(p, input.crouch and !p.crouch_off, pieces);
    if (!input.crouch) p.crouch_off = false;
    const jump = (p.buffer > 0 or (input.jump and !s.auto_block)) and (p.grounded or p.coyote > 0) and p.vel.y <= 0.001;
    if (p.grounded or jump) {
        ground(p, input, wish, landed, jump);
        if (jump) air(p, wish, facing, &q, true);
        return false;
    }
    s.set(.air);
    if ((input.forward > 0.1 or bounce) and catchWall(p, wish, facing, bounce, pieces)) return s.mode == .hang;
    p.vel.y = @max(-move.max_fall, p.vel.y - 9.8 * dt);
    air(p, wish, facing, &q, false);
    return false;
}
