const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const audio = @import("audio.zig");

const Vec3 = shared.math.Vec3;
const State = shared.race.State;

pub const lamp_count = 5;
pub const countdown_time: f32 = 3;
pub const go_shown: f32 = 0.6;
pub const calm_alpha: f32 = 1;

pub var hud_alpha: f32 = 1;

const go_green = rl.Color{ .r = 84, .g = 222, .b = 112, .a = 255 };
const lamp_red = rl.Color{ .r = 255, .g = 44, .b = 34, .a = 255 };
const lamp_core = rl.Color{ .r = 255, .g = 150, .b = 120, .a = 255 };
const lamp_off = rl.Color{ .r = 34, .g = 26, .b = 28, .a = 255 };
const plate_ink = rl.Color{ .r = 12, .g = 12, .b = 14, .a = 255 };
const lamp_u = [lamp_count]f32{ -2.32, -1.16, 0, 1.16, 2.32 };
const board_half_width: f32 = 2.9;
const board_height: f32 = 5.25;
const board_half_height: f32 = 0.4;
const board_depth: f32 = 0.63;
const lamp_radius: f32 = 0.34;

pub const Lamps = struct {
    lit: u8,
    go: bool,
};

pub fn lamps(s: *const State) Lamps {
    if (s.phase == .countdown) {
        const k = std.math.clamp(s.countdown / countdown_time, 0, 1);

        return .{ .lit = @intFromFloat(@ceil(k * lamp_count)), .go = false };
    }

    return .{ .lit = 0, .go = s.phase == .running and s.go_timer > 1 - go_shown };
}

pub fn digit(s: *const State) u32 {
    return @max(1, @as(u32, @intFromFloat(@ceil(s.countdown))));
}

pub fn sinceTick(s: *const State) f32 {
    if (s.phase == .countdown) return std.math.clamp(@ceil(s.countdown) - s.countdown, 0, 1);

    return std.math.clamp(1 - s.go_timer, 0, 1);
}

pub fn active(s: *const State) bool {
    const l = lamps(s);

    return s.phase == .countdown or l.go;
}

pub fn calm(s: *const State) f32 {
    if (s.phase == .countdown) return calm_alpha;

    if (s.phase != .running or s.go_timer <= 0) return 1;

    const back = std.math.clamp((1 - s.go_timer - 0.1) / go_shown, 0, 1);

    return calm_alpha + (1 - calm_alpha) * back;
}

fn pop(since: f32) f32 {
    const k = std.math.clamp(since / 0.24, 0, 1);

    return 1 + 0.34 * (1 - k) * (1 - k);
}

var heard_lit: i32 = -1;
var heard_go = false;

fn listen(s: *const State) void {
    const l = lamps(s);

    if (s.phase == .countdown) {
        if (heard_lit != l.lit) {
            if (heard_lit >= 0) audio.ui(.hover);

            heard_lit = l.lit;
        }

        heard_go = false;

        return;
    }

    heard_lit = -1;

    if (l.go and !heard_go) audio.ui(.toast);

    heard_go = l.go;
}

pub var held = false;

pub fn hud(s: *const State, v: theme.View) void {
    hud_alpha = calm(s);

    if (held) return;

    listen(s);

    if (!active(s)) return;

    const u = frame.unit();
    const l = lamps(s);
    const w = 14 * u;
    const h = 10 * u;
    const rect: rl.Rectangle = .{ .x = @round(v.cx() - w / 2), .y = @round(v.h * 0.2), .width = w, .height = h };
    const scale = pop(sinceTick(s));
    const size = 6 * u * scale;

    theme.round(rect, 1.5 * u, theme.fade(kit.navy, 0.8));

    var buf: [8:0]u8 = undefined;
    const text: [:0]const u8 = if (l.go) "GO" else std.fmt.bufPrintSentinel(&buf, "{d}", .{digit(s)}, 0) catch "";
    const ink = if (l.go) go_green else kit.cream;

    theme.center(theme.heavy, text, rect.x + w / 2, rect.y + 4.1 * u, size, ink);

    const gap = 2.3 * u;
    const first = rect.x + w / 2 - gap * 2;
    const y = rect.y + h - 1.9 * u;

    for (0..lamp_count) |i| {
        const at: rl.Vector2 = .{ .x = first + gap * @as(f32, @floatFromInt(i)), .y = y };
        const on = i < l.lit;

        if (l.go) {
            rl.DrawCircleV(at, 0.62 * u, go_green);
        } else if (on) {
            rl.DrawCircleV(at, 0.62 * u, lamp_red);
        } else {
            rl.DrawCircleV(at, 0.62 * u, theme.fade(kit.cream, 0.14));
        }
    }
}

fn disc(centre: Vec3, across: Vec3, up: Vec3, radius: f32, inner: rl.Color, rim: rl.Color) void {
    const steps = 24;

    rlgl.rlBegin(rlgl.RL_TRIANGLES);

    for (0..steps) |i| {
        const a0 = std.math.tau * @as(f32, @floatFromInt(i)) / steps;
        const a1 = std.math.tau * @as(f32, @floatFromInt(i + 1)) / steps;
        const p0 = centre.add(across.scale(@cos(a0) * radius)).add(up.scale(@sin(a0) * radius));
        const p1 = centre.add(across.scale(@cos(a1) * radius)).add(up.scale(@sin(a1) * radius));

        rlgl.rlColor4ub(inner.r, inner.g, inner.b, inner.a);
        rlgl.rlVertex3f(centre.x, centre.y, centre.z);
        rlgl.rlColor4ub(rim.r, rim.g, rim.b, rim.a);
        rlgl.rlVertex3f(p0.x, p0.y, p0.z);
        rlgl.rlVertex3f(p1.x, p1.y, p1.z);
    }

    rlgl.rlEnd();
}

fn plate(centre: Vec3, across: Vec3, up: Vec3, half_w: f32, half_h: f32, color: rl.Color) void {
    const a = centre.sub(across.scale(half_w)).sub(up.scale(half_h));
    const b = centre.add(across.scale(half_w)).sub(up.scale(half_h));
    const c = centre.add(across.scale(half_w)).add(up.scale(half_h));
    const d = centre.sub(across.scale(half_w)).add(up.scale(half_h));

    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(color.r, color.g, color.b, color.a);
    rlgl.rlVertex3f(a.x, a.y, a.z);
    rlgl.rlVertex3f(b.x, b.y, b.z);
    rlgl.rlVertex3f(c.x, c.y, c.z);
    rlgl.rlVertex3f(d.x, d.y, d.z);
    rlgl.rlEnd();
}

fn onGantryMap() bool {
    return false;
}

pub fn gantry(r: *gfx.Renderer, s: *const State, eye: Vec3) void {
    if (r.phase == .shadow or !onGantryMap()) return;

    const t = &shared.race.route.track;

    if (t.count == 0) return;

    const start = t.at(0);
    const mid = start.pos.add(start.right.scale((start.width_right - start.left) / 2));

    if (mid.sub(eye).length() > 220) return;

    const forward = start.tangent;
    const across = start.right;
    const up: Vec3 = .{ .y = 1 };
    const l = lamps(s);
    const centre = mid.add(.{ .y = board_height }).sub(forward.scale(board_depth + 0.04));
    const front = forward.scale(-0.035);

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableBackfaceCulling();
    rl.BeginShaderMode(.{ .id = rlgl.rlGetShaderIdDefault(), .locs = rlgl.rlGetShaderLocsDefault() });

    plate(centre, across, up, board_half_width, board_half_height + 0.05, plate_ink);

    for (lamp_u, 0..) |offset, i| {
        const at = centre.add(across.scale(offset)).add(front);
        const lit = l.go or i < l.lit;
        const body = if (l.go) go_green else if (lit) lamp_red else lamp_off;

        disc(at, across, up, lamp_radius + 0.04, plate_ink, plate_ink);
        disc(at.add(front), across, up, lamp_radius, body, body);

        if (lit) disc(at.add(front.scale(2)), across, up, lamp_radius * 0.5, if (l.go) rl.Color{ .r = 210, .g = 255, .b = 220, .a = 255 } else lamp_core, if (l.go) go_green else lamp_red);
    }

    rlgl.rlDrawRenderBatchActive();

    if (l.go or l.lit > 0) {
        r.blend(true);
        rlgl.rlDisableDepthMask();
        rlgl.rlSetBlendMode(rl.BLEND_ADDITIVE);

        for (lamp_u, 0..) |offset, i| {
            if (!(l.go or i < l.lit)) continue;

            const at = centre.add(across.scale(offset)).add(front.scale(4));
            const tint: rl.Color = if (l.go) .{ .r = 70, .g = 230, .b = 110, .a = 110 } else .{ .r = 255, .g = 40, .b = 30, .a = 110 };

            disc(at, across, up, lamp_radius * 2.3, tint, .{ .r = tint.r, .g = tint.g, .b = tint.b, .a = 0 });
        }

        rlgl.rlDrawRenderBatchActive();
        rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
        rlgl.rlEnableDepthMask();
        r.blend(false);
    }

    rl.EndShaderMode();
    rlgl.rlEnableBackfaceCulling();
}
