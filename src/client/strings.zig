const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const assets = @import("assets.zig");
const mesh = @import("mesh.zig");
const tennis = @import("tennis.zig");

const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;

const half_wide: f32 = 0.108;
const half_long: f32 = 0.142;
const middle: f32 = -0.415;
const power: f32 = 2.15;
const mains = 22;
const crosses = 21;
const lines = mains + crosses;
const sides = 3;
const bent_parts = 10;
const near_r: f32 = 0.0005;
const far_r: f32 = 0.00105;
const close_px: f32 = 420;
const colour: [4]u8 = .{ 236, 233, 218, 255 };

const Line = struct { a: [2]f32, b: [2]f32 };

const Bed = struct {
    model: rl.Model,
    parts: usize,
    r: f32,
    bent: bool = false,

    const max = lines * (bent_parts + 1) * sides;

    var spots: [max][3]f32 = undefined;
    var turns: [max][3]f32 = undefined;

    fn count(b: *const Bed) usize {
        return lines * (b.parts + 1) * sides;
    }

    fn lay(b: *const Bed, push: f32) void {
        var n: usize = 0;

        for (0..lines) |i| {
            const l = line(i);
            const along: Vec3 = .{ .y = l.b[0] - l.a[0], .z = l.b[1] - l.a[1] };
            const way = along.normalize();
            const flat = way.cross(.{ .x = 1 });

            for (0..b.parts + 1) |j| {
                const k = @as(f32, @floatFromInt(j)) / @as(f32, @floatFromInt(b.parts));
                const y = std.math.lerp(l.a[0], l.b[0], k);
                const z = std.math.lerp(l.a[1], l.b[1], k);
                const at: Vec3 = .{ .x = push * sag(y, z), .y = y, .z = middle + z };

                for (0..sides) |s| {
                    const ang = @as(f32, @floatFromInt(s)) / sides * std.math.tau;
                    const out = flat.scale(@cos(ang)).add(.{ .x = @sin(ang) });
                    const p = at.add(out.scale(b.r));

                    spots[n] = .{ p.x, p.y, p.z };
                    turns[n] = .{ out.x, out.y, out.z };
                    n += 1;
                }
            }
        }
    }
};

fn main(i: usize) f32 {
    const k: f32 = @floatFromInt(i / 2);

    return (0.0048 + 0.0096 * k) * @as(f32, if (i % 2 == 0) 1 else -1);
}

fn line(i: usize) Line {
    if (i < mains) {
        const y = main(i);
        const z = half_long * std.math.pow(f32, 1 - std.math.pow(f32, @abs(y) / half_wide, power), 1 / power);

        return .{ .a = .{ y, -z }, .b = .{ y, z } };
    }

    const z = 0.0125 * (@as(f32, @floatFromInt(i - mains)) - 10);
    const y = half_wide * std.math.pow(f32, 1 - std.math.pow(f32, @abs(z) / half_long, power), 1 / power);

    return .{ .a = .{ -y, z }, .b = .{ y, z } };
}

fn sag(y: f32, z: f32) f32 {
    const rho = std.math.pow(f32, std.math.pow(f32, @abs(y) / half_wide, power) + std.math.pow(f32, @abs(z) / half_long, power), 1 / power);

    if (rho >= 1) return 0;

    return @min(1, @log(1.0 / @max(rho, 0.01)) / @log(@as(f32, 1.0 / 0.3)));
}

fn build(parts: usize, r: f32, moving: bool) ?Bed {
    var bed: Bed = .{ .model = undefined, .parts = parts, .r = r };
    const n = bed.count();
    const tris = lines * parts * sides * 2;
    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(n);
    m.triangleCount = @intCast(tris);
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.colors = @ptrCast(rl.MemAlloc(@intCast(n * 4)) orelse return null);
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 6)) orelse return null));

    bed.lay(0);

    for (0..n) |i| {
        m.vertices[i * 3 ..][0..3].* = Bed.spots[i];
        m.normals[i * 3 ..][0..3].* = Bed.turns[i];
        m.colors[i * 4 ..][0..4].* = colour;
    }

    var at: usize = 0;

    for (0..lines) |i| {
        for (0..parts) |j| {
            for (0..sides) |s| {
                const base = (i * (parts + 1) + j) * sides;
                const a: u16 = @intCast(base + s);
                const b: u16 = @intCast(base + (s + 1) % sides);
                const c = a + sides;
                const d = b + sides;

                m.indices[at..][0..6].* = .{ a, b, c, b, d, c };
                at += 6;
            }
        }
    }

    rl.UploadMesh(&m, moving);
    bed.model = rl.LoadModelFromMesh(m);

    const mat = &bed.model.materials[0];

    mat.maps[rl.MATERIAL_MAP_ROUGHNESS].value = 0.38;
    mat.maps[rl.MATERIAL_MAP_METALNESS].value = 0;

    return bed;
}

var still: [2]?Bed = @splat(null);
var bouncy: ?Bed = null;
var ready = false;

fn load() void {
    ready = true;
    still = .{ build(1, near_r, false), build(1, far_r, false) };
    bouncy = build(bent_parts, near_r, true);
}

pub fn draw(r: *gfx.Renderer, slot: usize, origin: Vec3, basis: Basis, own: bool) void {
    if (r.phase == .shadow) return;

    if (assets.mobile) {
        if (r.phase == .main and hung < queue.len) {
            queue[hung] = .{ .at = origin, .basis = basis, .push = pressed(slot, basis), .own = own };
            hung += 1;
        }

        return;
    }

    if (!ready) load();

    const push = pressed(slot, basis);
    const close = own or gfx.pixelSize(origin, 0.68) > close_px;
    const at = mesh.transform(origin, basis, 1);

    if (@abs(push) > 0.0006) {
        if (bouncy) |*b| {
            b.r = if (close) near_r else far_r;
            b.lay(push);

            const m = b.model.meshes[0];

            rl.UpdateMeshBuffer(m, 0, &Bed.spots, @intCast(b.count() * 12), 0);
            rl.UpdateMeshBuffer(m, 2, &Bed.turns, @intCast(b.count() * 12), 0);
            rlgl.rlDisableBackfaceCulling();
            r.drawModelLit(b.model, at);
            rlgl.rlEnableBackfaceCulling();

            return;
        }
    }

    const bed = still[if (close) 0 else 1] orelse return;

    rlgl.rlDisableBackfaceCulling();
    r.drawModelLit(bed.model, at);
    rlgl.rlEnableBackfaceCulling();
}

const page_wide = 256;
const page_tall = 512;
const page_levels = 10;
const loose_lines = 11;
const loose_main: f32 = 0.0216;
const loose_cross: f32 = 0.0258;
const loose_r: f32 = 0.0022;
const card_wide = 10;
const card_tall = 12;
const card_spots = (card_wide + 1) * (card_tall + 1);

const Hung = struct { at: Vec3, basis: Basis, push: f32, own: bool };
const Part = enum { beyond, rest, held };

var queue: [tennis.slots + 1]Hung = undefined;
var hung: usize = 0;
var weave: ?rl.Texture2D = null;
var taut: ?rl.Mesh = null;
var bowed: ?rl.Mesh = null;
var bow: [card_spots * 2][3]f32 = undefined;

fn beyondNet(at: Vec3, eye: Vec3) bool {
    const c = &tennis.state.court;

    return c.local(at)[1] * c.local(eye)[1] < 0;
}

pub fn waiting(part: Part) bool {
    for (queue[0..hung]) |h| {
        if (h.own == (part == .held)) return true;
    }

    return false;
}

pub fn finish(r: *gfx.Renderer, eye: Vec3, part: Part) void {
    if (!assets.mobile) return;

    var kept: usize = 0;

    for (queue[0..hung]) |h| {
        const due = switch (part) {
            .held => h.own,
            .beyond => !h.own and beyondNet(h.at, eye),
            .rest => !h.own,
        };

        if (due) {
            drawCard(r, h);
        } else {
            queue[kept] = h;
            kept += 1;
        }
    }

    hung = kept;
}

fn drawCard(r: *gfx.Renderer, h: Hung) void {
    if (weave == null) {
        weave = paint();
        taut = card(1, 1, false);
        bowed = card(card_wide, card_tall, true);
    }

    const calm = taut orelse return;
    const moving = bowed orelse return;
    const pushed = @abs(h.push) > 0.0006;

    if (pushed) {
        layCard(card_wide, card_tall, h.push);
        rl.UpdateMeshBuffer(moving, 0, &bow, @sizeOf(@TypeOf(bow)), 0);
    }

    const cloth = weave orelse return;
    const b = h.basis;
    const at = [16]f32{ b.x.x, b.x.y, b.x.z, 0, b.y.x, b.y.y, b.y.z, 0, b.z.x, b.z.y, b.z.z, 0, h.at.x, h.at.y, h.at.z, 1 };

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlMatrixMode(rlgl.RL_MODELVIEW);
    rlgl.rlPushMatrix();
    rlgl.rlMultMatrixf(&at);
    r.setSurface(.{ .roughness = 0.38 });
    r.drawVeil(if (pushed) moving else calm, cloth, .{
        .wind = @splat(0),
        .hit = @splat(0),
        .burns = @splat(gfx.unburnt),
        .across = .{ 1, 0, 0 },
        .along = .{ 0, 0, 1 },
    });
    r.setSurface(.{ .roughness = 0.5 });
    rlgl.rlPopMatrix();
}

fn layCard(wide: usize, tall: usize, push: f32) void {
    const n = (wide + 1) * (tall + 1);

    for (0..n) |i| {
        const u = @as(f32, @floatFromInt(i % (wide + 1))) / @as(f32, @floatFromInt(wide));
        const v = @as(f32, @floatFromInt(i / (wide + 1))) / @as(f32, @floatFromInt(tall));
        const y = (u * 2 - 1) * half_wide;
        const z = (v * 2 - 1) * half_long;

        bow[i] = .{ push * sag(y, z), y, middle + z };
        bow[n + i] = bow[i];
    }
}

fn card(wide: usize, tall: usize, moving: bool) ?rl.Mesh {
    const half = (wide + 1) * (tall + 1);
    const n = half * 2;
    const tris = wide * tall * 4;
    var m = std.mem.zeroes(rl.Mesh);

    m.vertexCount = @intCast(n);
    m.triangleCount = @intCast(tris);
    m.vertices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.normals = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 12)) orelse return null));
    m.texcoords = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 8)) orelse return null));
    m.tangents = @ptrCast(@alignCast(rl.MemAlloc(@intCast(n * 16)) orelse return null));
    m.colors = @ptrCast(rl.MemAlloc(@intCast(n * 4)) orelse return null);
    m.indices = @ptrCast(@alignCast(rl.MemAlloc(@intCast(tris * 6)) orelse return null));

    layCard(wide, tall, 0);

    for (0..n) |i| {
        const side: f32 = if (i < half) 1 else -1;

        m.vertices[i * 3 ..][0..3].* = bow[i];
        m.normals[i * 3 ..][0..3].* = .{ side * 0.6, 0, -0.8 };
        m.texcoords[i * 2 ..][0..2].* = .{ bow[i][1] / half_wide * 0.5 + 0.5, (bow[i][2] - middle) / half_long * 0.5 + 0.5 };
        m.tangents[i * 4 ..][0..4].* = @splat(0);
        m.colors[i * 4 ..][0..4].* = @splat(255);
    }

    var at: usize = 0;

    for (0..tall) |j| {
        for (0..wide) |i| {
            const a: u16 = @intCast(j * (wide + 1) + i);
            const b = a + 1;
            const c: u16 = @intCast(a + wide + 1);
            const d = c + 1;
            const o: u16 = @intCast(half);

            m.indices[at..][0..12].* = .{ a, b, c, b, d, c, a + o, c + o, b + o, b + o, c + o, d + o };
            at += 12;
        }
    }

    rl.UploadMesh(&m, moving);

    return m;
}

fn hit(at: f32, spot: f32, cell: f32, r: f32) f32 {
    const wide = @max(2 * r, cell);
    const over = @min(at + cell / 2, spot + wide / 2) - @max(at - cell / 2, spot - wide / 2);

    return math.clamp01(over / cell) * @min(1, 2 * r / wide);
}

fn paint() ?rl.Texture2D {
    const gpa = std.heap.page_allocator;
    var total: usize = 0;

    for (0..page_levels) |l| total += @max(1, @as(usize, page_wide) >> @intCast(l)) * @max(1, @as(usize, page_tall) >> @intCast(l));

    const data = gpa.alloc([4]u8, total) catch return null;

    defer gpa.free(data);

    var from: usize = 0;

    for (0..page_levels) |l| {
        const wide = @max(1, @as(usize, page_wide) >> @intCast(l));
        const tall = @max(1, @as(usize, page_tall) >> @intCast(l));
        const cell_y = 2 * half_wide / @as(f32, @floatFromInt(wide));
        const cell_z = 2 * half_long / @as(f32, @floatFromInt(tall));
        const loose = l >= 2;
        const r: f32 = if (loose) loose_r else near_r;
        var up: [page_wide]f32 = @splat(0);

        for (0..wide) |i| {
            const y = (@as(f32, @floatFromInt(i)) + 0.5) * cell_y - half_wide;

            if (loose) {
                for (0..loose_lines) |k| up[i] = @min(1, up[i] + hit(y, loose_main * (@as(f32, @floatFromInt(k)) - 5), cell_y, r));
            } else {
                for (0..mains) |k| up[i] = @min(1, up[i] + hit(y, main(k), cell_y, r));
            }
        }

        for (0..tall) |j| {
            const z = (@as(f32, @floatFromInt(j)) + 0.5) * cell_z - half_long;
            const reach = half_wide * std.math.pow(f32, @max(0, 1 - std.math.pow(f32, @abs(z) / half_long, power)), 1 / power);
            var over: f32 = 0;

            if (loose) {
                for (0..loose_lines) |k| over = @min(1, over + hit(z, loose_cross * (@as(f32, @floatFromInt(k)) - 5), cell_z, r));
            } else {
                for (0..crosses) |k| over = @min(1, over + hit(z, 0.0125 * (@as(f32, @floatFromInt(k)) - 10), cell_z, r));
            }

            for (0..wide) |i| {
                const y = (@as(f32, @floatFromInt(i)) + 0.5) * cell_y - half_wide;
                const inside = math.clamp01((reach - @abs(y)) / cell_y + 0.5);
                const cover = (1 - (1 - up[i]) * (1 - over)) * inside;

                data[from + j * wide + i] = .{ colour[0], colour[1], colour[2], @intFromFloat(@round(cover * 255)) };
            }
        }

        from += wide * tall;
    }

    const id = rlgl.rlLoadTexture(data.ptr, page_wide, page_tall, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, page_levels);

    if (id == 0) return null;

    const tex: rl.Texture2D = .{ .id = id, .width = page_wide, .height = page_tall, .mipmaps = page_levels, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureFilter(tex, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
    rl.SetTextureWrap(tex, rl.TEXTURE_WRAP_CLAMP);

    return tex;
}

fn pressed(slot: usize, basis: Basis) f32 {
    const give = tennis.giveOf(slot).strings;

    return if (basis.x.dot(tennis.state.hit_way) > 0) -give else give;
}

test "strings end on the frame and give most in the middle" {
    for (0..lines) |i| {
        const l = line(i);

        try std.testing.expect(sag(l.a[0], l.a[1]) < 0.01);
        try std.testing.expect(sag(l.b[0], l.b[1]) < 0.01);
    }

    try std.testing.expect(sag(0, 0) == 1);
    try std.testing.expect(sag(0.06, 0) < 0.8);
}
