const std = @import("std");
const shared = @import("shared");
const gl = @import("skygl.zig");
const clouds = @import("clouds.zig");
const land = @import("airland.zig");
const files = @import("airfiles.zig");

const Vec3 = shared.math.Vec3;
const map = shared.maps.airspace;
const mass = shared.maps.airspace_clouds;
const View = clouds.View;
const Air = clouds.Air;
const smooth = shared.terrain.smooth;

const kinds = [_][]const u8{ "bush", "oak", "pines" };
const sizes = [kinds.len][2]f32{ .{ 3.6, 6.2 }, .{ 1.2, 1.7 }, .{ 0.9, 1.5 } };
const widths = [kinds.len]f32{ 1, 1.35, 1.2 };
const crowns = [kinds.len][2]f32{ .{ 0.8, 1.3 }, .{ 2.4, 6.2 }, .{ 1.8, 8.4 } };
const tile: f32 = 48;
const across = 6;
const ring = 16;
const reach: f32 = if (gl.mobile) 200 else 350;
const fill_most = 32;
const top_y: f32 = 900;
const most = 1100;

const vs =
    \\layout(location = 0) in highp vec3 spot;
    \\layout(location = 1) in vec4 normal;
    \\layout(location = 2) in highp vec2 uv;
    \\layout(location = 3) in vec4 paint;
    \\layout(location = 4) in highp vec4 place;
    \\layout(location = 5) in vec4 extra;
    \\uniform highp mat4 project;
    \\uniform highp vec4 lens[4];
    \\out highp vec2 at;
    \\out vec3 tint;
    \\out vec4 mist;
    \\void main() {
    \\    vec2 turn = extra.xy * 2.0 - 1.0;
    \\    highp vec3 p = spot * vec3(lens[1].y, 1.0, lens[1].y) * place.w;
    \\    highp vec3 away = place.xyz + vec3(p.x * turn.x - p.z * turn.y, p.y, p.x * turn.y + p.z * turn.x);
    \\    vec3 n = vec3(normal.x * turn.x - normal.z * turn.y, normal.y, normal.x * turn.y + normal.z * turn.x);
    \\    highp float dist = length(away);
    \\    float sun = clamp(dot(n, air[0].xyz) * 0.25 + 0.75, 0.0, 1.0) * extra.w;
    \\    tint = paint.rgb * (0.8 + 0.4 * extra.z) * (air[5].rgb * (0.52 + 0.16 * n.y) + air[4].rgb * 1.55 * sun);
    \\    mist = vec4(air[3].rgb, 1.0 - exp2(-dist * lens[1].x));
    \\    at = uv;
    \\    gl_Position = project * vec4(away, 1.0);
    \\}
    \\
;

const fs =
    \\in highp vec2 at;
    \\in vec3 tint;
    \\in vec4 mist;
    \\layout(location = 0) out vec4 color;
    \\uniform sampler2D leaf;
    \\void main() {
    \\    vec4 g = texture(leaf, at);
    \\    if (g.a < 0.45) discard;
    \\    color = vec4(min(mix(g.rgb * tint, mist.rgb, mist.w), vec3(1.0)), 1.0);
    \\}
    \\
;

const Vertex = extern struct { spot: [3]f32, uv: [2]f32, normal: [4]i8, paint: [4]u8 };
const Instance = extern struct { place: [4]f32, extra: [4]u8 };
const Tree = struct { x: f32, y: f32, z: f32, size: f32, extra: [4]u8, kind: u8 };
const Tile = struct { x: i32 = 1 << 30, z: i32 = 1 << 30, n: u8 = 0, mid: f32 = 0, trees: [across * across]Tree = undefined };
const Mesh = struct { list: gl.Id = 0, data: [2]gl.Id = @splat(0), count: c_int = 0 };
const Offset = struct { x: i8, z: i8 };

var program: gl.Id = 0;
var at: struct { air: c_int = -1, lens: c_int = -1, project: c_int = -1 } = .{};
var meshes: [kinds.len]Mesh = @splat(.{});
var skins: [kinds.len]gl.Id = @splat(0);
var streams: [3]gl.Id = @splat(0);
var turn_of: usize = 0;
var tiles: [ring * ring]Tile = @splat(.{});
var light: Air = undefined;
var ready = false;
pub var drawn: usize = 0;

const order = blk: {
    @setEvalBranchQuota(400000);

    var list: [ring * ring]Offset = undefined;
    var n: usize = 0;

    for (0..ring) |j| {
        for (0..ring) |i| {
            list[n] = .{ .x = @as(i8, @intCast(i)) - ring / 2, .z = @as(i8, @intCast(j)) - ring / 2 };
            n += 1;
        }
    }

    const far = struct {
        fn less(_: void, a: Offset, b: Offset) bool {
            const p = @as(i32, a.x) * a.x + @as(i32, a.z) * a.z;
            const q = @as(i32, b.x) * b.x + @as(i32, b.z) * b.z;

            return p < q;
        }
    };

    std.sort.insertion(Offset, &list, {}, far.less);

    break :blk list;
};

fn dice(x: i32, z: i32, salt: u32) f32 {
    var h = @as(u32, @bitCast(x)) *% 374761393 +% @as(u32, @bitCast(z)) *% 668265263 +% salt *% 2246822519;

    h = (h ^ (h >> 13)) *% 1274126177;
    h ^= h >> 16;

    return @as(f32, @floatFromInt(h & 0xffff)) / 65535.0;
}

fn byte(v: f32) u8 {
    return @intFromFloat(std.math.clamp(v, 0, 1) * 255);
}

fn plant(t: *Tile, tx: i32, tz: i32) void {
    const step = tile / across;

    t.* = .{ .x = tx, .z = tz };

    var sum: f32 = 0;

    for (0..across) |j| {
        for (0..across) |i| {
            const cx = tx * across + @as(i32, @intCast(i));
            const cz = tz * across + @as(i32, @intCast(j));
            const x = (@as(f32, @floatFromInt(cx)) + 0.1 + 0.8 * dice(cx, cz, 1)) * step;
            const z = (@as(f32, @floatFromInt(cz)) + 0.1 + 0.8 * dice(cx, cz, 2)) * step;
            const spot = land.standing(x, z) orelse continue;
            const luck = dice(cx, cz, 3);

            if (spot.y < 5 or spot.y > top_y or spot.slope > 1.1) continue;

            if (luck > spot.wood * 1.5 - 0.4) {
                if (luck > 0.03 or spot.y < 9 or spot.slope > 0.5) continue;

                var bare: f32 = 0;

                for (map.pads) |p| bare = @max(bare, map.padMask(p, x, z));

                if (bare > 0.02) continue;
            }

            const high = smooth(120, 520, spot.y + (dice(cx, cz, 4) - 0.5) * 300);
            const kind: usize = if (dice(cx, cz, 5) < 0.12 + 0.8 * high) 2 else if (dice(cx, cz, 6) < 0.8) 0 else 1;
            const big = dice(cx, cz, 7);
            const angle = dice(cx, cz, 8) * std.math.tau;

            t.trees[t.n] = .{
                .x = x,
                .y = spot.y - 0.25 - spot.slope * 0.5,
                .z = z,
                .size = std.math.lerp(sizes[kind][0], sizes[kind][1], big * big),
                .kind = @intCast(kind),
                .extra = .{ byte(@cos(angle) * 0.5 + 0.5), byte(@sin(angle) * 0.5 + 0.5), byte(dice(cx, cz, 9)), byte(land.shadeOver(&light, x, spot.y, z) * spot.sun) },
            };
            t.n += 1;
            sum += spot.y;
        }
    }

    t.mid = if (t.n > 0) sum / @as(f32, @floatFromInt(t.n)) else 0;
}

pub fn touches(p: Vec3) bool {
    if (!ready) return false;

    const tx: i32 = @intFromFloat(@floor(p.x / tile));
    const tz: i32 = @intFromFloat(@floor(p.z / tile));
    const t = &tiles[@as(usize, @intCast(tz & (ring - 1))) * ring + @as(usize, @intCast(tx & (ring - 1)))];

    if (t.x != tx or t.z != tz) return false;

    for (t.trees[0..t.n]) |tree| {
        if (p.y > tree.y + crowns[tree.kind][1] * tree.size) continue;

        const dx = p.x - tree.x;
        const dz = p.z - tree.z;
        const r = crowns[tree.kind][0] * tree.size + 1.5;

        if (dx * dx + dz * dz < r * r) return true;
    }

    return false;
}

fn upload(p: files.Part) Mesh {
    var list: [64]Vertex = undefined;
    const n = @min(p.spots.len, list.len);

    if (p.spots.len > list.len) return .{};

    for (list[0..n], p.spots, p.normals, p.uvs, p.paints) |*v, spot, normal, uv, shade| {
        v.* = .{ .spot = spot, .uv = uv, .normal = undefined, .paint = shade };

        for (v.normal[0..3], normal) |*o, q| o.* = @intFromFloat(std.math.clamp(q, -1, 1) * 127);

        v.normal[3] = 0;
    }

    var m = Mesh{ .count = @intCast(p.list.len) };

    m.list = gl.genArray();
    gl.array(m.list);
    m.data[0] = gl.buffer(gl.vertices, std.mem.sliceAsBytes(list[0..n]));
    gl.attribute(0, 3, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "spot"));
    gl.attribute(1, 4, 0x1400, true, @sizeOf(Vertex), @offsetOf(Vertex, "normal"));
    gl.attribute(2, 2, 0x1406, false, @sizeOf(Vertex), @offsetOf(Vertex, "uv"));
    gl.attribute(3, 4, gl.byte, true, @sizeOf(Vertex), @offsetOf(Vertex, "paint"));
    m.data[1] = gl.buffer(gl.indices, std.mem.sliceAsBytes(p.list));
    gl.divisor(4, 1);
    gl.divisor(5, 1);
    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bindBuffer(gl.indices, 0);

    return m;
}

fn build() bool {
    var name: [96]u8 = undefined;

    for (kinds, &meshes, &skins) |kind, *m, *skin| {
        const stem = std.fmt.bufPrint(&name, "props/forest/{s}.impostor", .{kind}) catch return false;
        var file: [96]u8 = undefined;
        const model = files.model(std.fmt.bufPrint(&file, "{s}.glb", .{stem}) catch return false) orelse return false;

        defer model.free();

        if (model.count == 0) return false;

        m.* = upload(model.parts[0]);
        gl.rest();
        files.skins(stem, skin[0..1]);
        gl.rest();

        if (m.count == 0 or skin.* == 0) return false;
    }

    return true;
}

pub fn load(air: *const Air) void {
    drop();
    light = air.*;

    if (!build()) return drop();

    program = gl.program(&.{ clouds.sky_lib, vs }, &.{fs});

    if (program == 0) return drop();

    at = .{ .air = gl.locate(program, "air"), .lens = gl.locate(program, "lens"), .project = gl.locate(program, "project") };
    gl.use(program);
    gl.set1i(gl.locate(program, "leaf"), 0);
    gl.use(0);

    for (&streams) |*s| s.* = gl.buffer(gl.vertices, &.{});

    gl.bindBuffer(gl.vertices, 0);

    for (&tiles) |*t| t.* = .{};

    ready = true;
}

pub fn drop() void {
    ready = false;

    for (&meshes) |*m| {
        gl.dropArray(&m.list);

        for (&m.data) |*d| gl.dropBuffer(d);

        m.count = 0;
    }

    for (&skins) |*s| gl.dropTexture(s);

    for (&streams) |*s| gl.dropBuffer(s);

    gl.dropProgram(&program);
}

const Bucket = struct { list: [most]Instance = undefined, n: usize = 0 };

var buckets: [kinds.len]Bucket = undefined;

fn gather(view: View) usize {
    const eye = view.eye;
    const ex: i32 = @intFromFloat(@floor(eye.x / tile));
    const ez: i32 = @intFromFloat(@floor(eye.z / tile));
    const side = tile * 0.75 + 10;
    const wide = side * @sqrt(1 + view.wide * view.wide);
    const tall = side * @sqrt(1 + view.tall * view.tall);
    var fresh: usize = 0;
    var total: usize = 0;

    for (&buckets) |*b| b.n = 0;

    for (order) |o| {
        const tx = ex + o.x;
        const tz = ez + o.z;
        const t = &tiles[@as(usize, @intCast(tz & (ring - 1))) * ring + @as(usize, @intCast(tx & (ring - 1)))];

        if (t.x != tx or t.z != tz) {
            if (fresh == fill_most) continue;

            fresh += 1;
            plant(t, tx, tz);
        }

        if (t.n == 0) continue;

        const mid = Vec3{ .x = (@as(f32, @floatFromInt(tx)) + 0.5) * tile - eye.x, .y = t.mid + 5 - eye.y, .z = (@as(f32, @floatFromInt(tz)) + 0.5) * tile - eye.z };
        const ahead = mid.dot(view.forward);

        if (ahead < -side or mid.length() > reach + side) continue;
        if (@abs(mid.dot(view.right)) > ahead * view.wide + wide) continue;
        if (@abs(mid.dot(view.up)) > ahead * view.tall + tall) continue;

        for (t.trees[0..t.n]) |tree| {
            const away = Vec3{ .x = tree.x - eye.x, .y = tree.y - eye.y, .z = tree.z - eye.z };
            const far = away.length();

            if (far >= reach) continue;

            const b = &buckets[tree.kind];

            if (b.n == most) continue;

            const above = 1 - smooth(0.7, 0.86, -(away.y + tree.size) / @max(far, 1));

            if (above <= 0) continue;

            b.list[b.n] = .{ .place = .{ away.x, away.y, away.z, tree.size * above * (1 - smooth(reach * 0.72, reach, far)) }, .extra = tree.extra };
            b.n += 1;
            total += 1;
        }
    }

    return total;
}

fn draw(m: Mesh, skin: gl.Id, from: usize, n: usize) void {
    const size = @sizeOf(Instance);

    gl.bind(0, gl.flat, skin);
    gl.array(m.list);
    gl.attribute(4, 4, 0x1406, false, size, from * size);
    gl.attribute(5, 4, gl.byte, true, size, from * size + 16);
    gl.drawInstanced(m.count, @intCast(n));
}

pub fn paint(view: View, project: *const [16]f32) void {
    drawn = 0;

    if (!ready or view.eye.y > top_y + reach) return;

    drawn = gather(view);

    if (drawn == 0) return;

    var list: [kinds.len * most]Instance = undefined;
    var n: usize = 0;

    for (&buckets) |*b| {
        @memcpy(list[n..][0..b.n], b.list[0..b.n]);
        n += b.n;
    }

    turn_of = (turn_of + 1) % streams.len;
    gl.refill(streams[turn_of], std.mem.sliceAsBytes(list[0..n]));
    gl.use(program);
    gl.set4(at.air, &light);
    gl.setMatrix(at.project, project);

    var from: usize = 0;

    for (&buckets, meshes, skins, widths) |*b, m, s, wide| {
        if (b.n == 0) continue;

        gl.set4(at.lens, &.{ @splat(0), .{ light[0][3], wide, 0, 0 }, @splat(0), @splat(0) });
        draw(m, s, from, b.n);
        from += b.n;
    }

    gl.array(0);
    gl.bindBuffer(gl.vertices, 0);
    gl.bind(0, gl.flat, 0);
}
