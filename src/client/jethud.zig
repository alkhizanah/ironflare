const std = @import("std");
const rl = @import("raylib");
const binds = @import("binds.zig");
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

pub fn pilotName(i: usize) [:0]const u8 {
    if (net.jet_room and !jetmode.fight.fighters[i].bot) {
        if (jetonline.name(i)) |n| return n;
    }
    return names[i];
}

const radar_reach: f32 = 2000;

const controls = [_]hud.Spec{
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &.{ .jet_left, .jet_right } } }, .a = "Turn", .only = .keys },
    .{ .s = .{ .stick = .{ .pad = "LS", .keys = &.{} } }, .a = "Fly", .only = .pad },
    .{ .s = .{ .one = .jet_up }, .a = "Nose up" },
    .{ .s = .{ .one = .jet_down }, .a = "Nose down" },
    .{ .s = .{ .all = .jet_gas }, .a = "Afterburner" },
    .{ .s = .{ .all = .jet_brake }, .a = "Air brake" },
    .{ .s = .{ .sum = .{ .jet_gas, .jet_brake } }, .a = "Hard turn" },
    .{ .s = .{ .list = &.{ .jet_roll_left, .jet_roll_right } }, .a = "Roll" },
    .{ .s = .{ .all = .jet_gun }, .a = "Gun" },
    .{ .s = .{ .all = .jet_missile }, .a = "Missiles" },
    .{ .s = .{ .one = .jet_flare }, .a = "Flares" },
    .{ .s = .{ .all = .jet_target }, .a = "Next target" },
};

const controller_end = [_]hud.Spec{
    .{ .s = .{ .all = .jet_look }, .a = "Look at target" },
    .{ .s = binds.look, .a = "Look round", .only = .keys },
    .{ .s = binds.look, .a = "Look", .only = .pad },
    .{ .s = binds.pause, .a = "Pause", .only = .pad },
};

const mouse_end = [_]hud.Spec{
    .{ .s = .{ .all = .jet_look }, .a = "Look round", .only = .keys },
    .{ .s = .{ .all = .jet_look }, .a = "Look at target", .only = .pad },
    .{ .s = binds.look, .a = "Point to fly", .only = .keys },
    .{ .s = binds.look, .a = "Look", .only = .pad },
    .{ .s = binds.pause, .a = "Pause", .only = .pad },
};

const key_controls = controls ++ controller_end;
const mouse_controls = controls ++ mouse_end;

pub fn specs() []const hud.Spec {
    return if (@import("settings.zig").mouse_jet) &mouse_controls else &key_controls;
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

    const missile = if (f.threat(jetfight.you)) |t| &f.missiles[t.index] else null;
    const locker = f.lockingPilot(jetfight.you);
    const hitter = jetmode.recentAttacker();
    const gunner = if (missile == null) firingAtUs(f, p) else null;
    const attacker = if (missile) |m| @as(?u8, m.owner) else gunner orelse locker orelse hitter;

    marks(f, p, attacker, w, h, s);
    readouts(p, w, h, s);
    radar(f, p, attacker, h, s);
    stores(p, w, h, s);
    warnings(p, missile, locker, gunner, hitter, w, h, s);
}

fn firingAtUs(f: *const jetfight.Fight, p: *const jetfight.Fighter) ?u8 {
    var closest = jetfight.gun_reach * jetfight.gun_reach;
    var gunner: ?u8 = null;

    for (f.fighters, 0..) |o, i| {
        if (!o.active or !o.alive or o.side == p.side or !o.order.gun or o.jammed) continue;

        const delta = p.fly.pos.sub(o.fly.pos);
        const d2 = delta.dot(delta);
        if (d2 >= closest) continue;

        const lead = f.lead(i, jetfight.you) orelse continue;
        if (lead.sub(o.fly.pos).normalize().dot(o.fly.fwd) < 0.997) continue;

        closest = d2;
        gunner = @intCast(i);
    }

    return gunner;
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
        const verb: [:0]const u8 = if (t.crashed or t.killer == null) "crashed" else if (t.gun) "gun" else "missile";

        rightward(theme.body, verb, x, y, 14 * s, green, a * 0.9);

        if (!t.crashed) if (t.killer) |k| rightward(theme.bold, pilotName(k), x - widthOf(theme.body, verb, 14 * s) - 12 * s, y, size, if (f.fighters[k].side == mine) friend else danger, a);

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

    var buf: [80]u8 = undefined;
    const left: u32 = @intFromFloat(@ceil(@max(0, jetfight.respawn_after - p.down_for)));
    const loss = jetmode.last_loss;
    const crash = if (loss) |e| e.crashed or e.by == null else false;
    const title: [:0]const u8 = if (crash)
        (if (f.floorAt(loss.?.at) > 1) "TERRAIN IMPACT" else "WATER IMPACT")
    else
        "SHOT DOWN";
    const y = h * 0.3;
    centred(theme.heavy, title, w / 2, y, 44 * s, danger, 1);
    if (!crash) if (loss) |e| if (e.by) |by| {
        centred(theme.bold, print(&buf, "{s}  /  {s}", .{ pilotName(by), if (e.gun) "CANNON" else "MISSILE" }), w / 2, y + 38 * s, 19 * s, kit.cream, 1);
    };
    centred(theme.bold, print(&buf, "New jet in {d}", .{left}), w / 2, y + 62 * s, 20 * s, green, 1);
}

fn onScreen(at: [3]f32, w: f32, h: f32, pad: f32) bool {
    return at[0] > pad and at[0] < w - pad and at[1] > pad and at[1] < h - pad;
}

fn marks(f: *const jetfight.Fight, p: *const jetfight.Fighter, attacker: ?u8, w: f32, h: f32, s: f32) void {
    const here = jetmode.alphaPos(jetfight.you);
    var buf: [24]u8 = undefined;
    const mobile = touch.shown;
    const focus = if (p.want) |k| jetmode.project2(jetmode.alphaPos(k), w, h) else null;
    const offscreen_attacker = if (attacker) |k| f.fighters[k].alive and
        (if (jetmode.project2(jetmode.alphaPos(k), w, h)) |at| !onScreen(at, w, h, 42 * s) else true) else false;

    for (f.fighters, 0..) |o, i| {
        if (!o.active or !o.alive or i == jetfight.you) continue;

        const id: u8 = @intCast(i);
        const target = p.want == id;
        const attacking = attacker == id;
        const tracked = target or attacking;
        const at = jetmode.alphaPos(i);
        const d = at.sub(here).length();
        const foe = o.side != p.side;
        const veiled = f.cloud(at) > 0.6;
        const spot = jetmode.project2(at, w, h);
        const pad: f32 = if (tracked) 42 * s else 18 * s;

        if (spot == null or !onScreen(spot.?, w, h, pad)) {
            if (attacking or (target and !offscreen_attacker)) pointer(at, i, d, w, h, s, attacking);
            continue;
        }
        if (veiled and !tracked and (!foe or d > radar_reach)) continue;

        const point = spot.?;
        const ink = if (!foe) friend else if (attacking) amber else danger;
        const real = air.specs[o.kind].radius * h * 0.5 / @tan(jetmode.shown_fov * std.math.pi / 360) / point[2];
        const minimum: f32 = if (tracked) 20 else if (mobile and foe) 13 else 10;
        const half = std.math.clamp(real, minimum * s, 60 * s);
        const a: f32 = if (tracked) 1 else if (foe) 0.92 else 0.75;

        if (foe) {
            // At long range several fighters can project onto the same pixels.
            // Keep the selected target legible until the formation separates.
            if (!tracked) {
                if (focus) |picked| {
                    if (std.math.hypot(point[0] - picked[0], point[1] - picked[1]) < 30 * s) continue;
                }
            }
            const stroke = if (tracked or mobile) 1.18 * s else s;
            corners(point[0], point[1], half, stroke, ink, a);
        } else {
            const y = point[1] - half;

            line(v2(point[0] - 8 * s, y - 7 * s), v2(point[0], y), s, ink, a);
            line(v2(point[0], y), v2(point[0] + 8 * s, y - 7 * s), s, ink, a);
        }

        if (tracked) {
            const name = pilotName(i);
            const right = point[0] + half + 10 * s;
            const x = if (right + widthOf(theme.bold, name, 17 * s) + 14 * s < w) right else @max(14 * s, point[0] - half - widthOf(theme.bold, name, 17 * s) - 10 * s);

            words(theme.bold, name, x, point[1] - 9 * s, 17 * s, ink, a);
            words(theme.body, distance(&buf, d), x, point[1] + 9 * s, 15 * s, kit.cream, a);

            if (target and o.health() < 0.99) {
                const wide = half * 2;

                rl.DrawRectangleRec(.{ .x = point[0] - half, .y = point[1] + half + 6 * s, .width = wide, .height = 3 * s }, theme.fade(shade, 0.45));
                rl.DrawRectangleRec(.{ .x = point[0] - half, .y = point[1] + half + 6 * s, .width = wide * o.health(), .height = 3 * s }, theme.fade(ink, 1));
            }

            if (target) locking(p, point, half, s);
        } else if (!foe) centred(theme.body, pilotName(i), point[0], point[1] - half - 17 * s, 13 * s, ink, a);
    }

    sight(f, p, here, w, h, s);
}

fn sight(f: *const jetfight.Fight, p: *const jetfight.Fighter, here: Vec3, w: f32, h: f32, s: f32) void {
    const sight_depth: f32 = 2200;
    const nose = jetmode.project2(here.add(p.fly.fwd.scale(sight_depth)), w, h);
    var lead_mark: ?[3]f32 = null;
    var aligned = false;

    if (!p.jammed) {
        if (p.want) |k| {
            const o = &f.fighters[k];
            if (o.active and o.alive and o.fly.pos.distance(p.fly.pos) < jetfight.gun_reach) {
                if (f.lead(jetfight.you, k)) |ahead| {
                    // Use the current intercept direction with the same interpolated
                    // origin as the jet, so the cues stay together between ticks.
                    const offset = ahead.sub(p.fly.pos);
                    if (jetmode.project2(here.add(offset), w, h)) |at| {
                        if (onScreen(at, w, h, 20 * s)) {
                            lead_mark = at;
                            aligned = p.fly.fwd.dot(offset.normalize()) >= 0.99985;
                        }
                    }
                }
            }
        }
    }

    if (nose) |n| {
        if (onScreen(n, w, h, 16 * s)) {
            const ink = if (p.jammed) amber else if (aligned) green else kit.cream;

            // Leave the middle open for the intercept diamond and the target.
            for ([_]f32{ -1, 1 }) |side| {
                const outer = n[0] + side * 17 * s;
                const inner = n[0] + side * 7 * s;
                line(v2(outer, n[1]), v2(inner, n[1]), s, ink, 0.95);
                line(v2(inner, n[1]), v2(inner, n[1] + 3 * s), s, ink, 0.95);
            }
            if (lead_mark == null) line(v2(n[0], n[1] - s), v2(n[0], n[1] + s), s, ink, 0.95);

            if (p.hit_mark > 0) for ([_][2]f32{ .{ 1, 1 }, .{ -1, 1 }, .{ 1, -1 }, .{ -1, -1 } }) |c| {
                line(v2(n[0] + c[0] * 13 * s, n[1] + c[1] * 13 * s), v2(n[0] + c[0] * 21 * s, n[1] + c[1] * 21 * s), s * 1.3, kit.cream, 1);
            };
        }
    }

    if (lead_mark) |at| {
        const ink = if (aligned) green else amber;
        const x = at[0];
        const y = at[1];
        const r = 9 * s;
        const points = [_]rl.Vector2{ v2(x, y - r), v2(x + r, y), v2(x, y + r), v2(x - r, y) };

        for (points, 0..) |point, i| line(point, points[(i + 1) % points.len], s, ink, 1);
        if (aligned) rl.DrawCircleV(v2(x, y), 2 * s, ink);
    } else {
        // Keep the flight-path marker for hard turns, clear of the gun cues.
        const drift = guided.angle(p.fly.fwd, p.fly.path);
        const alpha = math.clamp01((drift - 0.038) / 0.04) * 0.66;
        if (alpha > 0.02) {
            if (jetmode.project2(here.add(p.fly.path.scale(sight_depth)), w, h)) |at| {
                if (onScreen(at, w, h, 14 * s)) {
                    ring(at[0], at[1], 4.5 * s, s * 0.72, green, alpha);
                    line(v2(at[0] - 10 * s, at[1]), v2(at[0] - 5 * s, at[1]), s * 0.72, green, alpha);
                    line(v2(at[0] + 5 * s, at[1]), v2(at[0] + 10 * s, at[1]), s * 0.72, green, alpha);
                }
            }
        }
    }

    if (jetmode.scheme == .mouse and !p.bot) {
        if (jetmode.project2(here.add(jetmode.aim.scale(sight_depth)), w, h)) |at| {
            // Hide the mouse steering ring while it sits on top of the sight.
            const separated = if (nose) |n| std.math.hypot(at[0] - n[0], at[1] - n[1]) > 21 * s else true;
            const clear = if (lead_mark) |m| std.math.hypot(at[0] - m[0], at[1] - m[1]) > 18 * s else true;

            if (separated and clear and onScreen(at, w, h, 10 * s)) ring(at[0], at[1], 6 * s, s * 0.8, friend, 0.8);
        }
    }
}

fn locking(p: *const jetfight.Fighter, spot: [3]f32, half: f32, s: f32) void {
    if (p.lock.held <= 0) return;

    const ready = p.lock.full and p.racks > 0;
    const holding = p.lock.full and !ready;
    const ink = if (ready) green else amber;
    const progress = if (p.lock.full) 1 else math.clamp01(p.lock.held / 0.85);
    const bar = 44 * s;
    const x = spot[0] - bar * 0.5;
    const y = spot[1] - half - 7 * s;

    line(v2(x, y), v2(x + bar, y), s, shade, 0.8);
    line(v2(x, y), v2(x + bar * progress, y), s, ink, 1);
    centred(theme.bold, if (ready) "MSL LOCK" else if (holding) "MSL RELOAD" else "ACQUIRING", spot[0], y - 12 * s, 13 * s, ink, 1);
}

fn distance(buf: []u8, d: f32) [:0]const u8 {
    return if (d >= 1000) print(buf, "{d:.1} km", .{d / 1000}) else print(buf, "{d} m", .{@as(u32, @intFromFloat(d / 10)) * 10});
}

fn pointer(at: Vec3, pilot: usize, range: f32, w: f32, h: f32, s: f32, attacking: bool) void {
    const v = jetmode.shown;
    const to = at.sub(v.eye).normalize();
    var x = to.dot(v.right);
    var y = -to.dot(v.up);
    if (to.dot(v.forward) < 0 and @abs(x) < 0.05 and @abs(y) < 0.05) {
        x = 0;
        y = 1;
    }
    const len = std.math.hypot(x, y);
    if (len < 0.0001) return;
    const ux = x / len;
    const uy = y / len;
    const span_x = w / 2 - 58 * s;
    const span_y = h / 2 - 124 * s;
    const reach = 1 / @max(@abs(ux) / span_x, @abs(uy) / span_y);
    const cx = w / 2 + ux * reach;
    const cy = h / 2 + uy * reach;
    const ink = if (attacking) amber else danger;

    const tip = v2(cx + ux * 9 * s, cy + uy * 9 * s);
    line(v2(cx - (ux + uy) * 7 * s, cy - (uy - ux) * 7 * s), tip, s * 1.35, ink, 1);
    line(v2(cx - (ux - uy) * 7 * s, cy - (uy + ux) * 7 * s), tip, s * 1.35, ink, 1);

    var range_buf: [24]u8 = undefined;
    var label_buf: [80]u8 = undefined;
    const me = jetmode.me().fly;
    const behind = at.sub(me.pos).dot(me.fwd) < 0;
    const label = print(&label_buf, "{s}  {s}{s}", .{ pilotName(pilot), distance(&range_buf, range), if (behind) "  BEHIND" else "" });
    const inset = widthOf(theme.bold, label, 16 * s) / 2 + 14 * s;

    centred(theme.bold, label, std.math.clamp(cx - ux * 24 * s, inset, w - inset), cy - uy * 14 * s + 18 * s, 16 * s, ink, 1);
}

fn readouts(p: *const jetfight.Fighter, w: f32, h: f32, s: f32) void {
    const cx = w / 2;
    const cy = h / 2;
    const reach = 190 * s;
    var buf: [24]u8 = undefined;
    const speed: u32 = @intFromFloat(@round(p.fly.speed * 3.6));
    const height: u32 = @intFromFloat(@round(jetmode.clearance));
    const slow = p.fly.stalled;
    const low = jetmode.terrain_danger;
    const box_w = 92 * s;
    const box_h = 30 * s;

    frameBox(cx - reach - box_w, cy - box_h / 2, box_w, box_h, s, if (slow) danger else green);
    rightward(theme.bold, print(&buf, "{d}", .{speed}), cx - reach - 10 * s, cy, 23 * s, if (slow) danger else green, 1);
    words(theme.body, "km/h", cx - reach - box_w, cy - box_h / 2 - 11 * s, 13 * s, green, 0.85);
    frameBox(cx + reach, cy - box_h / 2, box_w, box_h, s, if (low) danger else green);
    rightward(theme.bold, print(&buf, "{d}", .{height}), cx + reach + box_w - 10 * s, cy, 23 * s, if (low) danger else green, 1);
    words(theme.body, "m AGL", cx + reach + box_w - 40 * s, cy - box_h / 2 - 11 * s, 13 * s, green, 0.85);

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

    if (low) centred(theme.bold, "PULL UP", cx, cy + 92 * s, 24 * s, danger, 1) else if (slow) centred(theme.bold, "STALL", cx, cy + 92 * s, 24 * s, danger, 1) else if (p.outside > 0) centred(theme.bold, "TURN BACK TO THE FIGHT", cx, cy + 92 * s, 20 * s, amber, 1);
}

fn frameBox(x: f32, y: f32, w: f32, h: f32, s: f32, ink: rl.Color) void {
    rl.DrawRectangleRec(.{ .x = x, .y = y, .width = w, .height = h }, theme.fade(shade, 0.34));
    line(v2(x, y), v2(x + w, y), s, ink, 0.9);
    line(v2(x + w, y), v2(x + w, y + h), s, ink, 0.9);
    line(v2(x + w, y + h), v2(x, y + h), s, ink, 0.9);
    line(v2(x, y + h), v2(x, y), s, ink, 0.9);
}

fn radar(f: *const jetfight.Fight, p: *const jetfight.Fighter, attacker: ?u8, h: f32, s: f32) void {
    const r = 74 * s;
    const cx = if (touch.shown) 250 * s else 28 * s + r;
    const cy = if (touch.shown) 28 * s + r else h - 28 * s - r;
    const plot = r - 11 * s;
    const flat = Vec3{ .x = p.fly.fwd.x, .z = p.fly.fwd.z };
    const fwd = if (flat.length() < 0.05) Vec3{ .z = 1 } else flat.normalize();
    const right = fwd.cross(math.up);

    rl.DrawCircleV(v2(cx, cy), r, theme.fade(shade, 0.42));
    ring(cx, cy, plot, s, green, 0.95);
    ring(cx, cy, plot * 0.5, s * 0.7, green, 0.4);
    line(v2(cx, cy), v2(cx - plot * 0.5, cy - plot * 0.866), s * 0.7, green, 0.4);
    line(v2(cx, cy), v2(cx + plot * 0.5, cy - plot * 0.866), s * 0.7, green, 0.4);
    rl.DrawTriangle(v2(cx, cy - 7 * s), v2(cx - 5 * s, cy + 5 * s), v2(cx + 5 * s, cy + 5 * s), green);
    centred(theme.bold, "2 KM", cx, cy + r + 10 * s, 14 * s, green, 0.9);

    for (f.fighters, 0..) |o, i| {
        if (!o.active or !o.alive or i == jetfight.you) continue;

        const delta = o.fly.pos.sub(p.fly.pos);
        const dot = radarPoint(delta, fwd, right, cx, cy, plot);
        const ink = if (o.side == p.side) friend else danger;
        const hostile = attacker == @as(u8, @intCast(i));

        if (hostile or p.want == @as(u8, @intCast(i))) ring(dot.x, dot.y, 7.2 * s, s, if (hostile) amber else ink, 1);

        if (delta.x * delta.x + delta.z * delta.z > radar_reach * radar_reach) {
            rl.DrawCircleLinesV(dot, 3.8 * s, ink);
        } else {
            rl.DrawCircleV(dot, 3.2 * s, ink);
        }

        if (@abs(delta.y) > 125) {
            const side: f32 = if (delta.y > 0) -1 else 1;
            const base = dot.y + side * 8 * s;
            const tip = v2(dot.x, base + side * 4 * s);
            const color = if (hostile) amber else ink;
            rl.DrawLineEx(v2(dot.x - 3.5 * s, base), tip, 1.5 * s, color);
            rl.DrawLineEx(v2(dot.x + 3.5 * s, base), tip, 1.5 * s, color);
        }
    }

    for (f.missiles) |m| {
        if (!m.active or m.fooled or !guided.same(m.target, .{ .jet = jetfight.you })) continue;

        const dot = radarPoint(m.pos.sub(p.fly.pos), fwd, right, cx, cy, plot);

        rl.DrawPoly(dot, 4, 5.5 * s, 0, shade);
        rl.DrawPoly(dot, 4, 4.1 * s, 0, amber);
    }
}

fn radarPoint(d: Vec3, fwd: Vec3, right: Vec3, cx: f32, cy: f32, r: f32) rl.Vector2 {
    const x = d.dot(right) / radar_reach;
    const y = d.dot(fwd) / radar_reach;
    const len = std.math.hypot(x, y);
    const k = 1 / @max(1, len);

    return v2(cx + x * k * r, cy - y * k * r);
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

fn warnings(p: *const jetfight.Fighter, incoming: ?*const guided.Missile, locker: ?u8, gunner: ?u8, hitter: ?u8, w: f32, h: f32, s: f32) void {
    var buf: [80]u8 = undefined;
    const missile = incoming orelse {
        if (gunner) |i| {
            centred(theme.bold, print(&buf, "{s} FIRING ON YOU", .{pilotName(i)}), w / 2, h * 0.36, 18 * s, amber, 1);
        } else if (locker) |i| {
            centred(theme.bold, print(&buf, "{s} LOCKING ON", .{pilotName(i)}), w / 2, h * 0.36, 18 * s, amber, 1);
        } else if (hitter) |i| {
            centred(theme.bold, print(&buf, "HIT BY {s}", .{pilotName(i)}), w / 2, h * 0.36, 18 * s, amber, 1);
        }

        return;
    };
    const blink = @mod(rl.GetTime(), 0.3) < 0.2;
    const to = missile.pos.sub(p.fly.pos);
    const v = jetmode.shown;
    const behind = to.dot(p.fly.fwd) < 0;
    const str = print(&buf, "MISSILE FROM {s}  /  {d} M{s}", .{
        pilotName(missile.owner),
        @as(u32, @intFromFloat(@round(to.length() / 10))) * 10,
        if (behind) " BEHIND" else "",
    });
    const size = 20 * s;
    const wide = widthOf(theme.heavy, str, size) + 32 * s;
    const tall = 30 * s;
    const y = h * 0.25;

    rl.DrawRectangleRec(.{ .x = w / 2 - wide / 2, .y = y, .width = wide, .height = tall }, theme.fade(danger, if (blink) 0.95 else 0.55));

    rl.DrawTextEx(theme.heavy, str.ptr, v2(w / 2 - widthOf(theme.heavy, str, size) / 2, y + tall / 2 - size / 2), size, size * 0.03, kit.cream);

    const d = to.normalize();
    const x = d.dot(v.right);
    const altitude = d.dot(v.up);
    const up = if (d.dot(v.forward) < 0 and @abs(x) < 0.12 and @abs(altitude) < 0.12) -1 else altitude;
    const len = @max(0.05, std.math.hypot(x, up));
    const ux = x / len;
    const uy = -up / len;
    const r = 118 * s;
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
