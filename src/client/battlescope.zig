const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const game = @import("game.zig");
const battle = @import("battle.zig");
const aimcam = @import("aimcam.zig");
const truck = @import("samtruck.zig");
const ui = @import("ui.zig");

const Mount = struct {
    kind: enum { car, cannon, launcher },
    seat: usize,
};

var mount: ?Mount = null;
var engaged = false;
var blend: f32 = 0;

fn selected(g: *const game.Game) ?Mount {
    if (!battle.playing(g) or g.dead > 0 or battle.watching() or battle.picking() or @import("missilecam.zig").riding() or @import("killcam.zig").covers()) return null;
    if (truck.seat) |i| {
        const t = truck.trucks[i];
        if (!t.active or t.hp <= 0) return null;
        return .{ .kind = if (t.kind == .battle_tank) .cannon else .launcher, .seat = i };
    }
    return .{ .kind = .car, .seat = @import("carguns.zig").armed(g) orelse return null };
}

pub fn available(g: *const game.Game) bool {
    return selected(g) != null;
}

pub fn hint(g: *const game.Game) ?[:0]const u8 {
    const m = selected(g) orelse return null;
    if (engaged and mount != null and std.meta.eql(mount.?, m)) return "ZOOM OUT";
    return if (m.kind == .car) "2x SCOPE" else "3x SCOPE";
}

pub fn active() bool {
    return engaged;
}

pub fn toggle() void {
    if (mount != null) engaged = !engaged;
}

fn weight() f32 {
    return blend * blend * (3 - 2 * blend);
}

fn power() f32 {
    const m = mount orelse return 1;
    return 1 + weight() * (if (m.kind == .car) @as(f32, 1) else 2);
}

fn selectMount(next: ?Mount) void {
    if (std.meta.eql(mount, next)) return;
    mount = next;
    engaged = false;
    blend = 0;
}

pub fn update(g: *const game.Game, dt: f32, live: bool, captured: bool) f32 {
    selectMount(if (live) selected(g) else null);
    if (mount == null) return 1;
    if (captured and (rl.IsKeyPressed(rl.KEY_N) or rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_MIDDLE))) toggle();

    blend = math.clamp01(blend + dt * (if (engaged) @as(f32, 6) else -8));

    return 1 / power();
}

fn current(g: *const game.Game) ?Mount {
    return if (blend > 0 and std.meta.eql(mount, selected(g))) mount else null;
}

fn pitch(g: *const game.Game, m: Mount) f32 {
    return switch (m.kind) {
        .car => aimcam.aimed(g.pitch),
        .cannon => std.math.clamp(g.pitch, -1.25, 1.25),
        .launcher => std.math.clamp(g.pitch, -0.55, 1.25),
    };
}

pub fn view(g: *const game.Game, raw: game.View) game.View {
    const m = current(g) orelse return raw;

    var out = raw;
    out.forward = raw.forward.lerp(math.lookDir(g.yaw, pitch(g, m)), weight()).normalize();
    out.right = out.forward.cross(math.up).normalize();
    out.up = out.right.cross(out.forward);

    return out;
}

pub fn fovy(g: *const game.Game, degrees: f32) f32 {
    if (current(g) == null) return degrees;
    return magnify(degrees, power());
}

fn magnify(degrees: f32, zoom: f32) f32 {
    const half = std.math.degreesToRadians(degrees * 0.5);
    return std.math.radiansToDegrees(2 * std.math.atan(@tan(half) / zoom));
}

fn line(a: rl.Vector2, b: rl.Vector2, width: f32, alpha: f32) void {
    rl.DrawLineEx(a, b, width + 2, ui.fade(ui.ink, alpha * 0.74));
    rl.DrawLineEx(a, b, width, ui.fade(ui.white, alpha));
}

pub fn draw(g: *const game.Game, cam: rl.Camera3D, font: rl.Font) void {
    const m = current(g) orelse return;
    const at = aimcam.place(cam, g.yaw, pitch(g, m));
    const u = @min(@as(f32, @floatFromInt(rl.GetScreenHeight())) / 900, @as(f32, @floatFromInt(rl.GetScreenWidth())) / 1500);
    const k = weight();
    const thick = @max(1, 1.6 * u);

    const radius = 184 * u;
    rl.DrawRing(at, radius - 5 * u, radius + 5 * u, 0, 360, 72, ui.fade(ui.ink, 0.22 * k));
    rl.DrawRing(at, radius - thick, radius, 0, 360, 72, ui.fade(ui.white, 0.46 * k));

    for ([_]f32{ -1, 1 }) |side| {
        const step = side * u;
        line(ui.v2(at.x + 34 * step, at.y), ui.v2(at.x + 132 * step, at.y), thick, k);
        for (0..5) |i| {
            const x = at.x + (46 + 20 * @as(f32, @floatFromInt(i))) * step;
            const half = if (i % 2 == 0) 7 * u else 3.5 * u;
            line(ui.v2(x, at.y - half), ui.v2(x, at.y + half), thick, k);
        }
        line(ui.v2(at.x + 7 * step, at.y + 8 * u), at, thick, k);
    }
    line(ui.v2(at.x, at.y - 80 * u), ui.v2(at.x, at.y - 34 * u), thick, k);
    const label: [:0]const u8 = if (m.kind == .car) "2x" else "3x";
    ui.outlined(font, label, at.x + 102 * u, at.y + 13 * u, 18 * u, ui.fade(ui.yellow, k));
}

test "vehicle optics preserve image magnification across base FOVs" {
    for ([_]f32{ 55, 80, 100 }) |degrees| {
        for ([_]f32{ 1, 2, 3 }) |zoom| {
            const before = @tan(std.math.degreesToRadians(degrees * 0.5));
            const after = @tan(std.math.degreesToRadians(magnify(degrees, zoom) * 0.5));
            try std.testing.expectApproxEqAbs(zoom, before / after, 0.00001);
        }
    }
}

test "scope holds on the same vehicle and resets when changing mounts or leaving" {
    defer selectMount(null);
    const car: Mount = .{ .kind = .car, .seat = 0 };
    selectMount(car);
    toggle();
    blend = 1;
    selectMount(car);
    try std.testing.expect(active());
    try std.testing.expectEqual(@as(f32, 2), power());
    for ([_]Mount{ .{ .kind = .car, .seat = 1 }, .{ .kind = .cannon, .seat = 1 }, .{ .kind = .launcher, .seat = 1 } }) |next| {
        selectMount(next);
        try std.testing.expect(!active());
        try std.testing.expectEqual(@as(f32, 1), power());
        toggle();
        blend = 1;
        try std.testing.expectEqual(if (next.kind == .car) @as(f32, 2) else 3, power());
    }
    selectMount(null);
    toggle();
    try std.testing.expect(!active());
    try std.testing.expectEqual(@as(f32, 1), power());
}
