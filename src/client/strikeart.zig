const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const gunart = @import("gunart.zig");
const pvs = @import("pvs.zig");

const strike = shared.dronestrike;
const math = shared.math;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Kind = strike.Kind;
const Builder = mesh.Builder;

const slot_count = strike.kind_count + 1;
const tank2_slot = strike.kind_count;
const reach: f32 = 340;
const lod_reach = [_]f32{ 35, 100 };
const max_mats = 24;

const Part = struct {
    lods: [3]?rl.Model = .{ null, null, null },
    maps: ?gfx.CarMaps = null,
    block: ?rl.Mesh = null,
    at: Vec3 = .{},
};

const Art = struct {
    body: Part = .{},
    turret: Part = .{},
    gun: Part = .{},
    tried: bool = false,
};

var arts: [slot_count]Art = @splat(.{});
var names: [max_mats][48]u8 = undefined;
var name_len: [max_mats]usize = @splat(0);
var lod_names: [max_mats][48]u8 = undefined;
var lod_len: [max_mats]usize = @splat(0);

fn folder(slot: usize) []const u8 {
    if (slot == tank2_slot) return "strike_tank2";

    return switch (@as(Kind, @enumFromInt(slot))) {
        .truck => "strike_truck",
        .apc => "strike_apc",
        .tank => "strike_tank",
        .aa => "strike_aa",
        .artillery => "strike_artillery",
        .fuel => "strike_fuel",
    };
}

pub fn slotOf(kind: Kind) usize {
    if (kind == .tank and (shared.terrain.current == .forest or shared.terrain.current == .alpine or shared.terrain.current == .japan)) return tank2_slot;

    return @intFromEnum(kind);
}

fn readNames(path: [:0]const u8, out: *[max_mats][48]u8, lens: *[max_mats]usize) void {
    for (lens) |*n| n.* = 0;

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

        const len = @min(n.string.len, 48);

        @memcpy(out[i][0..len], n.string[0..len]);
        lens[i] = len;
    }
}

fn borrow(full: rl.Model, part: rl.Model) void {
    const count: usize = @intCast(part.materialCount);

    for (1..count) |j| {
        if (j - 1 >= max_mats) break;

        const want = lod_names[j - 1][0..lod_len[j - 1]];

        for (1..@as(usize, @intCast(full.materialCount))) |k| {
            if (k - 1 >= max_mats) break;

            const have = names[k - 1][0..name_len[k - 1]];
            const same = if (want.len > 0) std.mem.eql(u8, have, want) else j == k;

            if (!same) continue;

            for ([_]c_int{ rl.MATERIAL_MAP_ALBEDO, rl.MATERIAL_MAP_NORMAL }) |map| {
                const dst = &part.materials[j].maps[@intCast(map)];
                const src = full.materials[k].maps[@intCast(map)].texture;

                if (dst.texture.id == src.id or src.id == 0) continue;

                dst.texture = src;
            }

            break;
        }
    }
}

fn model(dir: []const u8, name: []const u8, file: []const u8, lod: bool) ?rl.Model {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.glb", .{ dir, name, file }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const m = rl.LoadModel(path.ptr);

    if (m.meshCount == 0) return null;

    etc.apply(m, path);
    gunart.surface(m, path);

    if (lod) readNames(path, &lod_names, &lod_len) else readNames(path, &names, &name_len);

    return m;
}

fn pivot(dir: []const u8, name: []const u8, file: []const u8) ?Vec3 {
    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}/{s}.txt", .{ dir, name, file }, 0) catch return null;

    if (!assets.exists(path)) return null;

    const text = rl.LoadFileText(path.ptr) orelse return null;

    defer rl.UnloadFileText(text);

    var it = std.mem.tokenizeAny(u8, std.mem.span(text), " \r\n\t");
    var v: [3]f32 = undefined;

    for (&v) |*c| c.* = std.fmt.parseFloat(f32, it.next() orelse return null) catch return null;

    return .{ .x = v[0], .y = v[1], .z = v[2] };
}

fn loadPart(dir: []const u8, name: []const u8, base: []const u8) Part {
    var p: Part = .{};
    var buf: [64]u8 = undefined;
    const full = model(dir, name, base, false) orelse return p;

    for (1..@as(usize, @intCast(full.materialCount))) |j| {
        const t = full.materials[j].maps[rl.MATERIAL_MAP_ALBEDO].texture;

        if (t.id > 0) rl.SetTextureFilter(t, rl.TEXTURE_FILTER_ANISOTROPIC_4X);
    }

    p.lods[0] = full;

    for (1..3) |l| {
        const file = std.fmt.bufPrint(&buf, "{s}.lod{d}", .{ base, l }) catch continue;

        if (model(dir, name, file, true)) |m| {
            borrow(full, m);
            p.lods[l] = m;
        }
    }

    p.maps = gfx.CarMaps.load(dir, name, base);

    for (p.lods) |m| {
        if (m) |x| mesh.dropCpu(x);
    }

    return p;
}

fn box(b: *Builder, paint: shared.map.Paint, lo: Vec3, hi: Vec3) void {
    b.paint(paint);
    b.bevelBox(lo, hi, 0.06);
}

fn wheel(b: *Builder, x: f32, z: f32, r: f32) void {
    b.paint(.dark);
    b.cylinder(.{ .x = x - 0.18, .y = r, .z = z }, .{ .x = x + 0.18, .y = r, .z = z }, r, 12, true);
}

fn blockBody(kind: Kind, tank_green: bool) rl.Mesh {
    var b: Builder = .{};
    const hull: shared.map.Paint = if (tank_green) .green else .olive;

    switch (kind) {
        .truck => {
            box(&b, .olive, .{ .x = -1.2, .y = 0.7, .z = -3.6 }, .{ .x = 1.2, .y = 2.5, .z = -1.8 });
            box(&b, .dark, .{ .x = -1.0, .y = 1.7, .z = -3.65 }, .{ .x = 1.0, .y = 2.3, .z = -3.55 });
            box(&b, .olive, .{ .x = -1.25, .y = 0.7, .z = -1.7 }, .{ .x = 1.25, .y = 1.3, .z = 3.4 });
            box(&b, .tan, .{ .x = -1.2, .y = 1.3, .z = -1.6 }, .{ .x = 1.2, .y = 3.0, .z = 3.3 });

            for ([_]f32{ -2.8, 0.9, 2.4 }) |z| {
                wheel(&b, -1.15, z, 0.55);
                wheel(&b, 1.15, z, 0.55);
            }
        },
        .apc => {
            box(&b, .olive, .{ .x = -1.4, .y = 0.6, .z = -3.2 }, .{ .x = 1.4, .y = 2.1, .z = 3.2 });
            box(&b, .olive, .{ .x = -1.2, .y = 0.9, .z = -3.9 }, .{ .x = 1.2, .y = 1.9, .z = -3.2 });

            for ([_]f32{ -2.2, -0.7, 0.8, 2.3 }) |z| {
                wheel(&b, -1.35, z, 0.6);
                wheel(&b, 1.35, z, 0.6);
            }
        },
        .tank => {
            box(&b, hull, .{ .x = -1.7, .y = 0.5, .z = -3.9 }, .{ .x = 1.7, .y = 1.6, .z = 3.6 });
            box(&b, .dark, .{ .x = -1.85, .y = 0.0, .z = -3.7 }, .{ .x = -1.25, .y = 1.0, .z = 3.5 });
            box(&b, .dark, .{ .x = 1.25, .y = 0.0, .z = -3.7 }, .{ .x = 1.85, .y = 1.0, .z = 3.5 });
        },
        .aa => {
            box(&b, .dark, .{ .x = -1.8, .y = 0, .z = -1.8 }, .{ .x = 1.8, .y = 0.35, .z = 1.8 });
            box(&b, .olive, .{ .x = -0.7, .y = 0.35, .z = -0.7 }, .{ .x = 0.7, .y = 1.0, .z = 0.7 });
        },
        .artillery => {
            box(&b, .olive, .{ .x = -1.0, .y = 0.6, .z = -1.0 }, .{ .x = 1.0, .y = 1.1, .z = 1.2 });
            box(&b, .dark, .{ .x = -0.9, .y = 0.1, .z = 1.0 }, .{ .x = -0.6, .y = 0.4, .z = 3.6 });
            box(&b, .dark, .{ .x = 0.6, .y = 0.1, .z = 1.0 }, .{ .x = 0.9, .y = 0.4, .z = 3.6 });
            wheel(&b, -1.15, 0.2, 0.6);
            wheel(&b, 1.15, 0.2, 0.6);
        },
        .fuel => {
            box(&b, .dark, .{ .x = -1.3, .y = 0, .z = -2.8 }, .{ .x = 1.3, .y = 0.5, .z = 2.8 });
            b.paint(.steel);
            b.cylinder(.{ .y = 1.9, .z = -2.6 }, .{ .y = 1.9, .z = 2.6 }, 1.4, 18, true);
            b.paint(.red);
            b.cylinder(.{ .y = 1.9, .z = -2.65 }, .{ .y = 1.9, .z = -2.6 }, 0.5, 12, true);
        },
    }

    return b.finish();
}

fn blockTurret(kind: Kind, tank_green: bool) ?rl.Mesh {
    var b: Builder = .{};

    switch (kind) {
        .apc => {
            box(&b, .olive, .{ .x = -0.6, .y = 0, .z = -0.6 }, .{ .x = 0.6, .y = 0.5, .z = 0.6 });
            b.paint(.dark);
            b.cylinder(.{ .y = 0.25, .z = -0.5 }, .{ .y = 0.25, .z = -2.0 }, 0.07, 8, true);
        },
        .tank => {
            box(&b, if (tank_green) .green else .olive, .{ .x = -1.3, .y = 0, .z = -1.6 }, .{ .x = 1.3, .y = 0.85, .z = 1.6 });
            b.paint(.dark);
            b.cylinder(.{ .y = 0.45, .z = -1.5 }, .{ .y = 0.45, .z = -5.6 }, 0.13, 10, true);
        },
        .aa => {
            box(&b, .olive, .{ .x = -0.8, .y = 0, .z = -0.7 }, .{ .x = 0.8, .y = 0.9, .z = 0.9 });
            b.paint(.dark);
            b.cylinder(.{ .x = -0.35, .y = 0.55, .z = -0.6 }, .{ .x = -0.35, .y = 0.55, .z = -3.2 }, 0.08, 8, true);
            b.cylinder(.{ .x = 0.35, .y = 0.55, .z = -0.6 }, .{ .x = 0.35, .y = 0.55, .z = -3.2 }, 0.08, 8, true);
        },
        .artillery => {
            box(&b, .olive, .{ .x = -0.4, .y = -0.3, .z = -0.6 }, .{ .x = 0.4, .y = 0.3, .z = 0.6 });
            b.paint(.dark);
            b.cylinder(.{ .z = -0.5 }, .{ .z = -4.4 }, 0.12, 10, true);
        },
        else => return null,
    }

    return b.finish();
}

fn turretSpot(kind: Kind) Vec3 {
    return switch (kind) {
        .apc => .{ .y = 2.1, .z = 0.3 },
        .tank => .{ .y = 1.6, .z = 0.3 },
        .aa => .{ .y = 1.0 },
        .artillery => .{ .y = 1.3, .z = 0.1 },
        else => .{},
    };
}

pub fn load(kind: Kind) void {
    const slot = slotOf(kind);
    const a = &arts[slot];

    if (a.tried) return;

    a.tried = true;

    var dir_buf: [512]u8 = undefined;
    const dir = assets.dir(&dir_buf, "cars");
    const name = folder(slot);
    const green = slot == tank2_slot;

    a.body = loadPart(dir, name, "body");
    a.turret = loadPart(dir, name, "turret");
    a.gun = loadPart(dir, name, "gun");

    if (a.body.lods[0] == null) {
        a.body.block = blockBody(kind, green);
        a.turret.block = blockTurret(kind, green);
    }

    a.turret.at = pivot(dir, name, "turret") orelse turretSpot(kind);
    a.gun.at = pivot(dir, name, "gun") orelse .{};
}

pub fn prepare(f: *const strike.Field) void {
    for (f.targets[0..f.count]) |t| {
        if (t.used) load(t.kind);
    }
}

fn yawBasis(yaw: f32) Basis {
    return Basis.yawed(yaw + std.math.pi);
}

fn pitched(b: Basis, pitch: f32) Basis {
    const c = @cos(pitch);
    const s = @sin(pitch);

    return .{ .x = b.x, .y = b.y.scale(c).add(b.z.scale(s)), .z = b.z.scale(c).sub(b.y.scale(s)) };
}

fn place(p: Vec3, b: Basis, local: Vec3) Vec3 {
    return p.add(b.x.scale(local.x)).add(b.y.scale(local.y)).add(b.z.scale(local.z));
}

fn charred(r: *gfx.Renderer, m: rl.Model, transform: rl.Matrix) void {
    var saved: [64]rl.Color = undefined;
    const n: usize = @min(64, @as(usize, @intCast(m.materialCount)));

    for (0..n) |i| {
        saved[i] = m.materials[i].maps[0].color;
        m.materials[i].maps[0].color = .{ .r = 74, .g = 66, .b = 60, .a = saved[i].a };
    }

    r.drawModelLit(m, transform);

    for (0..n) |i| m.materials[i].maps[0].color = saved[i];
}

fn drawPart(r: *gfx.Renderer, p: *const Part, lod: usize, transform: rl.Matrix, dead: bool) void {
    if (p.lods[0]) |full| {
        const m = p.lods[@min(lod, 2)] orelse p.lods[1] orelse full;

        if (dead) return charred(r, m, transform);

        gfx.car_look = .{ 1, 1, 1, 1 };

        if (p.maps) |*maps| return r.drawCar(m, transform, maps);

        r.gunMaps(true);
        r.drawAuthoredModel(m, transform);
        r.gunMaps(false);

        return;
    }

    if (p.block) |m| r.draw(m, transform, true);
}

pub fn draw(r: *gfx.Renderer, f: *const strike.Field, eye: Vec3) void {
    r.fillBoost(gfx.vehicle_fill);

    defer r.fillBoost(1);

    for (f.targets[0..f.count]) |*t| {
        if (!t.used or t.escaped) continue;

        const s = strike.spec(t.kind);
        const c = t.center();
        const d = c.sub(eye).length();

        if (d > reach) continue;
        if (!gfx.sphereVisible(c, s.radius * 1.6)) continue;
        if (r.phase == .main and !pvs.visible(eye, c, s.radius * 1.6)) continue;

        const a = &arts[slotOf(t.kind)];

        if (!a.tried) continue;

        const lod: usize = if (d < lod_reach[0]) 0 else if (d < lod_reach[1]) 1 else 2;
        const sink: f32 = if (t.dead) @min(0.35, t.burn * 0.1) else 0;
        var body = yawBasis(t.yaw);

        if (t.dead) body = pitched(body, 0.06);

        const at = t.pos.sub(.{ .y = sink });

        drawPart(r, &a.body, lod, mesh.transform(at, body, 1), t.dead);

        if (lod >= 2 and !t.dead and a.turret.lods[0] != null) continue;

        const turn = if (t.dead) t.yaw + 0.5 else t.aim_yaw;
        const top = place(at, body, a.turret.at);
        var turret = yawBasis(turn);

        if (a.gun.lods[0] == null and a.gun.block == null) turret = pitched(turret, if (t.dead) -0.1 else t.aim_pitch);

        drawPart(r, &a.turret, lod, mesh.transform(top, turret, 1), t.dead);

        if (a.gun.lods[0] != null) drawPart(r, &a.gun, lod, mesh.transform(place(top, turret, a.gun.at), pitched(turret, if (t.dead) -0.1 else t.aim_pitch), 1), t.dead);
    }
}
