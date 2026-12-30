const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const arms = @import("arms.zig");
const boom = @import("boom.zig");
const fx = @import("guidedfx.zig");
const game_mod = @import("game.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const vehicleart = @import("vehicleart.zig");

const math = shared.math;
const vehicle = shared.vehicle;
const Vec3 = math.Vec3;
const vec = math.vec;
const Basis = mesh.Basis;
const Game = game_mod.Game;
const lean = assets.mobile;

const car_parts = 8;
const bike_parts = 4;
const skin_cap = 64;
const buffer_slots = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_BONEWEIGHTS + 1;
const index_slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_INDICES;
const fall: f32 = 15;
const stay: f32 = 9.5;
const sink: f32 = 1.4;

const Set = struct {
    ready: bool = false,
    models: [car_parts]?rl.Model = @splat(null),
    mid: [car_parts]Vec3 = @splat(.{}),
    half: [car_parts]Vec3 = @splat(.{}),
};

const Body = enum { panel, wheel, rear, loose };

const Piece = struct {
    active: bool = false,
    body: Body = .panel,
    kind: u8 = 0,
    part: u8 = 0,
    loose: ?rl.Model = null,
    mid: Vec3 = .{},
    half: Vec3 = .{},
    pos: Vec3 = .{},
    prev: Vec3 = .{},
    vel: Vec3 = .{},
    basis: Basis = undefined,
    axis: Vec3 = .{ .x = 1 },
    spin: f32 = 0,
    age: f32 = 0,
    rest: f32 = 0,
    rolling: bool = false,
    hot: f32 = 0,
    emit: f32 = 0,
    tone: u8 = 90,
};

const Loss = struct { panels: u8 = 0, wheels: u8 = 0 };

var sets: [vehicle.count]Set = @splat(.{});
var pieces: [if (lean) 16 else 48]Piece = @splat(.{});
var losses: [@typeInfo(@FieldType(Game, "vehicles")).array.len]Loss = @splat(.{});

pub fn reset() void {
    pieces = @splat(.{});
    losses = @splat(.{});
}

fn carPart(x: f32, y: f32, z: f32) u8 {
    if (z > 0.9 and y < 0.55) return 6;
    if (z < -0.9 and y < 0.62) return 7;
    if (y > 0.84 and @abs(z) < 0.36) return 3;
    if (z > 0.36 and z <= 0.92 and y > 0.42 and @abs(x) < 0.7) return 1;
    if (z < -0.52 and y > 0.52 and @abs(x) < 0.82) return 2;
    if (@abs(x) > 0.7 and z > -0.3 and z < 0.34 and y > 0.16) return if (x > 0) 4 else 5;

    return 0;
}

fn bikePart(y: f32, z: f32) u8 {
    if (z > 0.28) return 1;
    if (z < -0.36) return 2;

    return if (y > 0.62) 3 else 0;
}

pub fn keep(kind: usize, source: rl.Model) void {
    forget(kind);

    const parts = source.meshes[0..@intCast(source.meshCount)];

    if (parts.len == 0 or parts.len > skin_cap) return;

    for (parts) |m| {
        if (m.vertices == null or m.vaoId == 0 or m.vertexCount > 65535) return;
    }

    const box = rl.GetModelBoundingBox(source);
    const mid = vec((box.min.x + box.max.x) / 2, box.min.y, (box.min.z + box.max.z) / 2);
    const half = vec(@max(0.01, (box.max.x - box.min.x) / 2), @max(0.01, box.max.y - box.min.y), @max(0.01, (box.max.z - box.min.z) / 2));
    const bike = vehicle.specs[kind].class == .bike;
    const gpa = std.heap.page_allocator;
    var most: usize = 0;

    for (parts) |m| most = @max(most, @as(usize, @intCast(m.triangleCount)));

    const tags = gpa.alloc(u8, most) catch return;
    defer gpa.free(tags);

    const lists = gpa.alloc(u16, most * 3) catch return;
    defer gpa.free(lists);

    const s = &sets[kind];
    var low: [car_parts]Vec3 = @splat(vec(1e9, 1e9, 1e9));
    var high: [car_parts]Vec3 = @splat(vec(-1e9, -1e9, -1e9));

    for (&s.models) |*slot| {
        var m = source;

        m.meshCount = 0;
        m.meshes = @ptrCast(@alignCast(rl.MemAlloc(@intCast(parts.len * @sizeOf(rl.Mesh))) orelse return));
        m.meshMaterial = @ptrCast(@alignCast(rl.MemAlloc(@intCast(parts.len * @sizeOf(c_int))) orelse return));
        slot.* = m;
    }

    s.ready = true;

    for (parts, 0..) |m, i| {
        const n: usize = @intCast(m.triangleCount);

        for (0..n) |t| {
            var c = Vec3{};

            for (0..3) |k| {
                const v = corner(m, t, k) * 3;

                c = c.add(vec(m.vertices[v], m.vertices[v + 1], m.vertices[v + 2]).scale(1.0 / 3.0));
            }

            const q = c.sub(mid);
            const p = if (bike) bikePart(q.y / half.y, q.z / half.z) else carPart(q.x / half.x, q.y / half.y, q.z / half.z);

            tags[t] = p;
            low[p] = vec(@min(low[p].x, c.x), @min(low[p].y, c.y), @min(low[p].z, c.z));
            high[p] = vec(@max(high[p].x, c.x), @max(high[p].y, c.y), @max(high[p].z, c.z));
        }

        for (&s.models, 0..) |*slot, p| {
            var count: usize = 0;

            for (tags[0..n], 0..) |tag, t| {
                if (tag != p) continue;

                for (0..3) |k| {
                    lists[count] = @intCast(corner(m, t, k));
                    count += 1;
                }
            }

            if (count == 0) continue;

            const out = borrowed(m, lists[0..count]) orelse continue;
            const at: usize = @intCast(slot.*.?.meshCount);

            slot.*.?.meshes[at] = out;
            slot.*.?.meshMaterial[at] = source.meshMaterial[i];
            slot.*.?.meshCount += 1;
        }
    }

    for (0..car_parts) |p| {
        if (s.models[p].?.meshCount == 0) continue;

        s.mid[p] = low[p].add(high[p]).scale(0.5);
        s.half[p] = high[p].sub(low[p]).scale(0.5);
    }
}

fn corner(m: rl.Mesh, t: usize, k: usize) usize {
    return if (m.indices != null) m.indices[t * 3 + k] else t * 3 + k;
}

fn borrowed(source: rl.Mesh, list: []const u16) ?rl.Mesh {
    var out = std.mem.zeroes(rl.Mesh);

    out.vboId = @ptrCast(@alignCast(rl.MemAlloc(buffer_slots * @sizeOf(c_uint)) orelse return null));
    @memset(out.vboId[0..buffer_slots], 0);
    out.indices = @ptrCast(@alignCast(rl.MemAlloc(@sizeOf(u16)) orelse return null));
    out.indices[0] = 0;
    out.vertexCount = source.vertexCount;
    out.triangleCount = @intCast(list.len / 3);
    out.vaoId = rlgl.rlLoadVertexArray();

    if (out.vaoId == 0 or !rlgl.rlEnableVertexArray(out.vaoId)) return null;

    const shapes = [_]struct { slot: usize, size: c_int, bytes: bool }{
        .{ .slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_POSITION, .size = 3, .bytes = false },
        .{ .slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_TEXCOORD, .size = 2, .bytes = false },
        .{ .slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_NORMAL, .size = 3, .bytes = false },
        .{ .slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_COLOR, .size = 4, .bytes = true },
        .{ .slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_TANGENT, .size = 4, .bytes = false },
        .{ .slot = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_TEXCOORD2, .size = 2, .bytes = false },
    };

    for (shapes) |a| {
        const at: c_uint = @intCast(a.slot);

        if (source.vboId[a.slot] == 0) {
            if (a.bytes) {
                const plain = [4]f32{ 1, 1, 1, 1 };

                rlgl.rlSetVertexAttributeDefault(@intCast(a.slot), &plain, rlgl.RL_SHADER_ATTRIB_VEC4, 4);
            }

            rlgl.rlDisableVertexAttribute(at);

            continue;
        }

        rlgl.rlEnableVertexBuffer(source.vboId[a.slot]);
        rlgl.rlSetVertexAttribute(at, a.size, if (a.bytes) rlgl.RL_UNSIGNED_BYTE else rlgl.RL_FLOAT, a.bytes, 0, 0);
        rlgl.rlEnableVertexAttribute(at);
    }

    out.vboId[index_slot] = rlgl.rlLoadVertexBufferElement(list.ptr, @intCast(list.len * @sizeOf(u16)), false);
    rlgl.rlDisableVertexArray();
    rlgl.rlDisableVertexBuffer();
    rlgl.rlDisableVertexBufferElement();

    return out;
}

pub fn forget(kind: usize) void {
    const s = &sets[kind];

    if (!s.ready) return;

    for (s.models) |slot| {
        const m = slot orelse continue;

        for (m.meshes[0..@intCast(m.meshCount)]) |part| rl.UnloadMesh(part);

        rl.MemFree(m.meshes);
        rl.MemFree(m.meshMaterial);
    }

    s.* = .{};

    for (&pieces) |*p| {
        if (p.kind == kind and p.body != .loose) p.active = false;
    }
}

fn place(at: Vec3, b: Basis, p: Vec3) Vec3 {
    return at.add(b.x.scale(p.x)).add(b.y.scale(p.y)).add(b.z.scale(p.z));
}

fn rolled(v: Vec3, axis: Vec3, turn: f32) Vec3 {
    const c = @cos(turn);

    return v.scale(c).add(axis.cross(v).scale(@sin(turn))).add(axis.scale(axis.dot(v) * (1 - c)));
}

pub fn spun(b: Basis, axis: Vec3, turn: f32) Basis {
    const x = rolled(b.x, axis, turn).normalize();
    const y = rolled(b.y, axis, turn);
    const z = x.cross(y).normalize();

    return .{ .x = x, .y = z.cross(x), .z = z };
}

fn throw(p: Piece) void {
    var slot = &pieces[0];

    for (&pieces) |*o| {
        if (!o.active) {
            slot = o;

            break;
        }

        if (o.age > slot.age) slot = o;
    }

    slot.* = p;
    slot.active = true;
    slot.prev = p.pos;
}

pub fn scatter(g: *Game, i: usize, force: f32) void {
    const v = g.vehicles[i];
    const s = &sets[v.kind];
    const h = vehicleart.heroes[v.kind];
    const b = vehicleart.bodyBasis(v);
    const base = v.pos.sub(b.y.scale(h.ground));
    const bike = v.twoWheeled();
    const carried = v.forward().scale(v.speed * 0.7);
    const loss = &losses[i];

    loss.* = .{};

    if (s.ready) for (0..car_parts) |p| {
        if (s.models[p].?.meshCount == 0 or (!bike and (p == 0 or g.rand() > @as(f32, if (lean) 0.55 else 0.78)))) continue;

        const mid = s.mid[p].scale(h.scale);
        const flat = b.x.scale(mid.x).add(b.z.scale(mid.z * 0.7));
        const out = if (flat.length() > 0.05) flat.normalize() else b.x.scale(g.rand() - 0.5);
        const top = p == 1 or p == 2 or p == 3;
        const up = (if (top) @as(f32, 9) else 4.5) + 5 * g.rand();
        const away = (if (top) @as(f32, 2.4) else 6) + 5 * g.rand();

        loss.panels |= @as(u8, 1) << @intCast(p);
        throw(.{ .kind = v.kind, .part = @intCast(p), .mid = mid, .half = s.half[p].scale(h.scale), .pos = place(base, b, mid), .vel = carried.add(out.scale(away * force)).add(.{ .x = (g.rand() - 0.5) * 3, .y = up * force, .z = (g.rand() - 0.5) * 3 }), .basis = b, .axis = vec(g.rand() - 0.5, g.rand() - 0.5, g.rand() - 0.5).add(b.x.scale(0.6)).normalize(), .spin = (3 + 7 * g.rand()) * (if (g.rand() < 0.5) @as(f32, -1) else 1), .hot = if (g.rand() < 0.55) 1.4 + 1.6 * g.rand() else 0.2, .tone = @intFromFloat(if (bike) 60 else 40 + 60 * g.rand()) });
    };

    const count: usize = if (bike) 2 else 4;

    for (0..count) |k| {
        if (!bike and g.rand() > 0.6) continue;

        const front = if (bike) k == 0 else k < 2;
        const side: f32 = if (bike) 0 else if (k % 2 == 0) 1 else -1;
        const axle = if (front) h.front else h.rear;
        const at = vec(axle.x * side, axle.y, axle.z);
        const r = @max(0.15, axle.y);
        const out = b.x.scale(if (bike) g.rand() - 0.5 else side).add(b.z.scale(if (front) @as(f32, 0.7) else -0.7)).normalize();

        loss.wheels |= @as(u8, 1) << @intCast(k);
        throw(.{ .body = if (front) .wheel else .rear, .kind = v.kind, .half = vec(if (bike) 0.07 else 0.13, r, r), .pos = place(base, b, at), .vel = carried.add(out.scale((5 + 6 * g.rand()) * force)).add(.{ .y = (5 + 6 * g.rand()) * force }), .basis = if (side < 0) spun(b, b.y, std.math.pi) else b, .axis = b.x, .spin = 8 + 14 * g.rand(), .hot = if (g.rand() < 0.5) 2.6 else 0.3, .rolling = g.rand() < 0.6, .tone = 70 });
    }
}

pub fn step(g: *Game, dt: f32) void {
    for (&pieces) |*p| {
        if (!p.active) continue;

        p.age += dt;
        p.prev = p.pos;

        if (p.age > stay + sink) {
            p.active = false;

            continue;
        }

        if (p.age > stay) {
            p.pos.y -= dt * 0.55;

            continue;
        }

        smoke(p, dt);

        if (p.rest > 0) lie(p, dt) else fly(g, p, dt);
    }
}

fn smoke(p: *Piece, dt: f32) void {
    if (p.hot <= 0) return;

    p.hot -= dt;
    p.emit -= dt;

    if (p.emit > 0) return;

    p.emit = if (lean) 0.13 else 0.045;

    const k = @min(1, p.hot);
    const size = 0.1 + 0.12 * @min(1.2, @max(p.half.x, p.half.z));

    fx.puff(.{ .at = p.pos, .vel = p.vel.scale(0.12).add(fx.wind.scale(0.4)).add(.{ .y = 0.8 }), .drag = 0.8, .lift = 0.5, .life = 1.1 + 0.8 * fx.luck(), .from = size, .to = size * 3.1, .tint = .{ 0.1, 0.095, 0.09 }, .late = .{ 0.33, 0.33, 0.33 }, .alpha = 0.3 + 0.45 * k, .heat = 0.95 * k, .shade = 0.9, .book = if (fx.luck() < 0.5) .burst_a else .burst_b, .first = 9 + 5 * fx.luck(), .last = 46, .turn = fx.luck() * 6, .spin = fx.luck() - 0.5, .hold = 0.15 });
}

fn reach(p: *const Piece, n: Vec3) f32 {
    return @abs(p.basis.x.dot(n)) * p.half.x + @abs(p.basis.y.dot(n)) * p.half.y + @abs(p.basis.z.dot(n)) * p.half.z;
}

fn fly(g: *Game, p: *Piece, dt: f32) void {
    const wheel = p.body == .wheel or p.body == .rear;

    p.vel.y -= fall * dt;
    p.vel = p.vel.scale(@exp(-dt * (if (wheel) @as(f32, 0.08) else 0.35)));

    const move = p.vel.scale(dt);
    const len = move.length();

    if (len > 1e-3) if (arms.hits(p.pos, move.scale(1 / len), len + 0.2)) |h| if (h.normal.y < 0.6) {
        p.vel = p.vel.sub(h.normal.scale(1.45 * p.vel.dot(h.normal))).scale(0.7);
    };

    p.pos = p.pos.add(p.vel.scale(dt));
    p.basis = spun(p.basis, p.axis, p.spin * dt);

    const soil = arms.floorOf(p.pos);
    const n = shared.terrain.normal(p.pos.x, p.pos.z);
    const tall = reach(p, n);

    if (p.pos.y - tall * 0.8 > soil) return;

    if (shared.terrain.waterSurface(p.pos.x, p.pos.z)) |level| if (level >= soil - 0.01) {
        boom.drench(.{ .x = p.pos.x, .y = level, .z = p.pos.z }, 2.2);
        p.active = false;

        return;
    };

    p.pos.y = soil + tall * 0.8;

    const into = p.vel.dot(n);

    if (into < -3.5) knock(p, soil, -into);

    if (p.rolling and into < 0) {
        const flat = Vec3{ .x = p.vel.x, .z = p.vel.z };
        const speed = flat.length();

        p.vel = flat.add(.{ .y = -into * 0.42 });

        if (speed > 1.6) {
            const way = flat.scale(1 / speed);
            const x = Vec3{ .x = way.z, .z = -way.x };
            const turn = p.basis.y;
            const y = turn.sub(x.scale(turn.dot(x)));
            const up = if (y.length() > 0.2) y.normalize() else math.up;

            p.basis = .{ .x = x, .y = up, .z = x.cross(up) };
            p.axis = x;
            p.spin = speed / @max(0.2, p.half.y);
            p.vel = p.vel.sub(flat.scale(@min(1, dt * 0.5)));
            p.pos.y = soil + p.half.y;

            return;
        }

        p.rolling = false;
    }

    p.vel = p.vel.sub(n.scale(1.34 * into));
    p.vel.x *= 0.62;
    p.vel.z *= 0.62;
    p.spin *= 0.62;
    p.axis = vec(g.rand() - 0.5, (g.rand() - 0.5) * 0.4, g.rand() - 0.5).normalize();

    if (p.vel.length() < 2.4) {
        p.rest = 0.01;
        p.vel = .{};
    }
}

fn knock(p: *const Piece, soil: f32, hard: f32) void {
    const at = Vec3{ .x = p.pos.x, .y = soil + 0.08, .z = p.pos.z };

    for (0..if (lean) 3 else 9) |_| {
        const a = fx.luck() * std.math.tau;

        fx.puff(.{ .at = at, .vel = .{ .x = @cos(a) * (2 + 3 * fx.luck()) + p.vel.x * 0.4, .y = 1.5 + hard * 0.35 * fx.luck(), .z = @sin(a) * (2 + 3 * fx.luck()) + p.vel.z * 0.4 }, .drag = 0.4, .lift = -14, .life = 0.35 + 0.5 * fx.luck(), .from = 0.022, .to = 0.008, .tint = .{ 1, 0.86, 0.55 }, .late = .{ 1, 0.4, 0.1 }, .shade = 0, .cell = .streak, .axial = 0.03, .floor = soil + 0.03, .bounce = 0.4 });
    }

    boom.scuff(at, 0.35 + 0.05 * hard);
}

fn lie(p: *Piece, dt: f32) void {
    const n = shared.terrain.normal(p.pos.x, p.pos.z);
    const axes = [3]Vec3{ p.basis.x, p.basis.y, p.basis.z };
    const sizes = [3]f32{ p.half.x, p.half.y, p.half.z };
    var thin: usize = 0;

    for (1..3) |k| {
        if (sizes[k] < sizes[thin]) thin = k;
    }

    const way = axes[thin].scale(if (axes[thin].dot(n) < 0) -1 else 1);
    const turn = way.cross(n);
    const off = turn.length();

    p.rest += dt;

    if (off > 0.004) p.basis = spun(p.basis, turn.scale(1 / off), @min(std.math.asin(@min(1, off)), dt * (1.5 + p.rest * 14)));

    p.pos.y = arms.floorOf(p.pos) + reach(p, n) * 0.92 + 0.01;
}

pub fn drawWreck(r: *gfx.Renderer, kind: usize, slot: usize, transform: rl.Matrix) bool {
    const s = &sets[kind];

    if (!s.ready or slot >= losses.len) return false;

    rlgl.rlDisableBackfaceCulling();
    defer rlgl.rlEnableBackfaceCulling();

    for (s.models, 0..) |m, p| {
        if (losses[slot].panels & (@as(u8, 1) << @intCast(p)) != 0 or m.?.meshCount == 0) continue;

        vehicleart.charred(r, m.?, transform, 24);
    }

    return true;
}

pub fn wheelLost(slot: usize, k: usize) bool {
    return slot < losses.len and losses[slot].wheels & (@as(u8, 1) << @intCast(k)) != 0;
}

pub fn draw(r: *gfx.Renderer, cars: *const vehicleart.Art, eye: Vec3, alpha: f32) void {
    const casting = r.phase == .shadow;

    for (&pieces) |*p| {
        if (!p.active or !sets[p.kind].ready and p.body == .panel) continue;

        const at = p.prev.lerp(p.pos, alpha);
        const wide = p.half.length();

        if (at.distance(eye) > 240 or (casting and !gfx.inDynamic(at, wide)) or (!casting and !gfx.sphereVisible(at, wide + 0.2))) continue;

        if (p.body == .loose) {
            if (!casting) rlgl.rlDisableBackfaceCulling();
            vehicleart.charred(r, p.loose orelse continue, mesh.transform(place(at, p.basis, p.mid.neg()), p.basis, 1), p.tone);
            if (!casting) rlgl.rlEnableBackfaceCulling();

            continue;
        }

        const scale = vehicleart.heroes[p.kind].scale;

        if (p.body == .panel) {
            rlgl.rlDisableBackfaceCulling();
            vehicleart.charred(r, sets[p.kind].models[p.part].?, mesh.transform(place(at, p.basis, p.mid.neg()), p.basis, scale), p.tone);
            rlgl.rlEnableBackfaceCulling();

            continue;
        }

        if (vehicleart.wheelOf(cars, p.kind, p.body == .rear)) |m| vehicleart.charred(r, m, mesh.transform(at, p.basis, scale), p.tone);
    }
}

pub const Cut = struct { models: [3]rl.Model, mid: [3]Vec3, half: [3]Vec3 };

pub fn slice(source: rl.Model, z: f32, roof: f32) ?Cut {
    const parts = source.meshes[0..@intCast(source.meshCount)];
    const gpa = std.heap.page_allocator;
    var most: usize = 0;

    for (parts) |m| {
        if (m.vertices == null or m.vaoId == 0 or m.vertexCount > 65535) return null;

        most = @max(most, @as(usize, @intCast(m.triangleCount)));
    }

    if (most == 0) return null;

    const list = gpa.alloc(u16, most * 3) catch return null;
    defer gpa.free(list);

    var out: Cut = .{ .models = @splat(source), .mid = undefined, .half = undefined };

    for (&out.models) |*o| {
        o.meshCount = 0;
        o.meshes = @ptrCast(@alignCast(rl.MemAlloc(@intCast(parts.len * @sizeOf(rl.Mesh))) orelse return null));
        o.meshMaterial = @ptrCast(@alignCast(rl.MemAlloc(@intCast(parts.len * @sizeOf(c_int))) orelse return null));
    }

    for (&out.models, 0..) |*o, part| {
        var low = vec(1e9, 1e9, 1e9);
        var high = vec(-1e9, -1e9, -1e9);

        for (parts, 0..) |m, i| {
            var count: usize = 0;

            for (0..@intCast(m.triangleCount)) |t| {
                var mid: Vec3 = .{};

                for (0..3) |k| {
                    const v = corner(m, t, k) * 3;

                    mid = mid.add(vec(m.vertices[v], m.vertices[v + 1], m.vertices[v + 2]).scale(1.0 / 3.0));
                }

                const tear = 0.9 * @sin(mid.y * 1.7) + 0.6 * @sin(mid.x * 2.9 + 1) + 0.5 * @sin(mid.y * 4.3 + mid.x);
                const own: usize = if (mid.y > roof + tear * 0.2) 2 else if (mid.z > z + tear) 0 else 1;

                if (own != part) continue;

                low = vec(@min(low.x, mid.x), @min(low.y, mid.y), @min(low.z, mid.z));
                high = vec(@max(high.x, mid.x), @max(high.y, mid.y), @max(high.z, mid.z));

                for (0..3) |k| {
                    list[count] = @intCast(corner(m, t, k));
                    count += 1;
                }
            }

            if (count == 0) continue;

            const piece = borrowed(m, list[0..count]) orelse return null;
            const at: usize = @intCast(o.meshCount);

            o.meshes[at] = piece;
            o.meshMaterial[at] = source.meshMaterial[i];
            o.meshCount += 1;
        }

        out.mid[part] = low.add(high).scale(0.5);
        out.half[part] = high.sub(low).scale(0.5);
    }

    return out;
}

pub fn fling(model: rl.Model, mid: Vec3, half: Vec3, at: Vec3, b: Basis, vel: Vec3, spin: f32, stay_hot: f32) void {
    const axis = vec(vel.z, 0.35 * vel.length(), -vel.x);

    throw(.{ .body = .loose, .loose = model, .mid = mid, .half = half, .pos = place(at, b, mid), .vel = vel, .basis = b, .axis = if (axis.length() > 0.01) axis.normalize() else math.up, .spin = spin, .hot = stay_hot, .tone = 90 });
}

pub fn forgetLoose() void {
    for (&pieces) |*p| {
        if (p.body == .loose) p.active = false;
    }
}

pub fn dropHalf(m: rl.Model) void {
    for (m.meshes[0..@intCast(m.meshCount)]) |part| rl.UnloadMesh(part);

    rl.MemFree(m.meshes);
    rl.MemFree(m.meshMaterial);
}
