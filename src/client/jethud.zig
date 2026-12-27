const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const hud = @import("hud.zig");
const touch = @import("touch.zig");
const jetmode = @import("jetmode.zig");
const jetart = @import("jetart.zig");
const air = @import("air.zig");
const game_mod = @import("game.zig");
const net = @import("net.zig");
const jetonline = @import("jetonline.zig");

const math = shared.math;
const jetfight = shared.jetfight;
const guided = shared.guided;
const Vec3 = math.Vec3;
const Game = game_mod.Game;

const green: rl.Color = .{ .r = 122, .g = 246, .b = 150, .a = 255 };
const friend: rl.Color = .{ .r = 120, .g = 196, .b = 255, .a = 255 };
const danger: rl.Color = .{ .r = 255, .g = 78, .b = 62, .a = 255 };
const amber: rl.Color = .{ .r = 255, .g = 196, .b = 88, .a = 255 };
const shade: rl.Color = .{ .r = 6, .g = 14, .b = 18, .a = 255 };
const plate: rl.Color = .{ .r = 18, .g = 21, .b = 27, .a = 225 };

pub const names = [jetfight.seats][:0]const u8{ "You", "Flint", "Vapor", "Slate", "Cinder", "Onyx", "Drift", "Sable", "Comet", "Quartz", "Nomad", "Blitz", "Torch", "Rivet", "Echo", "Ember" };

fn pilotName(i: usize) [:0]const u8 {
    if (net.jet_room and !jetmode.fight.fighters[i].bot) {
        if (jetonline.name(i)) |n| return n;
    }
    return names[i];
}

const radar_reach: f32 = 6000;

const keyboard = [_]hud.Key{
    .{ .k = "A / D", .a = "Turn" },          .{ .k = "Space", .a = "Nose up" },
    .{ .k = "Ctrl", .a = "Nose down" },      .{ .k = "W / Shift", .a = "Afterburner" },
    .{ .k = "S", .a = "Air brake" },         .{ .k = "W + S", .a = "Hard turn" },
    .{ .k = "Q / E", .a = "Roll" },          .{ .k = "LMB", .a = "Gun" },
    .{ .k = "RMB / F", .a = "Missiles" },    .{ .k = "X", .a = "Flares" },
    .{ .k = "R / Tab", .a = "Next target" }, .{ .k = "C", .a = "Look at target" },
    .{ .k = "Mouse", .a = "Look round" },
};

const keyboard_mouse = keyboard[0 .. keyboard.len - 2].* ++ [_]hud.Key{ .{ .k = "C", .a = "Look round" }, .{ .k = "Mouse", .a = "Steer" } };

const controller = [_]hud.Key{
    .{ .k = "LS", .a = "Fly" },            .{ .k = "RS", .a = "Look" },
    .{ .k = "RT", .a = "Afterburner" },    .{ .k = "LT", .a = "Air brake" },
    .{ .k = "LT + RT", .a = "Hard turn" }, .{ .k = "RB", .a = "Gun" },
    .{ .k = "LB", .a = "Missiles" },       .{ .k = "X", .a = "Flares" },
    .{ .k = "Y", .a = "Next target" },     .{ .k = "B", .a = "Look at target" },
    .{ .k = "Start", .a = "Pause" },
};

pub fn binds(pad: bool) []const hud.Key {
    return if (pad) &controller else if (@import("settings.zig").mouse_jet) &keyboard_mouse else &keyboard;
}

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn v2(x: f32, y: f32) rl.Vector2 {
    return .{ .x = x, .y = y };
}

fn line(a: rl.Vector2, b: rl.Vector2, s: f32, ink: rl.Color, alpha: f32) void {
    rl.DrawLineEx(a, b, 3.8 * s, theme.fade(shade, 0.55 * alpha));
    rl.DrawLineEx(a, b, 1.6 * s, theme.fade(ink, alpha));
}

fn ring(x: f32, y: f32, r: f32, s: f32, ink: rl.Color, alpha: f32) void {
    arc(x, y, r, 0, 360, s, ink, alpha);
}

fn arc(x: f32, y: f32, r: f32, from: f32, to: f32, s: f32, ink: rl.Color, alpha: f32) void {
    const parts: c_int = @intFromFloat(std.math.clamp(r * 0.9, 20, 64));

    rl.DrawRing(v2(x, y), r - 1.7 * s, r + 1.7 * s, from, to, parts, theme.fade(shade, 0.55 * alpha));
    rl.DrawRing(v2(x, y), r - 0.8 * s, r + 0.8 * s, from, to, parts, theme.fade(ink, alpha));
}

fn widthOf(font: rl.Font, str: [:0]const u8, size: f32) f32 {
    return rl.MeasureTextEx(font, str.ptr, size, size * 0.03).x;
}

fn words(font: rl.Font, str: [:0]const u8, x: f32, cy: f32, size: f32, ink: rl.Color, alpha: f32) void {
    const y = cy - size * 0.5;

    for ([_][2]f32{ .{ 1, 1 }, .{ -1, 1 }, .{ 1, -1 }, .{ -1, -1 } }) |o| rl.DrawTextEx(font, str.ptr, v2(x + o[0] * size * 0.05, y + o[1] * size * 0.05), size, size * 0.03, theme.fade(shade, 0.7 * alpha));

    rl.DrawTextEx(font, str.ptr, v2(x, y), size, size * 0.03, theme.fade(ink, alpha));
}

fn centred(font: rl.Font, str: [:0]const u8, cx: f32, cy: f32, size: f32, ink: rl.Color, alpha: f32) void {
    words(font, str, cx - widthOf(font, str, size) / 2, cy, size, ink, alpha);
}

fn rightward(font: rl.Font, str: [:0]const u8, right: f32, cy: f32, size: f32, ink: rl.Color, alpha: f32) void {
    words(font, str, right - widthOf(font, str, size), cy, size, ink, alpha);
}

fn corners(x: f32, y: f32, half: f32, s: f32, ink: rl.Color, alpha: f32) void {
    const leg = half * 0.5;

    for ([_][2]f32{ .{ -1, -1 }, .{ 1, -1 }, .{ 1, 1 }, .{ -1, 1 } }) |c| {
        const px = x + c[0] * half;
        const py = y + c[1] * half;

        line(v2(px, py), v2(px - c[0] * leg, py), s, ink, alpha);
        line(v2(px, py), v2(px, py - c[1] * leg), s, ink, alpha);
    }
}

pub fn draw(_: *const Game) void {
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const s = @min(h / 720, w / 1180);
    const f = &jetmode.fight;
    const p = jetmode.me();

    header(f, w, s);
    kills(f, w, s);
    radio(w, s);

    if (!p.alive) return down(f, p, w, h, s);

    marks(f, p, w, h, s);
    readouts(p, w, h, s);
    radar(f, p, h, s);
    stores(p, w, h, s);
    warnings(f, p, w, h, s);
}

fn header(f: *const jetfight.Fight, w: f32, s: f32) void {
    var buf: [32]u8 = undefined;
    const side = f.fighters[jetfight.you].side;
    const left: u32 = @intFromFloat(@max(0, @ceil(f.setup.seconds - f.clock)));
    const cy = 30 * s;

    if (net.jet_room) {
        const room = if (net.lost) "Reconnecting" else print(&buf, "ROOM {d:0>3}", .{net.code});
        centred(theme.bold, room, w / 2, cy + 24 * s, 14 * s, if (net.lost) amber else friend, 0.95);
    }

    centred(theme.bold, print(&buf, "{d}:{d:0>2}", .{ left / 60, left % 60 }), w / 2, cy, 22 * s, green, 0.95);
    rightward(theme.bold, print(&buf, "{d}", .{f.score[side]}), w / 2 - 48 * s, cy, 30 * s, friend, 1);
    words(theme.bold, print(&buf, "{d}", .{f.score[1 - side]}), w / 2 + 48 * s, cy, 30 * s, danger, 1);
}

fn kills(f: *const jetfight.Fight, w: f32, s: f32) void {
    const mine = f.fighters[jetfight.you].side;
    var y = 30 * s;

    for (jetmode.tells) |t| {
        if (t.left <= 0) continue;

        const a = math.clamp01(t.left * 2);
        const size = 17 * s;
        const right = w - 28 * s;
        const dead = pilotName(t.dead);
        const dead_ink = if (f.fighters[t.dead].side == mine) friend else danger;

        rightward(theme.bold, dead, right, y, size, dead_ink, a);

        const x = right - widthOf(theme.bold, dead, size) - 12 * s;
        const verb: [:0]const u8 = if (t.killer == null) "crashed" else if (t.gun) "gun" else "missile";

        rightward(theme.body, verb, x, y, 14 * s, green, a * 0.9);

        if (t.killer) |k| rightward(theme.bold, pilotName(k), x - widthOf(theme.body, verb, 14 * s) - 12 * s, y, size, if (f.fighters[k].side == mine) friend else danger, a);

        y += 24 * s;
    }
}

fn radio(w: f32, s: f32) void {
    const n = jetmode.notes[0];

    if (n.left <= 0) return;

    const a = math.clamp01(@min(n.left * 3, (4.5 - n.left) * 6));
    const size = 17 * s;
    const name = pilotName(n.from);
    const text: [:0]const u8 = n.text[0..n.len :0];
    const tall = 50 * s;
    const wide = tall + 14 * s + @max(widthOf(theme.body, text, size), widthOf(theme.bold, name, 14 * s)) + 18 * s;
    const x = if (touch.shown) w / 2 - wide / 2 else 40 * s;
    const y = if (touch.shown) 62 * s else if (@import("settings.zig").show_fps) 72 * s else 40 * s;
    const inset = 9 * s;

    rl.DrawRectangleRec(.{ .x = x, .y = y, .width = wide, .height = tall }, theme.fade(plate, a));
    emblem(.{ .x = x + inset, .y = y + inset, .width = tall - inset * 2, .height = tall - inset * 2 }, s, n.from, a);
    rl.DrawTextEx(theme.bold, name.ptr, v2(x + tall + 4 * s, y + 9 * s), 14 * s, 0.4 * s, theme.fade(friend, a));
    rl.DrawTextEx(theme.body, text.ptr, v2(x + tall + 4 * s, y + 25 * s), size, 0.4 * s, theme.fade(kit.cream, a));
}

fn emblem(r: rl.Rectangle, s: f32, id: u8, a: f32) void {
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;
    const k = r.width / 2;
    const lean = 0.16 + 0.07 * @as(f32, @floatFromInt(id % 5));

    rl.DrawRectangleLinesEx(r, 1.6 * s, theme.fade(friend, a));
    rl.DrawTriangle(v2(cx, cy - k * 0.68), v2(cx - k * 0.66, cy + k * 0.5), v2(cx, cy + k * lean), theme.fade(friend, a));
    rl.DrawTriangle(v2(cx, cy - k * 0.68), v2(cx, cy + k * lean), v2(cx + k * 0.66, cy + k * 0.5), theme.fade(friend, a * 0.62));
}

fn down(f: *const jetfight.Fight, p: *const jetfight.Fighter, w: f32, h: f32, s: f32) void {
    if (f.over) return;

    var buf: [48]u8 = undefined;
    const left: u32 = @intFromFloat(@ceil(@max(0, jetfight.respawn_after - p.down_for)));

    centred(theme.heavy, "SHOT DOWN", w / 2, h * 0.3, 44 * s, danger, 1);
    centred(theme.bold, print(&buf, "New jet in {d}", .{left}), w / 2, h * 0.3 + 40 * s, 20 * s, green, 1);
}

fn onScreen(at: [3]f32, w: f32, h: f32, pad: f32) bool {
    return at[0] > pad and at[0] < w - pad and at[1] > pad and at[1] < h - pad;
}

fn marks(f: *const jetfight.Fight, p: *const jetfight.Fighter, w: f32, h: f32, s: f32) void {
    const here = jetmode.alphaPos(jetfight.you);
    var buf: [48]u8 = undefined;

    for (f.fighters, 0..) |o, i| {
        if (!o.active or !o.alive or i == jetfight.you) continue;

        const target = p.want == @as(u8, @intCast(i));
        const at = jetmode.alphaPos(i);
        const d = at.sub(here).length();
        const foe = o.side != p.side;
        const veiled = f.cloud(at) > 0.6;

        if (veiled and !target) continue;

        const spot = jetmode.project2(at, w, h) orelse continue;

        if (!onScreen(spot, w, h, 14 * s)) continue;

        const ink = if (!foe) friend else if (target and p.lock.full) danger else green;
        const real = air.specs[o.kind].radius * h * 0.5 / @tan(jetmode.shown_fov * std.math.pi / 360) / spot[2];
        const half = std.math.clamp(real, 13 * s, 60 * s);
        const a: f32 = if (target) 1 else if (d > 3500) 0.55 else 0.85;

        if (foe) corners(spot[0], spot[1], half, s, ink, a) else {
            const y = spot[1] - half;

            line(v2(spot[0] - 8 * s, y - 7 * s), v2(spot[0], y), s, ink, a);
            line(v2(spot[0], y), v2(spot[0] + 8 * s, y - 7 * s), s, ink, a);
        }

        if (target) {
            words(theme.bold, pilotName(i), spot[0] + half + 9 * s, spot[1] - 8 * s, 15 * s, ink, a);
            words(theme.body, distance(&buf, d), spot[0] + half + 9 * s, spot[1] + 9 * s, 15 * s, ink, a);

            if (o.health() < 0.99) {
                const wide = half * 2;

                rl.DrawRectangleRec(.{ .x = spot[0] - half, .y = spot[1] + half + 6 * s, .width = wide, .height = 3 * s }, theme.fade(shade, 0.45));
                rl.DrawRectangleRec(.{ .x = spot[0] - half, .y = spot[1] + half + 6 * s, .width = wide * o.health(), .height = 3 * s }, theme.fade(ink, 1));
            }

            locking(p, spot, half, s);
        } else if (!foe or d < 3500) centred(theme.body, if (foe) distance(&buf, d) else pilotName(i), spot[0], if (foe) spot[1] + half + 11 * s else spot[1] - half - 17 * s, 13 * s, ink, a);
    }

    const nose = jetmode.project2(here.add(p.fly.fwd.scale(2200)), w, h);

    if (p.want) |k| {
        const o = f.fighters[k];
        const d = o.fly.pos.sub(p.fly.pos).length();

        if (o.alive and d < jetfight.gun_reach) {
            if (f.lead(jetfight.you, k)) |ahead| {
                if (jetmode.project2(ahead, w, h)) |spot| {
                    const body = jetmode.project2(jetmode.alphaPos(k), w, h);
                    const close = if (nose) |n| std.math.hypot(spot[0] - n[0], spot[1] - n[1]) < 20 * s else false;
                    const ink = if (close) danger else amber;

                    if (body) |b| {
                        const dx = spot[0] - b[0];
                        const dy = spot[1] - b[1];
                        const len = std.math.hypot(dx, dy);

                        if (len > 24 * s) line(v2(b[0] + dx / len * 12 * s, b[1] + dy / len * 12 * s), v2(spot[0] - dx / len * 10 * s, spot[1] - dy / len * 10 * s), s * 0.7, ink, 0.6);
                    }

                    ring(spot[0], spot[1], 9 * s, s * 1.2, ink, 1);
                    rl.DrawCircleV(v2(spot[0], spot[1]), 2 * s, ink);
                }
            }
        }

        const seen = jetmode.project2(jetmode.alphaPos(k), w, h);

        if (o.alive and (seen == null or !onScreen(seen.?, w, h, 40 * s))) pointer(jetmode.alphaPos(k), w, h, s);
    }

    if (nose) |n| {
        const hit = p.hit_mark > 0;
        const ink = if (hit) danger else green;
        const gap = 7 * s;
        const leg = 9 * s;

        for ([_][2]f32{ .{ 1, 0 }, .{ -1, 0 }, .{ 0, 1 }, .{ 0, -1 } }) |c| line(v2(n[0] + c[0] * gap, n[1] + c[1] * gap), v2(n[0] + c[0] * (gap + leg), n[1] + c[1] * (gap + leg)), s, ink, 1);

        if (p.heat > 0.3) arc(n[0], n[1], 24 * s, -90, -90 + 360 * p.heat, s, if (p.jammed) danger else amber, 0.9);
        if (hit) for ([_][2]f32{ .{ 1, 1 }, .{ -1, 1 }, .{ 1, -1 }, .{ -1, -1 } }) |c| line(v2(n[0] + c[0] * 13 * s, n[1] + c[1] * 13 * s), v2(n[0] + c[0] * 21 * s, n[1] + c[1] * 21 * s), s * 1.3, kit.cream, 1);
    }

    const drift = guided.angle(p.fly.fwd, p.fly.path);
    const shows = math.clamp01((drift - 0.02) / 0.03) * 0.85;

    if (shows > 0.02) {
        if (jetmode.project2(here.add(p.fly.path.scale(2200)), w, h)) |at| {
            if (onScreen(at, w, h, 14 * s)) {
                ring(at[0], at[1], 5 * s, s * 0.9, green, shows);
                line(v2(at[0] - 13 * s, at[1]), v2(at[0] - 6 * s, at[1]), s * 0.9, green, shows);
                line(v2(at[0] + 6 * s, at[1]), v2(at[0] + 13 * s, at[1]), s * 0.9, green, shows);
                line(v2(at[0], at[1] - 11 * s), v2(at[0], at[1] - 6 * s), s * 0.9, green, shows);
            }
        }
    }

    if (jetmode.scheme == .mouse and !p.bot) {
        if (jetmode.project2(here.add(jetmode.aim.scale(2200)), w, h)) |at| ring(at[0], at[1], 15 * s, s, green, 0.9);
    }
}

fn locking(p: *const jetfight.Fighter, spot: [3]f32, half: f32, s: f32) void {
    if (p.lock.held <= 0) return;

    const k = math.clamp01(p.lock.held / 0.85);

    if (p.lock.full) {
        ring(spot[0], spot[1], half * 1.42 + 4 * s, s * 1.4, danger, 1);
        centred(theme.bold, "LOCK", spot[0], spot[1] - half * 1.42 - 16 * s, 16 * s, danger, 1);

        return;
    }

    const r = half * 1.42 + 4 * s + (1 - k) * 90 * s;

    for (0..4) |i| {
        const at = @as(f32, @floatFromInt(i)) * 90 + k * 90;

        arc(spot[0], spot[1], r, at + 12, at + 78, s * 1.2, amber, 0.4 + 0.6 * k);
    }
}

fn distance(buf: []u8, d: f32) [:0]const u8 {
    return if (d >= 1000) print(buf, "{d:.1} km", .{d / 1000}) else print(buf, "{d} m", .{@as(u32, @intFromFloat(d / 10)) * 10});
}

fn pointer(at: Vec3, w: f32, h: f32, s: f32) void {
    const v = jetmode.shown;
    const to = at.sub(v.eye).normalize();
    const d = Vec3{ .x = to.dot(v.right), .y = to.dot(v.up), .z = to.dot(v.forward) };
    const cx = w / 2;
    const cy = h * 0.235;
    const size = 40 * s;
    var side = d.cross(.{ .y = 1 });

    side = if (side.length() < 0.1) .{ .x = 1 } else side.normalize();

    const lift = side.cross(d).normalize();
    const pts = [_]Vec3{ d.scale(1), d.scale(-0.55).add(side.scale(0.5)), d.scale(-0.55).sub(side.scale(0.5)), d.scale(-0.25).add(lift.scale(0.24)), d.scale(-0.25).sub(lift.scale(0.24)) };
    var flat: [pts.len]rl.Vector2 = undefined;

    for (pts, &flat) |p, *out| {
        const depth = 2.6 / (2.6 + p.z);

        out.* = v2(cx + p.x * size * depth, cy - p.y * size * depth);
    }

    const faces = [_][3]u8{ .{ 0, 1, 3 }, .{ 0, 3, 2 }, .{ 0, 4, 1 }, .{ 0, 2, 4 }, .{ 1, 4, 3 }, .{ 2, 3, 4 } };

    for (faces) |f| {
        const n = pts[f[1]].sub(pts[f[0]]).cross(pts[f[2]].sub(pts[f[0]])).normalize();
        const lit = 0.25 + 0.4 * @abs(n.y) + 0.2 * @abs(n.x);
        const ink: rl.Color = .{ .r = @intFromFloat(122 * lit), .g = @intFromFloat(246 * lit), .b = @intFromFloat(150 * lit), .a = 200 };

        rl.DrawTriangle(flat[f[0]], flat[f[1]], flat[f[2]], ink);
        rl.DrawTriangle(flat[f[0]], flat[f[2]], flat[f[1]], ink);
    }

    for ([_][2]u8{ .{ 0, 1 }, .{ 0, 2 }, .{ 0, 3 }, .{ 0, 4 }, .{ 1, 3 }, .{ 3, 2 }, .{ 1, 4 }, .{ 4, 2 } }) |e| rl.DrawLineEx(flat[e[0]], flat[e[1]], 1.4 * s, green);

    var buf: [24]u8 = undefined;

    centred(theme.bold, distance(&buf, at.sub(jetmode.alphaPos(jetfight.you)).length()), cx, cy + size + 16 * s, 15 * s, green, 1);
}

fn readouts(p: *const jetfight.Fighter, w: f32, h: f32, s: f32) void {
    const cx = w / 2;
    const cy = h / 2;
    const reach = 190 * s;
    var buf: [24]u8 = undefined;
    const speed: u32 = @intFromFloat(@round(p.fly.speed * 3.6));
    const height: u32 = @intFromFloat(@max(0, @round(p.fly.pos.y)));
    const slow = p.fly.stalled;
    const low = height < 350 and p.fly.path.y < 0;
    const box_w = 92 * s;
    const box_h = 30 * s;

    frameBox(cx - reach - box_w, cy - box_h / 2, box_w, box_h, s, if (slow) danger else green);
    rightward(theme.bold, print(&buf, "{d}", .{speed}), cx - reach - 10 * s, cy, 23 * s, if (slow) danger else green, 1);
    words(theme.body, "km/h", cx - reach - box_w, cy - box_h / 2 - 11 * s, 13 * s, green, 0.85);
    frameBox(cx + reach, cy - box_h / 2, box_w, box_h, s, if (low) danger else green);
    rightward(theme.bold, print(&buf, "{d}", .{height}), cx + reach + box_w - 10 * s, cy, 23 * s, if (low) danger else green, 1);
    words(theme.body, "m", cx + reach + box_w - 13 * s, cy - box_h / 2 - 11 * s, 13 * s, green, 0.85);

    const bar_y = cy + box_h / 2 + 9 * s;

    rl.DrawRectangleRec(.{ .x = cx - reach - box_w, .y = bar_y, .width = box_w, .height = 4 * s }, theme.fade(shade, 0.4));
    rl.DrawRectangleRec(.{ .x = cx - reach - box_w, .y = bar_y, .width = box_w * p.fly.burner, .height = 4 * s }, if (p.fly.spent) danger else if (p.fly.burning) amber else green);

    const pull = jetmode.felt_g;
    const lean: i32 = @intFromFloat(@round(jetmode.felt_alpha * std.math.deg_per_rad));
    const left = cx - reach - box_w;
    const strained = pull > p.jet().flight.limit * 1.08;
    const deep = jetmode.felt_alpha > shared.jetflight.critical * 1.1;

    words(theme.body, "G", left, bar_y + 17 * s, 14 * s, green, 0.85);
    rightward(theme.bold, print(&buf, "{d:.1}", .{pull}), cx - reach - 10 * s, bar_y + 17 * s, 16 * s, if (strained) amber else green, 1);
    words(theme.body, "AOA", left, bar_y + 34 * s, 14 * s, green, 0.85);
    rightward(theme.bold, print(&buf, "{d}", .{lean}), cx - reach - 10 * s, bar_y + 34 * s, 16 * s, if (deep) amber else green, 1);

    if (slow) centred(theme.bold, "STALL", cx, cy + 92 * s, 24 * s, danger, 1) else if (low) centred(theme.bold, "PULL UP", cx, cy + 92 * s, 24 * s, danger, 1) else if (p.outside > 0) centred(theme.bold, "TURN BACK TO THE FIGHT", cx, cy + 92 * s, 20 * s, amber, 1);
}

fn frameBox(x: f32, y: f32, w: f32, h: f32, s: f32, ink: rl.Color) void {
    rl.DrawRectangleRec(.{ .x = x, .y = y, .width = w, .height = h }, theme.fade(shade, 0.34));
    line(v2(x, y), v2(x + w, y), s, ink, 0.9);
    line(v2(x + w, y), v2(x + w, y + h), s, ink, 0.9);
    line(v2(x + w, y + h), v2(x, y + h), s, ink, 0.9);
    line(v2(x, y + h), v2(x, y), s, ink, 0.9);
}

fn radar(f: *const jetfight.Fight, p: *const jetfight.Fighter, h: f32, s: f32) void {
    const r = 74 * s;
    const cx = if (touch.shown) 250 * s else 28 * s + r;
    const cy = if (touch.shown) 28 * s + r else h - 28 * s - r;
    const flat = Vec3{ .x = p.fly.fwd.x, .z = p.fly.fwd.z };
    const fwd = if (flat.length() < 0.05) Vec3{ .z = 1 } else flat.normalize();
    const right = fwd.cross(math.up);

    rl.DrawCircleV(v2(cx, cy), r, theme.fade(shade, 0.42));
    ring(cx, cy, r, s, green, 0.95);
    ring(cx, cy, r * 0.5, s * 0.7, green, 0.4);
    line(v2(cx, cy), v2(cx - r * 0.5, cy - r * 0.866), s * 0.7, green, 0.4);
    line(v2(cx, cy), v2(cx + r * 0.5, cy - r * 0.866), s * 0.7, green, 0.4);
    rl.DrawTriangle(v2(cx, cy - 7 * s), v2(cx - 5 * s, cy + 5 * s), v2(cx + 5 * s, cy + 5 * s), green);

    for (f.fighters, 0..) |o, i| {
        if (!o.active or !o.alive or i == jetfight.you) continue;

        const dot = place(o.fly.pos, p.fly.pos, fwd, right, cx, cy, r);
        const ink = if (o.side == p.side) friend else danger;

        if (p.want == @as(u8, @intCast(i))) ring(dot[0], dot[1], 6.5 * s, s, ink, 1);

        rl.DrawCircleV(v2(dot[0], dot[1]), 3.2 * s, ink);
    }

    for (f.missiles) |m| {
        if (!m.active or !guided.same(m.target, .{ .jet = jetfight.you })) continue;

        const dot = place(m.pos, p.fly.pos, fwd, right, cx, cy, r);

        rl.DrawRectangleRec(.{ .x = dot[0] - 2 * s, .y = dot[1] - 2 * s, .width = 4 * s, .height = 4 * s }, amber);
    }
}

fn place(at: Vec3, from: Vec3, fwd: Vec3, right: Vec3, cx: f32, cy: f32, r: f32) [2]f32 {
    const d = at.sub(from);
    const x = d.dot(right) / radar_reach;
    const y = d.dot(fwd) / radar_reach;
    const len = std.math.hypot(x, y);
    const k = if (len > 0.94) 0.94 / len else 1;

    return .{ cx + x * k * r, cy - y * k * r };
}

fn stores(p: *const jetfight.Fighter, w: f32, h: f32, s: f32) void {
    const jet = p.jet();
    const right = w - 28 * s;
    const base = if (touch.shown) 180 * s else h - 28 * s;
    const col = right - 96 * s;
    var buf: [16]u8 = undefined;
    const ink = if (p.aflame()) danger else if (p.smoking()) amber else green;

    jetart.outline(p.kind, col - 58 * s, base - 46 * s, 46 * s, 1.5 * s, ink);

    const rows = [_][:0]const u8{ "GUN", "MSL", "FLR" };

    for (rows, 0..) |name, i| {
        const cy = base - 82 * s + @as(f32, @floatFromInt(i)) * 28 * s + 13 * s;

        words(theme.bold, name, col, cy, 16 * s, green, 0.9);

        switch (i) {
            0 => {
                const x = col + 42 * s;

                rl.DrawRectangleRec(.{ .x = x, .y = cy - 3 * s, .width = 54 * s, .height = 6 * s }, theme.fade(shade, 0.45));
                rl.DrawRectangleRec(.{ .x = x, .y = cy - 3 * s, .width = 54 * s * (1 - p.heat), .height = 6 * s }, if (p.jammed) danger else green);
            },
            1 => {
                rightward(theme.bold, print(&buf, "{d}", .{@as(u32, p.racks) * 2}), right, cy, 22 * s, if (p.racks == 0) danger else green, 1);

                if (p.racks < jet.racks) rl.DrawRectangleRec(.{ .x = col, .y = cy + 12 * s, .width = 96 * s * p.rack_wait / jetfight.rack_time, .height = 2 * s }, theme.fade(green, 0.8));
            },
            else => rightward(theme.bold, print(&buf, "{d}", .{p.flares}), right, cy, 22 * s, if (p.flares == 0) danger else green, 1),
        }
    }

    const hp: u32 = @intFromFloat(@ceil(p.health() * 100));

    if (hp < 100) centred(theme.bold, print(&buf, "{d}%", .{hp}), col - 58 * s, base - 4 * s, 14 * s, ink, 1);
}

fn warnings(f: *const jetfight.Fight, p: *const jetfight.Fighter, w: f32, h: f32, s: f32) void {
    const t = f.threat(jetfight.you) orelse {
        if (f.lockedOn(jetfight.you)) centred(theme.bold, "LOCKED ON", w / 2, h * 0.36, 18 * s, amber, 1);

        return;
    };
    const blink = @mod(rl.GetTime(), 0.3) < 0.2;
    const wide = 190 * s;
    const tall = 30 * s;
    const y = h * 0.34;

    rl.DrawRectangleRec(.{ .x = w / 2 - wide / 2, .y = y, .width = wide, .height = tall }, theme.fade(danger, if (blink) 0.95 else 0.55));

    const str: [:0]const u8 = "MISSILE";
    const size = 20 * s;

    rl.DrawTextEx(theme.heavy, str.ptr, v2(w / 2 - widthOf(theme.heavy, str, size) / 2, y + tall / 2 - size / 2), size, size * 0.03, kit.cream);

    const d = f.missiles[t.index].pos.sub(p.fly.pos).normalize();
    const v = jetmode.shown;
    const x = d.dot(v.right);
    const up = d.dot(v.up);
    const len = @max(0.05, std.math.hypot(x, up));
    const ux = x / len;
    const uy = -up / len;
    const r = 150 * s;
    const cx = w / 2 + ux * r;
    const cy = h / 2 + uy * r;

    rl.DrawTriangle(v2(cx + ux * 16 * s, cy + uy * 16 * s), v2(cx + uy * 11 * s, cy - ux * 11 * s), v2(cx - uy * 11 * s, cy + ux * 11 * s), danger);
}

pub const Action = enum { none, again, menu };

pub fn results(pad: bool) Action {
    const v = theme.view();
    const s = frame.scale();
    const u = frame.unit();
    const keyed = v.keyed() or pad;
    const f = &jetmode.fight;
    const side = f.fighters[jetfight.you].side;
    const n: usize = @as(usize, f.setup.per_side) * 2;
    const hd = frame.head(s, "VICTORY", 34 * s, 0);
    const button_h = frame.rowHeight();
    const row_h: f32 = if (n > 10) 29 * s else 36 * s;
    const labels_h: f32 = 13 * s + 2 * u;
    const rows_top = hd.content + labels_h;
    const foot_h = frame.footGap() + button_h + frame.footPad(s, true);
    const bw = frame.slimWidth(s, &.{ .{ .label = "FLY AGAIN", .key = "Enter" }, .{ .label = "MAIN MENU", .key = "Esc" } });
    const r = frame.middle(@max(900 * s, 2 * bw + 40 * u), rows_top + @as(f32, @floatFromInt(n)) * row_h + foot_h);
    const left = r.x + 5 * u;
    const wide = r.width - 10 * u;
    const win = f.winner();
    const title: [:0]const u8 = if (win == null) "DRAW" else if (win.? == side) "VICTORY" else "DEFEAT";
    var buf: [48]u8 = undefined;
    var action: Action = .none;
    var order: [jetfight.seats]u8 = undefined;

    frame.dim(1);
    frame.card(r, s, 1);

    const title_cy = r.y + hd.title_cy;
    const title_end = frame.title(left + u, title_cy, s, title, 1);
    const sub = print(&buf, "Your side {d}  Enemy {d}", .{ f.score[side], f.score[1 - side] });
    const sub_w = @min(frame.width(theme.bold, sub, 18 * s), left + wide - title_end);

    frame.text(theme.bold, sub, left + wide - sub_w, title_cy, 18 * s, sub_w + s, kit.cream);
    frame.rule(left, left + wide, r.y + hd.rule_y, s, 1);

    const cols = [_]f32{ left + 24 * s, left + wide * 0.36, left + wide * 0.64, left + wide * 0.82 };
    const rows_y = r.y + rows_top;

    for ([_][:0]const u8{ "PILOT", "JET", "KILLS", "LOSSES" }, cols) |label, x| frame.text(theme.bold, label, x, rows_y - 2 * u - 6.5 * s, 13 * s, wide * 0.2, kit.muted);

    for (0..n) |i| order[i] = @intCast(i);

    std.mem.sort(u8, order[0..n], f, struct {
        fn before(at: *const jetfight.Fight, a: u8, b: u8) bool {
            const x = at.fighters[a];
            const y = at.fighters[b];

            if (x.kills != y.kills) return x.kills > y.kills;
            if (x.deaths != y.deaths) return x.deaths < y.deaths;

            return a < b;
        }
    }.before);

    for (order[0..n], 0..) |id, i| {
        const o = f.fighters[id];
        const y = rows_y + row_h * @as(f32, @floatFromInt(i));
        const cy = y + row_h / 2;
        const ink = if (o.side == side) friend else danger;
        var num: [16]u8 = undefined;

        if (id == jetfight.you) frame.selected(.{ .x = left, .y = y + s, .width = wide, .height = row_h - 2 * s }, s, 1) else if (i % 2 == 0) frame.stripe(.{ .x = left, .y = y, .width = wide, .height = row_h }, s, 1);

        frame.text(theme.bold, pilotName(id), cols[0], cy, 16 * s, wide * 0.25, ink);
        frame.text(theme.body, air.specs[o.kind].name, cols[1], cy, 15 * s, wide * 0.25, kit.cream);
        frame.text(theme.bold, print(&num, "{d}", .{o.kills}), cols[2], cy, 16 * s, wide * 0.1, kit.cream);
        frame.text(theme.bold, print(&num, "{d}", .{o.deaths}), cols[3], cy, 16 * s, wide * 0.1, kit.cream);
    }

    const button_y = r.y + r.height - frame.footPad(s, true) - button_h;
    const buttons = frame.slimRow(2, r.x + r.width / 2, button_y, s, bw, button_h);

    for ([_][:0]const u8{ "FLY AGAIN", "MAIN MENU" }, [_]theme.Icon{ .refresh, .home }, [_]Action{ .again, .menu }, 0..) |label, mark, act, i| {
        const e = theme.reveal(@floatFromInt(i));
        if (net.jet_room and act == .again) {
            const seconds: u8 = @intFromFloat(@ceil(@max(0, shared.jetroom.results_s - f.over_for)));
            const box = buttons[i];
            frame.centred(theme.bold, print(&buf, "Next round in {d}s", .{seconds}), box.x + box.width / 2, box.y + box.height / 2, 17 * s, box.width, kit.cream);
            continue;
        }
        const reach = kit.hit(e.move(buttons[i]));
        const hint: [:0]const u8 = if (pad) ([_][:0]const u8{ "A", "B" })[i] else ([_][:0]const u8{ "Enter", "Esc" })[i];

        frame.slim(e.move(buttons[i]), s, label, .{ .icon = mark, .key = if (keyed) hint else "", .primary = i == 0, .hover = kit.hovering(reach) }, e.a);

        if (theme.press(theme.tag("jetresult", i), reach)) action = act;
    }

    if (!net.jet_room and rl.IsKeyPressed(rl.KEY_ENTER)) action = .again;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) action = .menu;

    if (@import("pads.zig").find()) |id| {
        if (!net.jet_room and rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) action = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) action = .menu;
    }

    return action;
}
