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
const skin: f32 = 0.002;
const max_nudge: f32 = 0.4;
const max_eject: f32 = 3;
pub const kill_y: f32 = -20;

pub const Input = struct {
    forward: f32 = 0,
    right: f32 = 0,
    walk_pace: f32 = walk_speed,
    jump: bool = false,
    jet_ascend: bool = false,
    jet_descend: bool = false,
    aiming: bool = false,
    sprint: bool = false,
    yaw: f32 = 0,
    pitch: f32 = 0,
};

pub const Player = struct {
    pos: Vec3,
    vel: Vec3 = .{},
    grounded: bool = false,
    coyote: f32 = 0,
    boost: bool = false,
    launched: bool = false,
    jetpack: bool = false,
    hover_y: ?f32 = null,

    pub fn spawn(at: Vec3) Player {
        return .{ .pos = at };
    }

    pub fn eye(p: Player) Vec3 {
        return p.pos.add(.{ .y = eye_height });
    }

    pub fn center(p: Player) Vec3 {
        return p.pos.add(.{ .y = height / 2 });
    }
};

fn footprint(pos: Vec3) geom.Rect {
    return geom.Rect.around(pos, radius);
}

fn blocks(piece: map.Piece, pos: Vec3) bool {
    const top = piece.shape.topOver(footprint(pos)) orelse return false;

    if (top <= pos.y + step_height) return false;

    return pos.y + height > piece.shape.bottom() and pos.y < top;
}

fn blockedBy(pieces: []const map.Piece, pos: Vec3) ?map.Piece {
    var near = grid.rect(pieces, footprint(pos));

    while (near.next()) |piece| {
        if (blocks(piece.*, pos)) return piece.*;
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
        const clean = e.length() < max_eject and blockedBy(pieces, p.pos.add(e)) == null;
        const cost = e.length() + @as(f32, if (clean) 0 else 100);

        if (cost >= least) continue;

        least = cost;
        best = e;
    }

    p.pos = p.pos.add(best);
}

pub fn solidAt(pieces: []const map.Piece, pos: Vec3) bool {
    var near = grid.rect(pieces, footprint(pos));

    while (near.next()) |piece_ref| {
        const piece = piece_ref.*;
        const top = piece.shape.topOver(footprint(pos)) orelse continue;

        if (pos.y + height > piece.shape.bottom() and pos.y < top - skin) return true;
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

fn ceilingAbove(pieces: []const map.Piece, pos: Vec3) f32 {
    var lowest: f32 = 1e9;
    const head = pos.y + height;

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

fn moveHorizontal(p: *Player, pieces: []const map.Piece, along_x: bool, delta: f32) void {
    if (delta == 0) return;

    const from = p.pos;
    var pushed = false;

    if (along_x) p.pos.x += delta else p.pos.z += delta;

    var near = grid.rect(pieces, geom.Rect.around(p.pos, radius + 1));

    while (near.next()) |piece_ref| {
        const piece = piece_ref.*;
        if (!blocks(piece, p.pos)) continue;

        pushOut(p, piece, along_x, delta);
        pushed = true;
    }

    if (pushed and (p.pos.sub(from).flatLength() > @abs(delta) + max_nudge or blockedBy(pieces, p.pos) != null)) {
        p.pos = from;

        if (along_x) p.vel.x = 0 else p.vel.z = 0;

        if (blockedBy(pieces, from)) |piece| eject(p, pieces, piece);

        return;
    }

    if (p.jetpack or !adrift(pieces, p.pos) or adrift(pieces, from)) return;

    p.pos = from;

    if (along_x) p.vel.x = 0 else p.vel.z = 0;
}

pub fn approachFlat(vel: Vec3, target: Vec3, max_delta: f32) Vec3 {
    const dx = target.x - vel.x;
    const dz = target.z - vel.z;
    const gap = @sqrt(dx * dx + dz * dz);

    if (gap <= max_delta) return .{ .x = target.x, .y = vel.y, .z = target.z };

    const k = max_delta / gap;

    return .{ .x = vel.x + dx * k, .y = vel.y, .z = vel.z + dz * k };
}

fn keepJetpackInside(p: *Player) void {
    const edge = terrain.half - radius - skin;
    const x = std.math.clamp(p.pos.x, -edge, edge);
    const z = std.math.clamp(p.pos.z, -edge, edge);

    if (x != p.pos.x and p.vel.x * p.pos.x > 0) p.vel.x = 0;
    if (z != p.pos.z and p.vel.z * p.pos.z > 0) p.vel.z = 0;

    p.pos.x = x;
    p.pos.z = z;
}

pub fn step(p: *Player, input: Input, pieces: []const map.Piece) void {
    const forward = math.flatDir(input.yaw);
    const right = forward.cross(math.up);
    var wish = forward.scale(input.forward).add(right.scale(input.right));

    if (wish.length() > 1) wish = wish.normalize();

    const speed = if (p.jetpack) jetpack_speed else if (!input.aiming and input.sprint and input.forward > 0.3) sprint_speed else input.walk_pace;
    const target = wish.scale(speed);
    const accel = if (p.grounded) ground_accel else air_accel;
    const was_grounded = p.grounded;

    p.launched = false;
    if (p.jetpack) {
        p.boost = false;
        p.coyote = 0;
        p.vel = approachFlat(p.vel, target, jetpack_steer_accel * dt);
        keepJetpackInside(p);
    } else if (p.boost and !p.grounded) {
        p.vel.x += wish.x * jumppads.steer * dt;
        p.vel.z += wish.z * jumppads.steer * dt;
    } else if (p.grounded or p.vel.flatLength() <= speed) {
        p.vel = approachFlat(p.vel, target, accel * dt);
    } else {
        const before = p.vel.flatLength();
        const pushed: Vec3 = .{ .x = p.vel.x + wish.x * air_accel * dt, .z = p.vel.z + wish.z * air_accel * dt };
        const keep = before * (1 - air_drag * dt) / @max(pushed.flatLength(), 0.001);

        p.vel.x = pushed.x * @min(1, keep);
        p.vel.z = pushed.z * @min(1, keep);
    }

    const jumping = !p.jetpack and input.jump and (p.grounded or p.coyote > 0) and p.vel.y <= 0.001;

    if (jumping) {
        p.vel.y = jump_speed;
        p.coyote = 0;
    }

    if (!p.jetpack) p.vel.y = @max(p.vel.y - gravity * dt, -max_fall);
    p.grounded = false;

    moveHorizontal(p, pieces, true, p.vel.x * dt);
    moveHorizontal(p, pieces, false, p.vel.z * dt);
    if (p.jetpack) keepJetpackInside(p);

    const stand = groundUnder(pieces, p.pos, p.pos.y + step_height);

    if (stand > p.pos.y) {
        const lifted: Vec3 = .{ .x = p.pos.x, .y = stand, .z = p.pos.z };

        if (!solidAt(pieces, lifted)) {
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
        const ceiling = ceilingAbove(pieces, p.pos);

        if (p.jetpack) p.grounded = false;
        p.pos.y += dy;

        if (p.pos.y + height > ceiling) {
            p.pos.y = ceiling - height - skin;
            p.vel.y = 0;
        }
    } else {
        const ground = groundUnder(pieces, p.pos, p.pos.y + skin);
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

    if (p.grounded) {
        p.boost = false;
        if (!p.jetpack) padLaunch(p);
    }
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
