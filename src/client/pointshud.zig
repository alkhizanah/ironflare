const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const frame = @import("frame.zig");
const audio = @import("audio.zig");
const game_mod = @import("game.zig");
const points = @import("points.zig");
const hints = @import("hints.zig");
const render = @import("render.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const pvs = @import("pvs.zig");

const Vec3 = shared.math.Vec3;
const Game = game_mod.Game;
const View = game_mod.View;
const rules = shared.points;

const around = 96;
const rings = 6;
const band = 0.55;
const lift = 0.06;
const trim = 0.24;
const step_up = 0.7;
const wall_most = 2.4;
const wall_off = 0.04;
const bump = 0.25;
const bump_cells = 6;
const reach_far = 170;
const fill_steps = 128;
const quad_most = (rings + 1) * around + around + 4 * around + 64;
const letters = [_][:0]const u8{ "A", "B", "C" };

const Mark = struct { x: f32, y: f32, beside: bool, away: f32 };
const Look = struct { stage: u32, owner: ?u8, taker: ?u8, fill: u8, open: bool, flash: bool, inside: bool };
const Lap = [around]Vec3;

var spots: [rings + 1]Lap = @splat(@splat(.{}));
var lip: Lap = @splat(.{});
var cuts: [around]f32 = @splat(-1);
var middle: Vec3 = .{};
var measured: u32 = 0;
var laps: usize = 0;
var shown: ?Look = null;
var sheet: ?rl.Mesh = null;
var plain: rl.Material = undefined;
var verts: [quad_most * 4][3]f32 = undefined;
var tones: [quad_most * 4]rl.Color = undefined;
var order: [quad_most * 6]u16 = undefined;
var quads: usize = 0;
var panel_rect: ?rl.Rectangle = null;
var call_rect: ?rl.Rectangle = null;
var mark_rect: ?rl.Rectangle = null;

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn tone(side: ?u8) rl.Color {
    const s = side orelse return kit.cream;

    return if (s == points.mine()) kit.ally else kit.red;
}

fn floorAt(x: f32, z: f32) f32 {
    const land = shared.terrain.height(x, z);
    const top = @max(points.m.zone.at.y, land) + 1.3;
    const hit = shared.movement.raycast(shared.world.pieces, .{ .x = x, .y = top, .z = z }, .{ .y = -1 }, 4);
    const floor = if (hit) |ray| (if (ray.t > 0.02) top - ray.t else land) else land;

    return if (shared.terrain.waterSurface(x, z)) |sea| @max(floor, sea) else floor;
}

fn settled(lap: *Lap, reach: f32) void {
    var land: [around]f32 = undefined;

    for (lap, &land, 0..) |*p, *y, i| {
        p.* = rim(@floatFromInt(i), reach);
        y.* = shared.terrain.height(p.x, p.z);
    }

    settle(lap, land);
}

fn rim(i: f32, reach: f32) Vec3 {
    const a = i * std.math.tau / around;
    const x = points.m.zone.at.x + @sin(a) * reach;
    const z = points.m.zone.at.z + @cos(a) * reach;

    return .{ .x = x, .y = floorAt(x, z), .z = z };
}

fn split(i: usize) f32 {
    const a = spots[rings][i].y;
    const b = spots[rings][(i + 1) % around].y;

    if (@abs(a - b) <= step_up) return -1;

    var low: f32 = 0;
    var high: f32 = 1;

    for (0..6) |_| {
        const mid = (low + high) / 2;
        const y = rim(@as(f32, @floatFromInt(i)) + mid, points.m.zone.radius - trim / 2.0).y;

        if (@abs(y - a) < @abs(y - b)) low = mid else high = mid;
    }

    return (low + high) / 2;
}

fn opened(rise: [around]f32) [around]f32 {
    var low = rise;
    var out: [around]f32 = undefined;

    for (&low, 0..) |*v, i| {
        for (1..bump_cells + 1) |k| v.* = @min(v.*, @min(rise[(i + k) % around], rise[(i + around - k) % around]));
    }

    for (&out, 0..) |*v, i| {
        v.* = low[i];

        for (1..bump_cells + 1) |k| v.* = @max(v.*, @max(low[(i + k) % around], low[(i + around - k) % around]));
    }

    return out;
}

fn settle(lap: *Lap, land: [around]f32) void {
    var tall: [around]f32 = undefined;
    var over: [around]f32 = undefined;

    for (lap, land, &tall, &over) |p, y, *t, *o| {
        t.* = p.y;
        o.* = p.y - y;
    }

    tall = opened(tall);
    over = opened(over);

    for (lap, land, tall, over) |*p, y, t, o| {
        const flat = @max(t, y + o);

        if (p.y - flat > bump) p.y = flat;
    }
}

fn measure() void {
    if (measured != points.m.stage) {
        const at = points.m.zone.at;

        measured = points.m.stage;
        laps = 0;
        middle = .{ .x = at.x, .y = floorAt(at.x, at.z), .z = at.z };
    }

    if (laps > rings + 1) return;

    if (laps <= rings) {
        settled(&spots[laps], points.m.zone.radius * @as(f32, @floatFromInt(laps)) / rings);
    } else {
        settled(&lip, points.m.zone.radius - trim);

        for (&cuts, 0..) |*c, i| c.* = split(i);
    }

    laps += 1;
}

fn spotAt(i: usize, reach: f32) Vec3 {
    const along = std.math.clamp(reach, 0, 1) * rings;
    const low: usize = @min(rings - 1, @as(usize, @intFromFloat(along)));

    return spots[low][i % around].lerp(spots[low + 1][i % around], along - @as(f32, @floatFromInt(low)));
}

fn ink(c: rl.Color, alpha: f32) rl.Color {
    return .{ .r = c.r, .g = c.g, .b = c.b, .a = @intFromFloat(std.math.clamp(alpha, 0, 1) * 255) };
}

fn put(cell: [4]Vec3, up: f32, color: rl.Color) void {
    if (quads == quad_most) return;

    for (cell, 0..) |p, k| {
        verts[quads * 4 + k] = .{ p.x, p.y + up, p.z };
        tones[quads * 4 + k] = color;
    }

    quads += 1;
}

fn evened(cell: [4]Vec3) [4]Vec3 {
    const low = @min(@min(cell[0].y, cell[1].y), @min(cell[2].y, cell[3].y));
    const high = @max(@max(cell[0].y, cell[1].y), @max(cell[2].y, cell[3].y));

    if (high - low <= step_up) return cell;

    var out = cell;

    for (&out) |*p| p.y = low;

    return out;
}

fn hoop(from: f32, to: f32, up: f32, color: rl.Color) void {
    for (0..around) |i| put(evened(.{ spotAt(i, from), spotAt(i + 1, from), spotAt(i + 1, to), spotAt(i, to) }), up, color);
}

fn level(p: Vec3, y: f32) Vec3 {
    return if (@abs(p.y - y) > step_up) .{ .x = p.x, .y = y, .z = p.z } else p;
}

fn border(color: rl.Color, faint: rl.Color, curtain: bool) void {
    for (0..around) |i| {
        const next = (i + 1) % around;
        const a = spots[rings][i];
        const b = spots[rings][next];
        const c = lip[i];
        const d = lip[next];

        if (cuts[i] < 0) {
            put(.{ level(c, a.y), level(d, b.y), b, a }, lift, color);

            if (curtain) raise(a, b, faint);

            continue;
        }

        const out = a.lerp(b, cuts[i]);
        const in = c.lerp(d, cuts[i]);
        const near: [2]Vec3 = .{ .{ .x = in.x, .y = a.y, .z = in.z }, .{ .x = out.x, .y = a.y, .z = out.z } };
        const far: [2]Vec3 = .{ .{ .x = in.x, .y = b.y, .z = in.z }, .{ .x = out.x, .y = b.y, .z = out.z } };

        put(.{ level(c, a.y), near[0], near[1], a }, lift, color);
        put(.{ far[0], level(d, b.y), b, far[1] }, lift, color);

        if (@abs(a.y - b.y) < wall_most) {
            const along = b.sub(a);
            const way = (Vec3{ .x = along.x, .z = along.z }).normalize().scale(if (a.y > b.y) wall_off else -wall_off);

            put(.{ near[0].add(way), near[1].add(way), far[1].add(way), far[0].add(way) }, lift, color);
        }

        if (curtain) {
            raise(a, near[1], faint);
            raise(far[1], b, faint);
        }
    }
}

fn raise(a: Vec3, b: Vec3, color: rl.Color) void {
    put(.{ a, b, b.add(.{ .y = band }), a.add(.{ .y = band }) }, 0, color);
}

fn paint(look: Look) void {
    const owner = tone(look.owner);
    const edge = if (look.flash) kit.yellow else owner;
    const wash: f32 = if (shared.terrain.current == .islands) 0.47 else 1;
    const base: f32 = if (look.open) 0.17 else 0.09;
    const filled = @sqrt(@as(f32, @floatFromInt(look.fill)) / fill_steps);

    quads = 0;

    for (0..rings) |r| {
        const from = @as(f32, @floatFromInt(r)) / rings;
        const to = @as(f32, @floatFromInt(r + 1)) / rings;

        if (to > filled) hoop(@max(from, filled), to, lift * 0.6, ink(owner, base * wash));
        if (from < filled) hoop(from, @min(to, filled), lift * 0.6, ink(tone(look.taker), 0.3 * wash));
    }

    if (filled > 0.03) hoop(@max(0, filled - 0.02), filled, lift, ink(tone(look.taker), 0.95));

    border(ink(edge, if (look.open) 0.95 else 0.55), ink(edge, if (look.open) 0.3 else 0.16), !look.inside);
}

fn send() void {
    if (sheet) |m| {
        rlgl.rlUpdateVertexBuffer(m.vboId[rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_POSITION], &verts, @intCast(quads * 4 * @sizeOf([3]f32)), 0);
        rlgl.rlUpdateVertexBuffer(m.vboId[rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_COLOR], &tones, @intCast(quads * 4 * @sizeOf(rl.Color)), 0);

        return;
    }

    for (0..quad_most) |q| {
        for ([_]usize{ 0, 1, 2, 0, 2, 3 }, 0..) |k, n| order[q * 6 + n] = @intCast(q * 4 + k);
    }

    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = quad_most * 4;
    m.triangleCount = quad_most * 2;
    m.vertices = @ptrCast(&verts);
    m.colors = @ptrCast(&tones);
    m.indices = &order;
    rl.UploadMesh(&m, true);
    plain = rl.LoadMaterialDefault();
    sheet = m;
}

pub fn ground(g: *const Game, eye: Vec3) void {
    if (!points.playing(g)) return;

    measure();

    if (laps <= rings + 1) return;

    const reach = points.m.zone.radius + 1;

    if (eye.sub(middle).length() > reach_far or !gfx.sphereVisible(middle, reach) or !pvs.visible(eye, middle, reach)) return;

    const s = &points.m.state;
    const p = s.point();
    const look: Look = .{
        .stage = points.m.stage,
        .owner = p.owner,
        .taker = p.taker,
        .fill = if (p.taker != null) @intFromFloat(std.math.clamp(p.progress, 0, 1) * fill_steps) else 0,
        .open = s.open(),
        .flash = p.contested and @mod(points.m.clock, 0.5) < 0.25,
        .inside = g.player.pos.sub(points.m.zone.at).flatLength() < reach,
    };

    if (shown == null or !std.meta.eql(shown.?, look)) {
        shown = look;
        paint(look);
        send();
    }

    var m = sheet orelse return;

    m.triangleCount = @intCast(quads * 2);
    rl.DrawMesh(m, plain, mesh.identity);
}

fn tile(cx: f32, cy: f32, size: f32, index: usize, color: rl.Color, live: bool, a: f32) void {
    const r: rl.Rectangle = .{ .x = @round(cx - size / 2), .y = @round(cy - size / 2), .width = @round(size), .height = @round(size) };
    const inner = if (live) color else kit.navy;
    const letter = if (live) kit.navy else color;

    frame.framed(r, size * 0.2, @max(1, size * 0.05), theme.fade(color, a), theme.fade(inner, if (live) a else 0.85 * a));

    if (points.mode == .hill) {
        theme.icon(.flag, r.x + r.width / 2, r.y + r.height / 2, size * 0.6, theme.fade(letter, a));
    } else {
        frame.centred(theme.heavy, letters[@min(index, letters.len - 1)], r.x + r.width / 2, r.y + r.height / 2, size * 0.44, size, theme.fade(letter, a));
    }
}

fn mark(g: *const Game, view: View, u: f32, w: f32, h: f32) ?Mark {
    const at = middle.add(.{ .y = 3.6 });
    const cam = render.camera(g, view);
    const from: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
    const to: Vec3 = .{ .x = cam.target.x, .y = cam.target.y, .z = cam.target.z };
    const ahead = to.sub(from).normalize();
    const off = at.sub(from);
    const depth = off.dot(ahead);
    const wide = w / 2 - 190 * u;
    const tall = h / 2 - 210 * u;
    const right = ahead.cross(shared.math.up).normalize();
    const up = right.cross(ahead);
    var x: f32 = undefined;
    var y: f32 = undefined;

    if (depth > 0.5) {
        const p = rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam);

        x = p.x - w / 2;
        y = p.y - h / 2;
    } else {
        x = off.dot(right) * 1000;
        y = -off.dot(up) * 1000;

        if (@abs(x) < 1) x = 1;
    }

    const out = @max(@abs(x) / wide, @abs(y) / tall);
    const beside = out > 1 or depth <= 0.5;

    if (beside) {
        x /= out;
        y /= out;
    }

    return .{ .x = w / 2 + x, .y = h / 2 + y, .beside = beside, .away = points.m.zone.at.sub(g.player.pos).flatLength() };
}

fn callAt(g: *const Game, u: f32, h: f32) f32 {
    if (!points.playing(g)) return h * 0.27;

    return @max(h * 0.27, @max(hints.low, if (panel_rect) |r| r.y + r.height else 0) + 44 * u);
}

fn clear(g: *const Game, at: Mark, size: f32, u: f32, w: f32, h: f32) f32 {
    const preparing = points.m.state.phase == .prepare;

    if (!preparing and points.call.left <= 0) return at.y;

    const y = callAt(g, u, h);
    const low = y + (if (preparing) @as(f32, 44) else 17) * u;
    const over = @abs(at.x - w / 2) < 270 * u and at.y + size / 2 + 30 * u > y - 21 * u and at.y - size / 2 < low;

    return if (over) low + size / 2 + 10 * u else at.y;
}

fn marker(g: *const Game, view: View, u: f32, w: f32, h: f32) void {
    mark_rect = null;

    if (g.dead > 0 or points.m.zone.holds(g.player.pos)) return;

    measure();

    var m = mark(g, view, u, w, h) orelse return;
    const size = 40 * u;

    m.y = clear(g, m, size, u, w, h);
    mark_rect = .{ .x = m.x - size * 0.75, .y = m.y - size / 2, .width = size * 1.5, .height = size + 32 * u };

    const centred = 1 - std.math.clamp(std.math.hypot(m.x - w / 2, m.y - h / 2) / (90 * u), 0, 1);
    const a = 1 - (1 - (if (g.ads > 0.5) @as(f32, 0.25) else 0.55)) * centred;
    const p = points.m.state.point();
    var buf: [16]u8 = undefined;
    const flash = p.contested and @mod(points.m.clock, 0.5) < 0.25;

    tile(m.x, m.y, size, points.m.state.active, if (flash) kit.yellow else tone(p.owner), points.m.state.open(), a);

    if (p.taker != null and p.progress > 0.01) {
        const bar: rl.Rectangle = .{ .x = @round(m.x - size / 2), .y = @round(m.y + size / 2 + 4 * u), .width = @round(size), .height = @max(3, @round(5 * u)) };

        kit.fill(bar, kit.navy, 0.8 * a);
        kit.fill(.{ .x = bar.x, .y = bar.y, .width = bar.width * p.progress, .height = bar.height }, tone(p.taker), a);
    }

    const text = print(&buf, "{d} M", .{@as(u32, @intFromFloat(@round(m.away)))});
    const y = m.y + size / 2 + 22 * u;
    const cap = 12 * u;

    frame.centred(theme.heavy, text, m.x + 1, y + 1, cap, 200 * u, theme.fade(kit.navy, 0.7 * a));
    frame.centred(theme.heavy, text, m.x, y, cap, 200 * u, theme.fade(kit.cream, a));

    if (!m.beside) return;

    const dx = m.x - w / 2;
    const dy = m.y - h / 2;
    const long = @max(1, std.math.hypot(dx, dy));
    const way: rl.Vector2 = .{ .x = dx / long, .y = dy / long };
    const tip: rl.Vector2 = .{ .x = m.x + way.x * size * 0.98, .y = m.y + way.y * size * 0.98 };
    const base: rl.Vector2 = .{ .x = m.x + way.x * size * 0.76, .y = m.y + way.y * size * 0.76 };
    const half = size * 0.2;

    rl.DrawTriangle(tip, .{ .x = base.x + way.y * half, .y = base.y - way.x * half }, .{ .x = base.x - way.y * half, .y = base.y + way.x * half }, theme.fade(if (flash) kit.yellow else tone(p.owner), a));
}

fn crowd(x: f32, cy: f32, u: f32, n: u8, way: f32, color: rl.Color) void {
    const size = @round(9 * u);
    const pitch = @round(13 * u);

    for (0..5) |i| {
        const at = x + way * (@as(f32, @floatFromInt(i)) * pitch + size / 2);

        kit.fill(.{ .x = @round(at - size / 2), .y = @round(cy - size / 2), .width = size, .height = size }, if (i < n) color else kit.line, 1);
    }
}

fn status(buf: []u8) struct { text: [:0]const u8, color: rl.Color } {
    const s = &points.m.state;
    const p = s.point();
    const mine = points.mine();

    if (s.phase == .prepare) return .{ .text = if (s.held(mine)) "WAIT FOR THE START" else "SET UP YOUR DEFENCE", .color = kit.cream };
    if (s.regroup > 0) return .{ .text = print(buf, "OPENS IN {d}", .{@as(u32, @intFromFloat(@ceil(s.regroup)))}), .color = kit.cream };
    if (p.contested) return .{ .text = "CONTESTED", .color = kit.yellow };
    if (p.taker) |t| if (s.on[t] > 0) return .{ .text = if (t == mine) "CAPTURING" else "BEING CAPTURED", .color = tone(t) };
    if (s.overtime) return .{ .text = "OVERTIME", .color = kit.yellow };
    if (p.owner) |t| return .{ .text = if (t == mine) "HOLD THE POINT" else "TAKE THE POINT", .color = kit.cream };

    return .{ .text = "TAKE THE POINT", .color = kit.cream };
}

fn panel(given: f32, w: f32, top: f32) rl.Rectangle {
    const u = given * @as(f32, if (theme.screenView().touch) 1.35 else 1.1);
    const s = &points.m.state;
    const p = s.point();
    const push = points.mode == .push;
    const r: rl.Rectangle = .{ .x = @round(w / 2 - 150 * u), .y = @round(top), .width = @round(300 * u), .height = @round(76 * u) };
    const row = r.y + 25 * u;
    const mine = points.mine();
    var buf: [32]u8 = undefined;

    frame.cut(r, 10 * u, theme.fade(kit.navy, 0.82));

    if (push) {
        for (0..rules.max_points) |i| {
            const here = i == s.active;
            const x = w / 2 + (@as(f32, @floatFromInt(i)) - 1) * 40 * u;

            tile(x, row, @as(f32, if (here) 34 else 26) * u, i, tone(s.points[i].owner), here, if (here or i < s.active) 1 else 0.75);
        }
    } else tile(w / 2, row, 34 * u, 0, tone(p.owner), true, 1);

    crowd(r.x + 12 * u, row, u, s.on[mine], 1, kit.ally);
    crowd(r.x + r.width - 12 * u, row, u, s.on[1 - mine], -1, kit.red);

    const note = status(&buf);

    frame.centred(theme.heavy, note.text, w / 2, r.y + 54 * u, 10.5 * u, r.width - 24 * u, note.color);

    const bar: rl.Rectangle = .{ .x = r.x + 12 * u, .y = @round(r.y + r.height - 11 * u), .width = r.width - 24 * u, .height = @max(3, @round(5 * u)) };

    kit.fill(bar, kit.line, 1);

    if (p.taker) |t| kit.fill(.{ .x = bar.x, .y = bar.y, .width = @round(bar.width * p.progress), .height = bar.height }, tone(t), 1);

    return r;
}

pub fn draw(g: *const Game, view: View, u: f32, w: f32, h: f32, top: f32) void {
    if (!points.playing(g)) return;

    marker(g, view, u, w, h);
    panel_rect = panel(u, w, top + (if (theme.screenView().touch) @as(f32, 78) else if (points.mode == .hill) @as(f32, 48) else 42) * u);
}

pub fn below(g: *const Game, y: f32, u: f32) f32 {
    const r = panel_rect orelse return y;

    return if (points.playing(g)) @max(y, r.y + r.height + 14 * u) else y;
}

pub fn covers(r: rl.Rectangle) bool {
    if (!points.active()) return false;

    for ([_]?rl.Rectangle{ mark_rect, call_rect, panel_rect }) |given| {
        if (rl.CheckCollisionRecs(r, given orelse continue)) return true;
    }

    return false;
}

pub fn banner(g: *const Game, u: f32, w: f32, h: f32) bool {
    call_rect = null;

    if (!points.playing(g)) return false;

    const s = &points.m.state;
    var buf: [32]u8 = undefined;
    const cap = 34 * u;
    const y = callAt(g, u, h);
    const mine = points.mine();

    if (s.phase == .prepare) {
        const line = print(&buf, "PREPARE 0:{d:0>2}", .{@as(u32, @intFromFloat(@ceil(s.prepare)))});
        const sub: [:0]const u8 = if (points.mode == .hill) "HOLD THE HILL LONGEST TO WIN" else if (s.attackers == mine) "YOU ATTACK   TAKE A, B AND C" else "YOU DEFEND   KEEP THEM OFF THE POINTS";

        shout(line, sub, kit.yellow, w / 2, y, cap, u, 1);

        return true;
    }

    const c = points.call;

    if (c.left <= 0) return false;

    shout(c.text, "", if (c.side) |side| tone(side) else kit.yellow, w / 2, y, cap, u, @min(1, c.left * 3));

    return g.dead <= 0;
}

pub fn down(g: *const Game, u: f32, w: f32, h: f32, line: [:0]const u8, a: f32) void {
    const under: f32 = if (points.playing(g) and points.call.left > 0) 58 else 0;

    shout(line, "", kit.red, w / 2, callAt(g, u, h) + under * u, 34 * u, u, a);
}

fn shout(line: [:0]const u8, sub: [:0]const u8, color: rl.Color, cx: f32, y: f32, cap: f32, u: f32, a: f32) void {
    const wide = frame.width(theme.heavy, line, cap);
    const low = y + cap / 2 + 20 * u;
    const span = @max(wide + 136 * u, if (sub.len > 0) frame.width(theme.heavy, sub, 14 * u) else 0);

    const box: rl.Rectangle = .{ .x = cx - span / 2, .y = y - cap / 2, .width = span, .height = if (sub.len > 0) low + 7 * u - y + cap / 2 else cap };

    call_rect = if (call_rect) |r| .{ .x = @min(r.x, box.x), .y = r.y, .width = @max(r.width, box.width), .height = box.y + box.height - r.y } else box;

    rimmed(line, cx, y, cap, 2 * u, u, a);

    for ([_]f32{ -1, 1 }) |way| {
        const x = cx + way * (wide / 2 + 44 * u);

        kit.fill(.{ .x = @round(x - 24 * u), .y = @round(y - 2 * u), .width = @round(48 * u), .height = @max(2, @round(4 * u)) }, color, a);
    }

    if (sub.len == 0) return;

    rimmed(sub, cx, low, 14 * u, @max(1, 1.2 * u), u, a);
}

fn rimmed(line: [:0]const u8, cx: f32, y: f32, cap: f32, edge: f32, u: f32, a: f32) void {
    for (0..8) |i| {
        const way = shared.math.flatDir(@as(f32, @floatFromInt(i)) * std.math.tau / 8).scale(edge);

        frame.centred(theme.heavy, line, cx + way.x, y + way.z, cap, 1200 * u, theme.fade(kit.navy, 0.5 * a));
    }

    frame.centred(theme.heavy, line, cx, y, cap, 1200 * u, theme.fade(kit.cream, a));
}

pub fn cells(text: *[112]u8, out: *[4]kit.Cell) []const kit.Cell {
    const s = &points.m.state;
    const mine = points.mine();
    const left: u32 = @intFromFloat(@ceil(@max(0, if (s.phase == .prepare) s.prepare else s.clock)));
    const urgent = s.phase == .live and left <= 30;
    const late = s.overtime;

    if (points.mode == .hill) {
        const ours: u32 = @intFromFloat(@floor(s.hold[mine]));
        const others: u32 = @intFromFloat(@floor(s.hold[1 - mine]));

        out[0] = .{ .text = print(text[0..20], "BLUE {d}:{d:0>2}", .{ ours / 60, ours % 60 }), .dot = kit.ally, .min = "BLUE 0:00" };
        out[2] = .{ .text = print(text[20..40], "RED {d}:{d:0>2}", .{ others / 60, others % 60 }), .dot = kit.red, .min = "RED 0:00" };
    } else {
        out[0] = .{ .text = if (s.attackers == mine) "ATTACK" else "DEFEND", .dot = kit.ally };
    }

    out[1] = .{ .text = if (late) "OVERTIME" else print(text[40..60], "{d}:{d:0>2}", .{ left / 60, left % 60 }), .min = "0:00", .color = if (late) kit.yellow else if (urgent) kit.red else kit.cream };

    return out[0..if (points.mode == .hill) 3 else 2];
}

pub fn onMap(g: *const Game, cx: f32, cy: f32, size: f32, at: Vec3, right: Vec3, ahead: Vec3, metres: f32) void {
    if (!points.playing(g)) return;

    const s = &points.m.state;
    const v = theme.screenView();
    const edge = size / 2 - v.sp(14);

    for (0..if (points.mode == .hill) 1 else rules.max_points) |i| {
        if (i < s.captured()) continue;

        const here = i == s.active;
        const away = (if (here) points.m.zone.at else shared.pointplaces.zone(.push, @intCast(i)).at).sub(at);
        const x = away.dot(right) / metres;
        const y = -away.dot(ahead) / metres;
        const far = @max(1, @max(@abs(x), @abs(y)) / edge);

        if (here and far <= 1) {
            const reach = points.m.zone.radius / metres;

            if (@max(@abs(x), @abs(y)) + reach < size / 2) rl.DrawCircleV(.{ .x = cx + x, .y = cy + y }, reach, theme.fade(tone(s.points[i].owner), 0.3));
        }

        tile(cx + x / far, cy + y / far, v.sp(if (here) 22 else 17), i, tone(s.points[i].owner), here, if (here) 1 else 0.7);
    }
}

pub fn listen() void {
    const s = points.sound orelse return;

    points.sound = null;

    if (!points.active()) return;

    switch (s) {
        .tick => audio.cue(.ui_hover, null, 0.9, 1),
        .opened => audio.cue(.horn, null, 0.55, 1),
        .taken => audio.cue(.pickup, null, 1, 1),
        .lost => audio.cue(.door_close, null, 1, 0.8),
        .contested => audio.cue(.ui_toast, null, 0.8, 0.9),
        .overtime => audio.cue(.horn, null, 0.6, 1.12),
        .won => audio.cue(.pickup, null, 1, 1.15),
        .beaten => audio.cue(.door_close, null, 1, 0.65),
    }
}

test "points ring steps over a rock but keeps a slope and its top" {
    var lap: Lap = undefined;
    var land: [around]f32 = undefined;

    for (&lap, &land, 0..) |*p, *y, i| {
        y.* = 6 * @sin(@as(f32, @floatFromInt(i)) * std.math.tau / around);
        p.* = .{ .y = y.* };
    }

    for (4..11) |i| lap[i].y += 1;

    settle(&lap, land);

    for (lap, land) |p, y| try std.testing.expect(@abs(p.y - y) < 0.01);

    for (&lap, 0..) |*p, i| p.* = .{ .y = if (i < 40) 8 else 7 };

    const floor = lap;

    settle(&lap, land);

    for (lap, floor) |p, was| try std.testing.expectEqual(was.y, p.y);
}
