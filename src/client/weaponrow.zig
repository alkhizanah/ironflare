const std = @import("std");
const rl = @import("raylib");
const binds = @import("binds.zig");
const shared = @import("shared");
const ui = @import("ui.zig");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const battlescope = @import("battlescope.zig");
const bombs = @import("bombs.zig");
const carguns = @import("carguns.zig");
const game_mod = @import("game.zig");
const jetarms = @import("jetarms.zig");
const samtruck = @import("samtruck.zig");
const ships = @import("ships.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");

const Game = game_mod.Game;
const Controls = game_mod.Controls;
const amber = ui.rgba(255, 196, 90, 255);

const Key = struct { show: binds.Show, name: [:0]const u8 };
const Load = struct { left: ?u8 = null, most: u8 = 0, wait: f32 = 0, fill: f32 = 1, hot: bool = false };

const car = [_]Key{
    .{ .show = .{ .click = .vehicle_fire }, .name = "BAZOOKA" },
    .{ .show = .{ .click = .vehicle_missile }, .name = "SALVOS" },
    .{ .show = .{ .hold = .vehicle_gun }, .name = "MACHINE GUN" },
};

const truck = [_]Key{
    .{ .show = .{ .click = .vehicle_fire }, .name = "MISSILE" },
};

const cannon = [_]Key{.{ .show = .{ .click = .vehicle_fire }, .name = "CANNON" }};

const ship = [_]Key{
    .{ .show = .{ .click = .vehicle_fire }, .name = "GUNS" },
    .{ .show = .{ .click = .vehicle_missile }, .name = "MISSILE" },
    .{ .show = .{ .hold = .vehicle_gun }, .name = "ANTI-AIR" },
};

const jet = [_]Key{
    .{ .show = .{ .click = .plane_fire }, .name = "GUNS" },
    .{ .show = .{ .click = .plane_missile }, .name = "MISSILE" },
    .{ .show = .{ .click = .plane_bomb }, .name = "BOMB" },
    .{ .show = .{ .click = .plane_flare }, .name = "FLARES" },
};

var line: [64]u8 = undefined;
var line_len: usize = 0;
var line_left: f32 = 0;
var pre_match = false;

pub fn say(comptime fmt: []const u8, args: anytype) void {
    line_len = (std.fmt.bufPrint(&line, fmt, args) catch return).len;
    line_left = 1.2;
    pre_match = false;
}

pub fn reloading(wait: f32) void {
    say("Missile reloading", .{});
    line_left = @min(line_left, wait);
}

pub fn step(g: *const Game, dt: f32, c: Controls) void {
    line_left = @max(0, line_left - dt);

    if (!battle.holding()) {
        if (pre_match) line_left = 0;
    } else if (keys(g).len > 0 and (c.fire_down or c.aim or c.turret)) {
        say("Weapons open when the countdown ends", .{});
        pre_match = true;
    }
}

fn keys(g: *const Game) []const Key {
    if (g.dead > 0) return &.{};

    if (air.flying()) return &jet;

    if (ships.seat != null) return &ship;

    if (samtruck.seat != null) return if (samtruck.cannonSelected()) &cannon else &truck;

    return if (carguns.armed(g) != null) &car else &.{};
}

fn loadOf(g: *const Game, k: usize) Load {
    if (air.flying()) {
        const i = air.seat orelse return .{};
        const a = air.crafts[i];

        return switch (k) {
            0 => .{},
            1 => .{ .left = a.missiles, .most = a.spec().missiles },
            2 => .{ .left = bombs.racks[i].left, .most = shared.bombs.carried },
            else => .{ .left = jetarms.flaresLeft(), .most = jetarms.flare_loads },
        };
    }

    if (ships.seat) |i| {
        const s = ships.ships[i];
        const full = shared.ship.missile_reload;

        return switch (k) {
            0 => .{ .fill = ships.gunLoad(i) },
            1 => rounds(s.missiles, s.spec().missiles, s.missile_load, full),
            else => .{ .fill = 1 - s.flak_heat, .hot = s.flak_hot },
        };
    }

    if (samtruck.seat) |i| {
        const t = samtruck.trucks[i];

        return if (t.kind == .battle_tank)
            .{ .fill = shared.math.clamp01(1 - t.gap / shared.samtruck.cannon_gap) }
        else
            missiles(t.rounds, shared.samtruck.max_rounds, t.missileWait(), shared.samtruck.reload_time);
    }

    const i = carguns.armed(g) orelse return .{};
    const r = carguns.racks[i];
    const kind = shared.carguns.kindOf(g.vehicles[i].kind);

    return switch (k) {
        0 => .{
            .wait = if (r.shell_wait > 0) @max(0.1, r.shell_wait) else 0,
            .fill = shared.math.clamp01(1 - r.shell_wait / shared.carguns.shell_gap),
        },
        1 => missiles(r.rounds, kind.tubes, r.missileWait(kind), kind.reload),
        else => .{ .fill = 1 - r.heat, .hot = r.hot },
    };
}

fn missiles(left: u8, most: u8, wait: f32, reload: f32) Load {
    const duration = if (left == 0) reload else shared.carguns.gap;
    return .{ .left = left, .most = most, .wait = if (wait > 0) @max(0.1, wait) else 0, .fill = shared.math.clamp01(1 - wait / duration) };
}

fn rounds(left: u8, most: u8, done: f32, full: f32) Load {
    return .{ .left = left, .most = most, .wait = if (left == 0) @max(0.1, full - done) else 0, .fill = if (left < most) done / full else 1 };
}

pub fn hud(g: *const Game, font: rl.Font, w: f32, h: f32) void {
    const list = keys(g);

    if (list.len == 0) return;

    const u = @min(h / 900, w / 1500);
    const mobile = touch.shown;
    const each: f32 = (if (mobile) @as(f32, 158) else if (list.len > 3) @as(f32, 204) else 236) * u;
    const gap = 8 * u;
    const high: f32 = 32 * u;
    const total = each * @as(f32, @floatFromInt(list.len)) + gap * @as(f32, @floatFromInt(list.len - 1));
    const stacked = battle.active() and !mobile and !air.flying() and ships.seat == null and samtruck.seat == null;
    const scope = if (mobile or theme.pad_live) null else battlescope.hint(g);
    const scope_width = if (stacked) each else 202 * u;
    const rows: f32 = @floatFromInt(list.len + @as(usize, @intFromBool(scope != null)));
    const bottom = if (stacked and battle.openingHints()) h - 112 * u else h - 22 * u;
    const y = if (mobile) @max(h * 0.135, touch.besidePause(w, h).y * 1.5 + gap) else if (stacked) bottom - (high + gap) * rows + gap else h - 65 * u - high;
    var x = if (stacked) w - each - 22 * u else if (scope != null) @max(376 * u, (w - total - gap - scope_width) / 2) else (w - total) / 2;
    var row_y = y;

    for (list, 0..) |k, n| {
        tile(font, x, row_y, each, high, u, k, loadOf(g, n), mobile);
        if (stacked) row_y += high + gap else x += each + gap;
    }

    if (scope) |label| {
        ui.card(x, row_y, scope_width, high, 1);
        const key = ui.keycap(font, binds.show(.{ .click = .vehicle_scope }, false), x + 10 * u, row_y + 5 * u, 15 * u, 1);
        ui.text(font, label, x + key + 18 * u, row_y + 7 * u, 18 * u, if (battlescope.active()) amber else ui.white);
    }

    if (line_left <= 0) return;

    var buf: [65]u8 = undefined;
    const text = std.fmt.bufPrintSentinel(&buf, "{s}", .{line[0..line_len]}, 0) catch return;
    const size = 24 * u;
    const wide = ui.width(font, text, size);
    const box = if (mobile) y + high + gap else if (stacked) h * 0.24 else y - 50 * u;

    ui.card((w - wide) / 2 - 14 * u, box, wide + 28 * u, 42 * u, 1);
    ui.text(font, text, (w - wide) / 2, box + 9 * u, size, amber);
}

fn tile(font: rl.Font, x: f32, y: f32, w: f32, h: f32, u: f32, k: Key, load: Load, mobile: bool) void {
    const pad = 10 * u;
    const out = load.hot or load.wait > 0 or (load.left != null and load.left.? == 0);
    const ink = if (load.hot) ui.red else if (out) amber else ui.white;
    var buf: [16]u8 = undefined;
    const amount: [:0]const u8 = if (load.hot) "HOT" else if (load.wait > 0)
        std.fmt.bufPrintSentinel(&buf, "{d:.1} s", .{load.wait}, 0) catch return
    else if (load.left) |n|
        std.fmt.bufPrintSentinel(&buf, "{d}/{d}", .{ n, load.most }, 0) catch return
    else
        "";
    const top = y + 5 * u;
    var left = x + pad;

    ui.card(x, y, w, h, 1);

    const key = binds.show(k.show, theme.pad_live);

    if (!mobile and key.len > 0) left += ui.keycap(font, key, left, y + 4 * u, 15 * u, 1) + 8 * u;

    ui.text(font, k.name, left, top, 18 * u, ink);
    ui.text(font, amount, x + w - pad - ui.width(font, amount, 18 * u), top, 18 * u, ink);
    ui.bar(x + pad, y + h - 4 * u, w - 2 * pad, 2 * u, load.fill, ink);
}
