const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const carguns = @import("carguns.zig");
const driving = @import("driving.zig");
const homeview = @import("homeview.zig");
const samtruck = @import("samtruck.zig");
const ships = @import("ships.zig");
const sortie = @import("sortie.zig");
const game_mod = @import("game.zig");

const Game = game_mod.Game;

const Step = struct {
    name: [:0]const u8,
    keys: []const c_int = &.{},
    with: []const c_int = &.{},
    button: ?c_int = null,
    look: [2]f32 = .{ 0, 0 },
    hold: f32 = 0.8,
    rest: f32 = 0.8,
    lead: f32 = 0.5,
};

const metric_names = [_][]const u8{ "speed", "yaw", "nose", "roll", "height", "throttle", "boost", "missiles", "shots", "aim yaw", "aim up", "seated", "camera" };
const limits = [_]f32{ 0.6, 0.02, 0.02, 0.02, 0.25, 0.03, 0.01, 0.5, 0.5, 0.02, 0.02, 0.5, 0.5 };
const count = metric_names.len;

const w = [_]c_int{rl.KEY_W};

const car_steps = [_]Step{
    .{ .name = "W", .keys = &w, .hold = 1.6, .rest = 0 },
    .{ .name = "A", .keys = &.{rl.KEY_A}, .with = &w },
    .{ .name = "D", .keys = &.{rl.KEY_D}, .with = &w },
    .{ .name = "Shift", .keys = &.{rl.KEY_LEFT_SHIFT}, .with = &w },
    .{ .name = "Space", .keys = &.{rl.KEY_SPACE}, .with = &w },
    .{ .name = "S", .keys = &.{rl.KEY_S}, .hold = 1.6 },
    .{ .name = "Mouse right", .look = .{ 14, 0 }, .hold = 0.5 },
    .{ .name = "Mouse up", .look = .{ 0, -8 }, .hold = 0.4 },
    .{ .name = "Left mouse", .button = 0 },
    .{ .name = "Right mouse", .button = 1, .hold = 0.3, .rest = 1.4 },
    .{ .name = "C", .keys = &.{rl.KEY_C}, .hold = 0.1 },
    .{ .name = "C back", .keys = &.{rl.KEY_C}, .hold = 0.1 },
    .{ .name = "H", .keys = &.{rl.KEY_H} },
    .{ .name = "R", .keys = &.{rl.KEY_R}, .hold = 0.1 },
    .{ .name = "F out", .keys = &.{rl.KEY_F}, .hold = 0.1, .rest = 1.2 },
    .{ .name = "F in", .keys = &.{rl.KEY_F}, .hold = 0.1, .rest = 1.2 },
    .{ .name = "E out", .keys = &.{rl.KEY_E}, .hold = 0.1, .rest = 1.2 },
    .{ .name = "E in", .keys = &.{rl.KEY_E}, .hold = 0.1, .rest = 1.2 },
};

const jet_steps = [_]Step{
    .{ .name = "W", .keys = &w, .hold = 5, .rest = 0 },
    .{ .name = "Space", .keys = &.{rl.KEY_SPACE}, .with = &w, .hold = 3, .rest = 1.5 },
    .{ .name = "A", .keys = &.{rl.KEY_A}, .hold = 1.2, .rest = 1.2 },
    .{ .name = "D", .keys = &.{rl.KEY_D}, .hold = 1.2, .rest = 1.2 },
    .{ .name = "Ctrl", .keys = &.{rl.KEY_LEFT_CONTROL}, .rest = 1.4 },
    .{ .name = "Mouse right", .look = .{ 14, 0 }, .hold = 0.5, .rest = 1.2 },
    .{ .name = "Mouse up", .look = .{ 0, -8 }, .hold = 0.5, .rest = 1.2 },
    .{ .name = "S", .keys = &.{rl.KEY_S} },
    .{ .name = "W again", .keys = &w },
    .{ .name = "Shift", .keys = &.{rl.KEY_LEFT_SHIFT} },
    .{ .name = "Left mouse", .button = 0 },
    .{ .name = "Right mouse", .button = 1, .hold = 0.3, .rest = 1.4 },
    .{ .name = "G", .keys = &.{rl.KEY_G}, .hold = 0.1, .rest = 1 },
    .{ .name = "X", .keys = &.{rl.KEY_X}, .hold = 0.1, .rest = 1 },
    .{ .name = "F out", .keys = &.{rl.KEY_F}, .hold = 0.1, .rest = 2 },
};

const ship_steps = [_]Step{
    .{ .name = "W", .keys = &w, .hold = 2.5, .rest = 0 },
    .{ .name = "A", .keys = &.{rl.KEY_A}, .with = &w, .hold = 1.2 },
    .{ .name = "D", .keys = &.{rl.KEY_D}, .with = &w, .hold = 1.2 },
    .{ .name = "Shift", .keys = &.{rl.KEY_LEFT_SHIFT}, .with = &w, .hold = 1.2 },
    .{ .name = "S", .keys = &.{rl.KEY_S}, .hold = 1.6 },
    .{ .name = "Mouse right", .look = .{ 14, 0 }, .hold = 0.5 },
    .{ .name = "Mouse up", .look = .{ 0, -8 }, .hold = 0.4 },
    .{ .name = "Left mouse", .button = 0, .hold = 1.2 },
    .{ .name = "Right mouse", .button = 1, .hold = 0.3, .rest = 1.4 },
    .{ .name = "F out", .keys = &.{rl.KEY_F}, .hold = 0.1, .rest = 1.4 },
};

const truck_steps = [_]Step{
    .{ .name = "W", .keys = &w, .hold = 2, .rest = 0 },
    .{ .name = "A", .keys = &.{rl.KEY_A}, .with = &w },
    .{ .name = "D", .keys = &.{rl.KEY_D}, .with = &w },
    .{ .name = "Space", .keys = &.{rl.KEY_SPACE}, .with = &w },
    .{ .name = "S", .keys = &.{rl.KEY_S}, .hold = 1.6 },
    .{ .name = "Mouse right", .look = .{ 14, 0 }, .hold = 0.5 },
    .{ .name = "Mouse up", .look = .{ 0, -14 }, .hold = 0.5 },
    .{ .name = "Left mouse", .button = 0, .hold = 0.3, .rest = 1.4 },
    .{ .name = "F out", .keys = &.{rl.KEY_F}, .hold = 0.1, .rest = 1.2 },
    .{ .name = "F in", .keys = &.{rl.KEY_F}, .hold = 0.1, .rest = 1.2 },
};

var on: ?bool = null;
var clock: f32 = 0;
var step: usize = 0;
var shooting = false;
var pending = false;
var before: [count]f32 = @splat(0);
var start: [count]f32 = @splat(0);
var trend: [count]f32 = @splat(0);
var first: [count]f32 = @splat(-1);
var half: [count]f32 = @splat(0);
var half_done = false;
var began = false;
var offered = false;
var lost = false;
var waited: f32 = 0;
var mouse: [2]f32 = .{ 400, 400 };

fn send(kind: c_uint, a: c_int, b: c_int) void {
    var e = std.mem.zeroes(rl.AutomationEvent);

    e.type = kind;
    e.params[0] = a;
    e.params[1] = b;
    rl.PlayAutomationEvent(e);
}

fn key(k: c_int, down: bool) void {
    if (rl.IsKeyDown(k) != down) send(if (down) 2 else 1, k, 0);
}

var home_clock: f32 = 0;

pub fn home(dt: f32) void {
    const tap = std.c.getenv("DF_HOMETAP") orelse return;
    const choice_mode: homeview.Choice = if (std.mem.eql(u8, std.mem.span(tap), "sword")) .sword else .battle;

    home_clock += dt;

    for ([_]homeview.Choice{ choice_mode, .play }, [_]f32{ 6, 8 }) |choice, at| {
        if (home_clock < at or home_clock > at + 0.6) continue;

        const p = homeview.center(choice);

        send(7, @intFromFloat(p.x), @intFromFloat(p.y));
        send(if (home_clock > at + 0.3 and home_clock < at + 0.45) 6 else 5, 0, 0);
    }
}

fn read(g: *const Game) [count]f32 {
    var m: [count]f32 = @splat(0);

    m[9] = g.yaw;
    m[10] = g.pitch;
    m[12] = @floatFromInt(@backingInt(driving.camera));

    for (arms.shots) |s| {
        if (s.m.active and s.m.owner == game_mod.you) m[8] += 1;
    }

    if (air.seat) |i| {
        const a = air.crafts[i];

        m[0] = a.speed;
        m[1] = a.yaw;
        m[2] = a.pitch;
        m[3] = a.roll;
        m[4] = a.pos.y;
        m[5] = a.throttle;
        m[7] = @floatFromInt(a.missiles);
        m[8] += @floatFromInt(@intFromBool(a.gun_cd > 0));
        m[11] = 1;
    } else if (ships.seat) |i| {
        const s = ships.ships[i];

        m[0] = s.ahead;
        m[1] = s.yaw;
        m[2] = s.trim;
        m[3] = s.heel;
        m[4] = s.pos.y;
        m[5] = s.throttle;
        m[6] = s.surge;
        m[11] = 1;
    } else if (samtruck.seat) |i| {
        const t = samtruck.trucks[i];

        m[0] = t.speed;
        m[1] = t.yaw;
        m[2] = t.pitch;
        m[3] = t.roll;
        m[4] = t.pos.y;
        m[7] = @floatFromInt(t.rounds);
        m[8] += @floatFromInt(@intFromBool(t.recoil > 0));
        m[11] = 1;
    } else if (driving.seat) |i| {
        const v = g.vehicles[i];

        m[0] = v.speed;
        m[1] = v.yaw;
        m[2] = v.body_pitch;
        m[3] = v.body_roll;
        m[4] = v.pos.y;
        m[6] = v.nitro;
        m[7] = @floatFromInt(carguns.racks[i].rounds);
        m[8] = carguns.racks[i].heat * 10;
        m[11] = 1;
    }

    return m;
}

fn guard(g: *Game) void {
    g.hp = 100;

    if (air.seat) |i| air.crafts[i].hp = air.crafts[i].spec().hp;
    if (ships.seat) |i| ships.ships[i].hp = ships.ships[i].spec().hp;
    if (samtruck.seat) |i| samtruck.trucks[i].hp = shared.samtruck.max_hp;
    if (driving.seat) |i| g.vehicles[i].hp = g.vehicles[i].spec().hp;
}

pub fn shot() bool {
    defer shooting = false;

    return shooting;
}

pub fn index() usize {
    return if (photos > 0) photos else step;
}

const Stage = enum { idle, picking, waiting, playing, down, results };

var stage: Stage = .idle;
var stage_time: f32 = 0;
var match_time: f32 = 0;
var next_photo: f32 = 0;
var matches: usize = 0;
var photos: usize = 0;
var picks: usize = 0;

fn releaseAll() void {
    for ([_]c_int{ rl.KEY_W, rl.KEY_A, rl.KEY_D, rl.KEY_SPACE, rl.KEY_ENTER, rl.KEY_TAB, rl.KEY_LEFT_SHIFT }) |k| key(k, false);

    mouseButton(0, false);
    mouseButton(1, false);
}

fn mouseButton(b: c_int, down: bool) void {
    if (rl.IsMouseButtonDown(b) != down) send(if (down) 6 else 5, b, 0);
}

fn photo() void {
    photos += 1;
    shooting = true;
}

fn stageNow(g: *const Game) Stage {
    if (g.match_phase == .results) return .results;
    if (battle.picking()) return .picking;
    if (battle.holding()) return .waiting;

    return if (g.dead <= 0 and read(g)[11] == 1) .playing else .down;
}

fn playMatches(g: *Game, dt: f32) void {
    if (!battle.active()) return;

    const now = stageNow(g);

    if (now != stage) {
        if (now == .picking and (matches == 0 or stage == .results)) {
            matches += 1;
            match_time = 0;
            next_photo = 0;
        }

        releaseAll();
        std.debug.print("MATCH {d} {s} -> {s} at {d:.1}s, {s}, kills {d}, deaths {d}, clock {d:.0}, mouse taken {}\n", .{ matches, @tagName(stage), @tagName(now), match_time, @tagName(sortie.choice.class), battle.score(game_mod.you), battle.state.deaths[game_mod.you], battle.state.clock, rl.IsCursorHidden() });
        picks += @intFromBool(now == .picking);
        stage = now;
        stage_time = 0;
    }

    stage_time += dt;
    match_time += dt;

    if (match_time >= next_photo and now != .results) {
        next_photo += if (matches == 1) 10 else 4;
        photo();
    }

    switch (now) {
        .idle, .waiting, .down => {},
        .picking => {
            key(rl.KEY_TAB, picks > 1 and stage_time > 0.5 and stage_time < 0.65);
            key(rl.KEY_ENTER, stage_time > 1.4 and @mod(stage_time, 1) < 0.2);
        },
        .playing => {
            const beat = @mod(stage_time, 9);
            const jet = air.seat != null;
            const low = jet and (read(g)[4] < 160 or stage_time < 7);

            key(rl.KEY_W, true);
            key(rl.KEY_SPACE, low);
            key(rl.KEY_LEFT_SHIFT, beat > 6);
            key(rl.KEY_A, if (jet) !low and beat < 2.5 else beat > 2 and beat < 2.6);
            key(rl.KEY_D, !jet and beat > 4 and beat < 4.6);
            mouseButton(0, @mod(stage_time, 2.5) < 1);
            mouseButton(1, @mod(stage_time, 5) > 4.6);
        },
        .results => {
            if (stage_time > 2 and stage_time - dt <= 2) photo();

            key(rl.KEY_ENTER, stage_time > 4 and stage_time < 4.3);
        },
    }

    if (matches >= 2 and match_time > 60) {
        std.debug.print("MATCH second one played for a minute\n", .{});
        std.process.exit(0);
    }
}

var script_at: usize = 0;
var script_time: f32 = 0;
var script_pad = false;
var script_tap: ?c_int = null;

fn sendPad(kind: c_uint, which: c_int, value: c_int) void {
    var e = std.mem.zeroes(rl.AutomationEvent);

    e.type = kind;
    e.params[1] = which;
    e.params[2] = value;
    rl.PlayAutomationEvent(e);
}

fn playScript(g: *const Game, text: []const u8, dt: f32) void {
    script_time += dt;

    if (script_pad) send(9, 0, 0);

    if (script_tap) |button| {
        sendPad(11, button, 0);
        script_tap = null;
    }

    while (script_at < text.len) {
        const end = std.mem.indexOfScalarPos(u8, text, script_at, ';') orelse text.len;
        var parts = std.mem.tokenizeScalar(u8, text[script_at..end], ' ');
        const when = std.fmt.parseFloat(f32, parts.next() orelse "") catch return;
        const what = parts.next() orelse return;
        const a = std.fmt.parseInt(c_int, parts.next() orelse "0", 10) catch return;
        const b = std.fmt.parseInt(c_int, parts.next() orelse "0", 10) catch return;

        if (script_time < when) return;

        const kinds = .{ .up = 1, .down = 2, .unclick = 5, .click = 6, .move = 7, .wheel = 8 };

        inline for (@typeInfo(@TypeOf(kinds)).@"struct".field_names) |name| {
            if (std.mem.eql(u8, what, name)) send(@field(kinds, name), a, b);
        }

        if (std.mem.eql(u8, what, "pad")) {
            script_pad = true;
            send(9, 0, 0);

            for ([_]c_int{ rl.GAMEPAD_AXIS_LEFT_TRIGGER, rl.GAMEPAD_AXIS_RIGHT_TRIGGER }) |trigger| sendPad(13, trigger, -32768);
        }

        if (std.mem.eql(u8, what, "axis")) sendPad(13, a, b);

        if (std.mem.eql(u8, what, "button")) {
            sendPad(12, a, 0);
            script_tap = a;
        }

        if (std.mem.eql(u8, what, "shot")) {
            photos += 1;
            shooting = true;
        }

        const p = &g.player;

        std.debug.print("SCRIPT {d:.2} {s} {d} {d} | y={d:.2} speed={d:.2} low={} slide={} aim={d:.2} gun={d} ammo={d} mode={s}\n", .{ script_time, what, a, b, p.pos.y, p.vel.flatLength(), p.low, p.slide, g.ads, g.arsenal.active, g.arsenal.current().mag, @tagName(p.parkour.mode) });
        script_at = end + 1;
    }
}

pub fn feed(g: *Game, dt: f32) void {
    if (std.c.getenv("DF_KEYSCRIPT")) |text| return playScript(g, std.mem.sliceTo(text, 0), dt);
    if (std.c.getenv("DF_KEYMATCH") != null) return playMatches(g, dt);
    if (on == null) on = std.c.getenv("DF_KEYTEST") != null;
    if (!on.? or !battle.active()) return;

    if (!began) {
        waited += dt;

        if (battle.picking()) {
            offered = true;
            key(rl.KEY_ENTER, waited > 3 and waited < 3.2);

            return;
        }

        key(rl.KEY_ENTER, false);

        if ((!offered and !battle.auto) or battle.holding() or read(g)[11] == 0) return;

        began = true;
        std.debug.print("KEYTEST {s}, mouse taken back: {}\n", .{ @tagName(sortie.choice.class), rl.IsCursorHidden() });
        before = read(g);
        clock = 0;

        return;
    }

    guard(g);

    const steps: []const Step = switch (sortie.choice.class) {
        .car, .bike => &car_steps,
        .jet => &jet_steps,
        .ship => &ship_steps,
        .truck => &truck_steps,
    };

    if (step >= steps.len) {
        std.debug.print("KEYTEST done\n", .{});
        std.process.exit(0);
    }

    const s = steps[step];
    const now = read(g);

    if (now[11] == 0 and (g.dead > 0 or battle.picking())) {
        if (!lost) std.debug.print("KEYTEST destroyed during {s}, doing it again after the respawn\n", .{s.name});

        lost = true;
        waited += dt;
        clock = 0;
        pending = false;

        for (s.with) |k| key(k, false);
        for (s.keys) |k| key(k, false);

        if (s.button) |b| if (rl.IsMouseButtonDown(b)) send(5, b, 0);

        key(rl.KEY_ENTER, battle.picking() and @mod(waited, 1) < 0.2);

        return;
    }

    if (lost) {
        key(rl.KEY_ENTER, false);

        if (now[11] == 0 or battle.holding()) return;

        std.debug.print("KEYTEST seated again, mouse taken back: {}\n", .{rl.IsCursorHidden()});
        lost = false;
    }

    const held = clock - s.lead;

    if (clock == 0) before = now;

    clock += dt;

    const pressing = held >= 0 and held < s.hold;

    for (s.with) |k| key(k, true);
    for (s.keys) |k| key(k, pressing);

    if (s.button) |b| if (rl.IsMouseButtonDown(b) != pressing) send(if (pressing) 6 else 5, b, 0);

    if (pressing and (s.look[0] != 0 or s.look[1] != 0)) {
        mouse[0] += s.look[0];
        mouse[1] += s.look[1];
        send(7, @intFromFloat(mouse[0]), @intFromFloat(mouse[1]));
    }

    if (held < 0) return;

    if (!pending) {
        pending = true;
        half_done = false;
        start = now;
        first = @splat(-1);

        for (&trend, now, before) |*t, a, b| t.* = (a - b) / s.lead;
    }

    for (0..count) |i| {
        const off = now[i] - start[i] - (if (i < 6) trend[i] * held else 0);

        if (first[i] < 0 and @abs(off) > limits[i]) first[i] = held;
    }

    if (!half_done and held >= 0.5) {
        half_done = true;
        shooting = true;

        for (&half, now, start) |*h, a, b| h.* = a - b;
    }

    if (held < s.hold + s.rest) return;

    std.debug.print("KEY {s: <12}", .{s.name});

    for (0..count) |i| {
        if (first[i] >= 0 and first[i] <= 1.5) std.debug.print(" | {s} at {d:.2}s, {d:.2} after half a second", .{ metric_names[i], first[i], half[i] });
    }

    std.debug.print("\n", .{});

    if (step + 1 >= steps.len or steps[step + 1].with.len == 0) for (s.with) |k| key(k, false);

    step += 1;
    clock = 0;
    pending = false;
}
