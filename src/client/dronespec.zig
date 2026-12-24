const std = @import("std");
const shared = @import("shared");
const game_mod = @import("game.zig");
const tape = @import("dronetape.zig");
const dronemode = @import("dronemode.zig");
const dronematch = @import("dronematch.zig");
const dronecrash = @import("dronecrash.zig");

const math = shared.math;
const movement = shared.movement;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const View = game_mod.View;

const back: f32 = 2.4;
const rise: f32 = 0.75;

pub var on = false;
pub var who: usize = 1;

var ahead: Vec3 = .{ .z = 1 };
var spot: Vec3 = .{};
var fresh = true;

pub fn stop() void {
    on = false;
    fresh = true;
}

pub fn spent() bool {
    const me = &dronematch.fighters[0];

    return me.out or (!dronematch.online and !dronematch.mayRespawn());
}

fn follows(i: usize, allies: bool) bool {
    return i != 0 and i < dronematch.count and dronematch.alive(i) and (!allies or !dronematch.enemy(0, i));
}

fn find(from: usize, dir: i32, allies: bool) ?usize {
    const n: i32 = @intCast(dronematch.count);

    if (n < 2) return null;

    var i: i32 = @intCast(from);

    for (0..@intCast(n)) |_| {
        i = @mod(i + dir, n);

        if (follows(@intCast(i), allies)) return @intCast(i);
    }

    return null;
}

pub fn step(dir: i32) void {
    if (!on) return;

    const to = find(who, dir, true) orelse find(who, dir, false) orelse return;

    if (to != who) fresh = true;

    who = to;
}

pub fn update(g: *const Game, dt: f32) void {
    if (on and dronematch.over() and !dronematch.settled()) return;

    if (!dronemode.state.destroyed or dronematch.over() or !dronematch.on() or dronemode.down_for < dronecrash.card_after or !spent()) return stop();

    if (!on or !follows(who, false)) {
        who = find(0, 1, true) orelse find(0, 1, false) orelse return stop();
        fresh = true;
    }

    on = true;

    const st = &dronematch.fighters[who].state;
    const at = st.prev.lerp(st.pos, g.accumulator / movement.dt);
    const want = math.lookDir(st.yaw, st.pitch * 0.4);

    ahead = if (fresh) want else ahead.lerp(want, 1 - @exp(-dt * 5)).normalize();
    spot = at;
    fresh = false;
}

pub fn view() View {
    const eye = tape.boom(spot, spot.sub(ahead.scale(back)).add(.{ .y = rise }));
    const look = spot.add(ahead.scale(1.5)).add(.{ .y = 0.15 }).sub(eye).normalize();
    const side = look.cross(math.up).normalize();

    return .{ .eye = eye, .forward = look, .right = side, .up = side.cross(look), .muzzle = spot };
}

test "the camera never follows your own wreck" {
    const was = dronematch.count;

    defer dronematch.count = was;

    dronematch.count = 1;

    try std.testing.expect(find(0, 1, false) == null);
    try std.testing.expect(!follows(0, false));
}
