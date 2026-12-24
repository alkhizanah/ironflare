const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const gunart = @import("gunart.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;

pub const Kind = enum { heavy, lite, kamikaze };

const kind_count = std.enums.values(Kind).len;

const lod_reach = [_]f32{ 9, 30 };
const lite_from: f32 = 60;
const reach: f32 = 240;

const Art = struct {
    bodies: [3]?rl.Model = .{ null, null, null },
    rotors: ?rl.Model = null,
    hubs: [4]Vec3 = @splat(.{}),
    hub_count: usize = 0,
    maps: ?gfx.CarMaps = null,
    radius: f32 = 0.45,
    prop_r: f32 = 0,
    prop_y: f32 = 0,
    glow: [4]Vec3 = @splat(.{}),
    glow_count: usize = 0,
};

pub const Drawn = struct { kind: Kind, at: Vec3, b: Basis };

pub var drawn: [16]Drawn = undefined;
pub var drawn_count: usize = 0;

var arts: [kind_count]Art = @splat(.{});
var tried: [kind_count]bool = @splat(false);

fn folder(kind: Kind) []const u8 {
    return switch (kind) {
        .heavy => "drone_heavy",
        .lite => "drone_lite",
        .kamikaze => "drone_kamikaze",
    };
}

fn loadModel(dir: []const u8, name: []const u8, part: []const u8) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.glb", .{ dir, name, part }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0) return null;

    etc.apply(model, path);
    gunart.surface(model, path);
    names(path, model);

    return model;
}

const max_mats = 16;

var name_store: [kind_count][4][max_mats][32]u8 = undefined;
var name_len: [kind_count][4][max_mats]usize = @splat(@splat(@splat(0)));
var loading: usize = 0;
var part_no: usize = 0;

fn names(path: [:0]const u8, model: rl.Model) void {
    _ = model;

    const slot = part_no;

    if (slot >= 4) return;

    for (&name_len[loading][slot]) |*n| n.* = 0;

    var size: c_int = 0;
    const raw = rl.LoadFileData(path.ptr, &size);

    if (raw == null) return;

    defer rl.UnloadFileData(raw);

    const bytes = raw[0..@intCast(size)];

    if (bytes.len < 20) return;

    const json_len = std.mem.readInt(u32, bytes[12..16], .little);

    if (20 + json_len > bytes.len) return;

    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);

    defer arena.deinit();

    const root = std.json.parseFromSliceLeaky(std.json.Value, arena.allocator(), bytes[20 .. 20 + json_len], .{}) catch return;

    if (root != .object) return;

    const list = root.object.get("materials") orelse return;

    if (list != .array) return;

    for (list.array.items, 0..) |item, i| {
        if (i >= max_mats or item != .object) break;

        const n = item.object.get("name") orelse continue;

        if (n != .string) continue;

        const len = @min(n.string.len, 32);

        @memcpy(name_store[loading][slot][i][0..len], n.string[0..len]);
        name_len[loading][slot][i] = len;
    }
}

fn nameOf(slot: usize, i: usize) []const u8 {
    return name_store[loading][slot][i][0..name_len[loading][slot][i]];
}

const glow_material = "Material.006";

fn glowStrips(body: rl.Model, a: *Art) void {
    var lo: [2]Vec3 = @splat(.{ .x = 1e9, .y = 1e9, .z = 1e9 });
    var hi: [2]Vec3 = @splat(.{ .x = -1e9, .y = -1e9, .z = -1e9 });
    var seen = [2]bool{ false, false };

    for (0..@as(usize, @intCast(body.meshCount))) |m| {
        const mat: usize = @intCast(body.meshMaterial[m]);

        if (mat == 0 or mat > max_mats or !std.mem.eql(u8, nameOf(0, mat - 1), glow_material)) continue;

        const part = body.meshes[m];
        const verts = part.vertices orelse continue;

        for (0..@as(usize, @intCast(part.vertexCount))) |k| {
            const p: Vec3 = .{ .x = verts[k * 3], .y = verts[k * 3 + 1], .z = verts[k * 3 + 2] };
            const side: usize = if (p.x < 0) 0 else 1;

            lo[side] = .{ .x = @min(lo[side].x, p.x), .y = @min(lo[side].y, p.y), .z = @min(lo[side].z, p.z) };
            hi[side] = .{ .x = @max(hi[side].x, p.x), .y = @max(hi[side].y, p.y), .z = @max(hi[side].z, p.z) };
            seen[side] = true;
        }
    }

    for (0..2) |side| {
        if (!seen[side]) continue;

        const mid_y = (lo[side].y + hi[side].y) * 0.5;
        const front = lo[side].z + hi[side].z < 0;
        const outer_x = if (side == 0) lo[side].x else hi[side].x;
        const inner_x = if (side == 0) hi[side].x else lo[side].x;
        const outer_z = if (front) lo[side].z else hi[side].z;
        const inner_z = if (front) hi[side].z else lo[side].z;

        a.glow[a.glow_count] = .{ .x = inner_x, .y = mid_y, .z = inner_z };
        a.glow[a.glow_count + 1] = .{ .x = outer_x, .y = mid_y, .z = outer_z };
        a.glow_count += 2;
    }
}

fn borrow(body: rl.Model, part: rl.Model, slot: usize, release: bool) void {
    const count: usize = @intCast(part.materialCount);

    for (1..count) |j| {
        const want = nameOf(slot, j - 1);

        if (want.len == 0) continue;

        for (1..@as(usize, @intCast(body.materialCount))) |k| {
            if (!std.mem.eql(u8, nameOf(0, k - 1), want)) continue;

            for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |map| {
                const dst = &part.materials[j].maps[@intCast(map)];
                const src = body.materials[k].maps[@intCast(map)].texture;

                if (dst.texture.id == src.id) continue;

                if (release and dst.texture.id > 0 and dst.texture.id != @import("rlgl").rlGetTextureIdDefault()) rl.UnloadTexture(dst.texture);

                dst.texture = src;
            }

            break;
        }
    }
}

fn readHubs(dir: []const u8, name: []const u8, a: *Art) void {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/rotors.txt", .{ dir, name }, 0) catch return;

    if (!assets.exists(path)) return;

    const text = rl.LoadFileText(path.ptr) orelse return;

    defer rl.UnloadFileText(text);

    var lines = std.mem.tokenizeAny(u8, std.mem.span(text), "\r\n");

    while (lines.next()) |line| {
        if (a.hub_count >= a.hubs.len) break;

        var it = std.mem.tokenizeScalar(u8, line, ' ');
        var v: [3]f32 = undefined;

        for (&v) |*c| c.* = std.fmt.parseFloat(f32, it.next() orelse "0") catch 0;

        a.hubs[a.hub_count] = .{ .x = v[0], .y = v[1], .z = v[2] };
        a.hub_count += 1;
    }
}

pub fn load(kind: Kind) void {
    const i = @backingInt(kind);

    if (tried[i]) return;

    tried[i] = true;

    var dir_buf: [512]u8 = undefined;
    const dir = assets.dir(&dir_buf, "cars");
    const name = folder(kind);
    var a: Art = .{};

    loading = i;
    part_no = 0;

    const body = loadModel(dir, name, "body") orelse return;
    const box = rl.GetModelBoundingBox(body);

    for (1..@as(usize, @intCast(body.materialCount))) |j| {
        const t = body.materials[j].maps[rl.MATERIAL_MAP_ALBEDO].texture;

        if (t.id > 0) rl.SetTextureFilter(t, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
    }

    a.radius = @max(@max(box.max.x - box.min.x, box.max.z - box.min.z), box.max.y - box.min.y) * 0.5;
    a.bodies[0] = body;
    part_no = 1;
    a.bodies[1] = loadModel(dir, name, "body.lod1");
    part_no = 2;
    a.bodies[2] = loadModel(dir, name, "body.lod2");
    part_no = 3;
    a.rotors = loadModel(dir, name, "rotors");
    a.maps = gfx.CarMaps.load(dir, name, "body");
    readHubs(dir, name, &a);

    for (a.bodies[1..], 1..) |m, slot| {
        if (m) |model| borrow(body, model, slot, false);
    }

    if (a.rotors) |model| borrow(body, model, 3, true);

    if (kind == .lite) glowStrips(body, &a);

    for (a.bodies) |m| {
        if (m) |model| mesh.dropCpu(model);
    }

    if (a.rotors) |model| {
        if (model.meshCount > 0) {
            const box_r = rl.GetMeshBoundingBox(model.meshes[0]);

            a.prop_r = @max(box_r.max.x - box_r.min.x, box_r.max.z - box_r.min.z) * 0.5;
            a.prop_y = (box_r.max.y + box_r.min.y) * 0.5;
        }

        mesh.dropCpu(model);
    }

    arts[i] = a;
}

pub fn label(kind: Kind) [:0]const u8 {
    return switch (kind) {
        .heavy => "HEAVY",
        .lite => "RACER",
        .kamikaze => "KAMIKAZE",
    };
}

pub fn code(kind: Kind) u8 {
    return switch (kind) {
        .heavy => shared.drone.heavy,
        .lite => shared.drone.lite,
        .kamikaze => shared.drone.kamikaze,
    };
}

pub fn fromCode(c: u8) Kind {
    return switch (c % shared.drone.class_count) {
        shared.drone.heavy => .heavy,
        shared.drone.lite => .lite,
        else => .kamikaze,
    };
}

pub fn ready(kind: Kind) bool {
    return arts[@backingInt(kind)].bodies[0] != null;
}

pub fn radius(kind: Kind) f32 {
    return arts[@backingInt(kind)].radius;
}

fn single(model: rl.Model, i: usize) rl.Model {
    var part = model;

    part.meshCount = 1;
    part.meshes = model.meshes + i;
    part.meshMaterial = model.meshMaterial + i;

    return part;
}

fn drawPart(r: *gfx.Renderer, model: rl.Model, transform: rl.Matrix, maps: *const ?gfx.CarMaps) void {
    if (maps.*) |*m| r.drawCar(model, transform, m) else r.drawAuthoredModel(model, transform);
}

pub fn draw(r: *gfx.Renderer, kind: Kind, at: Vec3, b: Basis, spin: f32, lod: usize) void {
    const a = &arts[@backingInt(kind)];
    const body = a.bodies[@min(lod, 2)] orelse a.bodies[0] orelse return;

    gfx.car_look = .{ 1, 1, 1, 1 };
    drawPart(r, body, mesh.transform(at, b, 1), &a.maps);

    if (lod >= 2) return;

    const rotors = a.rotors orelse return;
    const n = @min(a.hub_count, @as(usize, @intCast(rotors.meshCount)));

    for (0..n) |i| {
        const h = a.hubs[i];
        const turn = if (i % 3 == 0) spin else -spin;
        const c = @cos(turn);
        const s = @sin(turn);
        const blade: Basis = .{
            .x = b.x.scale(c).add(b.z.scale(-s)),
            .y = b.y,
            .z = b.x.scale(s).add(b.z.scale(c)),
        };
        const hub = at.add(b.x.scale(h.x)).add(b.y.scale(h.y)).add(b.z.scale(h.z));

        drawPart(r, single(rotors, i), mesh.transform(hub, blade, 1), &a.maps);
    }
}

const Mount = struct { up: f32, back: f32, tilt: f32 };

fn mountOf(kind: Kind) Mount {
    return switch (kind) {
        .heavy => .{ .up = 0.09, .back = 0.2, .tilt = 0.1 },
        .lite => .{ .up = 0.06, .back = 0.22, .tilt = 0.19 },
        .kamikaze => .{ .up = 0.08, .back = 0.22, .tilt = 0.16 },
    };
}

pub fn drawMounted(r: *gfx.Renderer, kind: Kind, eye: Vec3, look: Basis, spin: f32) void {
    const a = &arts[@backingInt(kind)];

    if (a.hub_count == 0) return;

    const m = mountOf(kind);
    var front = a.hubs[0];

    for (a.hubs[1..a.hub_count]) |h| {
        if (h.z < front.z) front = h;
    }

    const b: Basis = .{ .x = look.x, .y = rotate(look.y, look.x, -m.tilt), .z = rotate(look.z, look.x, -m.tilt) };
    const seat = b.y.scale(front.y + m.up).add(b.z.scale(front.z + m.back));

    const at = eye.sub(seat);

    draw(r, kind, at, b, spin, if (assets.mobile) 1 else 0);

    if (drawn_count < drawn.len) {
        drawn[drawn_count] = .{ .kind = kind, .at = at, .b = b };
        drawn_count += 1;
    }
}

const cruise_lean: f32 = 0.3;

fn rotate(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);
    const s = @sin(angle);

    return v.scale(c).add(axis.cross(v).scale(s)).add(axis.scale(axis.dot(v) * (1 - c)));
}

pub fn basis(st: shared.drone.State) Basis {
    const flat = shared.math.lookDir(st.yaw, 0);
    const side = flat.cross(shared.math.up).normalize();
    const speed = @sqrt(st.vel.x * st.vel.x + st.vel.z * st.vel.z);
    const nose = -st.tilt - cruise_lean * std.math.clamp(speed / 25, 0, 1);
    const fwd = rotate(flat, side, nose);
    const up = rotate(rotate(shared.math.up, side, nose), fwd, -st.roll);

    return .{ .x = fwd.cross(up).normalize(), .y = up, .z = fwd.neg() };
}

pub fn drawWorld(r: *gfx.Renderer, kind: Kind, at: Vec3, b: Basis, spin: f32, eye: Vec3) void {
    const d = at.sub(eye).length();

    if (d > reach) return;

    const use: Kind = if (d > lite_from and ready(.lite)) .lite else kind;

    if (!gfx.sphereVisible(at, radius(use))) return;

    const lod: usize = if (d < lod_reach[0]) 0 else if (d < lod_reach[1]) 1 else 2;

    draw(r, use, at, b, spin, lod);

    if (r.phase == .main and lod < 2 and drawn_count < drawn.len) {
        drawn[drawn_count] = .{ .kind = use, .at = at, .b = b };
        drawn_count += 1;
    }
}

pub const Prop = struct { at: Vec3, r: f32 };

pub fn props(d: Drawn, out: *[4]Prop) usize {
    const a = &arts[@backingInt(d.kind)];

    if (a.prop_r <= 0) return 0;

    for (a.hubs[0..a.hub_count], 0..) |h, i| {
        out[i] = .{ .at = d.at.add(d.b.x.scale(h.x)).add(d.b.y.scale(h.y + a.prop_y)).add(d.b.z.scale(h.z)), .r = a.prop_r };
    }

    return a.hub_count;
}

pub fn strips(d: Drawn, out: *[4]Vec3) usize {
    const a = &arts[@backingInt(d.kind)];

    for (a.glow[0..a.glow_count], 0..) |g, k| {
        out[k] = d.at.add(d.b.x.scale(g.x)).add(d.b.y.scale(g.y)).add(d.b.z.scale(g.z));
    }

    return a.glow_count;
}
