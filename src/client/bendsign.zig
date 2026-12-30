const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const theme = @import("theme.zig");
const kit = @import("kit.zig");
const mesh = @import("mesh.zig");
const startlights = @import("startlights.zig");
const hints = @import("hints.zig");
const game_mod = @import("game.zig");

const Game = game_mod.Game;
const Vec3 = shared.math.Vec3;
const Builder = mesh.Builder;
const Route = shared.maps.api.Route;
const bends = shared.bends;
const race = shared.race;
const vec = shared.math.vec;

const cell = 192;
const grades = std.enums.values(bends.Grade).len;
const stroke: f32 = 0.27;
const head_long: f32 = 0.62;
const head_half: f32 = 0.5;

var sheet: rl.Texture2D = std.mem.zeroes(rl.Texture2D);
var course: bends.Course = .{};
var course_route: ?*const Route = null;
var course_count: usize = 0;
var watch: bends.Watch = .{};
var shown: ?bends.Warning = null;
var alpha: f32 = 0;
var ink: rl.Color = kit.cream;
pub var bottom: f32 = 0;

const Path = struct { points: [20][2]f32 = undefined, count: usize = 0 };

fn trace(grade: bends.Grade) Path {
    const degrees: f32, const radius: f32, const stem: f32, const reach: f32 = switch (grade) {
        .gentle => .{ 38, 1.5, 0.5, 0.35 },
        .medium => .{ 72, 0.75, 0.6, 0.4 },
        .sharp => .{ 104, 0.16, 1.05, 0.6 },
        .hairpin => .{ 180, 0.52, 0.85, 0.35 },
    };
    const steps = 14;
    const turn = std.math.degreesToRadians(degrees);
    var p: Path = .{};

    p.points[0] = .{ 0, 0 };
    p.count = 1;

    for (0..steps + 1) |k| {
        const angle = turn * @as(f32, @floatFromInt(k)) / steps;

        p.points[p.count] = .{ radius * (1 - @cos(angle)), -stem - radius * @sin(angle) };
        p.count += 1;
    }

    const last = p.points[p.count - 1];

    p.points[p.count] = .{ last[0] + @sin(turn) * reach, last[1] - @cos(turn) * reach };
    p.count += 1;

    return p;
}

fn fromLine(x: f32, y: f32, a: [2]f32, b: [2]f32) f32 {
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    const k = std.math.clamp(((x - a[0]) * dx + (y - a[1]) * dy) / @max(dx * dx + dy * dy, 1e-6), 0, 1);

    return std.math.hypot(x - a[0] - dx * k, y - a[1] - dy * k);
}

fn fromHead(x: f32, y: f32, at: [2]f32, dir: [2]f32) f32 {
    const along = (x - at[0]) * dir[0] + (y - at[1]) * dir[1];
    const across = @abs((x - at[0]) * dir[1] - (y - at[1]) * dir[0]);
    const slope = std.math.hypot(head_long, head_half);

    return @max(-along, (across * head_long + along * head_half - head_half * head_long) / slope);
}

fn bake() void {
    const width = cell * grades;
    const pixels = std.heap.page_allocator.alloc(u8, width * cell * 2) catch return;
    defer std.heap.page_allocator.free(pixels);

    for (0..grades) |g| {
        const path = trace(@fromBackingInt(@as(u8, @intCast(g))));
        const end = path.points[path.count - 1];
        const before = path.points[path.count - 2];
        const long = std.math.hypot(end[0] - before[0], end[1] - before[1]);
        const dir: [2]f32 = .{ (end[0] - before[0]) / long, (end[1] - before[1]) / long };
        var low: [2]f32 = .{ 1e9, 1e9 };
        var high: [2]f32 = .{ -1e9, -1e9 };
        const half = stroke / 2;

        for (path.points[0..path.count]) |q| {
            low = .{ @min(low[0], q[0] - half), @min(low[1], q[1] - half) };
            high = .{ @max(high[0], q[0] + half), @max(high[1], q[1] + half) };
        }

        for ([_][2]f32{ .{ dir[0] * head_long, dir[1] * head_long }, .{ dir[1] * head_half, -dir[0] * head_half }, .{ -dir[1] * head_half, dir[0] * head_half } }) |q| {
            low = .{ @min(low[0], end[0] + q[0]), @min(low[1], end[1] + q[1]) };
            high = .{ @max(high[0], end[0] + q[0]), @max(high[1], end[1] + q[1]) };
        }

        const per = @max(high[0] - low[0], high[1] - low[1]) / (cell - 8.0);
        const middle: [2]f32 = .{ (low[0] + high[0]) / 2, (low[1] + high[1]) / 2 };

        for (0..cell) |row| {
            for (0..cell) |column| {
                const x = middle[0] + (@as(f32, @floatFromInt(column)) + 0.5 - cell / 2) * per;
                const y = middle[1] + (@as(f32, @floatFromInt(row)) + 0.5 - cell / 2) * per;
                var away = fromHead(x, y, end, dir);

                for (path.points[0 .. path.count - 1], path.points[1..path.count]) |a, b| away = @min(away, fromLine(x, y, a, b) - half);

                if (y > half * 0.2) away = @max(away, y);

                const at = (row * width + g * cell + column) * 2;

                pixels[at] = 255;
                pixels[at + 1] = @intFromFloat(std.math.clamp(0.5 - away / per, 0, 1) * 255);
            }
        }
    }

    sheet = rl.LoadTextureFromImage(.{ .data = pixels.ptr, .width = width, .height = cell, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_GRAY_ALPHA });
    rl.GenTextureMipmaps(&sheet);
    rl.SetTextureFilter(sheet, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(sheet, rl.TEXTURE_WRAP_CLAMP);
}

fn arrow(bend: bends.Bend, cx: f32, cy: f32, size: f32, color: rl.Color) void {
    const x: f32 = @floatFromInt(@as(usize, @backingInt(bend.grade)) * cell);
    const width: f32 = if (bend.right()) cell else -cell;

    rl.DrawTexturePro(sheet, .{ .x = x, .y = 0, .width = width, .height = cell }, .{ .x = cx - size / 2, .y = cy - size / 2, .width = size, .height = size }, .{ .x = 0, .y = 0 }, 0, color);
}

fn prepare() void {
    const route = race.route.current();

    if (course_route == route and course_count == route.samples.len) return;

    course = bends.Course.scan(route);
    course_route = route;
    course_count = route.samples.len;
    watch = .{};
    shown = null;
    alpha = 0;
}

fn look(g: *const Game) ?bends.Warning {
    const racer = g.race.racers[race.player_slot];
    const car = g.vehicles[race.player_slot];

    if (g.race.phase != .running or startlights.active(&g.race) or racer.finish_place > 0 or racer.wrong_way or !car.alive() or car.rush.wrecked()) {
        watch = .{};

        return null;
    }

    return watch.update(&course, .{ .kind = car.kind, .distance = racer.route_distance, .speed = car.speed, .tier = car.rush.tier });
}

pub fn draw(g: *const Game, top: f32) void {
    if (sheet.id == 0) bake();

    prepare();

    bottom = top;

    const dt = @min(rl.GetFrameTime(), 0.1);
    const now = look(g);

    if (now) |w| shown = w;

    alpha = std.math.clamp(alpha + dt * (if (now != null) @as(f32, 9) else -5), 0, 1);

    const w = shown orelse return;

    if (alpha <= 0) {
        shown = null;

        return;
    }

    const v = theme.view();
    const want = switch (w.pace) {
        .fine => kit.cream,
        .fast => kit.yellow,
        .brake => kit.red,
    };

    ink = if (alpha < 0.2) want else theme.mix(ink, want, @min(1, dt * 14));

    const pad = v.sp(12);
    const side = v.sp(80);
    const bar = @max(3, v.sp(6));
    const width = side + pad * 2;
    const height = side + pad * 3 + bar;
    const hint = hints.overhead();
    const x = @round(if (hint) |r| r.x else v.cx() - width / 2);
    const y = @round(v.sp(12) + if (hint) |r| r.y + r.height else top);
    const plate: rl.Rectangle = .{ .x = x, .y = y, .width = width, .height = height };
    const track: rl.Rectangle = .{ .x = x + pad, .y = y + pad * 2 + side, .width = side, .height = bar };
    const left = side * (1 - w.near);

    if (hint == null) bottom = top + (height + v.sp(12)) * alpha;

    theme.round(plate, v.sp(12), theme.fade(kit.navy, 0.74 * alpha));
    arrow(w.bend, x + width / 2, y + pad + side / 2, @round(side * (0.84 + 0.16 * w.near)), theme.fade(ink, alpha));
    rl.DrawRectangleRec(track, theme.fade(kit.cream, 0.16 * alpha));
    rl.DrawRectangleRec(.{ .x = track.x + (side - left) / 2, .y = track.y, .width = left, .height = bar }, theme.fade(ink, alpha));

    const next = w.next orelse return;
    const small = v.sp(44);
    const second: rl.Rectangle = .{ .x = x + width + v.sp(8), .y = y, .width = small + pad * 2, .height = small + pad * 2 };

    theme.round(second, v.sp(12), theme.fade(kit.navy, 0.74 * alpha));
    arrow(next, second.x + second.width / 2, second.y + second.height / 2, small, theme.fade(kit.muted, alpha));
}

const board_gap: f32 = 2.64;
const board_half: f32 = 0.9;
const board_low: f32 = 0.95;
const board_high: f32 = 2.1;
const boards_each = 3;
const aim_back = 22;

fn signed(bend: bends.Bend) bool {
    return bend.posted() and @backingInt(bend.grade) >= @backingInt(bends.Grade.sharp);
}

pub fn posted(c: *const bends.Course, i: usize, side: f32) bool {
    for (c.list()) |bend| {
        if (!signed(bend) or bend.right() != (side > 0)) continue;

        const first: usize = @intFromFloat(@round(bend.entry / c.spacing));
        const span: usize = @intFromFloat((bend.to - bend.from) / c.spacing);
        const total: usize = @intFromFloat(@round(c.length / c.spacing));
        const into = (i + total - first) % total;

        if (into < span) return true;
    }

    return false;
}

fn byLamp(i: usize) bool {
    if (shared.terrain.current != .desert_race) return false;

    for (shared.maps.desert_roadside.lamps) |run| {
        if (i + 1 < run.first or i > run.last + 1) continue;

        const past = (i + 1 - run.first) % run.every;

        if (past <= 2) return true;
    }

    return false;
}

pub fn boards(b: *Builder, c: *const bends.Course, route: *const Route, x0: f32, z0: f32, x1: f32, z1: f32) void {
    const n = route.samples.len;

    for (c.list()) |bend| {
        if (!signed(bend)) continue;

        const first: usize = @intFromFloat(@round(bend.entry / c.spacing));
        const span: usize = @intFromFloat((bend.to - bend.from) / c.spacing);

        for (0..boards_each) |k| {
            var i = (first + span * (k + 1) / (boards_each + 2)) % n;

            if (byLamp(i)) i = (i + 2) % n;

            const s = route.samples[i];

            if (s.x < x0 or s.x >= x1 or s.z < z0 or s.z >= z1) continue;

            board(b, route, i, bend.right());
        }
    }
}

fn beside(route: *const Route, i: usize, offset: f32) Vec3 {
    const n = route.samples.len;
    const a = route.samples[(i + n - 1) % n];
    const c = route.samples[(i + 1) % n];
    const s = route.samples[i];
    const right = vec(c.z - a.z, 0, a.x - c.x).normalize();

    return vec(s.x + right.x * offset, 0, s.z + right.z * offset);
}

fn point(centre: Vec3, along: Vec3, x: f32, y: f32) Vec3 {
    return vec(centre.x + along.x * x, y, centre.z + along.z * x);
}

fn panel(b: *Builder, corners: [4]Vec3, light: Vec3, front: Vec3) void {
    b.tri(corners[0], corners[1], corners[2], light, light, light, front);
    b.tri(corners[0], corners[2], corners[3], light, light, light, front);
}

fn board(b: *Builder, route: *const Route, i: usize, right: bool) void {
    const t = shared.terrain;
    const n = route.samples.len;
    const s = route.samples[i];
    const from = route.samples[(i + n - aim_back) % n];
    const side: f32 = if (right) 1 else -1;
    const out = side * @min(s.left, s.right);
    const at = beside(route, i, out + side * board_gap);
    const verge = beside(route, i, out + side);
    const ground = t.height(at.x, at.z);
    const base = @max(ground, t.height(verge.x, verge.z));
    const front = vec(from.x - at.x, 0, from.z - at.z).normalize();
    const across = vec(front.z, 0, -front.x);
    const low = base + board_low;
    const high = base + board_high;
    const mid = (low + high) / 2;
    const post = at.sub(front.scale(0.05));
    const ridge = point(post.add(front.scale(0.04)), across, 0, ground - 0.2);

    b.style = .{ .color = .{ 98, 96, 80 }, .layer = 3 };

    for ([_]f32{ -1, 1 }) |edge| {
        const foot = point(post, across, edge * 0.08, ground - 0.2);
        const lift = vec(0, low + 0.2 - ground + 0.2, 0);

        b.quad(ridge, foot, foot.add(lift), ridge.add(lift), front.add(across.scale(edge)));
    }

    const dusk = shared.maps.forest_race.dusk;
    const tilt: f32 = if (dusk) 0.3 else if (shared.maps.forest_race.night) 0.2 else 0.45;
    const light = front.scale(tilt).add(vec(0, 1, 0)).normalize();

    b.style = .{ .color = if (assets.mobile) .{ 26, 28, 32 } else .{ 15, 16, 18 }, .layer = if (assets.mobile) 15 else 11 };
    panel(b, .{ point(at, across, -board_half, low), point(at, across, board_half, low), point(at, across, board_half, high), point(at, across, -board_half, high) }, light, front);
    b.style = .{ .color = .{ 92, 94, 92 }, .layer = 15 };
    b.quad(point(at, across, board_half, low), point(at, across, -board_half, low), point(at, across, -board_half, high), point(at, across, board_half, high), front.neg());

    const face = at.add(front.scale(0.05));
    const tip = side * 0.6;
    const tail = -side * 0.08;
    const wide = side * 0.5;
    const upper = high - 0.16;
    const lower = low + 0.16;

    b.style = .{ .color = if (dusk) .{ 150, 146, 136 } else .{ 226, 222, 208 }, .layer = 15 };

    for ([_]f32{ upper, lower }) |end| {
        panel(b, .{ point(face, across, tip, mid), point(face, across, tail, end), point(face, across, tail - wide, end), point(face, across, tip - wide, mid) }, light, front);
    }
}
