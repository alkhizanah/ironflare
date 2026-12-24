const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const slant = @import("slant.zig");
const game_mod = @import("game.zig");
const tape = @import("dronetape.zig");
const dronehud = @import("dronehud.zig");
const dronemode = @import("dronemode.zig");
const dronemodels = @import("dronemodels.zig");
const dronereplay = @import("dronereplay.zig");
const dronefaction = @import("dronefaction.zig");

const math = shared.math;
const drone = shared.drone;
const dronebot = shared.dronebot;
const terrain = shared.terrain;
const world = shared.world;
const movement = shared.movement;
const Vec3 = math.Vec3;
const Game = game_mod.Game;
const View = game_mod.View;

const lead_time: f32 = 3.2;
const wingmen = 2;
const wing_lag: f32 = 0.42;
const panel_shift: f32 = 0.32;
const far_shot: f32 = 17;
const cams = [_]tape.Cam{ .tripod, .chase, .orbit, .tripod, .high };

pub const Action = enum { none, fly, home };

pub var up = false;

var lead: drone.State = .{};
var bot: dronebot.Bot = .{};
var goal: Vec3 = .{};
var ticks: u32 = 0;
var head: f32 = 0;
var ran: f32 = 0;
var spin: f32 = 0;
var dip: f32 = 1;
var turn: usize = 0;
var until: f32 = 0;
var rig: tape.Rig = .{};
var prng = std.Random.DefaultPrng.init(41);

fn rand() f32 {
    return prng.random().float(f32);
}

pub fn begin() void {
    prng = .init(41);
    dronereplay.reset();
    up = true;
    ticks = 0;
    ran = 0;
    turn = 0;
    bot = .init(0.7, 0);

    for (1..wingmen + 1) |i| dronemodels.load(wingman(i));

    launch();
    preroll();
    cut();
}

pub fn stop() void {
    if (!up) return;

    up = false;
    tape.wipe();
}

fn wingman(i: usize) dronemodels.Kind {
    return dronemodels.fromCode(@intCast((dronemodels.code(dronemode.kind) + i) % drone.class_count));
}

fn launch() void {
    lead = .{ .inertia = true };
    drone.reset(&lead, dronemode.state.pos.add(.{ .y = 3 }), dronemode.state.yaw);
    drone.equip(&lead, dronemodels.code(dronemode.kind));
    aim();
}

fn preroll() void {
    tape.wipe();

    while (tape.lastAt() - tape.firstAt() < lead_time) fly();

    head = tape.firstAt();
}

fn aim() void {
    if (world.spawns.len == 0) return;

    const k = @as(usize, @intFromFloat(rand() * @as(f32, @floatFromInt(world.spawns.len)))) % world.spawns.len;
    const at = world.spawns[k];

    goal = .{ .x = at.x, .y = @max(at.y, terrain.height(at.x, at.z)) + 2.5 + rand() * 3, .z = at.z };
}

fn fly() void {
    ticks +%= 1;

    if (goal.sub(lead.pos).flatLength() < 7 or ticks % 540 == 0) aim();

    const out = dronebot.think(&bot, &lead, goal, false, ticks, movement.dt);

    drone.step(&lead, out.input, movement.dt);

    if (lead.destroyed) launch();

    if (!tape.turn()) return;

    tape.put(.{ .look = .{ lead.yaw, lead.pitch }, .power = 0.45 + 0.3 * math.clamp01(lead.speed() / drone.top_speed), .speed = lead.speed() });
    tape.seat(0, lead.pos, dronemodels.basis(lead), dronemode.kind, true);

    const then = tape.lastAt() - wing_lag;
    const at = tape.posAt(then);
    const body = tape.bodyAt(then);
    const side = tape.heading(then).cross(math.up).normalize();

    for ([_]f32{ -1.7, 1.7 }, 1..) |off, i| {
        tape.seat(i, tape.boom(at, at.add(side.scale(off)).add(.{ .y = 0.2 * off })), body, wingman(i), true);
    }
}

fn cut() void {
    const cam = cams[turn % cams.len];
    const end = tape.lastAt();

    turn += 1;
    dip = 1;
    rig = .{ .cam = cam, .from = head, .turn = rand() * std.math.tau, .place = if (cam == .tripod) tape.tripod(head, end, head + lead_time * 0.45) else .{} };
    until = ran + if (cam == .tripod) lead_time else 5.5;
}

pub fn tick(g: *Game) void {
    fly();
    g.player.pos = tape.posAt(head);
    g.player.vel = .{};
    g.player.grounded = true;
    g.prev_pos = g.player.pos;
}

pub fn update(dt: f32) void {
    ran += dt;
    head = std.math.clamp(head + dt, tape.lastAt() - lead_time - 0.2, tape.lastAt() - lead_time + 0.2);
    spin = @mod(spin + dt * 26, std.math.tau);
    dip = @max(0, dip - dt * 5);

    if (ran >= until or (rig.cam == .tripod and head > rig.from + 1 and distance() > far_shot)) cut();
}

pub fn view() View {
    return tape.shifted(tape.view(rig, head, ran), panel_shift);
}

pub fn finish(raw: View) View {
    return tape.finish(raw, rig, head);
}

pub fn draw(r: *gfx.Renderer, v: View) void {
    tape.draw(r, v, rig, head, spin);
}

pub fn power() f32 {
    return tape.ownAt(head).power;
}

pub fn distance() f32 {
    return tape.posAt(head).sub(view().eye).length();
}

fn sideRow(i: usize, r: rl.Rectangle, s: f32, on: bool, hover: bool, a: f32) void {
    const f = &dronefaction.all[i];
    const cy = r.y + r.height / 2;
    const x = r.x + 98 * s;

    if (on) frame.selected(r, s, a) else slant.fill(frame.chamfer(frame.box(r), .{ 12 * s, 4 * s, 18 * s, 4 * s }), .solid(theme.fade(kit.cream, (if (hover) @as(f32, 0.07) else 0.037) * a)));

    dronefaction.insignia(i, r.x + 50 * s, cy, 46 * s, a);
    frame.text(theme.bold, f.name, x, cy - 12 * s, 18 * s, r.width - 120 * s, theme.fade(kit.cream, a));
    frame.text(theme.body, f.motto, x, cy + 14 * s, 14 * s, r.width - 120 * s, theme.fade(kit.muted, a));
}

pub fn overlay(pad: bool) Action {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const s = frame.scale();
    const v = theme.view();
    const screen = theme.screenView();
    const keyed = v.keyed() or pad;
    const inner = 36 * s;
    const wide = 500 * s;
    const row_h = 72 * s;
    const row_gap = 8 * s;
    const button_h = frame.rowHeight();
    const cap = 52 * s;
    const rows_h = 3 * row_h + 2 * row_gap;
    const tall = inner + cap + 60 * s + 72 * s + rows_h + 24 * s + button_h + frame.footPad(s, true);
    const r: rl.Rectangle = .{ .x = screen.left, .y = (h - tall) / 2, .width = wide, .height = tall };
    const left = r.x + inner;
    const room = r.width - inner * 2;
    const foot = r.y + r.height - frame.footPad(s, true) - button_h;
    const rows_top = foot - 24 * s - rows_h;
    const a = theme.reveal(0).a;
    const top = r.y + inner + cap / 2;
    const word: [:0]const u8 = "DRONES";
    const long = frame.slantedWidth(theme.heavy, word, cap);
    const map: [:0]const u8 = if (shared.maps.current()) |d| d.name else "";
    const line = top + cap / 2 + 34 * s;
    var action: Action = .none;

    if (dip > 0) rl.DrawRectangleRec(.{ .x = 0, .y = 0, .width = w, .height = h }, theme.fade(kit.navy, dip));

    frame.card(r, s, a);
    frame.slanted(theme.heavy, word, left - 8 * s, top, cap, room, theme.fade(kit.cream, a));
    frame.slash(left + long + 24 * s, top - cap / 2, 14 * s, cap, -18 * s, theme.fade(kit.red, a));
    frame.slash(left + long + 46 * s, top - cap / 2, 8 * s, cap, -18 * s, theme.fade(kit.red, a));
    frame.text(theme.bold, dronehud.modeName(), left, line, 18 * s, room, theme.fade(kit.cream, a));
    frame.text(theme.body, map, left, line + 26 * s, 16 * s, room, theme.fade(kit.muted, a));
    frame.text(theme.bold, "SIDE", left, rows_top - 20 * s, 15 * s, room, theme.fade(kit.muted, a));

    for (0..dronefaction.all.len) |i| {
        const k: f32 = @floatFromInt(i);
        const in = theme.reveal(1 + k * 0.5);
        const row = in.move(.{ .x = left, .y = rows_top + (row_h + row_gap) * k, .width = room, .height = row_h });
        const feel = theme.touched(theme.tag("drone-side", i), row, false);

        if (feel.click) dronefaction.pick(i);

        sideRow(i, row, s, i == dronefaction.index(), feel.lit > 0.15, in.a);
    }

    const gap = 12 * s;
    const home_w = room * 0.38;
    const names = [_][:0]const u8{ "BACK", "FLY" };
    const keys = [_][:0]const u8{ if (pad) "B" else "Esc", if (pad) "A" else "Enter" };
    const slots = [_]rl.Rectangle{ .{ .x = left, .y = foot, .width = home_w, .height = button_h }, .{ .x = left + home_w + gap, .y = foot, .width = room - home_w - gap, .height = button_h } };

    for (names, keys, slots, 0..) |name, key, slot, i| {
        const in = theme.reveal(3);
        const reach = kit.hit(in.move(slot));

        frame.slim(in.move(slot), s, name, .{ .icon = if (i == 1) .play else null, .key = if (keyed) key else "", .primary = i == 1, .hover = kit.hovering(reach) }, in.a);

        if (theme.press(theme.tag("drone-title", i), reach)) action = if (i == 0) .home else .fly;
    }

    if (rl.IsKeyPressed(rl.KEY_UP) or rl.IsKeyPressed(rl.KEY_W)) dronefaction.step(-1);
    if (rl.IsKeyPressed(rl.KEY_DOWN) or rl.IsKeyPressed(rl.KEY_S)) dronefaction.step(1);
    if (rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_SPACE)) action = .fly;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .home;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_UP)) dronefaction.step(-1);
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_LEFT_FACE_DOWN)) dronefaction.step(1);
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) action = .fly;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .home;
    }

    if (ran < 0.3) return .none;

    if (action == .fly) stop();

    return action;
}
