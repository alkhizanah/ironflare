const std = @import("std");
const rl = @import("raylib");
const math = @import("shared").math;
const game = @import("game.zig");
const battle = @import("battle.zig");
const aimcam = @import("aimcam.zig");
const truck = @import("samtruck.zig");
const ui = @import("ui.zig");

const Mount = struct {
    cannon: bool,
    seat: usize,
};

var mount: ?Mount = null;
var engaged = false;
var blend: f32 = 0;

fn selected(g: *const game.Game) ?Mount {
    if (!battle.playing(g) or g.dead > 0 or battle.watching() or battle.picking() or @import("missilecam.zig").riding() or @import("killcam.zig").covers()) return null;
    if (truck.cannonSelected()) return .{ .cannon = true, .seat = truck.seat.? };
    return .{ .cannon = false, .seat = @import("carguns.zig").armed(g) orelse return null };
}

pub fn available(g: *const game.Game) bool {
    return selected(g) != null;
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
    return 1 + weight() * (if (m.cannon) @as(f32, 2) else 1);
}

pub fn update(g: *const game.Game, dt: f32, live: bool, captured: bool) f32 {
    const next = if (live) selected(g) else null;

    if (!std.meta.eql(mount, next)) {
        mount = next;
        engaged = false;
        blend = 0;
    }

    if (mount == null) return 1;
    if (captured and (rl.IsKeyPressed(rl.KEY_N) or rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_MIDDLE))) toggle();

    blend = math.clamp01(blend + dt * (if (engaged) @as(f32, 6) else -8));

    return 1 / power();
}

fn current(g: *const game.Game) ?Mount {
    return if (blend > 0 and std.meta.eql(mount, selected(g))) mount else null;
}

fn pitch(g: *const game.Game, m: Mount) f32 {
    return if (m.cannon) std.math.clamp(g.pitch, -1.25, 1.25) else aimcam.aimed(g.pitch);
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
    const label: [:0]const u8 = if (m.cannon) "3x" else "2x";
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
