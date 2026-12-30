const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const settings = @import("settings.zig");
const game_mod = @import("game.zig");
const driving = @import("driving.zig");
const air = @import("air.zig");
const battle = @import("battle.zig");
const battlehud = @import("battlehud.zig");
const isleplan = @import("isleplan.zig");
const arms = @import("arms.zig");

const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;
const terrain = shared.terrain;
const race = shared.race;

const cells = 256;
const reach: f32 = 45;
const far_reach: f32 = 900;
const memory: f32 = 2.5;
const arc = 6;

const Ping = struct { pos: Vec3 = .{}, at: f32 = -1000 };

const Sheet = struct {
    texture: rl.Texture2D = std.mem.zeroes(rl.Texture2D),
    map: ?terrain.Map = null,
    stamp: usize = 0,
};

var plan: Sheet = .{};
var outline: Sheet = .{};
var outline_origin: [2]f32 = .{ 0, 0 };
var outline_scale: f32 = 1;
var pings: [16]Ping = @splat(.{});

fn side(v: theme.View) f32 {
    return v.sp(176);
}

fn upload(sheet: *Sheet, pixels: []u8) void {
    if (sheet.texture.id == 0) {
        const image: rl.Image = .{ .data = pixels.ptr, .width = cells, .height = cells, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA };

        sheet.texture = rl.LoadTextureFromImage(image);
        rl.SetTextureFilter(sheet.texture, rl.TEXTURE_FILTER_BILINEAR);
        rl.SetTextureWrap(sheet.texture, rl.TEXTURE_WRAP_CLAMP);
    } else {
        rl.UpdateTexture(sheet.texture, pixels.ptr);
    }
}

fn blank() ?[]u8 {
    const pixels = std.heap.page_allocator.alloc(u8, cells * cells * 2) catch return null;
    var i: usize = 0;

    while (i < pixels.len) : (i += 2) {
        pixels[i] = 255;
        pixels[i + 1] = 0;
    }

    return pixels;
}

fn texel(value: f32) usize {
    return @intFromFloat(std.math.clamp(value, 1, cells - 2));
}

fn bakePlan() void {
    const pieces = shared.world.pieces;

    if (plan.map == terrain.current and plan.stamp == pieces.len) return;

    const pixels = blank() orelse return;
    defer std.heap.page_allocator.free(pixels);

    const half = terrain.half;
    const per = @as(f32, cells) / (half * 2);

    for (pieces) |piece| {
        const box = piece.shape.bounds();
        const ground = terrain.height((box.min.x + box.max.x) / 2, (box.min.z + box.max.z) / 2);

        if (box.min.y > ground + 1.4 or box.max.y < ground + 1.1) continue;

        if ((box.max.x - box.min.x) * (box.max.z - box.min.z) > half * half * 0.4) continue;

        if (box.max.x < -half or box.min.x > half or box.max.z < -half or box.min.z > half) continue;

        const x0 = texel((box.min.x + half) * per);
        const x1 = texel((box.max.x + half) * per);
        const z0 = texel((box.min.z + half) * per);
        const z1 = texel((box.max.z + half) * per);

        for (z0..z1 + 1) |z| {
            for (x0..x1 + 1) |x| pixels[(z * cells + x) * 2 + 1] = 255;
        }
    }

    upload(&plan, pixels);

    plan.map = terrain.current;
    plan.stamp = pieces.len;
    pings = @splat(.{});
}

fn stroke(pixels: []u8, a: [2]f32, b: [2]f32, radius: f32) void {
    const x0 = texel(@min(a[0], b[0]) - radius - 1);
    const x1 = texel(@max(a[0], b[0]) + radius + 1);
    const y0 = texel(@min(a[1], b[1]) - radius - 1);
    const y1 = texel(@max(a[1], b[1]) + radius + 1);
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    const long = dx * dx + dy * dy;

    for (y0..y1 + 1) |y| {
        for (x0..x1 + 1) |x| {
            const px = @as(f32, @floatFromInt(x)) + 0.5 - a[0];
            const py = @as(f32, @floatFromInt(y)) + 0.5 - a[1];
            const k = if (long > 1e-4) std.math.clamp((px * dx + py * dy) / long, 0, 1) else 0;
            const cover = std.math.clamp(radius + 0.5 - std.math.hypot(px - dx * k, py - dy * k), 0, 1);
            const alpha: u8 = @intFromFloat(cover * 255);
            const at = (y * cells + x) * 2 + 1;

            pixels[at] = @max(pixels[at], alpha);
        }
    }
}

fn onSheet(p: Vec3) [2]f32 {
    return .{ (p.x - outline_origin[0]) * outline_scale + cells / 2, (p.z - outline_origin[1]) * outline_scale + cells / 2 };
}

fn bakeOutline() void {
    const track = &race.route.track;

    if (track.count < 2) return;

    if (outline.map == terrain.current and outline.stamp == track.count) return;

    const pixels = blank() orelse return;
    defer std.heap.page_allocator.free(pixels);

    var low: [2]f32 = .{ std.math.inf(f32), std.math.inf(f32) };
    var high: [2]f32 = .{ -std.math.inf(f32), -std.math.inf(f32) };

    for (track.samples[0..track.count]) |s| {
        low = .{ @min(low[0], s.pos.x), @min(low[1], s.pos.z) };
        high = .{ @max(high[0], s.pos.x), @max(high[1], s.pos.z) };
    }

    outline_origin = .{ (low[0] + high[0]) / 2, (low[1] + high[1]) / 2 };
    outline_scale = (cells - 24) / @max(1, @max(high[0] - low[0], high[1] - low[1]));

    for (0..track.count) |i| stroke(pixels, onSheet(track.samples[i].pos), onSheet(track.at(i + 1).pos), 3.2);

    upload(&outline, pixels);

    outline.map = terrain.current;
    outline.stamp = track.count;
}

fn square(x: f32, y: f32, size: f32, color: rl.Color) void {
    rl.DrawRectangleRec(.{ .x = @round(x - size / 2), .y = @round(y - size / 2), .width = size, .height = size }, color);
}

fn rim(r: rl.Rectangle, k: f32) [4 * (arc + 1)][2]f32 {
    const centres = [_][2]f32{
        .{ r.x + k, r.y + k },
        .{ r.x + k, r.y + r.height - k },
        .{ r.x + r.width - k, r.y + r.height - k },
        .{ r.x + r.width - k, r.y + k },
    };
    const starts = [_]f32{ 270, 180, 90, 0 };
    var points: [4 * (arc + 1)][2]f32 = undefined;

    for (centres, starts, 0..) |centre, start, corner| {
        for (0..arc + 1) |step| {
            const angle = std.math.degreesToRadians(start - 90 * @as(f32, @floatFromInt(step)) / arc);

            points[corner * (arc + 1) + step] = .{ centre[0] + @cos(angle) * k, centre[1] + @sin(angle) * k };
        }
    }

    return points;
}

pub fn combat(g: *const Game, alert: battlehud.AirAlert) ?rl.Rectangle {
    if (!settings.minimap or g.match_phase == .results or (air.flying() and !arms.hosting()) or battle.aboard() or battle.watching()) return null;

    if (!isleplan.active()) bakePlan();

    const v = theme.screenView();
    const size = side(v);
    const w: f32 = @floatFromInt(rl.GetScreenWidth());
    const h: f32 = @floatFromInt(rl.GetScreenHeight());
    const margin = 22 * @min(h / 900, w / 1500);
    const r: rl.Rectangle = if (v.touch) .{ .x = @round(v.right - size), .y = @round(v.top), .width = size, .height = size } else .{ .x = @round(w - margin - size), .y = @round(margin), .width = size, .height = size };
    const plane = air.current();
    const at = if (plane) |a| a.center() else if (driving.current(g)) |car| car.pos else g.player.pos;
    const ahead = shared.math.flatDir(if (plane) |a| a.yaw else g.yaw);
    const right = ahead.cross(shared.math.up);
    const high = isleplan.active() and (air.flying() or arms.sailing() or battle.falling());
    const chart = if (battle.active()) battlehud.sheetWindow() else null;
    const air_chart = plane != null and battle.active();
    const scale: f32 = if (air_chart) 1200 else if (chart != null)
        (if (high) 650 else if (driving.driving() or arms.riding()) 230 else 110)
    else if (high) far_reach else reach;
    const metres = scale * 2 / size;
    const half = terrain.half;
    const cx = r.x + size / 2;
    const cy = r.y + size / 2;

    const corner = v.sp(12);

    kit.rounded(r, corner, kit.dusk, 0.84);

    const window = if (chart) |f| f else if (high) isleplan.whole() else if (isleplan.active()) isleplan.window(at) else null;
    const reach_x = if (window) |f| f.half else half;
    const middle: [2]f32 = if (window) |f| .{ f.x, f.z } else .{ 0, 0 };

    rlgl.rlSetTexture(if (window) |f| f.texture else plan.texture.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    const tint = if (window != null) rl.WHITE else kit.muted;
    rlgl.rlColor4ub(tint.r, tint.g, tint.b, if (chart != null) 225 else if (window != null) 82 else 137);

    const edges = rim(r, corner);

    for (edges, 0..) |from, i| {
        const to = edges[(i + 1) % edges.len];

        for ([_][2]f32{ .{ cx, cy }, from, to, to }) |point| {
            const world = at.add(right.scale((point[0] - cx) * metres)).add(ahead.scale((cy - point[1]) * metres));

            rlgl.rlTexCoord2f((world.x - middle[0] + reach_x) / (reach_x * 2), (world.z - middle[1] + reach_x) / (reach_x * 2));
            rlgl.rlVertex2f(point[0], point[1]);
        }
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);

    if (battle.active()) battlehud.mini(g, r, metres, at, ahead, right, alert);
    if (air_chart) theme.write(theme.bold, "1.2 KM", r.x + v.sp(10), r.y + v.sp(14), v.fs(13), kit.cream);

    const dot = v.sp(8);
    const edge = size / 2 - dot;

    for (g.bots.items, 0..) |b, i| {
        if (!b.alive()) {
            pings[i].at = -1000;

            continue;
        }

        if (b.shot > 0) pings[i] = .{ .pos = b.body.pos, .at = g.time };

        const age = g.time - pings[i].at;

        if (age < 0 or age > memory) continue;

        const away = pings[i].pos.sub(at);
        const x = away.dot(right) / metres;
        const y = -away.dot(ahead) / metres;
        const far = @max(1, @max(@abs(x), @abs(y)) / edge);

        square(cx + x / far, cy + y / far, if (far > 1) dot * 0.75 else dot, theme.fade(if (game_mod.friendly(i)) kit.ally else kit.red, @min(1, (memory - age) * 1.5)));
    }

    @import("pointshud.zig").onMap(g, cx, cy, size, at, right, ahead, metres);

    const tip = v.sp(12);

    rl.DrawTriangle(.{ .x = cx, .y = cy - tip }, .{ .x = cx - tip * 0.7, .y = cy + tip * 0.6 }, .{ .x = cx + tip * 0.7, .y = cy + tip * 0.6 }, if (window != null) kit.cream else kit.mint);
    return r;
}

pub fn raceSize() f32 {
    const v = theme.view();

    return if (v.touch) v.sp(136) else side(v);
}

pub fn racing(g: *const Game, right: f32, top: f32) void {
    if (!settings.minimap) return;

    bakeOutline();

    if (outline.texture.id == 0) return;

    const v = theme.view();
    const size = raceSize();
    const r: rl.Rectangle = .{ .x = @round(right - size), .y = @round(top), .width = size, .height = size };
    const k = size / cells;

    kit.rounded(r, v.sp(12), kit.dusk, 0.8);
    rl.DrawTexturePro(outline.texture, .{ .x = 0, .y = 0, .width = cells, .height = cells }, r, .{ .x = 0, .y = 0 }, 0, theme.fade(kit.cream, 0.72));

    const start = race.route.track.samples[0];
    const line = onSheet(start.pos);
    const across: rl.Vector2 = .{ .x = -start.tangent.z * v.sp(8), .y = start.tangent.x * v.sp(8) };
    const sx = r.x + line[0] * k;
    const sy = r.y + line[1] * k;

    rl.DrawLineEx(.{ .x = sx - across.x, .y = sy - across.y }, .{ .x = sx + across.x, .y = sy + across.y }, @max(2, v.sp(4)), kit.cream);

    for (g.vehicles[0..race.racer_count], 0..) |car, i| {
        if (i == race.player_slot) continue;

        const p = onSheet(car.pos);

        if (!car.alive() and car.pos.y < -50) continue;

        square(r.x + p[0] * k, r.y + p[1] * k, v.sp(8), if (!car.alive()) kit.faint else if (@import("raceonline.zig").human(i)) kit.cream else kit.red);
    }

    const me = onSheet(g.vehicles[race.player_slot].pos);

    square(r.x + me[0] * k, r.y + me[1] * k, v.sp(12), kit.dusk);
    square(r.x + me[0] * k, r.y + me[1] * k, v.sp(8), kit.mint);
}
