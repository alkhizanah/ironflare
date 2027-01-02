const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const bigground = @import("bigground.zig");
const lava = @import("lava.zig");

const Vec3 = shared.math.Vec3;

pub const cells = 256;
pub const span: f32 = 384;
const per: f32 = cells / span;
const drift: f32 = 60;
const fresh_a_frame = 1024;

pub const Window = struct { texture: c_uint, x: f32, z: f32, half: f32 = span / 2 };

var pixels: [cells * cells * 2]u8 = undefined;
var texture: rl.Texture2D = std.mem.zeroes(rl.Texture2D);
var shown: ?[2]f32 = null;
var next: [2]f32 = .{ 0, 0 };
var row: usize = cells;
var kept: [4]usize = @splat(0);
var whole_map: rl.Texture2D = std.mem.zeroes(rl.Texture2D);
var whole_ready = false;

pub fn active() bool {
    return bigground.active();
}

pub fn reset() void {
    shown = null;
    row = cells;
    whole_ready = false;
}

pub fn whole() ?Window {
    const tones = bigground.chartPixels();
    const n = bigground.chart_n;

    if (tones.len != n * n) return null;

    if (!whole_ready) {
        const out = std.heap.page_allocator.alloc(u8, n * n * 2) catch return null;

        defer std.heap.page_allocator.free(out);

        for (tones, 0..) |t, i| out[i * 2 ..][0..2].* = .{ 255, t };

        if (whole_map.id == 0) {
            whole_map = rl.LoadTextureFromImage(.{ .data = out.ptr, .width = n, .height = n, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA });
            rl.SetTextureFilter(whole_map, rl.TEXTURE_FILTER_BILINEAR);
            rl.SetTextureWrap(whole_map, rl.TEXTURE_WRAP_CLAMP);
        } else rl.UpdateTexture(whole_map, out.ptr);

        whole_ready = true;
    }

    return .{ .texture = whole_map.id, .x = 0, .z = 0, .half = bigground.map().paint_half };
}

pub fn outline(x: f32, z: f32, pace: f32) u8 {
    const island = bigground.map();
    const plan = island.look.plan;

    if (island.height(x, z) < island.sea_level) return 0;

    for ([_][2]f32{ .{ pace, 0 }, .{ -pace, 0 }, .{ 0, pace }, .{ 0, -pace } }) |d| {
        if (island.height(x + d[0], z + d[1]) < island.sea_level) return plan.wall;
    }

    if (island.roadGap(x, z) < pace * 0.6) return plan.road;

    if (island.runway) |run| {
        const dx = x - run.x;
        const dz = z - run.z;

        if (@abs(dx * @sin(run.yaw) + dz * @cos(run.yaw)) < run.length / 2 and @abs(dx * @cos(run.yaw) - dz * @sin(run.yaw)) < run.width / 2) return plan.road;
    }

    if (island.paved(x, z) > 0.5) return plan.yard;

    return if (island.wooded(x, z) > 0.4) plan.wood else plan.land;
}

pub fn buildings() []const shared.maps.battle_parts.Room {
    return if (active()) shared.maps.battle_parts.rooms.items else &.{};
}

pub fn earth(x: f32, z: f32) ?[3]f32 {
    if (!active()) return null;

    const island = bigground.map();

    if (lava.under(x, z)) return .{ 236, 98, 34 };
    if (island.roadGap(x, z) < 7) return .{ 158, 152, 140 };

    if (island.runway) |run| {
        const dx = x - run.x;
        const dz = z - run.z;

        if (@abs(dx * @sin(run.yaw) + dz * @cos(run.yaw)) < run.length / 2 and @abs(dx * @cos(run.yaw) - dz * @sin(run.yaw)) < run.width / 2) return .{ 164, 160, 152 };
    }

    if (island.paved(x, z) > 0.5) return .{ 132, 128, 118 };

    const wood = std.math.clamp(island.wooded(x, z), 0, 1);

    if (island.look.snowfield) {
        const soil: @Vector(3, f32) = @floatFromInt(@as(@Vector(3, u8), island.ground(x, z)));
        const shade: @Vector(3, f32) = @splat(0.93 - 0.5 * wood);

        return soil * shade;
    }

    return .{ 122 - 66 * wood, 118 - 38 * wood, 84 - 34 * wood };
}

pub fn window(at: Vec3) ?Window {
    if (row < cells) step(fresh_a_frame) else if (shown == null or @max(@abs(at.x - shown.?[0]), @abs(at.z - shown.?[1])) > drift) {
        next = .{ @round(at.x * per) / per, @round(at.z * per) / per };
        row = 0;
        slide();
        step(if (shown == null) cells * cells else fresh_a_frame);
    }

    const c = shown orelse return null;

    return .{ .texture = texture.id, .x = c[0], .z = c[1] };
}

fn slide() void {
    kept = @splat(0);

    const from = shown orelse return;
    const dx: i32 = @intFromFloat(@round((next[0] - from[0]) * per));
    const dz: i32 = @intFromFloat(@round((next[1] - from[1]) * per));

    if (@abs(dx) >= cells or @abs(dz) >= cells) return;

    const wide: usize = cells - @abs(dx);
    const tall: usize = cells - @abs(dz);
    const x0: usize = @intCast(@max(0, -dx));
    const z0: usize = @intCast(@max(0, -dz));
    const from_x: usize = @intCast(@max(0, dx));
    const from_z: usize = @intCast(@max(0, dz));

    for (0..tall) |k| {
        const line = if (dz > 0) k else tall - 1 - k;
        const into = pixels[((z0 + line) * cells + x0) * 2 ..][0 .. wide * 2];
        const out = pixels[((from_z + line) * cells + from_x) * 2 ..][0 .. wide * 2];

        @memmove(into, out);
    }

    kept = .{ x0, x0 + wide, z0, z0 + tall };
}

fn step(budget: usize) void {
    const west = next[0] - span / 2;
    const north = next[1] - span / 2;
    var fresh: usize = 0;
    var to = row;

    while (to < cells and fresh < budget) : (to += 1) {
        const z = north + (@as(f32, @floatFromInt(to)) + 0.5) / per;
        const known = to >= kept[2] and to < kept[3];
        var i: usize = 0;

        while (i < cells) : (i += 1) {
            if (known and i == kept[0]) {
                i = kept[1];

                if (i == cells) break;
            }

            const x = west + (@as(f32, @floatFromInt(i)) + 0.5) / per;

            pixels[(to * cells + i) * 2] = 255;
            pixels[(to * cells + i) * 2 + 1] = tone(x, z);
            fresh += 1;
        }
    }

    walls(west, north, row, to);
    row = to;

    if (row < cells) return;

    if (texture.id == 0) {
        texture = rl.LoadTextureFromImage(.{ .data = &pixels, .width = cells, .height = cells, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA });
        rl.SetTextureFilter(texture, rl.TEXTURE_FILTER_BILINEAR);
        rl.SetTextureWrap(texture, rl.TEXTURE_WRAP_CLAMP);
    } else rl.UpdateTexture(texture, &pixels);

    shown = next;
}

fn tone(x: f32, z: f32) u8 {
    const island = bigground.map();
    const plan = island.look.plan;
    const h = island.height(x, z);

    if (h < island.sea_level) return 0;
    if (h < island.sea_level + 0.5) return plan.bank;
    if (island.roadGap(x, z) < 4) return plan.road;

    if (island.runway) |run| {
        const dx = x - run.x;
        const dz = z - run.z;
        const along = @abs(dx * @sin(run.yaw) + dz * @cos(run.yaw));
        const side = @abs(dx * @cos(run.yaw) - dz * @sin(run.yaw));

        if (along < run.length / 2 and side < run.width / 2) return plan.road;
    }

    if (island.paved(x, z) > 0.5) return plan.yard;

    const level = @floor(h / plan.contour);
    const step_x = @floor(island.height(x + 1 / per, z) / plan.contour);
    const step_z = @floor(island.height(x, z + 1 / per) / plan.contour);

    if (level != step_x or level != step_z) return plan.line;

    return if (island.wooded(x, z) > 0.4) plan.wood else plan.land;
}

fn walls(west: f32, north: f32, from: usize, to: usize) void {
    const island = bigground.map();
    const top = north + @as(f32, @floatFromInt(from)) / per;
    const bottom = north + @as(f32, @floatFromInt(to)) / per;
    var near = shared.grid.rect(shared.world.pieces, .{ .min_x = west, .min_z = top, .max_x = west + span, .max_z = bottom });

    while (near.next()) |p| {
        const box = p.shape.bounds();

        if (box.max.x < west or box.min.x > west + span or box.max.z < top or box.min.z > bottom) continue;

        if (@max(box.max.x - box.min.x, box.max.z - box.min.z) < 4.4) continue;

        const ground = island.height((box.min.x + box.max.x) / 2, (box.min.z + box.max.z) / 2);

        if (box.min.y > ground + 2.2 or box.max.y < ground + 1.1) continue;

        block(.{ box.min.x - west, box.max.x - west, box.min.z - north, box.max.z - north }, from, to);
    }

    for (buildings()) |r| {
        if (r.max.x < west or r.min.x > west + span or r.max.z < top or r.min.z > bottom) continue;

        block(.{ r.min.x - west - 0.4, r.max.x - west + 0.4, r.min.z - north - 0.4, r.max.z - north + 0.4 }, from, to);
    }
}

fn block(at: [4]f32, from: usize, to: usize) void {
    const wall = bigground.map().look.plan.wall;
    const low: f32 = @floatFromInt(from);

    if (at[3] * per < low or at[2] * per >= @as(f32, @floatFromInt(to))) return;

    const x0 = column(at[0] * per, 0, cells - 1);
    const x1 = column(at[1] * per, 0, cells - 1);
    const z0 = column(at[2] * per, from, to - 1);
    const z1 = column(at[3] * per, from, to - 1);

    for (z0..z1 + 1) |j| {
        for (x0..x1 + 1) |i| pixels[(j * cells + i) * 2 + 1] = wall;
    }
}

fn column(v: f32, low: usize, high: usize) usize {
    return @intFromFloat(std.math.clamp(v, @as(f32, @floatFromInt(low)), @as(f32, @floatFromInt(high))));
}
