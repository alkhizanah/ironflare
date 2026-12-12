const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const game_mod = @import("game.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const ui = @import("ui.zig");

const Vec3 = shared.math.Vec3;

pub fn draw(g: *const game_mod.Game, cam: rl.Camera3D) void {
    const eye: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const ahead = (Vec3{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z }).sub(eye).normalize();
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const v = theme.view();

    for (g.vehicles) |car| {
        if (!car.alive() or car.pos.y < -20) continue;

        const top = car.pos.add(.{ .y = car.spec().height + 0.5 });
        const to = top.sub(eye);
        const dist = to.length();

        if (dist < 1 or dist > 22 or to.dot(ahead) < 0.1 * dist) continue;

        const p = rl.GetWorldToScreen(.{ .x = top.x, .y = top.y, .z = top.z }, cam);

        if (p.x < 0 or p.x > w or p.y < 0 or p.y > h) continue;

        const name: [:0]const u8 = car.spec().name;
        const size = v.fs(std.math.clamp(26 - dist * 0.4, 13, 24));
        const tw = ui.width(theme.bold, name, size);

        ui.outlined(theme.bold, name, @round(p.x - tw / 2), @round(p.y - size), size, kit.cream);
    }
}
