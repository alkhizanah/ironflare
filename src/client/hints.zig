const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const settings = @import("settings.zig");
const game_mod = @import("game.zig");
const parry = @import("parry.zig");
const tennis = @import("tennis.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const jetmode = @import("jetmode.zig");
const battle = @import("battle.zig");
const dronemode = @import("dronemode.zig");
const bench = @import("bench.zig");
const touch = @import("touch.zig");
const art = @import("touchart.zig");
const frame = @import("frame.zig");
const pointshud = @import("pointshud.zig");

const Game = game_mod.Game;

pub const Set = enum(u3) { combat, car, bike, tennis, jet };

const delay: f32 = 0.8;
const life: f32 = 18;
const start_life: f32 = 9;

pub var low: f32 = 0;

const Row = struct { key: [:0]const u8, action: [:0]const u8 };

pub const Press = union(enum) { stick, drag, word: [:0]const u8, button: struct { which: touch.Button, icon: art.Icon } };

const Tap = struct { press: Press, action: [:0]const u8 };

const Page = struct { keys: []const Row, pad: []const Row, taps: []const Tap };

fn tap(which: touch.Button, icon: art.Icon, action: [:0]const u8) Tap {
    return .{ .press = .{ .button = .{ .which = which, .icon = icon } }, .action = action };
}

const pages = std.EnumArray(Set, Page).init(.{
    .combat = .{
        .keys = &.{ .{ .key = "WASD", .action = "Move" }, .{ .key = "RMB", .action = "Aim" }, .{ .key = "LMB", .action = "Shoot" }, .{ .key = "R", .action = "Reload" }, .{ .key = "Ctrl", .action = "Crouch, slide" }, .{ .key = "C", .action = "Parry" } },
        .pad = &.{ .{ .key = "LS", .action = "Move" }, .{ .key = "LT", .action = "Aim" }, .{ .key = "RT", .action = "Shoot" }, .{ .key = "X", .action = "Reload" }, .{ .key = "B", .action = "Crouch, slide" }, .{ .key = "Y", .action = "Parry" } },
        .taps = &.{ .{ .press = .stick, .action = "Move" }, .{ .press = .drag, .action = "Look" }, tap(.aim, .aim, "Aim"), tap(.fire, .fire, "Shoot"), tap(.reload, .reload, "Reload"), tap(.jet_descend, .crouch, "Crouch, slide"), tap(.parry, .parry, "Parry") },
    },
    .tennis = .{
        .keys = &.{ .{ .key = "WASD", .action = "Move and aim" }, .{ .key = "LMB", .action = "Drive" }, .{ .key = "RMB", .action = "Smash" }, .{ .key = "E", .action = "Drop" }, .{ .key = "F", .action = "Clear" }, .{ .key = "Space", .action = "Jump" }, .{ .key = "Shift", .action = "Dash" } },
        .pad = &.{ .{ .key = "LS", .action = "Move and aim" }, .{ .key = "X", .action = "Drive" }, .{ .key = "RT", .action = "Smash" }, .{ .key = "B", .action = "Drop" }, .{ .key = "Y", .action = "Clear" }, .{ .key = "A", .action = "Jump" }, .{ .key = "RB", .action = "Dash" } },
        .taps = &.{ .{ .press = .stick, .action = "Move and aim" }, tap(.drive, .drive, "Drive"), tap(.smash, .smash, "Smash"), tap(.drop, .drop, "Drop"), tap(.clear, .clear, "Clear"), tap(.jump, .jump, "Jump"), tap(.dash, .dash, "Dash") },
    },
    .car = .{
        .keys = &.{ .{ .key = "WASD", .action = "Drive" }, .{ .key = "Shift", .action = "Nitro" }, .{ .key = "X", .action = "Spin" }, .{ .key = "LMB", .action = "Shoot" } },
        .pad = &.{ .{ .key = "LS", .action = "Steer" }, .{ .key = "RB", .action = "Nitro" }, .{ .key = "A", .action = "Shockwave" }, .{ .key = "X", .action = "Spin" }, .{ .key = "RT", .action = "Shoot" } },
        .taps = &.{ .{ .press = .stick, .action = "Steer" }, tap(.gas, .gas, "Gas"), tap(.boost, .boost, "Nitro"), .{ .press = .{ .word = "360" }, .action = "Spin" }, tap(.fire, .fire, "Shoot") },
    },
    .jet = .{
        .keys = &.{ .{ .key = "Mouse", .action = "Point to fly" }, .{ .key = "A D", .action = "Turn" }, .{ .key = "Space Ctrl", .action = "Up, down" }, .{ .key = "W S", .action = "Fast, slow" }, .{ .key = "LMB", .action = "Gun" }, .{ .key = "RMB", .action = "Missile" }, .{ .key = "X", .action = "Flares" } },
        .pad = &.{ .{ .key = "LS", .action = "Fly" }, .{ .key = "RT LT", .action = "Fast, slow" }, .{ .key = "RB", .action = "Gun" }, .{ .key = "LB", .action = "Missile" }, .{ .key = "X", .action = "Flares" } },
        .taps = &.{ .{ .press = .stick, .action = "Fly" }, tap(.boost, .boost, "Fast"), tap(.jet_descend, .brake, "Slow"), tap(.fire, .fire, "Gun"), tap(.aim, .missile, "Missile"), tap(.jet_ascend, .rocket_down, "Flares") },
    },
    .bike = .{
        .keys = &.{ .{ .key = "WASD", .action = "Drive" }, .{ .key = "Shift", .action = "Nitro" }, .{ .key = "LMB RMB", .action = "Attack" }, .{ .key = "E", .action = "Kick" }, .{ .key = "Q", .action = "Grab" } },
        .pad = &.{ .{ .key = "RB", .action = "Nitro" }, .{ .key = "A", .action = "Shockwave" }, .{ .key = "X Y", .action = "Attack" }, .{ .key = "B", .action = "Kick" }, .{ .key = "RT", .action = "Grab" } },
        .taps = &.{ .{ .press = .stick, .action = "Steer" }, tap(.gas, .gas, "Gas"), tap(.boost, .boost, "Nitro"), tap(.fire, .hit_left, "Hit left"), tap(.right, .hit_right, "Hit right"), tap(.kick, .kick, "Kick") },
    },
});

var current: ?Set = null;
var age: f32 = 0;
var rect: ?rl.Rectangle = null;
var live = false;
var held: [10]i32 = @splat(-1);

fn seen(set: Set) bool {
    return settings.hints_seen & (@as(u8, 1) << @backingInt(set)) != 0;
}

fn wanted(g: *const Game) ?Set {
    if (bench.active or g.match_phase == .results) return null;

    if (g.racing) {
        if (g.race.phase != .running or g.race.go_timer > 0) return null;

        return if (g.vehicles[shared.race.player_slot].twoWheeled()) .bike else .car;
    }

    if (jetmode.active) return if (jetmode.fight.over) null else .jet;

    if (g.dead > 0 or driving.driving() or air.flying() or dronemode.active or battle.active() or @import("swordmode.zig").active()) return null;

    return if (tennis.active()) .tennis else .combat;
}

fn tapped() bool {
    var now: [10]i32 = @splat(-1);
    var hit = false;
    const count: usize = @intCast(std.math.clamp(rl.GetTouchPointCount(), 0, 10));

    for (0..count) |i| {
        now[i] = rl.GetTouchPointId(@intCast(i));

        if (std.mem.indexOfScalar(i32, &held, now[i]) != null) continue;

        if (rect) |r| hit = hit or rl.CheckCollisionPointRec(rl.GetTouchPosition(@intCast(i)), r);
    }

    held = now;

    if (count == 0 and rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT)) {
        if (rect) |r| hit = rl.CheckCollisionPointRec(rl.GetMousePosition(), r);
    }

    return hit;
}

pub fn update(g: *const Game, playing: bool, pad: ?c_int, dt: f32) bool {
    const next = wanted(g);

    if (next != current) {
        current = next;
        age = 0;
    }

    live = false;

    const set = current orelse return false;

    const again = set == .tennis and tennis.state.since < start_life;

    if (!playing or (seen(set) and !again)) {
        rect = null;

        return false;
    }

    age += @min(dt, 0.1);

    if (age < delay) return false;

    live = true;

    var close = rl.IsKeyPressed(rl.KEY_ENTER) or rl.IsKeyPressed(rl.KEY_KP_ENTER);
    var by_pad = false;

    if (pad) |id| by_pad = rl.IsGamepadButtonReleased(id, rl.GAMEPAD_BUTTON_MIDDLE_LEFT);

    if (touch.shown) close = close or tapped() or (set == .tennis and tennis.state.phase == .rally);

    if (close or by_pad or age > delay + life) {
        settings.hints_seen |= @as(u8, 1) << @backingInt(set);
        settings.save();
        rect = null;
        live = false;
        tennis.state.since = start_life;
    }

    return by_pad;
}

fn rows(page: Page, pad: bool) []const Row {
    const all = if (pad) page.pad else page.keys;

    if (current == .jet and !pad and !settings.mouse_jet) return all[1..];

    return if (current == .combat and !parry.listed()) all[0 .. all.len - 1] else all;
}

fn keyWidth(v: theme.View, key: [:0]const u8) f32 {
    return kit.keycapWidth(v, key);
}

fn chipHeight(v: theme.View, touching: bool) f32 {
    return kit.keycapHeight(v) + (if (touching) kit.tight(v) else 0);
}

fn available(l: touch.Layout, press: Press) bool {
    return switch (press) {
        .button => |b| l.buttons[@backingInt(b.which)] != null,
        .word => l.buttons[@backingInt(touch.Button.spin)] != null,
        .stick, .drag => true,
    };
}

pub fn chipWidth(v: theme.View, press: Press) f32 {
    return switch (press) {
        .stick, .button => chipHeight(v, true),
        .drag => keyWidth(v, "Swipe"),
        .word => |w| keyWidth(v, w),
    };
}

fn notch(h: f32) f32 {
    return @round(h * 0.18);
}

fn word(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, px: f32, color: rl.Color) void {
    theme.writeInk(font, str, x, cy, px, color);
}

pub fn chip(v: theme.View, press: Press, r: rl.Rectangle, k: f32, a: f32) void {
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;
    const ink = theme.fade(kit.cream, a);
    const key_px = kit.size(v, .caption) * k;

    frame.cut(r, notch(r.height), theme.fade(kit.line, a));

    switch (press) {
        .stick => {
            rl.DrawRing(.{ .x = cx, .y = cy }, r.height * 0.28, r.height * 0.28 + @max(1.5, kit.border(v) * 2 * k), 0, 360, 32, ink);
            rl.DrawCircleV(.{ .x = cx, .y = cy }, r.height * 0.11, ink);
        },
        .button => |b| art.icon(b.icon, cx, cy, @round(r.height * 0.74), 1, ink),
        .drag => theme.centerInk(theme.bold, "Swipe", cx, cy, key_px, ink),
        .word => |w| theme.centerInk(theme.bold, w, cx, cy, key_px, ink),
    }
}

pub fn overhead() ?rl.Rectangle {
    return if (live and !touch.shown) rect else null;
}

pub fn draw(g: *const Game, pad: bool) void {
    low = 0;

    const set = current orelse return;

    if (!live) return;

    const v = theme.screenView();
    const l = touch.layout(v.w, v.h);
    const page = pages.get(set);
    const touching = touch.shown;
    const done: [:0]const u8 = if (touching) "OK" else if (pad) "Back" else "Enter";
    const text = kit.size(v, .body);
    const key_px = kit.size(v, .caption);
    const inside = kit.tight(v);
    const after = kit.tight(v);
    const between = kit.pad(v);
    const label: [:0]const u8 = if (touching) "TAP TO CLOSE" else "GOT IT";
    const label_w = frame.slantedWidth(theme.bold, label, theme.capHeight(theme.bold, text));
    const edge = inside * 2;
    var natural = edge * 2 + inside * 2 + keyWidth(v, done) + after + label_w + inside * 2;

    if (touching) {
        for (page.taps) |t| {
            if (available(l, t.press)) natural += chipWidth(v, t.press) + after + theme.inkWidth(theme.body, t.action, text) + between;
        }
    } else {
        for (rows(page, pad)) |row| natural += keyWidth(v, row.key) + after + theme.inkWidth(theme.body, row.action, text) + between;
    }

    const room = v.width() - (if (settings.minimap) v.sp(176 + 24) * 2 else 0);
    const k = @min(1, room / natural);
    const key_h = @round(chipHeight(v, touching) * k);
    const high = key_h + inside * 2;
    const wide = @round(natural * k);
    const lift = @min(v.h / 900, v.w / 1500) * 80;
    const usual = @round(if (set == .tennis and !touching) v.h - theme.bottomInset() - v.sp(28) - high else if (g.racing and touching) v.h - theme.bottomInset() - lift - v.sp(14) - high else v.h * (if (g.racing) @as(f32, 0.16) else 0.12));
    const top = if (set == .tennis) usual else @round(pointshud.below(g, usual, v.sp(1)));
    const r: rl.Rectangle = .{ .x = @round(v.cx() - wide / 2), .y = top, .width = wide, .height = high };

    low = r.y + r.height;

    const mid = r.y + high / 2;
    const left = if (set == .tennis and seen(set)) start_life - tennis.state.since else delay + life - age;
    const a = shared.math.clamp01(@min(age - delay, left) * 4);
    const s = high / 60;
    var x = r.x + @round(edge * k);

    rect = r;

    if (touching) art.prepare(l.unit);

    frame.card(r, s, a);

    if (touching) {
        for (page.taps) |t| {
            if (!available(l, t.press)) continue;

            const cw = @round(chipWidth(v, t.press) * k);

            chip(v, t.press, .{ .x = x, .y = r.y + inside, .width = cw, .height = key_h }, k, a);
            x += cw + @round(after * k);
            word(theme.body, t.action, x, mid, text * k, theme.fade(kit.cream, a));
            x += @round((theme.inkWidth(theme.body, t.action, text) + between) * k);
        }
    } else {
        for (rows(page, pad)) |row| {
            const kw = @round(keyWidth(v, row.key) * k);

            frame.cut(.{ .x = x, .y = r.y + inside, .width = kw, .height = key_h }, notch(key_h), theme.fade(kit.line, a));
            theme.centerInk(theme.bold, row.key, x + kw / 2, mid, key_px * k, theme.fade(kit.cream, a));
            x += kw + @round(after * k);
            word(theme.body, row.action, x, mid, text * k, theme.fade(kit.cream, a));
            x += @round((theme.inkWidth(theme.body, row.action, text) + between) * k);
        }
    }

    const dw = @round(keyWidth(v, done) * k);
    const button: rl.Rectangle = .{ .x = x, .y = r.y + inside, .width = r.x + r.width - @round(edge * k) - x, .height = key_h };
    const at = button.x + @round(inside * 1.5 * k);

    frame.controlFace(button, s, true, false, a);
    frame.cut(.{ .x = at, .y = button.y + @round(4 * k), .width = dw, .height = key_h - @round(8 * k) }, notch(key_h), theme.fade(kit.dusk, a));
    theme.centerInk(theme.bold, done, at + dw / 2, mid, key_px * k, theme.fade(kit.cream, a));
    frame.slanted(theme.bold, label, at + dw + @round(after * k), mid, theme.capHeight(theme.bold, text * k), label_w * k + 1, theme.fade(kit.dusk, a));
}
