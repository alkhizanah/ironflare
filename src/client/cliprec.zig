const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const game_mod = @import("game.zig");
const sniper = @import("sniper.zig");
const touch_mod = @import("touch.zig");
const parry = @import("parry.zig");

const Vec3 = shared.math.Vec3;
const Game = game_mod.Game;
const View = game_mod.View;
const Controls = game_mod.Controls;

pub var step: f32 = 1.0 / 30.0;

var warm: u32 = 90;
const Span = struct { from: u32, to: u32 };

pub var active = false;
var frames: u32 = 0;
var frame: u32 = 0;
var fires: [16]u32 = undefined;
var fire_count: usize = 0;
var aims: [8]Span = undefined;
var aim_count: usize = 0;
var sways: [8]Span = undefined;
var sway_count: usize = 0;
var runs: [8]Span = undefined;
var run_count: usize = 0;
var swaps: [8]u32 = undefined;
var swap_count: usize = 0;
var loads: [8]u32 = undefined;
var load_count: usize = 0;
var taps: [8]Span = undefined;
var tap_count: usize = 0;
var holds: [8]Span = undefined;
var hold_count: usize = 0;
var trigger: sniper.Trigger = .{};
var toggles: [8]u32 = undefined;
var toggle_count: usize = 0;
var jets: [4]Span = undefined;
var jet_count: usize = 0;
var jogs: [8]Span = undefined;
var jog_count: usize = 0;
var backs: [8]Span = undefined;
var back_count: usize = 0;
var rights: [8]Span = undefined;
var right_count: usize = 0;
var lefts: [8]Span = undefined;
var left_count: usize = 0;
var slows: [8]Span = undefined;
var slow_count: usize = 0;
var leaps: [8]Span = undefined;
var leap_count: usize = 0;
var shoulders: [8]Span = undefined;
var shoulder_count: usize = 0;
var turns: [8]Span = undefined;
var turn_count: usize = 0;
var ducks: [8]Span = undefined;
var duck_count: usize = 0;
var strolls: [8]Span = undefined;
var stroll_count: usize = 0;
var lifts: [4]Span = undefined;
var lift_count: usize = 0;
var cam: ?[5]f32 = null;
var bot: ?[3]f32 = null;
var base_yaw: f32 = 0;

pub fn init() void {
    const n = std.c.getenv("DF_REC") orelse return;

    frames = std.fmt.parseInt(u32, std.mem.sliceTo(n, 0), 10) catch return;
    active = frames > 0;

    if (std.c.getenv("DF_RECHZ")) |t| step = 1 / (std.fmt.parseFloat(f32, std.mem.sliceTo(t, 0)) catch 30);
    if (std.c.getenv("DF_RECPLAN")) |t| parsePlan(std.mem.sliceTo(t, 0));
    if (std.c.getenv("DF_RECCAM")) |t| cam = floats(5, std.mem.sliceTo(t, 0));
    if (std.c.getenv("DF_RECBOT")) |t| bot = floats(3, std.mem.sliceTo(t, 0));
    if (std.c.getenv("DF_RECWARM")) |t| warm = std.fmt.parseInt(u32, std.mem.sliceTo(t, 0), 10) catch warm;
}

fn floats(comptime n: usize, text: []const u8) [n]f32 {
    var out: [n]f32 = @splat(0);
    var it = std.mem.tokenizeScalar(u8, text, ',');

    for (&out) |*v| v.* = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

    return out;
}

fn span(text: []const u8) Span {
    var it = std.mem.tokenizeScalar(u8, text, '-');
    const a = std.fmt.parseInt(u32, it.next() orelse "0", 10) catch 0;
    const b = std.fmt.parseInt(u32, it.next() orelse "0", 10) catch a;

    return .{ .from = a, .to = b };
}

fn parsePlan(text: []const u8) void {
    var it = std.mem.tokenizeScalar(u8, text, ',');

    while (it.next()) |tok| {
        if (tok.len < 2) continue;

        const rest = tok[1..];

        switch (tok[0]) {
            'F' => if (fire_count < fires.len) {
                fires[fire_count] = std.fmt.parseInt(u32, rest, 10) catch continue;
                fire_count += 1;
            },
            'A' => if (aim_count < aims.len) {
                aims[aim_count] = span(rest);
                aim_count += 1;
            },
            'H' => if (hold_count < holds.len) {
                holds[hold_count] = span(rest);
                hold_count += 1;
            },
            'T' => if (tap_count < taps.len) {
                taps[tap_count] = span(rest);
                tap_count += 1;
            },
            'G' => if (toggle_count < toggles.len) {
                toggles[toggle_count] = std.fmt.parseInt(u32, rest, 10) catch continue;
                toggle_count += 1;
            },
            'J' => if (jet_count < jets.len) {
                jets[jet_count] = span(rest);
                jet_count += 1;
            },
            'S' => if (sway_count < sways.len) {
                sways[sway_count] = span(rest);
                sway_count += 1;
            },
            'R' => if (run_count < runs.len) {
                runs[run_count] = span(rest);
                run_count += 1;
            },
            'N' => if (jog_count < jogs.len) {
                jogs[jog_count] = span(rest);
                jog_count += 1;
            },
            'B' => if (back_count < backs.len) {
                backs[back_count] = span(rest);
                back_count += 1;
            },
            'D' => if (right_count < rights.len) {
                rights[right_count] = span(rest);
                right_count += 1;
            },
            'Q' => if (left_count < lefts.len) {
                lefts[left_count] = span(rest);
                left_count += 1;
            },
            'V' => if (slow_count < slows.len) {
                slows[slow_count] = span(rest);
                slow_count += 1;
            },
            'U' => if (leap_count < leaps.len) {
                leaps[leap_count] = span(rest);
                leap_count += 1;
            },
            'P' => if (shoulder_count < shoulders.len) {
                shoulders[shoulder_count] = span(rest);
                shoulder_count += 1;
            },
            'Y' => if (turn_count < turns.len) {
                turns[turn_count] = span(rest);
                turn_count += 1;
            },
            'C' => if (duck_count < ducks.len) {
                ducks[duck_count] = span(rest);
                duck_count += 1;
            },
            'K' => if (stroll_count < strolls.len) {
                strolls[stroll_count] = span(rest);
                stroll_count += 1;
            },
            'X' => if (lift_count < lifts.len) {
                lifts[lift_count] = span(rest);
                lift_count += 1;
            },
            'L' => if (load_count < loads.len) {
                loads[load_count] = std.fmt.parseInt(u32, rest, 10) catch continue;
                load_count += 1;
            },
            'W' => if (swap_count < swaps.len) {
                swaps[swap_count] = std.fmt.parseInt(u32, rest, 10) catch continue;
                swap_count += 1;
            },
            else => {},
        }
    }
}

fn inside(list: []const Span, f: u32) ?f32 {
    for (list) |s| {
        if (f >= s.from and f <= s.to) return @as(f32, @floatFromInt(f - s.from)) / @as(f32, @floatFromInt(@max(1, s.to - s.from)));
    }

    return null;
}

pub fn aimTap() bool {
    if (!active or frame < warm) return false;

    for (toggles[0..toggle_count]) |at| {
        if (frame - warm == at) return true;
    }

    return false;
}

pub fn drive(g: *Game, c: *Controls) void {
    if (!active) return;

    @import("gfx.zig").clock = @as(f32, @floatFromInt(frame)) * step;

    if (@import("tennis.zig").auto or @import("points.zig").auto) return;

    g.bots_off = true;
    g.hp = game_mod.max_hp;

    if (frame == warm) base_yaw = g.yaw;

    for (&g.arsenal.slots) |*slot| {
        if (slot.*) |*h| h.reserve = shared.weapons.specs[h.weapon].reserve;
    }

    if (frame == 0) {
        for (&g.vehicles, 0..) |*v, i| {
            v.* = shared.vehicle.spawn(@intCast(i), .{ .y = -100 }, 0);
            v.wreck = 1e9;
        }
    }

    if (!parry.stage.active) pinBot(g);
    if (frame == warm) approach(g);

    c.* = .{};

    if (frame < warm) return;

    const f = frame - warm;

    if (parry.stage.active) parry.stage.run(g, f, c);

    for (fires[0..fire_count]) |at| {
        if (f == at) {
            c.fire_down = true;
            c.fire_pressed = true;
        }
    }

    if (inside(holds[0..hold_count], f) != null) {
        c.fire_down = true;
        c.fire_pressed = true;
    }

    if (inside(aims[0..aim_count], f) != null) c.aim = true;

    for (jets[0..jet_count]) |s| {
        if (f == s.from) c.jetpack = true;
        if (f >= s.from and f <= s.to) c.jet_ascend = true;
    }

    const gun = touch_mod.sniperGun(g, true);
    var holding = false;

    for (taps[0..tap_count]) |t| {
        if (f == t.from) trigger.press(gun, 0);
        if (f >= t.from and f < t.to) holding = true;
    }

    const pull = trigger.step(gun, holding, step);

    if (pull.aim) c.aim = true;

    if (pull.fire) {
        c.fire_down = true;
        c.fire_pressed = true;
    }

    if (inside(runs[0..run_count], f) != null) {
        c.forward = 1;
        c.sprint = true;
    }

    if (inside(jogs[0..jog_count], f) != null) c.forward = 1;
    if (inside(backs[0..back_count], f) != null) c.forward = -1;
    if (inside(rights[0..right_count], f) != null) c.right = 1;
    if (inside(lefts[0..left_count], f) != null) c.right = -1;
    if (inside(slows[0..slow_count], f) != null) c.forward = 0.3;
    if (inside(leaps[0..leap_count], f) != null) c.jump = true;
    if (inside(shoulders[0..shoulder_count], f) != null) c.shoulder_aim = true;

    if (inside(ducks[0..duck_count], f) != null) c.crouch = true;
    if (inside(strolls[0..stroll_count], f) != null) c.steady = true;

    for (lifts[0..lift_count]) |lift| {
        if (f != lift.from) continue;

        g.player.pos.y += @floatFromInt(lift.to);
        g.player.grounded = false;
        g.prev_pos = g.player.pos;
    }

    for (swaps[0..swap_count]) |at| {
        if (f == at) c.cycle = 1;
    }

    for (loads[0..load_count]) |at| {
        if (f == at) c.reload = true;
    }

    if (inside(sways[0..sway_count], f)) |k| g.yaw = base_yaw + @sin(k * std.math.tau) * 0.35;
    if (inside(turns[0..turn_count], f)) |k| g.yaw = base_yaw + k * std.math.pi;
}

fn approach(g: *Game) void {
    const t = std.c.getenv("DF_RECNEAR") orelse return;
    const near = floats(1, std.mem.sliceTo(t, 0))[0];
    const eye = g.player.eye();
    const way = shared.math.lookDir(g.yaw, g.pitch);

    const hit = shared.movement.raycast(shared.world.pieces, eye, way, 400) orelse {
        std.debug.print("near: nothing solid\n", .{});

        return;
    };

    const at = eye.add(way.scale(@max(0, hit.t - near)));
    const ground = shared.terrain.height(at.x, at.z);

    std.debug.print("near: hit {d:.1} m away, normal {d:.2} {d:.2} {d:.2}\n", .{ hit.t, hit.normal.x, hit.normal.y, hit.normal.z });
    g.player.pos = .{ .x = at.x, .y = @max(g.player.pos.y, ground), .z = at.z };
    g.prev_pos = g.player.pos;
}

fn pinBot(g: *Game) void {
    if (std.c.getenv("DF_RECKEEP")) |t| {
        const dist = floats(1, std.mem.sliceTo(t, 0))[0];
        const at = g.player.pos.add(shared.math.flatDir(g.yaw).scale(dist));

        for (&g.bots.items) |*d| {
            if (!d.active) continue;

            d.body.pos = .{ .x = at.x, .y = shared.terrain.height(at.x, at.z), .z = at.z };
            d.body.vel = .{};
            d.prev = d.body.pos;
            d.hp = d.max_hp;
        }

        return;
    }

    var kept = false;

    for (&g.bots.items) |*d| {
        if (!d.active) continue;

        const b = bot orelse {
            d.active = false;

            continue;
        };

        if (kept or d.weapon != comptime shared.weapons.indexOf("Bazooka")) {
            d.active = false;

            continue;
        }

        kept = true;
        d.body.pos = .{ .x = b[0], .y = shared.terrain.height(b[0], b[1]), .z = b[1] };
        d.body.vel = .{};
        d.prev = d.body.pos;
        d.yaw = b[2];
        d.hp = d.max_hp;
    }
}

pub fn view(v: View) View {
    const c = cam orelse return v;
    const forward = shared.math.lookDir(c[3], c[4]);
    const right = forward.cross(shared.math.up).normalize();
    const eye: Vec3 = .{ .x = c[0], .y = c[1] + shared.terrain.height(c[0], c[2]), .z = c[2] };

    return .{ .eye = eye, .forward = forward, .right = right, .up = right.cross(forward), .muzzle = eye };
}

pub fn shoot() void {
    if (!active) return;

    frame += 1;

    if (frame <= warm) return;

    const dir = std.mem.sliceTo(std.c.getenv("DF_RECDIR") orelse "rec", 0);
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/f{d:0>4}.png", .{ dir, frame - warm - 1 }, 0) catch return;

    rlgl.rlDrawRenderBatchActive();
    rl.TakeScreenshot(path.ptr);

    if (frame - warm >= frames) std.c.exit(0);
}
