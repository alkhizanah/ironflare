const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");

const Vec3 = shared.math.Vec3;

pub var on = false;
pub var force_shake: f32 = 0;
var trace = false;

var eye: Vec3 = .{};
var aim: Vec3 = .{};
var shown: Vec3 = .{};
var end: Vec3 = .{};
var pellet: Vec3 = .{};
var count: u32 = 0;
var muzzle_px: ?[2]f32 = null;
var far_px: [2]f32 = .{ 0, 0 };

pub fn barrel(near: [2]f32, far: [2]f32) void {
    muzzle_px = near;
    far_px = far;
}

fn ndc(at: [2]f32, w: f32, h: f32) rl.Vector2 {
    return .{ .x = (at[0] + 1) * 0.5 * w, .y = (1 - at[1]) * 0.5 * h };
}

fn drawBarrel(w: f32, h: f32) void {
    const near = muzzle_px orelse return;
    const a = ndc(near, w, h);
    const b = ndc(far_px, w, h);
    const yellow: rl.Color = .{ .r = 255, .g = 230, .b = 40, .a = 255 };
    const white: rl.Color = .{ .r = 255, .g = 255, .b = 255, .a = 255 };
    var buf: [120]u8 = undefined;

    rl.DrawLineEx(a, b, 3, yellow);
    rl.DrawCircleV(a, 6, yellow);
    rl.DrawCircleLinesV(b, 10, yellow);
    rl.DrawLineEx(.{ .x = w / 2 - 22, .y = h / 2 }, .{ .x = w / 2 + 22, .y = h / 2 }, 2, white);
    rl.DrawLineEx(.{ .x = w / 2, .y = h / 2 - 22 }, .{ .x = w / 2, .y = h / 2 + 22 }, 2, white);

    const miss = @sqrt((b.x - w / 2) * (b.x - w / 2) + (b.y - h / 2) * (b.y - h / 2));
    const line = std.fmt.bufPrintSentinel(&buf, "barrel at 30 m: {d:.1} px from centre", .{miss}, 0) catch return;

    std.debug.print("BARREL {d:.1} {d:.1} {d:.1} {d:.1} {d:.1}\n", .{ miss, a.x, a.y, b.x, b.y });

    rl.DrawText(line.ptr, 16, 64, 20, white);
}

pub fn setup() void {
    const env = std.c.getenv("DF_AIMDEBUG") orelse return;
    const value = std.mem.span(env);

    on = true;
    trace = std.mem.eql(u8, value, "trace");
    force_shake = std.fmt.parseFloat(f32, value) catch 0;
}

fn mrad(a: Vec3, b: Vec3) f32 {
    return std.math.atan2(a.cross(b).length(), a.dot(b)) * 1000;
}

pub fn shot(from: Vec3, aimed: Vec3, view_dir: Vec3) void {
    eye = from;
    aim = aimed;
    shown = view_dir;
}

pub fn impact(dir: Vec3, at: Vec3) void {
    pellet = dir;
    end = at;
    count += 1;
    const went = at.sub(eye).normalize();

    std.debug.print("AIMDEBUG shot {d} shake_mrad {d:.2} spread_mrad {d:.2} impact_vs_aim_mrad {d:.2} impact_vs_view_mrad {d:.2} dist {d:.1}\n", .{ count, mrad(shown, aim), mrad(aim, dir), mrad(aim, went), mrad(shown, went), at.distance(eye) });
}

fn project(at: Vec3, cam: rl.Camera3D) ?rl.Vector2 {
    const from: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const to: Vec3 = .{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z };

    if (at.sub(from).dot(to.sub(from)) <= 0.001) return null;

    return rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam);
}

pub fn frame(index: u32, mouse: rl.Vector2, accepted: bool, yaw: f32, pitch: f32, ads: f32, view_eye: Vec3, cam: rl.Camera3D) void {
    if (!trace) return;

    std.debug.print("AIMFRAME {d} {d:.3} {d:.3} {} {d:.6} {d:.6} {d:.4} {d:.4} {d:.4} {d:.4} {d:.4} {d:.4} {d:.4} {d:.4}\n", .{
        index,      mouse.x,    mouse.y,    accepted,       yaw,            pitch,          ads, cam.fovy,
        view_eye.x, view_eye.y, view_eye.z, cam.position.x, cam.position.y, cam.position.z,
    });
}

fn cross(at: rl.Vector2, size: f32, color: rl.Color) void {
    rl.DrawLineEx(.{ .x = at.x - size, .y = at.y - size }, .{ .x = at.x + size, .y = at.y + size }, 2, color);
    rl.DrawLineEx(.{ .x = at.x - size, .y = at.y + size }, .{ .x = at.x + size, .y = at.y - size }, 2, color);
}

pub fn draw(cam: rl.Camera3D) void {
    if (!on) return;

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());

    drawBarrel(w, h);

    if (count == 0) return;
    const cx = w / 2;
    const cy = h / 2;
    const went = end.sub(eye).normalize();
    const depth = end.distance(eye);
    const red: rl.Color = .{ .r = 255, .g = 80, .b = 80, .a = 255 };
    const blue: rl.Color = .{ .r = 90, .g = 200, .b = 255, .a = 255 };
    const green: rl.Color = .{ .r = 120, .g = 255, .b = 120, .a = 255 };
    var buf: [200]u8 = undefined;

    if (project(eye.add(shown.scale(depth)), cam)) |old| cross(old, 7, red);
    if (project(eye.add(aim.scale(depth)), cam)) |at| {
        rl.DrawLineEx(.{ .x = cx, .y = cy }, at, 1, blue);
        rl.DrawCircleLinesV(at, 9, blue);
    }
    if (project(end, cam)) |hit| rl.DrawCircleV(hit, 4, green);

    const line = std.fmt.bufPrintSentinel(&buf, "shot {d}  shake {d:.1} mrad  impact from aim {d:.1} mrad  impact from shaken view {d:.1} mrad", .{ count, mrad(shown, aim), mrad(aim, went), mrad(shown, went) }, 0) catch return;

    rl.DrawText(line.ptr, 16, 16, 20, rl.Color{ .r = 255, .g = 255, .b = 255, .a = 255 });
    rl.DrawText("Blue: aim at shot time    Red: view at shot time    Green: impact", 16, 40, 20, rl.Color{ .r = 255, .g = 255, .b = 255, .a = 255 });
}
