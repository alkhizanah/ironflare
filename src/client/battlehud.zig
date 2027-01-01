const std = @import("std");
const rl = @import("raylib");
const binds = @import("binds.zig");
const shared = @import("shared");
const air = @import("air.zig");
const arms = @import("arms.zig");
const battle = @import("battle.zig");
const captains = @import("captains.zig");
const crews = @import("crews.zig");
const driving = @import("driving.zig");
const render = @import("render.zig");
const ridepick = @import("ridepick.zig");
const samtruck = @import("samtruck.zig");
const ships = @import("ships.zig");
const isleplan = @import("isleplan.zig");
const frame = @import("frame.zig");
const game_mod = @import("game.zig");
const hud = @import("hud.zig");
const kit = @import("kit.zig");
const matchboard = @import("matchboard.zig");
const net = @import("net.zig");
const parachute = @import("parachute.zig");
const theme = @import("theme.zig");
const touch = @import("touch.zig");
const tags = @import("tags.zig");
const ui = @import("ui.zig");

const rules = shared.battle;
const math = shared.math;
const guided = shared.guided;
const terrain = shared.terrain;
const weapons = shared.weapons;
const Vec3 = math.Vec3;
const Game = game_mod.Game;

const you: usize = game_mod.you;
const cells_wide = 512;
const rows_each = 32;
const sky = ui.rgba(96, 178, 255, 255);

var pixels: [cells_wide * cells_wide]rl.Color = undefined;
var sheet: rl.Texture2D = std.mem.zeroes(rl.Texture2D);
var sheet_map: ?terrain.Map = null;
var sheet_row: usize = 0;
var opened = false;
var kit_rect: ?rl.Rectangle = null;
var guide_for: u8 = 0;
var guide_t: f32 = 0;
const guide_time: f32 = 20;

fn print(buf: []u8, comptime fmt: []const u8, args: anytype) [:0]const u8 {
    return std.fmt.bufPrintSentinel(buf, fmt, args, 0) catch "";
}

fn clock(buf: []u8, seconds: f32) [:0]const u8 {
    const s: u32 = @intFromFloat(@max(0, @ceil(seconds)));

    return print(buf, "{d}:{d:0>2}", .{ s / 60, s % 60 });
}

fn playing(g: *const Game) bool {
    return battle.active() and battle.state.live and g.match_phase == .live;
}

pub fn cells(_: *const Game, text: *[112]u8, out: *[4]kit.Cell) []const kit.Cell {
    out[0] = .{ .text = clock(text[0..24], battle.state.clock), .min = "10:00", .dot = kit.cream };
    out[1] = .{ .text = print(text[24..60], "KILLS {d}/{d}", .{ battle.score(you), battle.goal() }), .min = "KILLS 00/00", .dot = kit.ally };
    out[2] = .{ .text = print(text[64..96], "{s} {d}", .{ if (battle.score(you) > battle.rivalScore()) "SECOND" else "LEADER", battle.rivalScore() }), .min = "LEADER 00", .dot = kit.red };

    if (battle.online()) {
        out[3] = .{ .text = print(text[96..], "ROOM {d:0>3}", .{net.code}), .dot = kit.muted };
        return out[0..4];
    }
    return out[0..3];
}

pub fn shows(b: touch.Button) bool {
    return switch (b) {
        .pause => true,
        .jet_ascend => false,
        .jet_descend => !battle.watching() and !battle.aboard() and !battle.airborne(),
        .jump => !battle.watching() and (!battle.aboard() or battle.doorOpen()),
        else => !battle.watching() and !battle.airborne(),
    };
}

pub fn healTapped() bool {
    if (!battle.active()) return false;

    const r = kit_rect orelse return false;

    return rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), r);
}

fn name(item: rules.Item) [:0]const u8 {
    return switch (item.kind) {
        .gun => "",
        .ammo => "Ammo",
        .heal => "Bandage",
        .armour => if (item.rarity == .common) "Light armour" else "Heavy armour",
    };
}

fn bake() void {
    if (sheet_map != terrain.current) {
        sheet_map = terrain.current;
        sheet_row = 0;
    }

    if (sheet_row >= cells_wide) return;

    const span = battle.span * 2;
    const step = span / cells_wide;

    for (sheet_row..@min(cells_wide, sheet_row + rows_each)) |row| {
        for (0..cells_wide) |col| {
            const x = -battle.span + (@as(f32, @floatFromInt(col)) + 0.5) * step;
            const z = -battle.span + (@as(f32, @floatFromInt(row)) + 0.5) * step;
            const wet = terrain.waterSurface(x, z) != null or terrain.height(x, z) < shared.movement.kill_y + 6;
            const slope = terrain.height(x + step, z) - terrain.height(x - step, z) + terrain.height(x, z + step) - terrain.height(x, z - step);
            const k = std.math.clamp(1 + slope / step * 0.22, 0.72, 1.3);

            const tone: ?[3]f32 = if (wet) null else isleplan.earth(x, z);

            pixels[row * cells_wide + col] = if (wet) .{ .r = 34, .g = 58, .b = 78, .a = 255 } else if (tone) |t| .{ .r = byte(t[0] * k), .g = byte(t[1] * k), .b = byte(t[2] * k), .a = 255 } else .{ .r = byte(92 * k), .g = byte(96 * k), .b = byte(80 * k), .a = 255 };
        }
    }

    sheet_row += rows_each;

    if (sheet_row < cells_wide) return;

    for (shared.world.pieces) |piece| {
        const box = piece.shape.bounds();
        const ground = terrain.height((box.min.x + box.max.x) / 2, (box.min.z + box.max.z) / 2);

        if (box.min.y > ground + 1.4 or box.max.y < ground + 1.1) continue;
        if ((box.max.x - box.min.x) * (box.max.z - box.min.z) > battle.span * battle.span * 0.4) continue;
        if (isleplan.active()) continue;
        if (box.max.x < -battle.span or box.min.x > battle.span or box.max.z < -battle.span or box.min.z > battle.span) continue;

        const x0 = cell(box.min.x);
        const x1 = cell(box.max.x);
        const z0 = cell(box.min.z);
        const z1 = cell(box.max.z);

        for (z0..z1 + 1) |z| {
            for (x0..x1 + 1) |x| pixels[z * cells_wide + x] = .{ .r = 206, .g = 200, .b = 184, .a = 255 };
        }
    }

    for (isleplan.buildings()) |r| {
        for (cell(r.min.z)..cell(r.max.z) + 1) |z| {
            for (cell(r.min.x)..cell(r.max.x) + 1) |x| pixels[z * cells_wide + x] = .{ .r = 206, .g = 200, .b = 184, .a = 255 };
        }
    }

    if (sheet.id == 0) {
        sheet = rl.LoadTextureFromImage(.{ .data = &pixels, .width = cells_wide, .height = cells_wide, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 });
        rl.SetTextureFilter(sheet, rl.TEXTURE_FILTER_BILINEAR);
        rl.SetTextureWrap(sheet, rl.TEXTURE_WRAP_CLAMP);
    } else rl.UpdateTexture(sheet, &pixels);
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 255));
}

fn cell(v: f32) usize {
    return @intFromFloat(std.math.clamp((v + battle.span) / (battle.span * 2) * cells_wide, 0, cells_wide - 1));
}

const Shelf = struct {
    boxes: [128]rl.Rectangle = undefined,
    count: usize = 0,

    fn keep(s: *Shelf, box: rl.Rectangle) void {
        if (s.count >= s.boxes.len) return;

        s.boxes[s.count] = box;
        s.count += 1;
    }

    fn free(s: *const Shelf, box: rl.Rectangle) bool {
        for (s.boxes[0..s.count]) |b| {
            if (box.x < b.x + b.width and b.x < box.x + box.width and box.y < b.y + b.height and b.y < box.y + box.height) return false;
        }

        return true;
    }

    fn settle(s: *Shelf, want: rl.Rectangle, step: f32) rl.Rectangle {
        var box = want;

        for (0..13) |i| {
            const out = @as(f32, @floatFromInt((i + 1) / 2)) * step;

            box.y = want.y + if (i % 2 == 1) -out else out;

            if (s.free(box)) break;
        } else box = want;

        s.keep(box);

        return box;
    }
};

const Class = enum { jet, ship, truck, car, bike };
const class_names = [_][:0]const u8{ "JET", "SHIP", "ARMOR", "CAR", "BIKE" };
const class_colors = [_]rl.Color{ kit.yellow, sky, ui.rgba(126, 214, 132, 255), kit.cream, ui.rgba(240, 150, 86, 255) };

const Ride = struct { class: Class, pos: Vec3, yaw: f32 };

fn rides(g: *const Game, out: *[96]Ride) []const Ride {
    var n: usize = 0;

    const add = struct {
        fn one(all: *[96]Ride, count: *usize, r: Ride) void {
            if (count.* >= all.len) return;

            all[count.*] = r;
            count.* += 1;
        }
    }.one;

    if (arms.live()) {
        for (air.crafts, 0..) |a, i| if (a.alive() and air.seat != i and crews.pilotOf(.jet, i) == null) add(out, &n, .{ .class = .jet, .pos = a.pos, .yaw = a.yaw });
        for (ships.ships, 0..) |s, i| if (s.alive() and ships.seat != i and !captains.manned(i)) add(out, &n, .{ .class = .ship, .pos = s.pos, .yaw = s.yaw });
        for (samtruck.trucks, 0..) |t, i| if (t.alive() and samtruck.seat != i and crews.pilotOf(.truck, i) == null) add(out, &n, .{ .class = .truck, .pos = t.pos, .yaw = t.yaw });
    }

    for (g.vehicles) |v| if (v.alive() and !v.occupied) add(out, &n, .{ .class = if (v.spec().class == .bike) .bike else .car, .pos = v.pos, .yaw = v.yaw });

    return out[0..n];
}

fn away(at: rl.Vector2, d: rl.Vector2, k: f32) rl.Vector2 {
    return .{ .x = at.x + d.x * k, .y = at.y + d.y * k };
}

fn wedge(a: rl.Vector2, b: rl.Vector2, c: rl.Vector2, color: rl.Color) void {
    rl.DrawTriangle(a, b, c, color);
    rl.DrawTriangle(a, c, b, color);
}

fn shape(class: Class, at: rl.Vector2, d: rl.Vector2, s: f32, color: rl.Color) void {
    const side: rl.Vector2 = .{ .x = -d.y, .y = d.x };

    switch (class) {
        .jet => {
            rl.DrawLineEx(away(at, d, -s * 0.8), away(at, d, s * 0.55), s * 0.3, color);
            wedge(away(at, d, s * 1.05), away(away(at, d, s * 0.5), side, s * 0.15), away(away(at, d, s * 0.5), side, -s * 0.15), color);
            wedge(away(at, d, s * 0.4), away(away(at, d, -s * 0.45), side, s * 0.9), away(away(at, d, -s * 0.45), side, -s * 0.9), color);
            wedge(away(at, d, -s * 0.5), away(away(at, d, -s * 0.95), side, s * 0.45), away(away(at, d, -s * 0.95), side, -s * 0.45), color);
        },
        .ship => {
            rl.DrawLineEx(away(at, d, -s), away(at, d, s * 0.3), s * 0.62, color);
            wedge(away(at, d, s * 1.15), away(away(at, d, s * 0.28), side, s * 0.31), away(away(at, d, s * 0.28), side, -s * 0.31), color);
        },
        .truck => {
            rl.DrawLineEx(away(at, d, -s * 0.95), away(at, d, s * 0.35), s * 0.72, color);
            rl.DrawLineEx(away(at, d, s * 0.5), away(at, d, s * 0.95), s * 0.72, color);
        },
        .car => rl.DrawLineEx(away(at, d, -s * 0.7), away(at, d, s * 0.7), s * 0.62, color),
        .bike => rl.DrawLineEx(away(at, d, -s * 0.6), away(at, d, s * 0.6), s * 0.3, color),
    }
}

fn sign(class: Class, at: rl.Vector2, d: rl.Vector2, s: f32) void {
    shape(class, at, d, s * 1.3, ui.rgba(10, 13, 18, 220));
    shape(class, at, d, s, class_colors[@backingInt(class)]);
}

fn shaded(font: rl.Font, text: [:0]const u8, cx: f32, y: f32, size: f32, color: rl.Color) void {
    centred(font, text, cx + size * 0.08, y + size * 0.08, size, ui.rgba(8, 10, 14, 210));
    centred(font, text, cx, y, size, color);
}

fn markers(g: *const Game, view: game_mod.View, u: f32, w: f32, h: f32) void {
    if (air.flying() or arms.riding()) return enemies(g, view, u, w, h);
    if (driving.driving()) return;

    const cam = render.camera(g, view);
    var all: [96]Ride = undefined;
    var buf: [32]u8 = undefined;
    var near: [class_names.len]?Ride = @splat(null);
    var reach: [class_names.len]f32 = @splat(1400);

    for (rides(g, &all)) |r| {
        const k = @backingInt(r.class);
        const d = r.pos.sub(g.player.pos).flatLength();

        if (d < reach[k]) {
            reach[k] = d;
            near[k] = r;
        }
    }

    var order: [class_names.len]usize = undefined;

    for (&order, 0..) |*o, k| o.* = k;

    std.mem.sort(usize, &order, reach, struct {
        fn less(far: [class_names.len]f32, a: usize, b: usize) bool {
            return far[a] < far[b];
        }
    }.less);

    var held: Shelf = .{};

    for (order) |k| {
        const r = near[k] orelse continue;
        const d = reach[k];

        if (d < 9) continue;

        const p = onView(cam, view, r.pos.add(.{ .y = if (r.class == .ship) 9 else 4 }), w, h) orelse continue;

        if (!tagged(&held, u, p, print(&buf, "{s}  {d} M", .{ class_names[k], @as(u32, @intFromFloat(d)) }), kit.cream)) continue;

        sign(r.class, .{ .x = p.x, .y = p.y - 80 * u }, .{ .x = 0, .y = -1 }, 10 * u);
    }
}

fn enemies(g: *const Game, view: game_mod.View, u: f32, w: f32, h: f32) void {
    if (arms.riding() and !arms.sailing()) return;

    const Seen = struct { class: Class, pilot: u8, d: f32, p: rl.Vector2 };
    const cam = render.camera(g, view);
    var near: [6]Seen = undefined;
    var n: usize = 0;

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;

        if (who == you or battle.mates(you, who) or tags.showing(who)) continue;

        const class: Class = switch (t) {
            .jet => .jet,
            .ship => .ship,
            .vehicle => |i| if (i >= arms.truck_base) .truck else if (g.vehicles[i].spec().class == .bike) .bike else .car,
            else => continue,
        };
        const at = arms.targetPos(g, t) orelse continue;
        const d = at.sub(g.player.pos).length();

        if (d > @as(f32, if (class == .car or class == .bike) 500 else 2000)) continue;

        const p = onView(cam, view, at.add(.{ .y = if (class == .ship) 12 else 5 }), w, h) orelse continue;
        var slot = n;

        while (slot > 0 and near[slot - 1].d > d) slot -= 1;

        if (slot >= near.len) continue;

        n = @min(n + 1, near.len);

        var k2 = n - 1;

        while (k2 > slot) : (k2 -= 1) near[k2] = near[k2 - 1];

        near[slot] = .{ .class = class, .pilot = who, .d = d, .p = p };
    }

    var held: Shelf = .{};
    var buf: [72]u8 = undefined;

    if (air.flying()) {
        held.keep(hud.speedBox(w, h, u));
    }

    for (near[0..n]) |s| {
        const kind = class_names[@backingInt(s.class)];
        const meters: u32 = @intFromFloat(s.d);
        const pilot = net.slotName(s.pilot);
        const text = if (pilot.len > 0 and s.class == .jet)
            print(&buf, "{s}  {s}  {d} M", .{ pilot, kind, meters })
        else
            print(&buf, "{s}  {d} M", .{ kind, meters });
        _ = tagged(&held, u, s.p, text, ui.rgba(255, 112, 96, 255));
    }
}

fn tagged(held: *Shelf, u: f32, p: rl.Vector2, text: [:0]const u8, color: rl.Color) bool {
    const size = 20 * u;
    const wide = ui.capsWidth(theme.bold, text, size) + 20 * u;
    const box: rl.Rectangle = .{ .x = p.x - wide / 2, .y = p.y - 66 * u, .width = wide, .height = 32 * u };
    const room: rl.Rectangle = .{ .x = box.x - 4 * u, .y = box.y - 26 * u, .width = box.width + 8 * u, .height = box.height + 30 * u };

    if (!held.free(room)) return false;

    held.keep(room);
    kit.rounded(box, 7 * u, kit.navy, 0.86);
    centred(theme.bold, text, p.x, box.y + (box.height - size) / 2, size, color);

    return true;
}

fn onView(cam: rl.Camera3D, view: game_mod.View, at: Vec3, w: f32, h: f32) ?rl.Vector2 {
    if (at.sub(.{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z }).dot(view.forward) < 1) return null;

    const p = rl.GetWorldToScreen(.{ .x = at.x, .y = at.y, .z = at.z }, cam);

    if (p.x < w * 0.03 or p.x > w * 0.97 or p.y < h * 0.1 or p.y > h * 0.82) return null;

    return p;
}

fn pointer(at: rl.Vector2, yaw: f32, size: f32, color: rl.Color) void {
    const d = math.flatDir(yaw);
    const side: rl.Vector2 = .{ .x = -d.z, .y = d.x };
    const tip: rl.Vector2 = .{ .x = at.x + d.x * size, .y = at.y + d.z * size };
    const left: rl.Vector2 = .{ .x = at.x - d.x * size * 0.6 - side.x * size * 0.66, .y = at.y - d.z * size * 0.6 - side.y * size * 0.66 };
    const right: rl.Vector2 = .{ .x = at.x - d.x * size * 0.6 + side.x * size * 0.66, .y = at.y - d.z * size * 0.6 + side.y * size * 0.66 };

    rl.DrawTriangle(tip, left, right, color);
    rl.DrawTriangle(tip, right, left, color);
}

fn chart(g: *const Game, r: rl.Rectangle, u: f32) void {
    const pad = 4 * u;
    const inner: rl.Rectangle = .{ .x = r.x + pad, .y = r.y + pad, .width = r.width - pad * 2, .height = r.height - pad * 2 };
    const k = inner.width / (battle.span * 2);

    kit.rounded(r, 10 * u, kit.navy, 0.92);

    if (sheet.id != 0 and sheet_row >= cells_wide) rl.DrawTexturePro(sheet, .{ .x = 0, .y = 0, .width = cells_wide, .height = cells_wide }, inner, .{ .x = 0, .y = 0 }, 0, rl.WHITE);

    const on = struct {
        fn at(box: rl.Rectangle, scale: f32, x: f32, z: f32) rl.Vector2 {
            return .{ .x = box.x + (x + battle.span) * scale, .y = box.y + (z + battle.span) * scale };
        }
    }.at;

    rl.BeginScissorMode(@intFromFloat(inner.x), @intFromFloat(inner.y), @intFromFloat(inner.width), @intFromFloat(inner.height));

    var all: [96]Ride = undefined;
    var held: Shelf = .{};
    const large = r.width > 420 * u;

    for (rides(g, &all)) |v| {
        const d = math.flatDir(v.yaw);
        const at = on(inner, k, v.pos.x, v.pos.z);
        const size = (if (v.class == .car) @as(f32, 4.5) else 6.5) * u * (if (large) @as(f32, 1.35) else 1);

        sign(v.class, at, .{ .x = d.x, .y = d.z }, size);
        held.keep(.{ .x = at.x - size * 1.3, .y = at.y - size * 1.3, .width = size * 2.6, .height = size * 2.6 });
    }

    if (shared.maps.battle.current()) |m| {
        const size = (if (large) @as(f32, 18) else 12) * u;

        for (m.places) |p| {
            const at = on(inner, k, p.x, p.z);
            const wide = ui.width(theme.bold, p.name, size) + 6 * u;
            const box = held.settle(.{ .x = std.math.clamp(at.x - wide / 2, inner.x + 4 * u, inner.x + inner.width - wide - 4 * u), .y = at.y - size / 2, .width = wide, .height = size * 1.05 }, size * 0.55);

            shaded(theme.bold, p.name, box.x + wide / 2, box.y, size, kit.cream);
        }
    }

    const f = &battle.state.flight;

    if (!f.over()) {
        const from = f.at(f.time);
        const open = f.at(@max(f.open, f.time));
        const shut = f.at(f.shut);

        rl.DrawLineEx(on(inner, k, f.from.x, f.from.z), on(inner, k, f.to.x, f.to.z), 1.5 * u, ui.fade(kit.cream, 0.45));

        if (f.time < f.shut) rl.DrawLineEx(on(inner, k, open.x, open.z), on(inner, k, shut.x, shut.z), 3.5 * u, kit.yellow);

        pointer(on(inner, k, from.x, from.z), f.heading(), 9 * u, kit.cream);
    }

    if (!battle.aboard()) pointer(on(inner, k, g.player.pos.x, g.player.pos.z), g.yaw, 9 * u, kit.red);

    rl.EndScissorMode();

    var x = r.x + 14 * u;
    const y = r.y + r.height + 8 * u;

    kit.rounded(.{ .x = r.x, .y = y, .width = r.width, .height = 30 * u }, 8 * u, kit.navy, 0.92);

    for (class_names, 0..) |label, i| {
        sign(@fromBackingInt(@as(u3, @intCast(i))), .{ .x = x, .y = y + 15 * u }, .{ .x = 0, .y = -1 }, 6 * u);
        ui.caps(theme.bold, label, x + 11 * u, y + 9 * u, 12 * u, kit.cream);
        x += 11 * u + ui.capsWidth(theme.bold, label, 12 * u) + 20 * u;
    }
}

pub fn sheetWindow() ?isleplan.Window {
    if (sheet.id == 0 or sheet_map != terrain.current or sheet_row < cells_wide) return null;

    return .{ .texture = sheet.id, .x = 0, .z = 0, .half = battle.span };
}

fn roadLines(at: Vec3, ahead: Vec3, right: Vec3, cx: f32, cy: f32, half: f32, metres: f32) void {
    const m = shared.maps.battle.current() orelse return;
    const far = half * metres * 1.5;

    for (m.roads) |*road| {
        const pts = road.points();

        if (pts.len < 2) continue;

        const thick = std.math.clamp(@as(f32, if (road.paved) 9 else 6) / metres, half * 0.012, half * 0.09);

        for (pts[0 .. pts.len - 1], pts[1..]) |a, b| {
            const p = a.sub(at);
            const q = b.sub(at);

            if (@min(p.flatLength(), q.flatLength()) > far) continue;

            const from: rl.Vector2 = .{ .x = p.dot(right) / metres, .y = -(p.x * ahead.x + p.z * ahead.z) / metres };
            const to: rl.Vector2 = .{ .x = q.dot(right) / metres, .y = -(q.x * ahead.x + q.z * ahead.z) / metres };
            const edge = half + thick;

            if (@min(from.x, to.x) > edge or @max(from.x, to.x) < -edge or @min(from.y, to.y) > edge or @max(from.y, to.y) < -edge) continue;

            rl.DrawLineEx(.{ .x = cx + from.x, .y = cy + from.y }, .{ .x = cx + to.x, .y = cy + to.y }, thick, if (road.paved) ui.rgba(232, 226, 210, 235) else ui.rgba(214, 192, 146, 235));
        }
    }
}

const AirSource = struct {
    pilot: u8,
    pos: Vec3,
    attack: ?crews.Attack,
};

pub const AirAlert = struct {
    source: ?AirSource = null,
    missile: ?arms.Threat = null,
};

pub fn airAlert(g: *const Game) AirAlert {
    if (!playing(g)) return .{};
    const seat = air.seat orelse return .{};
    const at = air.crafts[seat].center();
    const victim: guided.Target = .{ .jet = @intCast(seat) };
    var result: AirAlert = .{ .missile = arms.threat(seat) };
    var best = std.math.inf(f32);

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;
        if (who == you or battle.mates(you, who)) continue;

        const attack: ?crews.Attack = if (result.missile) |m| source: {
            if (who != m.owner) continue;
            break :source null;
        } else liveAttack(t, victim) orelse continue;
        const pos = arms.targetPos(g, t) orelse continue;
        const distance = pos.distance(at);
        if (distance >= best) continue;
        best = distance;
        result.source = .{ .pilot = who, .pos = pos, .attack = attack };
    }
    return result;
}

fn liveAttack(t: guided.Target, victim: guided.Target) ?crews.Attack {
    switch (t) {
        .jet => |i| return crews.jetAttack(i, victim),
        .vehicle => |i| {
            if (i < arms.truck_base) return null;
            const lock = samtruck.trucks[i - arms.truck_base].lock;
            return if (lock.held > 0.4 and guided.same(lock.target, victim)) .locking else null;
        },
        else => return null,
    }
}

fn flightAlert(alert: AirAlert, view: game_mod.View, font: rl.Font, u: f32, w: f32, h: f32) void {
    const source = alert.source orelse return;
    const attack = source.attack orelse return;
    const a = air.current() orelse return;
    const to = source.pos.sub(a.center());
    const eye = source.pos.sub(view.eye);
    const range = to.length();
    const x = eye.dot(view.right);
    const up = eye.dot(view.up);
    const nose = math.flatDir(a.yaw);
    const forward = to.dot(nose);
    const across = to.dot(nose.cross(math.up));
    const direction = bearing: {
        if (@abs(to.y) > @max(@abs(across), @abs(forward))) break :bearing if (to.y > 0) "ABOVE" else "BELOW";
        if (@abs(forward) >= @abs(across)) break :bearing if (forward > 0) "AHEAD" else "BEHIND";
        break :bearing if (across > 0) "RIGHT" else "LEFT";
    };
    const pilot = net.slotName(source.pilot);
    const action = switch (attack) {
        .locking => "LOCKING ON",
        .lining_up => "LINING UP",
        .firing => "FIRING",
    };
    const color = if (attack == .firing) kit.red else kit.yellow;
    var buf: [100]u8 = undefined;
    const label = print(&buf, "{s} {s}  /  {s} {d} M", .{ if (pilot.len > 0) pilot else "ENEMY", action, direction, @as(u32, @intFromFloat(@round(range))) });
    plate(font, u, w / 2, h * 0.29, label, color);

    const y = if (eye.dot(view.forward) < 0 and @abs(x) < range * 0.12 and @abs(up) < range * 0.12) range else -up;
    const length = std.math.hypot(x, y);
    const angle = if (length < 1) std.math.pi else std.math.atan2(x, y);
    const marker: rl.Vector2 = .{ .x = w / 2 + @sin(angle) * 128 * u, .y = h / 2 + @cos(angle) * 128 * u };
    pointer(marker, angle, 10 * u, color);
}

pub fn mini(g: *const Game, r: rl.Rectangle, metres: f32, at: Vec3, ahead: Vec3, right: Vec3, alert: AirAlert) void {
    if (!playing(g)) return;

    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;
    var all: [96]Ride = undefined;

    rl.BeginScissorMode(@intFromFloat(r.x + 1), @intFromFloat(r.y + 1), @intFromFloat(r.width - 2), @intFromFloat(r.height - 2));
    roadLines(at, ahead, right, cx, cy, r.width / 2, metres);

    for (rides(g, &all)) |v| {
        const to = v.pos.sub(at);
        const x = to.dot(right) / metres;
        const y = -(to.x * ahead.x + to.z * ahead.z) / metres;

        if (@abs(x) > r.width * 0.56 or @abs(y) > r.height * 0.56) continue;

        const face = math.flatDir(v.yaw);

        sign(v.class, .{ .x = cx + x, .y = cy + y }, .{ .x = face.dot(right), .y = -face.dot(ahead) }, r.width * 0.026);
    }

    for (0..arms.target_count) |k| {
        const t = arms.targetAt(k);
        const who = captains.pilotOf(t) orelse continue;

        if (who == you) continue;
        if (alert.source) |source| if (who == source.pilot) continue;

        const p = arms.targetPos(g, t) orelse continue;
        const to = p.sub(at);
        const x = to.dot(right) / metres;
        const y = -(to.x * ahead.x + to.z * ahead.z) / metres;

        if (@abs(x) > r.width / 2 or @abs(y) > r.height / 2) continue;

        const dot = r.width * 0.026;
        const color = if (battle.mates(you, who)) kit.ally else kit.red;
        const point: rl.Vector2 = .{ .x = cx + x, .y = cy + y };

        if (t == .jet) {
            const face = math.flatDir(air.crafts[t.jet].yaw);
            const angle = std.math.atan2(face.dot(right), -face.dot(ahead));
            pointer(point, angle, dot * 1.65, kit.navy);
            pointer(point, angle, dot * 1.25, color);
        } else {
            rl.DrawCircleV(point, dot * 1.35, ui.rgba(8, 10, 14, 220));
            rl.DrawCircleV(point, dot, color);
        }
    }

    const dot = r.width * 0.035;
    const edge = r.width / 2 - dot * 1.8;
    if (@import("jetarms.zig").returnRunway()) |runway| {
        const to = Vec3{ .x = runway.x - at.x, .z = runway.z - at.z };
        const blip = threatBlip(to, ahead, right, metres, edge);
        const p: rl.Vector2 = .{ .x = cx + blip.x, .y = cy + blip.y };
        const face = math.flatDir(runway.yaw);
        const d: rl.Vector2 = .{ .x = face.dot(right) * dot, .y = -face.dot(ahead) * dot };
        const from = away(p, d, -1.15);
        const end = away(p, d, 1.15);
        rl.DrawLineEx(from, end, dot * 1.25, kit.navy);
        rl.DrawLineEx(from, end, dot * 0.75, ui.rgba(121, 245, 169, 255));
    }
    if (alert.source) |source| {
        const blip = threatBlip(source.pos.sub(at), ahead, right, metres, edge);
        const p: rl.Vector2 = .{ .x = cx + blip.x, .y = cy + blip.y };
        rl.DrawCircleV(p, dot * 1.6, kit.navy);
        rl.DrawCircleLinesV(p, dot * 1.35, kit.yellow);
        rl.DrawCircleV(p, dot * 0.7, kit.red);
    }
    if (alert.missile) |missile| {
        const blip = threatBlip(missile.pos.sub(at), ahead, right, metres, edge);
        const p: rl.Vector2 = .{ .x = cx + blip.x, .y = cy + blip.y };
        rl.DrawPoly(p, 4, dot * 1.45, 0, kit.navy);
        rl.DrawPoly(p, 4, dot, 0, kit.yellow);
    }

    rl.EndScissorMode();
}

fn threatBlip(to: Vec3, ahead: Vec3, right: Vec3, metres: f32, edge: f32) rl.Vector2 {
    const x = to.dot(right) / metres;
    const y = -to.dot(ahead) / metres;
    const factor = 1 / @max(1, @max(@abs(x), @abs(y)) / edge);
    return .{ .x = x * factor, .y = y * factor };
}

fn centred(font: rl.Font, text: [:0]const u8, cx: f32, y: f32, size: f32, color: rl.Color) void {
    ui.caps(font, text, cx - ui.capsWidth(font, text, size) / 2, y, size, color);
}

fn plate(font: rl.Font, u: f32, cx: f32, y: f32, text: [:0]const u8, color: rl.Color) void {
    const size = 17 * u;
    const wide = ui.capsWidth(font, text, size) + 32 * u;

    ui.card(cx - wide / 2, y, wide, 36 * u, 1);
    ui.caps(font, text, cx - wide / 2 + 16 * u, y + (36 * u - size) / 2 - u, size, color);
}

fn ask(font: rl.Font, u: f32, cx: f32, y: f32, verb: [:0]const u8, pad: bool) void {
    const key: [:0]const u8 = if (touch.shown) "TAP" else binds.key(.foot_jump, pad);
    const ks = 15 * u;
    const vs = 18 * u;
    const kw = @max(ks * 1.4, ui.width(font, key, ks) + ks * 0.8);
    const vw = ui.capsWidth(font, verb, vs);
    const wide = 16 * u + kw + 14 * u + vw + 18 * u;
    const tall = 46 * u;
    const x = cx - wide / 2;

    ui.card(x, y, wide, tall, 1);
    _ = ui.keycap(font, key, x + 16 * u, y + (tall - ks * 1.4) / 2, ks, 1);
    ui.caps(font, verb, x + 16 * u + kw + 14 * u, y + (tall - vs) / 2 - u, vs, kit.cream);
}

fn altitude(g: *const Game, font: rl.Font, u: f32, x: f32, cy: f32) void {
    const s = battle.me();
    const high = battle.height(g.player.pos);
    const tall = 150 * u;
    const top = cy - tall / 2;
    const most = rules.Flight.height(battle.span);
    const at = top + tall * (1 - math.clamp01(high / most));
    const open = top + tall * (1 - math.clamp01(rules.open_height / most));
    var buf: [24]u8 = undefined;

    ui.card(x - 14 * u, top - 16 * u, 108 * u, tall + 32 * u, 1);
    rl.DrawRectangleRec(.{ .x = x, .y = top, .width = 4 * u, .height = tall }, ui.fade(kit.cream, 0.18));
    rl.DrawRectangleRec(.{ .x = x, .y = at, .width = 4 * u, .height = top + tall - at }, kit.cream);

    if (!s.fall.canopy) {
        rl.DrawRectangleRec(.{ .x = x - 4 * u, .y = open - u, .width = 12 * u, .height = 2 * u }, kit.yellow);

        if (@abs(open - at) > 26 * u) ui.caps(font, "OPENS", x + 14 * u, open - 9 * u, 16 * u, kit.yellow);
    }

    ui.text(theme.heavy, print(&buf, "{d}", .{@as(u32, @intFromFloat(high))}), x + 14 * u, std.math.clamp(at - 14 * u, top - 4 * u, top + tall - 24 * u), 26 * u, kit.cream);
    ui.caps(font, "M", x + 14 * u + ui.width(theme.heavy, print(&buf, "{d}", .{@as(u32, @intFromFloat(high))}), 26 * u) + 5 * u, std.math.clamp(at - 7 * u, top + 3 * u, top + tall - 17 * u), 18 * u, kit.cream);
}

pub fn preload(tick: *const fn () void) void {
    battle.survey();
    parachute.ensure();
    tick();

    ridepick.load();
    tick();

    if (sheet_map != terrain.current) sheet_row = 0;

    while (sheet_map != terrain.current or sheet_row < cells_wide) {
        bake();
        tick();
    }
}

fn tapped(r: rl.Rectangle) bool {
    return touch.shown and rl.IsMouseButtonPressed(rl.MOUSE_BUTTON_LEFT) and rl.CheckCollisionPointRec(rl.GetMousePosition(), kit.hit(r));
}

fn turner(r: rl.Rectangle, s: f32, key: [:0]const u8, forward: bool) bool {
    const cx = r.x + r.width / 2;
    const cy = r.y + r.height / 2;
    const reach = 5 * s;
    const lean: f32 = if (forward) 1 else -1;
    const chip = if (key.len > 0) frame.keyWidth(key, s) else 0;
    const gap = 10 * s;
    const total = reach * 2 + if (chip > 0) chip + gap else 0;
    const mark = if (forward) cx + total / 2 - reach else cx - total / 2 + reach;

    frame.framed(r, 9 * s, 1.5 * s, theme.mix(kit.navy, kit.line, 0.95), theme.mix(kit.navy, kit.cream, 0.05));

    for ([_]f32{ -1, 1 }) |side| {
        rl.DrawLineEx(.{ .x = mark + reach * 0.5 * lean, .y = cy }, .{ .x = mark - reach * 0.5 * lean, .y = cy + side * reach }, 2.5 * s, kit.cream);
    }

    if (chip > 0) _ = frame.keyChip(if (forward) cx - total / 2 else cx + total / 2 - chip, cy, s, key, kit.line, 1);

    return tapped(r);
}

pub fn draw(g: *const Game, view: game_mod.View, font: rl.Font, pad: bool, alert: AirAlert) void {
    kit_rect = null;

    if (!playing(g)) return;

    bake();

    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const u = @min(h / 900, w / 1500);
    const cx = w / 2;
    const cy = h / 2;
    const s = battle.me();
    var buf: [64]u8 = undefined;

    if (binds.pressed(.keys, .map) or binds.pressed(.pad, .map)) opened = !opened;

    if (battle.aboard()) {
        const size = 340 * u;
        const v = theme.screenView();
        const f = &battle.state.flight;

        chart(g, .{ .x = if (v.touch) v.right - size else w - 22 * u - size, .y = if (v.touch) v.top else 22 * u, .width = size, .height = size }, u);

        if (battle.doorOpen()) {
            ask(font, u, cx, h - 150 * u, "JUMP", pad);
        } else if (f.time < f.open) {
            plate(font, u, cx, h - 146 * u, print(&buf, "DOOR OPENS IN {d}", .{@as(u32, @intFromFloat(@ceil(f.open - f.time)))}), kit.cream);
        }

        return;
    }

    if (battle.falling()) {
        altitude(g, font, u, if (touch.shown) w * 0.3 else 50 * u, cy);

        if (!s.fall.canopy and s.fall.time > 0.7) ask(font, u, cx, h - 150 * u, "OPEN PARACHUTE", pad);
    }

    if (opened) {
        const size = @min(h * 0.78, w * 0.6);

        chart(g, .{ .x = cx - size / 2, .y = cy - size / 2, .width = size, .height = size }, u);
    }

    if (g.dead > 0) return;

    if (!opened) markers(g, view, u, w, h);
    if (!opened) flightAlert(alert, view, font, u, w, h);

    guide(font, u, cx, h, pad);

    if (battle.falling()) return;

    if (battle.holding()) centred(theme.heavy, print(&buf, "{d}", .{@as(u32, @intFromFloat(@max(1, @ceil(battle.state.lead_in))))}), cx, h * 0.26, 110 * u, kit.yellow);

    const t = battle.state.toast;

    if (t.life > 0) centred(font, t.text, cx, cy + 62 * u, 17 * u, ui.fade(kit.cream, @min(1, t.life * 2)));
}

fn guide(font: rl.Font, u: f32, cx: f32, h: f32, pad: bool) void {
    const now: u8 = if (air.flying()) 1 else if (arms.sailing()) 2 else if (arms.riding()) 3 else if (driving.driving()) 4 else if (battle.falling()) 5 else 0;

    if (now != guide_for) {
        guide_for = now;
        guide_t = 0;
    }

    guide_t += @min(rl.GetFrameTime(), 0.1);

    if (touch.shown or opened or now > 3 or battle.holding() == false and battle.me().landed > guide_time and guide_t > guide_time) return;

    hud.battleKeys(font, u, cx, if (now == 0) h - 132 * u else h - 60 * u, pad);
}

fn winner(buf: []u8) [:0]const u8 {
    const best = battle.rivalScore();

    if (battle.teams) return print(buf, "Red team won with {d} kills", .{best});

    for (0..shared.battle.fighters) |i| {
        if (i != you and battle.state.roster.standing[i] and battle.score(i) == best) return print(buf, "{s} won with {d} kills", .{ @import("net.zig").slotName(i), best });
    }

    return "Time is up";
}

pub fn results(_: *const Game, pad: bool) matchboard.Choice {
    const s = frame.scale();
    const u = frame.unit();
    const keyed = theme.view().keyed() or pad;
    const place = battle.placing();
    const title = 34 * s;
    const button_h = frame.rowHeight();
    const tall = 18 * u;
    const gap = 2 * u;
    const top = frame.padY() + title + frame.headGap();
    const foot = frame.footGap() + button_h + frame.footPad(s, true);
    const r = frame.middle(96 * u, top + tall + foot);
    const left = r.x + 5 * u;
    const right = r.x + r.width - 5 * u;
    const title_cy = r.y + frame.padY() + title / 2;
    const won = place == 1;
    var text: [4][48]u8 = undefined;
    const note = if (!won) winner(&text[0]) else if (battle.score(you) >= battle.goal()) print(&text[0], "First to {d} kills", .{battle.goal()}) else "Time is up";
    const stats = [_][2][:0]const u8{
        .{ "PLACE", print(&text[1], "#{d}", .{place}) },
        .{ "KILLS", print(&text[2], "{d}", .{battle.score(you)}) },
        .{ "DEATHS", print(&text[3], "{d}", .{battle.state.deaths[you]}) },
    };
    const w = @floor((right - left - gap * (stats.len - 1)) / stats.len);

    frame.dim(0.9);
    frame.card(r, s, 1);

    const title_end = frame.title(left + u, title_cy, s, if (won) "YOU WIN" else "MATCH OVER", 1);
    const note_w = @min(frame.width(theme.bold, note, 19 * s), right - title_end);

    frame.text(theme.bold, note, right - note_w, title_cy, 19 * s, note_w + s, kit.cream);

    for (stats, 0..) |stat, i| {
        const box: rl.Rectangle = .{ .x = left + (w + gap) * @as(f32, @floatFromInt(i)), .y = r.y + top, .width = w, .height = tall };
        const lit = i == 0 and won;

        frame.framed(box, 9 * s, if (lit) 2.5 * s else 1.5 * s, if (lit) kit.yellow else theme.mix(kit.navy, kit.line, 0.95), theme.mix(kit.navy, if (lit) kit.yellow else kit.cream, if (lit) 0.1 else 0.045));
        frame.centred(theme.bold, stat[1], box.x + w / 2, box.y + tall * 0.42, 44 * s, w - 4 * u, kit.cream);
        frame.centred(theme.bold, stat[0], box.x + w / 2, box.y + tall * 0.78, 14 * s, w - 4 * u, kit.muted);
    }

    const labels = [_][:0]const u8{ "NEW MATCH", "MAIN MENU" };
    const marks = [_]theme.Icon{ .refresh, .home };
    const keys = if (pad) [_][:0]const u8{ "A", "B" } else [_][:0]const u8{ "Enter", "Esc" };
    const acts = [_]matchboard.Choice{ .again, .menu };
    const bw = frame.slimWidth(s, &.{ .{ .label = "NEW MATCH", .key = if (keyed) "Enter" else "" }, .{ .label = "MAIN MENU", .key = if (keyed) "Esc" else "" } });
    const buttons = frame.slimRow(2, r.x + r.width / 2, r.y + r.height - frame.footPad(s, true) - button_h, s, bw, button_h);
    var picked: matchboard.Choice = .none;

    for (labels, marks, keys, acts, 0..) |label, mark, key, act, i| {
        const touching = kit.hit(buttons[i]);
        const click = theme.press(theme.tag("battleover", i), touching);

        frame.slim(buttons[i], s, label, .{ .icon = mark, .key = if (keyed) key else "", .primary = i == 0, .hover = kit.hovering(touching) }, 1);

        if (click) picked = act;
    }

    if (rl.IsKeyPressed(rl.KEY_ENTER)) picked = .again;
    if (rl.IsKeyPressed(rl.KEY_ESCAPE) or rl.IsKeyPressed(rl.KEY_BACK)) picked = .menu;

    if (@import("pads.zig").find()) |id| {
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_DOWN)) picked = .again;
        if (rl.IsGamepadButtonPressed(id, rl.GAMEPAD_BUTTON_RIGHT_FACE_RIGHT)) picked = .menu;
    }

    return if (shared.net.results_s - net.timeLeft() > 0.8) picked else .none;
}
