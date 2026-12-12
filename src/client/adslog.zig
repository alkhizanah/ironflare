const std = @import("std");
const game_mod = @import("game.zig");
const sniper = @import("sniper.zig");
const driving = @import("driving.zig");

const Game = game_mod.Game;

const Reason = enum { none, released, not_captured, dead, driving, melee, switching, reloading, cycling };

const Snap = struct {
    raw: bool = false,
    aim: bool = false,
    zooming: bool = false,
    level: u8 = 0,
    gun: u8 = 255,
    reason: Reason = .none,
};

var mode: enum { unset, off, on } = .unset;
var last: Snap = .{};
var clock: f64 = 0;
var pressed_at: f64 = 0;
var released_at: f64 = 0;

fn reasonFor(g: *Game, aim: bool, captured: bool) Reason {
    if (g.dead > 0) return .dead;

    if (driving.driver()) return .driving;

    if (!aim) return if (captured) .released else .not_captured;

    if (g.arsenal.spec().fire == .melee) return .melee;

    if (g.arsenal.switching > 0) return .switching;

    if (g.arsenal.reloading > 0) return .reloading;

    if (g.sinceShot()) |since| {
        if (sniper.cycling(since)) return .cycling;
    }

    return .none;
}

pub fn frame(g: *Game, raw: bool, aim: bool, captured: bool, dt: f32) void {
    if (mode == .unset) mode = if (std.c.getenv("DF_ADSLOG") != null) .on else .off;

    if (mode == .off) return;

    clock += dt;

    const now: Snap = .{
        .raw = raw,
        .aim = aim,
        .zooming = g.zooming(),
        .level = g.scope_level,
        .gun = g.arsenal.held().weapon,
        .reason = reasonFor(g, aim, captured),
    };

    if (std.meta.eql(now, last)) return;

    var gap: f64 = 0;

    if (raw and !last.raw) {
        gap = clock - released_at;
        pressed_at = clock;
    } else if (!raw and last.raw) {
        gap = clock - pressed_at;
        released_at = clock;
    }

    const edge: []const u8 = if (raw and !last.raw) "press" else if (!raw and last.raw) "release" else "change";

    var buf: [256]u8 = undefined;

    const line = std.fmt.bufPrint(&buf, "ADS t={d:.3} {s} gap={d:.0}ms rmb={} aim={} ads={d:.2} zoomed={} level={d} zoom={d:.1} gun={s} reason={s} dt={d:.1}ms\n", .{
        clock,
        edge,
        gap * 1000,
        raw,
        aim,
        g.ads,
        now.zooming,
        now.level,
        g.currentZoom(),
        g.arsenal.spec().name,
        @tagName(now.reason),
        dt * 1000,
    }) catch return;

    std.debug.print("{s}", .{line});
    last = now;
}
