const std = @import("std");
const math = @import("math.zig");
const geom = @import("geom.zig");
const map = @import("map.zig");
const terrain = @import("terrain.zig");
const registry = @import("maps/registry.zig");
const grid = @import("grid.zig");
const jumppads = @import("jumppads.zig");

const Vec3 = math.Vec3;

pub const tick_rate: f32 = 60;
pub const dt: f32 = 1 / tick_rate;

pub const radius: f32 = 0.35;
pub const height: f32 = 1.7;
pub const eye_height: f32 = 1.55;
pub const step_height: f32 = 0.55;
pub const low_height: f32 = 1.25;
pub const low_eye: f32 = 1.08;

pub const walk_speed: f32 = 5.8;
pub const combat_walk_speed = walk_speed;
const sprint_speed: f32 = 8;
const ground_accel: f32 = 120;
const air_accel: f32 = 70;
const air_drag: f32 = 0.35;
pub const gravity: f32 = 22;
const jump_speed: f32 = 8.2;
const jetpack_speed: f32 = 21.6;
const jetpack_steer_accel: f32 = 72;
const jetpack_climb: f32 = 19.5;
const jetpack_accel: f32 = 72;
pub var pads = true;
pub const max_fall: f32 = 45;
const snap_distance: f32 = step_height;
const coyote_time: f32 = 0.1;
const jump_buffer: f32 = 0.1;
const crouch_speed: f32 = 3;
pub const backward_speed: f32 = 0.88;
pub const slide_start: f32 = 6.6;
const slide_stop: f32 = 3.8;
const slide_boost: f32 = 3;
const slide_boost_top: f32 = 11;
const slide_friction: f32 = 6.5;
const slide_pull: f32 = 0.7;
const slide_top: f32 = 13;
const slide_steer: f32 = 11;
pub const slide_rest: f32 = 2;
const tired_jumps = [_]f32{ 1, 0.88, 0.78, 0.7 };
const tired_rest: f32 = 0.35;
const strafe_top: f32 = 10.5;
const strafe_gain: f32 = 8;
const drift_accel: f32 = 14;
const wall_jumps: u8 = 2;
const wall_reach: f32 = 0.3;
const wall_push: f32 = 5.2;
const wall_lift: f32 = 7.2;
const wall_hold: f32 = 0.25;
const grip_time: f32 = 0.9;
const grip_slip: f32 = 0.5;
const skin: f32 = 0.002;
const limp_drag: f32 = 16;
const max_nudge: f32 = 0.4;
const max_eject: f32 = 3;
pub const kill_y: f32 = -20;

pub const parkour = @import("parkour.zig");
pub const Input = struct {
    traversal: bool = false,
    stick: bool = false,
    walk: bool = false,
    taps: ?*const parkour.Taps = null,
    forward: f32 = 0,
    right: f32 = 0,
    walk_pace: f32 = walk_speed,
    jump: bool = false,
    jet_ascend: bool = false,
    jet_descend: bool = false,
    aiming: bool = false,
    sprint: bool = false,
    agile: bool = false,
    crouch: bool = false,
    grip: bool = false,
    yaw: f32 = 0,
    pitch: f32 = 0,
};

pub fn backing(input: Input) f32 {
    return if (input.agile and input.forward < -0.1) backward_speed else 1;
}

pub const Player = struct {
    parkour: @import("parkour.zig").State = .{},
    pos: Vec3,
    vel: Vec3 = .{},
    grounded: bool = false,
    coyote: f32 = 0,
    boost: bool = false,
    launched: bool = false,
    jetpack: bool = false,
    hover_y: ?f32 = null,
    low: bool = false,
    crouch_off: bool = false,
    slide: bool = false,
    slide_wait: f32 = 0,
    slope: f32 = 0,
    footing: f32 = 0,
    tired: u8 = 0,
    jump_held: bool = false,
    buffer: f32 = 0,
    walls: u8 = 0,
    wall: Vec3 = .{},
    wall_jumped: bool = false,
    wall_t: f32 = 0,
    grip_left: f32 = grip_time,
    gripping: bool = false,

    pub fn spawn(at: Vec3) Player {
        return .{ .pos = at };
    }

    pub fn eye(p: Player) Vec3 {
        return p.pos.add(.{ .y = if (p.low) low_eye else eye_height });
    }

    pub fn tall(p: Player) f32 {
        return if (p.low) low_height else height;
    }

    pub fn center(p: Player) Vec3 {
        return p.pos.add(.{ .y = p.tall() / 2 });
    }
};

fn footprint(pos: Vec3) geom.Rect {
    return geom.Rect.around(pos, radius);
}

fn blocks(piece: map.Piece, pos: Vec3, tall: f32) bool {
    const top = piece.shape.topOver(footprint(pos)) orelse return false;

    if (top <= pos.y + step_height) return false;

    return pos.y + tall > piece.shape.bottom() and pos.y < top;
}

fn blockedBy(pieces: []const map.Piece, pos: Vec3, tall: f32) ?map.Piece {
    var near = grid.rect(pieces, footprint(pos));

    while (near.next()) |piece| {
        if (blocks(piece.*, pos, tall)) return piece.*;
    }

    return null;
}

fn eject(p: *Player, pieces: []const map.Piece, piece: map.Piece) void {
    const b = piece.shape.bounds();
    const out = radius + skin;
    const exits = [5]Vec3{
        .{ .x = b.min.x - out - p.pos.x },
        .{ .x = b.max.x + out - p.pos.x },
        .{ .z = b.min.z - out - p.pos.z },
        .{ .z = b.max.z + out - p.pos.z },
        .{ .y = (piece.shape.topOver(footprint(p.pos)) orelse b.max.y) + skin - p.pos.y },
    };
    var best: Vec3 = .{};
    var least: f32 = 1e9;

    for (exits) |e| {
        const clean = e.length() < max_eject and blockedBy(pieces, p.pos.add(e), p.tall()) == null;
        const cost = e.length() + @as(f32, if (clean) 0 else 100);

        if (cost >= least) continue;

        least = cost;
        best = e;
    }

    p.pos = p.pos.add(best);
}

pub fn solidAt(pieces: []const map.Piece, pos: Vec3) bool {
    return solidFor(pieces, pos, height);
}

fn solidFor(pieces: []const map.Piece, pos: Vec3, tall: f32) bool {
    var near = grid.rect(pieces, footprint(pos));

    while (near.next()) |piece_ref| {
        const piece = piece_ref.*;
        const top = piece.shape.topOver(footprint(pos)) orelse continue;

        if (pos.y + tall > piece.shape.bottom() and pos.y < top - skin) return true;
    }

    return false;
}

fn groundUnder(pieces: []const map.Piece, pos: Vec3, max_top: f32) f32 {
    var best = terrain.height(pos.x, pos.z);

    var near = grid.rect(pieces, footprint(pos));

    while (near.next()) |piece_ref| {
        const piece = piece_ref.*;
        const top = piece.shape.topOver(footprint(pos)) orelse continue;

        if (top <= max_top and top > best) best = top;
    }

    return best;
}

pub fn adrift(pieces: []const map.Piece, pos: Vec3) bool {
    const def = registry.current() orelse return false;
    const water = def.water orelse return false;

    return water(pos.x, pos.z) and groundUnder(pieces, pos, pos.y + step_height) <= terrain.height(pos.x, pos.z) + 0.2;
}

pub fn ceilingAbove(pieces: []const map.Piece, pos: Vec3, tall: f32) f32 {
    var lowest: f32 = 1e9;
    const head = pos.y + tall;

    var near = grid.rect(pieces, footprint(pos));

    while (near.next()) |piece_ref| {
        const piece = piece_ref.*;
        if (piece.shape.topOver(footprint(pos)) == null) continue;

        const bottom = piece.shape.bottom();

        if (bottom >= head - skin and bottom < lowest) lowest = bottom;
    }

    return lowest;
}

fn pushOut(p: *Player, piece: map.Piece, along_x: bool, delta: f32) void {
    switch (piece.shape) {
        .cylinder => |c| {
            const dx = p.pos.x - c.base.x;
            const dz = p.pos.z - c.base.z;
            const dist = @sqrt(dx * dx + dz * dz);
            const need = c.radius + radius + skin;

            if (dist < 1e-4) {
                if (along_x) p.pos.x = c.base.x - need * @as(f32, if (delta > 0) 1 else -1) else p.pos.z = c.base.z - need * @as(f32, if (delta > 0) 1 else -1);

                return;
            }

            p.pos.x = c.base.x + dx / dist * need;
            p.pos.z = c.base.z + dz / dist * need;
        },
        else => {
            const b = piece.shape.bounds();

            if (along_x) {
                p.pos.x = if (delta > 0) b.min.x - radius - skin else b.max.x + radius + skin;
                p.vel.x = 0;
            } else {
                p.pos.z = if (delta > 0) b.min.z - radius - skin else b.max.z + radius + skin;
                p.vel.z = 0;
            }
        },
    }
}

fn moveHorizontal(p: *Player, pieces: []const map.Piece, along_x: bool, delta: f32, avoid_water: bool) void {
    if (delta == 0) return;

    const from = p.pos;
    var pushed = false;

    if (along_x) p.pos.x += delta else p.pos.z += delta;

    var near = grid.rect(pieces, geom.Rect.around(p.pos, radius + 1));

    while (near.next()) |piece_ref| {
        const piece = piece_ref.*;
        if (!blocks(piece, p.pos, p.tall())) continue;

        pushOut(p, piece, along_x, delta);
        pushed = true;
    }

    if (pushed and (p.pos.sub(from).flatLength() > @abs(delta) + max_nudge or blockedBy(pieces, p.pos, p.tall()) != null)) {
        p.pos = from;

        if (along_x) p.vel.x = 0 else p.vel.z = 0;

        if (blockedBy(pieces, from, p.tall())) |piece| eject(p, pieces, piece);
    } else if (avoid_water and !p.jetpack and adrift(pieces, p.pos) and !adrift(pieces, from)) {
        p.pos = from;
        if (along_x) p.vel.x = 0 else p.vel.z = 0;
    }
}

pub fn approachFlat(vel: Vec3, target: Vec3, max_delta: f32) Vec3 {
    const dx = target.x - vel.x;
    const dz = target.z - vel.z;
    const gap = @sqrt(dx * dx + dz * dz);

    if (gap <= max_delta) return .{ .x = target.x, .y = vel.y, .z = target.z };

    const k = max_delta / gap;

    return .{ .x = vel.x + dx * k, .y = vel.y, .z = vel.z + dz * k };
}

fn keepInside(p: *Player) void {
    const edge = terrain.half - radius - skin;
    const x = std.math.clamp(p.pos.x, -edge, edge);
    const z = std.math.clamp(p.pos.z, -edge, edge);

    if (x != p.pos.x and p.vel.x * p.pos.x > 0) p.vel.x = 0;
    if (z != p.pos.z and p.vel.z * p.pos.z > 0) p.vel.z = 0;

    p.pos.x = x;
    p.pos.z = z;
}

fn waterSupport(p: *const Player, pieces: []const map.Piece, stand: f32) f32 {
    const sea = terrain.sea() orelse return -std.math.inf(f32);
    const surface = sea.level - (if (p.low) low_eye else eye_height) + 0.38;
    if (stand >= surface or p.pos.y > surface + max_fall * dt or sea.offshore(p.pos.x, p.pos.z) <= 0) return -std.math.inf(f32);
    if (surface > p.pos.y) {
        const ceiling = ceilingAbove(pieces, p.pos, p.tall());
        return @min(surface, ceiling - p.tall() - skin);
    }
    return surface;
}

fn stance(p: *Player, input: Input, pieces: []const map.Piece) void {
    if (p.jetpack) p.crouch_off = true else if (!input.crouch) p.crouch_off = false;

    const want = input.agile and input.crouch and !p.crouch_off;

    if (want) p.low = true else if (p.low and ceilingAbove(pieces, p.pos, low_height) >= p.pos.y + height) p.low = false;
    if (!want or !p.grounded) p.slide = false;
}

fn startSlide(p: *Player) void {
    const fast = p.vel.flatLength();

    p.slide = true;
    p.slope = 0;

    if (p.slide_wait > 0) return;

    const boosted = @max(fast, @min(fast + slide_boost, slide_boost_top));

    p.vel.x *= boosted / fast;
    p.vel.z *= boosted / fast;
    p.slide_wait = slide_rest;
}

fn glide(p: *Player, wish: Vec3) void {
    const before = p.vel.flatLength();

    if (before < slide_stop) {
        p.slide = false;

        return;
    }

    const dir: Vec3 = .{ .x = p.vel.x / before, .z = p.vel.z / before };
    const side = wish.sub(dir.scale(wish.dot(dir)));
    const bent = dir.scale(before).add(side.scale(slide_steer * dt));
    const pulled = before - (slide_friction + gravity * slide_pull * p.slope) * dt;
    const after = if (pulled > before) @max(before, @min(pulled, slide_top)) else @max(pulled, 0);
    const k = after / bent.flatLength();

    p.vel.x = bent.x * k;
    p.vel.z = bent.z * k;

    if (after < slide_stop) p.slide = false;
}

fn wallNear(pieces: []const map.Piece, p: Player) ?Vec3 {
    const from = p.pos.add(.{ .y = 0.9 });
    var best: ?Vec3 = null;
    var limit = radius + wall_reach;

    for (0..8) |i| {
        const dir = math.flatDir(@as(f32, @floatFromInt(i)) * std.math.tau / 8.0);
        const hit = raycast(pieces, from, dir, limit) orelse continue;

        if (@abs(hit.normal.y) > 0.3 or hit.t >= limit) continue;

        limit = hit.t;
        best = (Vec3{ .x = hit.normal.x, .z = hit.normal.z }).normalize();
    }

    return best;
}

fn wallJump(p: *Player, normal: Vec3) void {
    const before = p.vel.flatLength();
    const into = @min(p.vel.x * normal.x + p.vel.z * normal.z, 0);
    const x = p.vel.x + normal.x * (wall_push - into);
    const z = p.vel.z + normal.z * (wall_push - into);
    const k = @min(1, @max(before, strafe_top) / @sqrt(x * x + z * z));

    p.vel = .{ .x = x * k, .y = @max(p.vel.y, wall_lift), .z = z * k };
    p.wall = normal;
    p.walls += 1;
    p.wall_jumped = true;
    p.wall_t = wall_hold;
    p.buffer = 0;
    p.tired = @min(p.tired + 1, tired_jumps.len - 1);
}

fn leaveWall(p: *Player, input: Input, wish: Vec3, pieces: []const map.Piece) void {
    const pushing = input.grip and p.grip_left > 0 and p.vel.y <= 0 and wish.length() > 0.3;
    const held = p.gripping;

    p.gripping = false;

    if (p.grounded or p.jetpack or p.boost or p.coyote > 0) return;

    if (p.buffer > 0 or pushing) if (wallNear(pieces, p.*)) |normal| {
        if (p.buffer > 0 and p.walls < wall_jumps and (p.walls == 0 or normal.dot(p.wall) < 0.7)) {
            wallJump(p, normal);

            if (held) p.grip_left = 0;

            return;
        }

        p.gripping = pushing and wish.dot(normal) < -0.3;
    };

    if (p.gripping) p.grip_left -= dt else if (held) p.grip_left = 0;
}

fn airborne(p: *Player, wish: Vec3, target: Vec3, speed: f32) void {
    const before = p.vel.flatLength();
    const grip: f32 = if (p.wall_t > 0) 0.12 else 1;
    const accel = air_accel * grip;

    if (before <= speed) {
        p.vel = approachFlat(p.vel, target, if (wish.length() < 0.05) drift_accel * grip * dt else accel * dt);

        return;
    }

    const pushed: Vec3 = .{ .x = p.vel.x + wish.x * accel * dt, .z = p.vel.z + wish.z * accel * dt };
    const side = @abs(p.vel.x * wish.z - p.vel.z * wish.x) / before;
    const gain = if (before < strafe_top and p.wall_t <= 0) strafe_gain * side * dt else 0;
    const keep = @min(before * (1 - air_drag * dt) + gain, @max(before, strafe_top)) / @max(pushed.flatLength(), 0.001);

    p.vel.x = pushed.x * @min(1, keep);
    p.vel.z = pushed.z * @min(1, keep);
}

pub fn stepBot(p: *Player, input: Input, pieces: []const map.Piece) void {
    advance(p, input, pieces, true);
}

pub fn step(p: *Player, input: Input, pieces: []const map.Piece) void {
    advance(p, input, pieces, false);
}

fn advance(p: *Player, input: Input, pieces: []const map.Piece, avoid_water: bool) void {
    const was_low = p.low;
    const v4 = input.traversal and input.agile and !avoid_water and !p.jetpack and !p.boost;

    p.wall_jumped = false;
    p.slide_wait = @max(0, p.slide_wait - dt);
    p.wall_t = @max(0, p.wall_t - dt);
    if (!v4) {
        if (p.parkour.mode != .ground or p.parkour.flight > 0) p.parkour = .{};
        p.buffer = if (!input.agile or p.jetpack) 0 else if (input.jump and !p.jump_held) jump_buffer else @max(0, p.buffer - dt);
        p.jump_held = input.jump;

        if (p.grounded and p.footing >= tired_rest) p.tired = 0;

        stance(p, input, pieces);
    }
    const forward = math.flatDir(input.yaw);
    const right = forward.cross(math.up);
    var wish = forward.scale(input.forward).add(right.scale(input.right));

    if (wish.length() > 1) wish = wish.normalize();

    const was_grounded = p.grounded;
    const start = p.pos;
    p.launched = false;
    var jumping: bool = false;
    if (v4) {
        if (parkour.step(p, input, forward, wish, pieces)) return;
        jumping = p.vel.y > 0;
    } else {
        const speed = if (p.jetpack) jetpack_speed else if (p.low and p.grounded) @min(crouch_speed, input.walk_pace) else if (!input.aiming and input.sprint and input.forward > 0.3) sprint_speed else input.walk_pace;
        const target = wish.scale(speed * if (p.grounded) backing(input) else 1);
        const accel = if (p.grounded) ground_accel else air_accel;
        jumping = !p.jetpack and (input.jump or p.buffer > 0) and (p.grounded or p.coyote > 0) and p.vel.y <= 0.001;

        if (p.low and input.crouch and p.grounded and !p.slide and !jumping and (!was_low or p.footing == 0) and p.vel.flatLength() >= slide_start) startSlide(p);

        if (p.jetpack) {
            p.boost = false;
            p.coyote = 0;
            p.vel = approachFlat(p.vel, target, jetpack_steer_accel * dt);
            keepInside(p);
        } else if (p.boost and !p.grounded) {
            p.vel.x += wish.x * jumppads.steer * dt;
            p.vel.z += wish.z * jumppads.steer * dt;
        } else if (p.slide and !jumping) {
            glide(p, wish);
        } else if (input.agile and (!p.grounded or (jumping and p.vel.flatLength() > speed))) {
            airborne(p, wish, target, speed);
        } else if (p.grounded or p.vel.flatLength() <= speed) {
            p.vel = approachFlat(p.vel, target, accel * dt);
        } else {
            const before = p.vel.flatLength();
            const pushed: Vec3 = .{ .x = p.vel.x + wish.x * air_accel * dt, .z = p.vel.z + wish.z * air_accel * dt };
            const keep = before * (1 - air_drag * dt) / @max(pushed.flatLength(), 0.001);

            p.vel.x = pushed.x * @min(1, keep);
            p.vel.z = pushed.z * @min(1, keep);
        }

        if (jumping) {
            p.vel.y = if (input.agile) jump_speed * tired_jumps[p.tired] else jump_speed;
            p.coyote = 0;
            p.buffer = 0;
            p.slide = false;
            p.tired = if (input.agile) @min(p.tired + 1, tired_jumps.len - 1) else 0;
        } else if (input.agile) leaveWall(p, input, wish, pieces) else p.gripping = false;

        if (p.gripping) {
            p.vel = .{ .y = -grip_slip };
        } else if (!p.jetpack) p.vel.y = @max(p.vel.y - gravity * dt, -max_fall);
    }

    p.grounded = false;

    const incoming = p.vel;
    moveHorizontal(p, pieces, true, p.vel.x * dt, avoid_water);
    moveHorizontal(p, pieces, false, p.vel.z * dt, avoid_water);
    if (v4) p.parkour.contact = p.vel.sub(incoming).normalize();
    if (p.jetpack or p.walls > 0 or (@max(@abs(p.pos.x), @abs(p.pos.z)) >= terrain.half - radius - skin and terrain.sea() != null)) keepInside(p);

    const floor = groundUnder(pieces, p.pos, p.pos.y + step_height);
    const support = waterSupport(p, pieces, floor);
    const stand = @max(floor, support);

    if (stand > p.pos.y) {
        const lifted: Vec3 = .{ .x = p.pos.x, .y = stand, .z = p.pos.z };

        if (!solidFor(pieces, lifted, p.tall())) {
            p.pos.y = stand;
            p.vel.y = @max(p.vel.y, 0);
            p.grounded = true;
        }
    }

    if (p.jetpack) {
        const climb = if (input.jet_ascend != input.jet_descend) blk: {
            p.hover_y = null;
            if (input.jet_ascend) break :blk jetpack_climb;
            break :blk std.math.clamp((stand - 0.35 - p.pos.y) * 3.2, -jetpack_climb, jetpack_climb);
        } else blk: {
            const braking = p.vel.y * @abs(p.vel.y) / (2 * jetpack_accel);
            const hold = @max(p.hover_y orelse (p.pos.y + braking), stand + 0.55);
            p.hover_y = hold;
            break :blk std.math.clamp((hold - p.pos.y) * 3.2, -jetpack_climb, jetpack_climb);
        };
        p.vel.y += std.math.clamp(climb - p.vel.y, -jetpack_accel * dt, jetpack_accel * dt);
    }

    const dy = p.vel.y * dt;

    if (dy > 0) {
        const ceiling = ceilingAbove(pieces, p.pos, p.tall());

        // Step-up support on rising ground must not ground an ascending jump.
        if (p.jetpack or v4) p.grounded = false;
        p.pos.y += dy;

        if (p.pos.y + p.tall() > ceiling) {
            p.pos.y = ceiling - p.tall() - skin;
            p.vel.y = 0;
        }
    } else {
        const ground = @max(groundUnder(pieces, p.pos, p.pos.y + skin), support);
        const next = p.pos.y + dy;

        if (next <= ground) {
            p.pos.y = ground;
            p.vel.y = 0;
            p.grounded = true;
        } else if (was_grounded and !jumping and p.pos.y - ground <= snap_distance) {
            p.pos.y = ground;
            p.vel.y = 0;
            p.grounded = true;
        } else {
            p.pos.y = next;
        }
    }

    if (p.jetpack and p.grounded and input.jet_descend and !input.jet_ascend) p.jetpack = false;
    if (!p.jetpack) p.hover_y = null;
    if (p.grounded and !p.jetpack) p.coyote = coyote_time else if (!jumping) p.coyote = @max(0, p.coyote - dt);

    settle(p, start, was_grounded);

    if (p.grounded) {
        if (v4) p.parkour.land();
        p.boost = false;
        if (!p.jetpack) padLaunch(p);
    }
}

pub fn limp(p: *Player, pieces: []const map.Piece) void {
    const was_grounded = p.grounded;

    p.jetpack = false;
    p.hover_y = null;
    p.boost = false;
    p.gripping = false;
    p.slide = false;

    if (was_grounded) {
        p.vel = approachFlat(p.vel, .{}, limp_drag * dt);

        if (p.vel.x == 0 and p.vel.z == 0 and p.pos.y - groundUnder(pieces, p.pos, p.pos.y + skin) < skin) {
            p.vel.y = 0;

            return;
        }
    }

    p.vel.y = @max(p.vel.y - gravity * dt, -max_fall);
    p.grounded = false;

    moveHorizontal(p, pieces, true, p.vel.x * dt, false);
    moveHorizontal(p, pieces, false, p.vel.z * dt, false);

    const ground = groundUnder(pieces, p.pos, p.pos.y + step_height);
    const next = p.pos.y + p.vel.y * dt;

    if (next <= ground or (was_grounded and p.vel.y <= 0 and p.pos.y - ground <= snap_distance)) {
        p.pos.y = ground;
        p.vel.y = 0;
        p.grounded = true;
    } else p.pos.y = @min(next, @max(p.pos.y, ceilingAbove(pieces, p.pos, low_height) - low_height - skin));
}

fn settle(p: *Player, start: Vec3, was_grounded: bool) void {
    if (!p.grounded) {
        p.footing = 0;
        p.slope = 0;

        return;
    }

    p.footing = if (was_grounded) p.footing + dt else 0;
    p.walls = 0;
    p.grip_left = grip_time;
    p.gripping = false;

    const run = p.pos.sub(start).flatLength();

    if (!p.slide or !was_grounded or run < 0.02) return;

    const slope = std.math.clamp((p.pos.y - start.y) / run, -0.8, 0.8);

    p.slope += (slope - p.slope) * 0.3;
}

fn padLaunch(p: *Player) void {
    if (!pads) return;

    const i = jumppads.under(p.pos) orelse return;

    p.vel = jumppads.list()[i].velocity(p.pos);
    p.grounded = false;
    p.coyote = 0;
    p.boost = true;
    p.launched = true;
}

pub fn launch(p: *Player, impulse: Vec3) void {
    p.parkour = .{};
    p.gripping = false;
    p.vel = p.vel.add(impulse);

    if (impulse.y > 0) {
        p.grounded = false;
        p.coyote = 0;
    }
}

pub fn raycast(pieces: []const map.Piece, origin: Vec3, dir: Vec3, max_t: f32) ?geom.Hit {
    var best: ?geom.Hit = null;
    var limit = max_t;

    if (terrain.raycast(origin, dir, max_t)) |t| {
        const p = origin.add(dir.scale(t));

        limit = t;
        best = .{ .t = t, .normal = terrain.normal(p.x, p.z) };
    }

    var near = grid.ray(pieces, origin, dir, limit);

    while (near.next()) |piece| {
        const hit = piece.shape.raycast(origin, dir, limit) orelse continue;

        limit = hit.t;
        best = .{ .t = hit.t, .normal = hit.normal, .skin = piece.skin };
    }

    return best;
}

const Strafe = struct {
    start: f32,
    stop: f32,
    flip: f32,
};

fn strafeTimes(heading: f32, vector: bool) Strafe {
    const right = math.flatDir(heading).cross(math.up);
    const target = right.scale(walk_speed);
    const back = target.scale(-1);
    const step_v = ground_accel * dt;
    var out: Strafe = .{ .start = 0, .stop = 0, .flip = 0 };

    for ([_]struct { from: Vec3, to: Vec3, at: *f32 }{
        .{ .from = .{}, .to = target, .at = &out.start },
        .{ .from = target, .to = .{}, .at = &out.stop },
        .{ .from = back, .to = target, .at = &out.flip },
    }) |leg| {
        var v = leg.from;
        var ticks: u32 = 0;

        while (v.sub(leg.to).flatLength() > 0.05 * walk_speed and ticks < 600) : (ticks += 1) {
            v = if (vector) approachFlat(v, leg.to, step_v) else .{ .x = math.approach(v.x, leg.to.x, step_v), .y = v.y, .z = math.approach(v.z, leg.to.z, step_v) };
        }

        leg.at.* = @as(f32, @floatFromInt(ticks)) * dt * 1000;
    }

    return out;
}

test "strafe start, stop and reversal take the same time at every heading" {
    const headings = [_]f32{ 0, std.math.pi / 8.0, std.math.pi / 4.0, std.math.pi / 3.0 };
    var first: ?Strafe = null;

    std.debug.print("\n[strafe] heading_deg  before start/stop/flip ms  after start/stop/flip ms\n", .{});

    for (headings) |h| {
        const old = strafeTimes(h, false);
        const now = strafeTimes(h, true);

        std.debug.print("[strafe] {d:>5.1}  {d:>5.1} {d:>5.1} {d:>5.1}  {d:>5.1} {d:>5.1} {d:>5.1}\n", .{ h * 180 / std.math.pi, old.start, old.stop, old.flip, now.start, now.stop, now.flip });

        const base = first orelse now;

        first = base;

        try std.testing.expectApproxEqAbs(base.start, now.start, dt * 1000 + 0.01);
        try std.testing.expectApproxEqAbs(base.stop, now.stop, dt * 1000 + 0.01);
        try std.testing.expectApproxEqAbs(base.flip, now.flip, dt * 1000 + 0.01);
    }
}

test "flat approach never overshoots and keeps vertical speed" {
    const v = approachFlat(.{ .x = 1, .y = -3, .z = 0 }, .{ .x = 0, .z = 4 }, 2);

    try std.testing.expectApproxEqAbs(@as(f32, 2), v.sub(.{ .x = 1, .y = -3, .z = 0 }).flatLength(), 1e-5);
    try std.testing.expectEqual(@as(f32, -3), v.y);

    const done = approachFlat(.{ .x = 0.1 }, .{ .x = 0.2 }, 1);

    try std.testing.expectEqual(@as(f32, 0.2), done.x);
}

test "players can cross the shoreline and walk back out" {
    const previous = terrain.current;
    defer {
        terrain.current = previous;
        terrain.configure();
    }
    const Site = struct { level: terrain.Map, x: f32, z: f32, ticks: usize };
    for ([_]Site{
        .{ .level = .desert, .x = -58, .z = 42, .ticks = 158 },
        .{ .level = .japan, .x = -24.25, .z = -40, .ticks = 116 },
        .{ .level = .islands, .x = 0, .z = 66, .ticks = 125 },
    }) |site| {
        terrain.current = site.level;
        terrain.configure();
        var p = Player.spawn(.{ .x = site.x, .z = site.z, .y = terrain.height(site.x, site.z) });
        try std.testing.expect(terrain.waterSurface(p.pos.x, p.pos.z) == null);
        var bot = p;
        for (0..site.ticks) |_| stepBot(&bot, .{ .forward = 1 }, &.{});
        try std.testing.expect(!adrift(&.{}, bot.pos));
        for (0..site.ticks) |_| step(&p, .{ .forward = 1 }, &.{});
        const level = terrain.waterSurface(p.pos.x, p.pos.z) orelse return error.MissedShore;
        try std.testing.expect(p.pos.y < level - 0.5 and p.eye().y > level);
        try std.testing.expect(adrift(&.{}, p.pos));
        step(&p, .{ .agile = true, .crouch = true }, &.{});
        try std.testing.expect(p.eye().y > level);
        for (0..site.ticks + 10) |_| step(&p, .{ .forward = -1 }, &.{});
        try std.testing.expect(terrain.waterSurface(p.pos.x, p.pos.z) == null);
    }
}

test "jetpack eases into a steered climb and falls after cutoff" {
    var p = Player.spawn(.{ .y = terrain.height(0, 0) });
    const start = p.pos;
    p.grounded = true;
    p.jetpack = true;

    step(&p, .{ .forward = 1, .jet_ascend = true }, &.{});
    try std.testing.expect(!p.grounded);
    try std.testing.expect(p.vel.y > 0 and p.vel.y < jetpack_climb);

    for (0..60) |_| step(&p, .{ .forward = 1, .jet_ascend = true }, &.{});
    try std.testing.expect(p.pos.y > start.y + 4);
    try std.testing.expect(p.pos.flatLength() > 4);

    const cruise_start = p.pos;
    for (0..60) |_| {
        step(&p, .{ .forward = 1, .jet_ascend = true }, &.{});
        try std.testing.expectApproxEqAbs(jetpack_speed, p.vel.flatLength(), 0.01);
        try std.testing.expectApproxEqAbs(jetpack_climb, p.vel.y, 0.01);
    }
    try std.testing.expectApproxEqAbs(jetpack_speed, p.pos.sub(cruise_start).flatLength(), 0.01);
    try std.testing.expectApproxEqAbs(jetpack_climb, p.pos.y - cruise_start.y, 0.01);

    p.jetpack = false;
    for (0..60) |_| step(&p, .{}, &.{});
    try std.testing.expect(p.vel.y < 0);

    for (0..180) |_| step(&p, .{}, &.{});
    try std.testing.expect(p.grounded);
}

test "jetpack holds altitude on release and powers off on touchdown" {
    var p = Player.spawn(.{ .y = terrain.height(0, 0) });
    p.grounded = true;
    p.jetpack = true;

    for (0..90) |_| step(&p, .{ .jet_ascend = true }, &.{});
    try std.testing.expect(p.pos.y > terrain.height(0, 0) + 15);
    for (0..160) |_| step(&p, .{}, &.{});
    const hover = p.pos.y;
    try std.testing.expect(hover > 5);
    for (0..90) |_| step(&p, .{}, &.{});
    try std.testing.expectApproxEqAbs(hover, p.pos.y, 0.03);

    for (0..180) |_| step(&p, .{ .jet_descend = true }, &.{});
    try std.testing.expect(p.grounded);
    try std.testing.expect(!p.jetpack);
}

test "jetpack recovers beyond the map edge without capping altitude" {
    const edge = terrain.half - radius - skin;
    var p = Player.spawn(.{ .y = 100, .z = terrain.half + 5 });
    p.jetpack = true;
    p.vel.z = jetpack_speed;

    step(&p, .{ .forward = 1, .jet_ascend = true }, &.{});
    try std.testing.expectApproxEqAbs(edge, p.pos.z, 0.001);
    try std.testing.expectEqual(@as(f32, 0), p.vel.z);

    step(&p, .{ .forward = -1, .jet_ascend = true }, &.{});
    try std.testing.expect(p.pos.z < edge);
    try std.testing.expect(p.pos.y > 100);
}

test "a regular jump lifts the player without engaging the jetpack" {
    const ground = terrain.height(0, 0);
    var p = Player.spawn(.{ .y = ground });
    p.grounded = true;

    step(&p, .{ .jump = true }, &.{});
    try std.testing.expect(!p.grounded and !p.jetpack);
    try std.testing.expect(p.pos.y > ground and p.vel.y > 0);
}

test "a round post beside a thin wall never throws the player through the wall" {
    const wall: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = 0, .z = -4 }, .max = .{ .x = 6, .y = 3, .z = 4 } } } };
    const thin: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = 0, .z = -4 }, .max = .{ .x = 0.2, .y = 3, .z = 4 } } } };

    for ([_]map.Piece{ wall, thin }) |side| {
        for ([_]f32{ -0.2, -0.45, -0.7, -0.95 }) |post_x| {
            const pieces = [_]map.Piece{ .{ .shape = .{ .cylinder = .{ .base = .{ .x = post_x }, .radius = 0.2, .height = 3 } } }, side };

            for (0..32) |turn| {
                const angle = @as(f32, @floatFromInt(turn)) * std.math.tau / 32;
                var p = Player.spawn(.{ .x = -0.4, .z = -1.5 });

                for (0..240) |tick| {
                    const was = p.pos;
                    const yaw = if (tick < 90) angle else angle + 0.6 * @sin(@as(f32, @floatFromInt(tick)) * 0.2);

                    step(&p, .{ .forward = 1, .sprint = true, .yaw = yaw }, &pieces);

                    try std.testing.expect(p.pos.sub(was).flatLength() < 0.4);

                    if (@abs(p.pos.z) < 3.5) try std.testing.expect(p.pos.x < 0);

                    if (@abs(p.pos.z) > 3) break;
                }
            }
        }
    }
}

test "a body caught inside a piece leaves by the nearest open face" {
    const pieces = [_]map.Piece{.{ .shape = .{ .box = .{ .min = .{ .x = -8, .z = -1 }, .max = .{ .x = 8, .y = 3, .z = 1 } } } }};
    var p = Player.spawn(.{ .x = 0, .z = 0.8 });

    step(&p, .{ .forward = 1, .yaw = std.math.pi / 2.0 }, &pieces);

    try std.testing.expect(p.pos.z >= 1 + radius);
    try std.testing.expect(@abs(p.pos.x) < 0.5);
}

const flat_run: Input = .{ .forward = 1, .sprint = true, .agile = true, .yaw = std.math.pi / 2.0 };

fn runner(speed: f32) Player {
    const at: Vec3 = .{ .y = terrain.height(0, 0) };
    var p = Player.spawn(at);

    p.grounded = true;
    p.footing = 1;
    p.vel = math.flatDir(flat_run.yaw).scale(speed);

    return p;
}

const test_floor: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = -60, .y = 39, .z = -60 }, .max = .{ .x = 60, .y = 40, .z = 60 } } } };

fn onFloor(speed: f32) Player {
    var p = runner(speed);

    p.pos = .{ .y = 40 };

    return p;
}

fn with(base: Input, crouch: bool, jump: bool) Input {
    var in = base;

    in.crouch = crouch;
    in.jump = jump;

    return in;
}

test "crouching lowers the eye and body, slows the walk and waits for headroom" {
    const roof: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = 2, .y = 41.3, .z = -4 }, .max = .{ .x = 6, .y = 42, .z = 4 } } } };
    const pieces = [_]map.Piece{ test_floor, roof };
    const ahead: Input = .{ .forward = 1, .agile = true, .yaw = std.math.pi / 2.0 };
    var tall = onFloor(0);

    for (0..90) |_| step(&tall, ahead, &pieces);
    try std.testing.expect(tall.pos.x < 2);

    var p = onFloor(0);

    for (0..75) |_| step(&p, with(ahead, true, false), &pieces);
    try std.testing.expect(p.low and !p.slide);
    try std.testing.expectApproxEqAbs(crouch_speed, p.vel.flatLength(), 0.01);
    try std.testing.expectApproxEqAbs(p.pos.y + low_eye, p.eye().y, 0.001);
    try std.testing.expect(p.pos.x > 2.5);

    for (0..20) |_| step(&p, .{ .agile = true }, &pieces);
    try std.testing.expect(p.low and p.pos.x < 6);

    for (0..200) |_| step(&p, ahead, &pieces);
    try std.testing.expect(!p.low and p.pos.x > 6);
}

test "a slide bursts forward, fades out and only boosts again after its rest" {
    const pieces = [_]map.Piece{test_floor};
    var p = onFloor(sprint_speed);

    step(&p, with(flat_run, true, false), &pieces);
    try std.testing.expect(p.slide and p.vel.flatLength() > 10.5 and p.vel.flatLength() <= slide_boost_top);

    var ticks: usize = 1;

    while (p.slide and ticks < 300) : (ticks += 1) step(&p, with(flat_run, true, false), &pieces);

    const seconds = @as(f32, @floatFromInt(ticks)) * dt;

    try std.testing.expect(seconds > 0.8 and seconds < 1.4);
    try std.testing.expect(p.low and p.vel.flatLength() < 4);

    for (0..12) |_| step(&p, flat_run, &pieces);
    try std.testing.expect(p.slide_wait > 0);
    step(&p, with(flat_run, true, false), &pieces);
    try std.testing.expect(p.slide and p.vel.flatLength() <= sprint_speed);

    for (0..150) |_| step(&p, flat_run, &pieces);
    step(&p, with(flat_run, true, false), &pieces);
    try std.testing.expect(p.vel.flatLength() > 10.5);
}

test "walking into a crouch never slides" {
    const pieces = [_]map.Piece{test_floor};
    var p = onFloor(walk_speed);

    step(&p, .{ .forward = 1, .agile = true, .crouch = true, .yaw = flat_run.yaw }, &pieces);
    try std.testing.expect(p.low and !p.slide);
}

test "a slide steers a little and runs further downhill than up" {
    const pieces = [_]map.Piece{test_floor};
    var turned = onFloor(sprint_speed);
    var in = with(flat_run, true, false);

    in.right = 1;
    for (0..30) |_| step(&turned, in, &pieces);

    const angle = std.math.atan2(@abs(turned.vel.z), turned.vel.x);

    try std.testing.expect(angle > 0.25 and angle < 1);

    var speeds: [2]f32 = undefined;

    for ([_]f32{ -0.3, 0.3 }, &speeds) |slope, *out| {
        var p = onFloor(9);

        p.slide = true;

        for (0..20) |_| {
            p.slope = slope;
            glide(&p, .{});
        }

        out.* = p.vel.flatLength();
    }

    try std.testing.expect(speeds[0] > speeds[1] + 2);
    try std.testing.expect(speeds[0] <= slide_top);
}

test "sliding head on into a wall ends the slide" {
    const wall: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = 2, .y = 40, .z = -5 }, .max = .{ .x = 3, .y = 44, .z = 5 } } } };
    const pieces = [_]map.Piece{ test_floor, wall };
    var p = onFloor(sprint_speed);

    for (0..60) |_| {
        step(&p, with(flat_run, true, false), &pieces);
        try std.testing.expect(std.math.isFinite(p.pos.x) and std.math.isFinite(p.pos.z) and p.pos.x < 2);
    }

    try std.testing.expect(p.low and !p.slide);
}

test "jumping out of a slide keeps its speed" {
    const pieces = [_]map.Piece{test_floor};
    var p = onFloor(sprint_speed);

    for (0..6) |_| step(&p, with(flat_run, true, false), &pieces);

    const fast = p.vel.flatLength();

    step(&p, with(flat_run, false, true), &pieces);
    try std.testing.expect(!p.slide and !p.grounded);

    for (0..30) |_| step(&p, flat_run, &pieces);
    try std.testing.expect(p.vel.flatLength() > fast * 0.8 and p.vel.flatLength() > sprint_speed);
}

fn peak(p: *Player, pieces: []const map.Piece) f32 {
    const from = p.pos.y;
    var top: f32 = 0;

    step(p, .{ .agile = true, .jump = true }, pieces);

    while (!p.grounded) {
        top = @max(top, p.pos.y - from);
        step(p, .{ .agile = true }, pieces);
    }

    return top;
}

test "a body that dies in the air falls, keeps its speed, slides and comes to rest" {
    var p = Player.spawn(.{ .y = terrain.height(0, 0) + 6 });

    p.vel = .{ .x = 6, .y = 3 };
    p.jetpack = true;

    var air: f32 = 0;

    for (0..240) |_| {
        limp(&p, &.{});

        if (!p.grounded) air += dt;
    }

    try std.testing.expect(air > 0.7 and air < 1.1);
    try std.testing.expect(p.grounded and p.vel.length() == 0);
    try std.testing.expect(p.pos.x > 5 and p.pos.x < 9);
    try std.testing.expectApproxEqAbs(terrain.height(p.pos.x, p.pos.z), p.pos.y, 0.01);
}

test "back to back jumps get lower until the legs rest" {
    const pieces = [_]map.Piece{test_floor};
    var p = onFloor(0);
    const first = peak(&p, &pieces);
    const second = peak(&p, &pieces);
    const third = peak(&p, &pieces);
    const fourth = peak(&p, &pieces);

    try std.testing.expect(first > 1.4);
    try std.testing.expect(second < first * 0.85 and third < second * 0.85 and fourth < third);
    try std.testing.expect(fourth > 0.6);

    for (0..24) |_| step(&p, .{ .agile = true }, &pieces);
    try std.testing.expectApproxEqAbs(first, peak(&p, &pieces), 0.01);
}

test "a jump pressed just before landing still counts" {
    const pieces = [_]map.Piece{test_floor};

    for ([_]struct { at: f32, jumps: bool }{ .{ .at = 0.35, .jumps = true }, .{ .at = 1.6, .jumps = false } }) |case| {
        var p = onFloor(0);

        p.pos.y += 2;
        p.grounded = false;

        while (p.pos.y - 40 > case.at) step(&p, .{ .agile = true }, &pieces);

        step(&p, .{ .agile = true, .jump = true }, &pieces);

        var rose = false;

        for (0..30) |_| {
            step(&p, .{ .agile = true }, &pieces);

            if (p.vel.y > 5) rose = true;
        }

        try std.testing.expectEqual(case.jumps, rose);
    }
}

test "walls throw the player off twice in one airtime and never from the same side twice" {
    const left: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = -20, .y = 40, .z = -2 }, .max = .{ .x = 20, .y = 60, .z = -1 } } } };
    const right: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = -20, .y = 40, .z = 1 }, .max = .{ .x = 20, .y = 60, .z = 2 } } } };
    const alley = [_]map.Piece{ test_floor, left, right };
    const single = [_]map.Piece{ test_floor, left };

    for ([_][]const map.Piece{ &single, &alley }, [_]u8{ 1, 2 }) |pieces, most| {
        var p = onFloor(0);
        var jumped: u8 = 0;
        var top: f32 = 0;

        p.pos.z = -0.6;
        step(&p, .{ .agile = true, .jump = true }, pieces);

        for (0..90) |tick| {
            step(&p, .{ .agile = true, .jump = tick % 6 == 5 }, pieces);

            if (p.wall_jumped) jumped += 1;
            if (p.grounded) break;

            top = @max(top, p.pos.y - 40);
            try std.testing.expect(p.pos.z > -1 and (most == 1 or p.pos.z < 1));
        }

        try std.testing.expectEqual(most, jumped);
        try std.testing.expect(top > 1.6 and top < 5);
        try std.testing.expect(p.grounded and p.walls == 0);
    }
}

test "turning while strafing in the air gains speed up to a limit" {
    var p = Player.spawn(.{ .y = 400 });

    p.vel = .{ .x = 0, .z = -8 };

    var yaw: f32 = std.math.atan2(p.vel.x, p.vel.z);
    var most: f32 = 0;

    for (0..600) |_| {
        p.pos.y = 400;
        p.vel.y = 0;
        yaw -= 0.08;
        step(&p, .{ .right = 1, .agile = true, .yaw = yaw }, &.{});
        most = @max(most, p.vel.flatLength());
    }

    try std.testing.expect(most > 8.8 and most <= strafe_top + 0.01);
}

test "holding a wall slows the fall for under a second" {
    const wall: map.Piece = .{ .shape = .{ .box = .{ .min = .{ .x = 1, .y = 40, .z = -5 }, .max = .{ .x = 2, .y = 70, .z = 5 } } } };
    const pieces = [_]map.Piece{ test_floor, wall };
    var p = Player.spawn(.{ .x = 0.6, .y = 50 });
    var held: usize = 0;

    for (0..120) |_| {
        step(&p, .{ .forward = 1, .agile = true, .grip = true, .yaw = std.math.pi / 2.0 }, &pieces);

        if (p.gripping) held += 1;
    }

    const seconds = @as(f32, @floatFromInt(held)) * dt;

    try std.testing.expect(seconds > 0.8 and seconds < 1);
    try std.testing.expect(p.pos.y < 46);
}

test "random agile input stays inside a closed room" {
    try randomRoom(false);
}

test "parkour: random movement stays inside a closed room" {
    try randomRoom(true);
}

fn randomRoom(traversal: bool) !void {
    const pieces = [_]map.Piece{
        test_floor,
        .{ .shape = .{ .box = .{ .min = .{ .x = -6, .y = 40, .z = -6 }, .max = .{ .x = -5, .y = 60, .z = 6 } } } },
        .{ .shape = .{ .box = .{ .min = .{ .x = 5, .y = 40, .z = -6 }, .max = .{ .x = 6, .y = 60, .z = 6 } } } },
        .{ .shape = .{ .box = .{ .min = .{ .x = -6, .y = 40, .z = -6 }, .max = .{ .x = 6, .y = 60, .z = -5 } } } },
        .{ .shape = .{ .box = .{ .min = .{ .x = -6, .y = 40, .z = 5 }, .max = .{ .x = 6, .y = 60, .z = 6 } } } },
        .{ .shape = .{ .box = .{ .min = .{ .x = -2, .y = 41.3, .z = -2 }, .max = .{ .x = 2, .y = 41.6, .z = 2 } } } },
    };
    var prng = std.Random.DefaultPrng.init(11);
    const random = prng.random();
    var p = onFloor(0);
    var in: Input = .{ .agile = true };

    p.pos.x = 3.5;

    for (0..40000) |tick| {
        if (tick % 9 == 0) in = .{ .traversal = traversal, .forward = random.float(f32) * 2 - 1, .right = random.float(f32) * 2 - 1, .agile = true, .sprint = random.boolean(), .jump = random.boolean(), .crouch = random.boolean(), .grip = random.boolean(), .yaw = random.float(f32) * std.math.tau };

        step(&p, in, &pieces);
        try std.testing.expect(std.math.isFinite(p.vel.x + p.vel.y + p.vel.z));
        try std.testing.expect(@abs(p.pos.x) < 5 and @abs(p.pos.z) < 5 and p.pos.y >= 40 - skin and p.pos.y < 59);
        try std.testing.expect(solidFor(&pieces, p.pos, p.tall()) == false);
        try std.testing.expect(p.vel.flatLength() < slide_top + 0.1);
    }
}

const park_run = Input{ .agile = true, .traversal = true, .forward = 1 };
const park_stop = Input{ .agile = true, .traversal = true };
const ledge_piece = map.Piece{ .shape = .{ .box = .{ .min = .{ .x = -4, .y = 40, .z = 1 }, .max = .{ .x = 4, .y = 42.59, .z = 5 } } } };
const high_wall = map.Piece{ .shape = .{ .box = .{ .min = .{ .x = -4, .y = 40, .z = 1 }, .max = .{ .x = 4, .y = 50, .z = 5 } } } };

fn parkLaunch(pieces: []const map.Piece) Player {
    var p = onFloor(0);
    p.pos.z = -1;
    p.vel.z = 7;
    step(&p, with(park_run, false, true), pieces);
    return p;
}

test "parkour: grab, hang, mantle, buffer a jump or queue a superglide" {
    const course = [_]map.Piece{ test_floor, ledge_piece };
    var from = parkLaunch(&course);
    for (0..48) |_| {
        step(&from, park_run, &course);
        if (from.parkour.mode == .hang) break;
    }
    try std.testing.expectEqual(parkour.Mode.hang, from.parkour.mode);
    const held = from.pos;
    for (0..30) |_| step(&from, park_stop, &course);
    try std.testing.expectEqual(held, from.pos);
    for (0..4) |kind| {
        var p = from;
        step(&p, park_run, &course);
        try std.testing.expectEqual(parkour.Mode.mantle, p.parkour.mode);
        for (0..20) |n| {
            const before = p.pos;
            const chord = kind == 2 and n == 3;
            step(&p, with(park_run, chord or (kind == 3 and n == 6), chord or (kind == 1 and n == 18) or (kind == 3 and n == 3)), &course);
            try std.testing.expect(!solidFor(&course, p.pos, p.tall()));
            try std.testing.expect(before.distance(p.pos) < 0.41);
        }
        try std.testing.expect(p.pos.z > 1 + radius);
        if (kind == 0) {
            try std.testing.expect(p.grounded and !p.gripping);
            try std.testing.expectApproxEqAbs(@as(f32, 42.59), p.pos.y, 0.002);
        } else if (kind == 1) {
            try std.testing.expect(p.vel.y > 5 and p.parkour.glide == 0);
        } else {
            try std.testing.expectApproxEqAbs(@as(f32, 12.4), p.vel.z, 0.002);
            try std.testing.expect(p.vel.y > 3 and p.parkour.glide > 0 and p.low);
        }
    }
    for (0..50) |_| step(&from, park_stop, &course);
    try std.testing.expect(!from.gripping and from.vel.y < 0);
}

test "parkour: no grab under an overhang or when the landing is blocked" {
    for ([_]f32{ -1, 1.1 }) |front| {
        const roof = map.Piece{ .shape = .{ .box = .{ .min = .{ .x = -2, .y = 43.6, .z = front }, .max = .{ .x = 2, .y = 52, .z = 3 } } } };
        const course = [_]map.Piece{ test_floor, ledge_piece, roof };
        var p = parkLaunch(&course);
        for (0..105) |_| {
            step(&p, park_run, &course);
            try std.testing.expect(p.parkour.mode != .hang and p.parkour.mode != .mantle);
            try std.testing.expect(!solidFor(&course, p.pos, p.tall()));
        }
        try std.testing.expect(p.pos.z < 1);
    }
}

test "parkour: a climb speeds up, falls when released and each face is climbed once per airtime" {
    const course = [_]map.Piece{ test_floor, high_wall };
    var p = parkLaunch(&course);

    for (0..30) |_| step(&p, park_run, &course);

    try std.testing.expectEqual(parkour.Mode.climb, p.parkour.mode);
    try std.testing.expect(p.vel.y > 3.5 and p.vel.y <= 3.8);

    for (0..9) |_| step(&p, park_stop, &course);

    try std.testing.expectEqual(parkour.Mode.climb, p.parkour.mode);
    try std.testing.expectApproxEqAbs(@as(f32, 3.8 - 1.5), p.vel.y, 0.05);

    var fall = p;

    step(&fall, with(park_run, true, false), &course);
    try std.testing.expect(!fall.gripping and fall.vel.y > 2);

    var effort = p;
    var left: usize = 0;

    while (effort.gripping and left < 90) : (left += 1) step(&effort, park_run, &course);

    try std.testing.expect(left < 60 and !effort.wall_jumped);
    try std.testing.expectApproxEqAbs(@as(f32, -1.65), effort.vel.z, 0.01);
    try std.testing.expect(effort.vel.y > 4.5);

    step(&p, with(park_run, false, true), &course);
    try std.testing.expect(p.wall_jumped and p.vel.z < -6);

    for (0..18) |_| step(&p, park_run, &course);

    try std.testing.expect(p.vel.z < -6);

    p.pos.z = 0.64;
    p.vel = .{};
    p.parkour.rest = 0;
    step(&p, park_run, &course);
    try std.testing.expect(!p.gripping);
}

test "parkour: a wall jump is highest just under where the wall was caught" {
    const course = [_]map.Piece{ test_floor, high_wall };

    for ([_]f32{ -0.8, -0.5, 0, 0.5, 0.8 }, [_]f32{ 2.5, 7, 6, 5, 3 }) |rise, up| {
        var p = parkLaunch(&course);

        for (0..16) |_| step(&p, park_run, &course);

        try std.testing.expectEqual(parkour.Mode.climb, p.parkour.mode);
        p.parkour.attach_y = p.pos.y - rise * 0.9999;
        step(&p, with(park_run, false, true), &course);
        try std.testing.expectApproxEqAbs(up, p.vel.y, 0.01);
    }
}

test "parkour: backing up is slower on foot and never in the air" {
    const course = [_]map.Piece{test_floor};

    for ([_]bool{ false, true }) |traversal| {
        for ([_]bool{ false, true }) |walking| {
            for ([_]f32{ -1, 0, 1 }) |side| {
                var pace: [2]f32 = undefined;

                for (&pace, [_]f32{ 1, -1 }) |*out, forward| {
                    var p = onFloor(0);

                    p.pos.x = 0;

                    for (0..60) |_| step(&p, .{ .agile = true, .traversal = traversal, .walk = walking, .forward = forward, .right = side }, &course);

                    out.* = p.vel.flatLength();

                    const before = p.vel.flatLength();

                    step(&p, .{ .agile = true, .traversal = traversal, .walk = walking, .forward = forward, .right = side, .jump = true }, &course);
                    try std.testing.expectApproxEqAbs(before, p.vel.flatLength(), 0.05);
                }

                try std.testing.expectApproxEqAbs(backward_speed, pace[1] / pace[0], 0.01);
            }
        }
    }
}

test "parkour: sprint is faster than running, and only forwards" {
    const course = [_]map.Piece{test_floor};
    const cases = [_]struct { in: Input, pace: f32 }{
        .{ .in = .{ .forward = 1 }, .pace = 7 },
        .{ .in = .{ .forward = 1, .sprint = true }, .pace = parkour.sprint_speed },
        .{ .in = .{ .forward = 1, .sprint = true, .aiming = true }, .pace = 4.6 },
        .{ .in = .{ .right = 1, .sprint = true }, .pace = 7 },
        .{ .in = .{ .forward = -1, .sprint = true }, .pace = 7 * backward_speed },
    };

    for (cases) |case| {
        var p = onFloor(0);
        var in = case.in;

        p.pos.x = 0;
        in.agile = true;
        in.traversal = true;

        for (0..90) |_| step(&p, in, &course);

        try std.testing.expectApproxEqAbs(case.pace, p.vel.flatLength(), 0.01);

        if (!case.in.sprint or case.in.forward <= 0 or case.in.aiming) continue;

        in.crouch = true;
        step(&p, in, &course);
        try std.testing.expect(p.slide and p.vel.flatLength() > parkour.sprint_speed + 1.4);
    }
}

test "parkour: landing slides carry speed, cooldown and held bunny hops respect fatigue" {
    const course = [_]map.Piece{test_floor};
    var p = onFloor(0);
    for (0..32) |_| step(&p, park_run, &course);
    try std.testing.expectApproxEqAbs(@as(f32, 7), p.vel.z, 0.001);
    step(&p, with(park_run, true, false), &course);
    try std.testing.expect(p.slide and p.vel.z > 8.5);
    step(&p, with(park_run, true, true), &course);
    try std.testing.expect(!p.slide and p.vel.z > 8.5 and p.vel.y == 5.3);
    for (0..90) |_| {
        step(&p, with(park_run, false, true), &course);
        if (p.grounded) break;
    }
    try std.testing.expect(p.grounded);
    step(&p, with(park_run, false, true), &course);
    try std.testing.expectApproxEqAbs(@as(f32, 5.3 * @sqrt(0.31)), p.vel.y, 0.001);
    for (0..105) |_| step(&p, park_run, &course);
    step(&p, with(park_run, false, true), &course);
    try std.testing.expectEqual(@as(f32, 5.3), p.vel.y);
    p = onFloor(4);
    p.parkour.flight = 0.2;
    step(&p, with(park_stop, true, false), &course);
    try std.testing.expect(p.slide and p.vel.x > 5.5);
    const speed = p.vel.x;
    step(&p, park_stop, &course);
    step(&p, with(park_stop, true, false), &course);
    try std.testing.expect(p.vel.x < speed);
}

test "parkour: taps after a jump redirect speed without adding any" {
    const course = [_]map.Piece{test_floor};
    var p = onFloor(7);
    var taps = parkour.Taps{};

    taps.press(.wheel, 0, 0, 0);
    taps.leap();

    for (0..50) |_| taps.press(.wheel, 0, 0, 0);

    try std.testing.expectEqual(@as(u8, 5), taps.count);

    var early = p;
    var input = park_stop;
    var approach = parkour.Taps{};

    approach.press(.wheel, 0, 0, 0);
    approach.leap();
    input.taps = &approach;
    step(&early, input, &course);
    try std.testing.expectApproxEqAbs(@as(f32, 0), early.vel.z, 0.001);

    input.taps = &taps;
    step(&p, input, &course);
    try std.testing.expectApproxEqAbs(@as(f32, 7), p.vel.flatLength(), 0.001);
    try std.testing.expect(p.vel.z > 5);

    for (0..24) |_| step(&p, park_stop, &course);

    const v = p.vel;

    taps.jump = false;
    step(&p, input, &course);
    try std.testing.expectApproxEqAbs(v.x, p.vel.x, 0.001);
    try std.testing.expectApproxEqAbs(v.z, p.vel.z, 0.001);
}

test "parkour: turning with a held strafe bends the flight and keeps its speed" {
    const course = [_]map.Piece{test_floor};
    var p = onFloor(0);

    p.pos.y += 20;
    p.grounded = false;
    p.coyote = 0;
    p.vel = .{ .z = 7 };

    var input = park_stop;

    input.right = -1;
    step(&p, input, &course);

    const before = p.vel;

    for (0..20) |_| {
        input.yaw += 0.03;
        step(&p, input, &course);
    }

    const turned = std.math.atan2(p.vel.x, p.vel.z) - std.math.atan2(before.x, before.z);

    try std.testing.expect(turned > 0.1 and turned < 0.35);
    try std.testing.expectApproxEqAbs(before.flatLength(), p.vel.flatLength(), 0.05);
}

test "parkour: a stick can reverse a strafe in the air without gaining speed" {
    const course = [_]map.Piece{test_floor};
    var p = onFloor(7);

    p.pos.y += 20;
    p.grounded = false;
    p.coyote = 0;

    for (0..30) |_| {
        step(&p, .{ .agile = true, .traversal = true, .stick = true, .right = 1 }, &course);
        try std.testing.expect(p.vel.flatLength() <= 7.001);
    }

    try std.testing.expect(p.vel.x < -6.5);
}

test "parkour: jumping onto a rising step stays airborne and wheel lockout uses press time" {
    const step_up = map.Piece{ .shape = .{ .box = .{ .min = .{ .x = -2, .y = 40, .z = radius + 0.03 }, .max = .{ .x = 2, .y = 40.05, .z = 3 } } } };
    var p = onFloor(0);
    p.vel.z = 7;
    step(&p, with(park_run, false, true), &.{ test_floor, step_up });
    try std.testing.expect(p.vel.y > 5 and !p.grounded);
    const course = [_]map.Piece{ test_floor, high_wall };
    p = parkLaunch(&course);
    for (0..6) |_| step(&p, park_run, &course);
    const taps = parkour.Taps{ .jump = true };
    var input = park_run;
    input.taps = &taps;
    step(&p, input, &course);
    for (0..10) |_| step(&p, park_run, &course);
    try std.testing.expect(p.gripping and !p.wall_jumped);
    step(&p, input, &course);
    try std.testing.expect(p.wall_jumped and !p.gripping);
}
