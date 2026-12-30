const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const ships = @import("ships.zig");
const air = @import("air.zig");
const jetmode = @import("jetmode.zig");
const game_mod = @import("game.zig");

const arms = @import("arms.zig");
const jetarms = @import("jetarms.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");

const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;

var clock: f32 = 0;
var frame: u32 = 0;
var placed = false;
var mouse: [2]f32 = .{ 400, 400 };
var injected: [128]bool = @splat(false);
var injecting = false;

fn send(kind: c_uint, a: c_int, b: c_int) void {
    var e = std.mem.zeroes(rl.AutomationEvent);

    e.type = kind;
    e.params[0] = a;
    e.params[1] = b;
    rl.PlayAutomationEvent(e);
}

fn started() bool {
    return jetmode.active or air.seat != null;
}

fn codeOf(c: u8) c_int {
    return switch (c) {
        '_' => rl.KEY_SPACE,
        '^' => rl.KEY_LEFT_SHIFT,
        '!' => rl.KEY_LEFT_CONTROL,
        '<' => rl.KEY_LEFT,
        '>' => rl.KEY_RIGHT,
        else => c,
    };
}

pub fn feed(g: *Game, dt: f32) void {
    const flight = started();
    if (!flight and (ships.seat == null or std.c.getenv("DF_SHIPLOG") == null)) return release();

    clock += dt;

    if (ships.seat) |i| ships.ships[i].hp = ships.ships[i].spec().hp;

    if (flight) {
        place(g);
        if (std.c.getenv("DF_CHASE") != null) return chase(g);
    }

    const spec = std.mem.sliceTo(std.c.getenv("DF_KEYS") orelse return, 0);
    var down: [128]bool = @splat(false);
    var it = std.mem.tokenizeScalar(u8, spec, ',');

    while (it.next()) |step| {
        var part = std.mem.tokenizeScalar(u8, step, ':');
        const from = std.fmt.parseFloat(f32, part.next() orelse continue) catch continue;
        const to = std.fmt.parseFloat(f32, part.next() orelse continue) catch continue;
        const keys = part.next() orelse continue;

        if (clock < from or clock >= to) continue;

        if (keys[0] == 'm') {
            mouse[0] += dt * (std.fmt.parseFloat(f32, part.next() orelse "0") catch 0);
            mouse[1] += dt * (std.fmt.parseFloat(f32, part.next() orelse "0") catch 0);
            send(7, @intFromFloat(mouse[0]), @intFromFloat(mouse[1]));

            continue;
        }

        for (keys) |k| down[k & 127] = true;
    }

    press(&down);
}

// The flight clock also runs during ordinary play. Only release inputs
// pressed by DF_KEYS or DF_CHASE, once, when leaving the aircraft.
pub fn release() void {
    if (injecting) press(&@splat(false));
}

fn applyButton(k: u8, code: c_int, want: bool, is_mouse: bool) void {
    if (!want and !injected[k]) return;

    const held = if (is_mouse) rl.IsMouseButtonDown(code) else rl.IsKeyDown(code);

    if (want and !held) {
        send(if (is_mouse) 6 else 2, code, 0);
        injected[k] = true;
    } else if (!want) {
        if (held) send(if (is_mouse) 5 else 1, code, 0);
        injected[k] = false;
    }

    injecting = injecting or injected[k];
}

fn press(down: *const [128]bool) void {
    injecting = false;
    for ("WASDQEGXC_^!<>") |k| applyButton(k, codeOf(k), down[k], false);
    for ([_]u8{ 'l', 'r' }, 0..) |k, b| applyButton(k, @intCast(b), down[k], true);
}

var prey: ?usize = null;
var said: f32 = 0;

fn quarry(g: *const Game, from: Vec3) ?Vec3 {
    if (jetmode.active) return if (jetmode.fight.lead(shared.jetfight.you, jetmode.me().want orelse return null)) |p| p else jetmode.fight.fighters[jetmode.me().want.?].fly.pos;

    if (prey) |k| if (arms.targetPos(g, arms.targetAt(k)) == null) {
        prey = null;
    };

    if (prey == null) {
        var best: f32 = 1e9;

        for (0..arms.target_count) |k| {
            const t = arms.targetAt(k);
            const who = captains.pilotOf(t) orelse continue;

            if (who == game_mod.you or (std.c.getenv("DF_CHASEJET") != null and t != .jet)) continue;

            const p = arms.targetPos(g, t) orelse continue;
            const d = p.distance(from) + (if (t == .jet) @as(f32, -1200) else 0);

            if (d < best) {
                best = d;
                prey = k;
            }
        }
    }

    return arms.targetPos(g, arms.targetAt(prey orelse return null));
}

fn chase(g: *Game) void {
    var down: [128]bool = @splat(false);

    defer press(&down);

    down['W'] = true;

    const pos = if (jetmode.active) jetmode.me().fly.pos else air.crafts[air.seat.?].center();
    const fwd = if (jetmode.active) jetmode.me().fly.fwd else air.crafts[air.seat.?].forward();
    const at = quarry(g, pos) orelse return;
    const to = at.sub(pos);
    const side = air.wrapped(std.math.atan2(to.x, to.z) - std.math.atan2(fwd.x, fwd.z));
    const rise = std.math.atan2(to.y, to.flatLength()) - std.math.asin(std.math.clamp(fwd.y, -1, 1));
    const locked = if (jetmode.active) jetmode.me().lock.full else jetarms.locked();
    const near = @abs(side) < 0.12 and @abs(rise) < 0.12;

    down['A'] = side > 0.06;
    down['D'] = side < -0.06;
    down['_'] = rise > 0.05 and @abs(side) < 1.2;
    down['!'] = rise < -0.05 and @abs(side) < 1.2 and to.y < 0;
    down['l'] = near and to.length() < 1000;
    down['r'] = locked and near and @mod(clock, 3) < 0.2;
    down['S'] = near and to.length() < 160;

    if (down['S']) down['W'] = false;

    if (clock > said) {
        said = clock + 1;
        std.debug.print("CHASE {d:.1} d {d:.0} side {d:.2} rise {d:.2} lock {} kills {d}\n", .{ clock, to.length(), side, rise, locked, if (jetmode.active) jetmode.fight.score[jetmode.me().side] else battle.score(game_mod.you) });
    }
}

fn place(g: *Game) void {
    if (placed) return;

    const raw = std.c.getenv("DF_JETAT") orelse return;
    var v: [5]f32 = .{ 0, 100, 0, 0, 80 };
    var it = std.mem.tokenizeScalar(u8, std.mem.sliceTo(raw, 0), ',');

    for (&v) |*x| x.* = std.fmt.parseFloat(f32, it.next() orelse break) catch 0;

    if (clock < 1) return;

    placed = true;

    const at: shared.math.Vec3 = .{ .x = v[0], .y = v[1], .z = v[2] };

    if (jetmode.active) {
        jetmode.me().fly = shared.jetflight.place(at, shared.math.flatDir(v[3]), v[4]);
        jetmode.aim = shared.math.flatDir(v[3]);

        return;
    }

    const a = &air.crafts[air.seat.?];

    a.pos = at;
    a.prev = at;
    a.yaw = v[3];
    a.pitch = 0;
    a.roll = 0;
    a.speed = v[4];
    a.grounded = v[4] == 0;
    a.throttle = if (a.grounded) 0 else 1;
    if (std.c.getenv("DF_TEST_JETFUEL")) |value| {
        const gas = std.fmt.parseFloat(f32, std.mem.span(value)) catch 1;
        @import("jetarms.zig").fuel[air.seat.?] = std.math.clamp(gas, 0, 1);
    }
    g.yaw = v[3];
    g.pitch = -0.1;
}

pub fn write(cam: rl.Camera3D) void {
    if (ships.seat) |i| {
        if (std.c.getenv("DF_SHIPLOG") == null) return;
        const s = ships.ships[i];
        const yaw = std.math.atan2(cam.target.x - cam.position.x, cam.target.z - cam.position.z);
        const deg = std.math.deg_per_rad;

        std.debug.print("SL {d:.3} {d:.1} {d:.2} {d:.2} {d:.2} {d:.2} {d:.2} {d:.2} {d:.2} {d:.2} {d:.2} {d:.1} {d:.1} {d:.1} {d:.2} {d:.2}\n", .{ clock, s.ahead * 3.6, s.rudder, s.spin * deg, s.heel * deg, s.yaw * deg, air.wrapped(yaw - s.yaw) * deg, cam.fovy, s.trim * deg, s.pos.y - ships.levelAt(s.pos.x, s.pos.z), s.slam, s.pos.x, s.pos.z, cam.position.y, s.stuck, s.fuel });
        return;
    }
    if (!started() or std.c.getenv("DF_JETLOG") == null) return;

    frame += 1;

    const eye: shared.math.Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const pos = if (jetmode.active) jetmode.me().fly.pos else air.crafts[air.seat orelse return].center();
    const fwd = if (jetmode.active) jetmode.me().fly.fwd else air.crafts[air.seat.?].forward();
    const speed = if (jetmode.active) jetmode.me().fly.speed else air.crafts[air.seat.?].speed;
    const roll = if (jetmode.active) jetmode.me().fly.bank() else air.crafts[air.seat.?].roll;
    const deg = std.math.deg_per_rad;
    const look: shared.math.Vec3 = .{ .x = cam.target.x - eye.x, .y = cam.target.y - eye.y, .z = cam.target.z - eye.z };

    std.debug.print("JL {d:.3} {d:.1} {d:.2} {d:.2} {d:.2} {d:.2} {d:.2} {d:.1} {d:.1} {d:.1} {d:.1} {d:.2}\n", .{ clock, speed * 3.6, std.math.atan2(fwd.x, fwd.z) * deg, std.math.asin(std.math.clamp(fwd.y, -1, 1)) * deg, roll * deg, cam.fovy, pos.distance(eye), pos.y - @max(0, shared.terrain.height(pos.x, pos.z)), pos.x, pos.y, pos.z, std.math.atan2(look.x, look.z) * deg });
}
