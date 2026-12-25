const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const game_mod = @import("game.zig");
const battle = @import("battle.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const gfx = @import("gfx.zig");
const gunart = @import("gunart.zig");
const mesh = @import("mesh.zig");
const models_mod = @import("models.zig");
const occlude = @import("occlude.zig");
const palette = @import("palette.zig");
const pvs = @import("pvs.zig");
const render = @import("render.zig");

const math = shared.math;
const movement = shared.movement;
const terrain = shared.terrain;
const Vec3 = math.Vec3;
const Basis = mesh.Basis;
const Builder = mesh.Builder;
const Game = game_mod.Game;

const plane_scale: f32 = 0.95;
const cells = 9;
const slices = 3;
const ribs = 7;
const half_span: f32 = 4;
const chord: f32 = 2.9;
const arc: f32 = 0.66;
const lift: f32 = 6.4;
const loot_reach: f32 = 75;
const canopy_reach: f32 = 600;
const wall_reach: f32 = 420;
const wall_tall: f32 = 70;
const wall_piece: f32 = 6;
const fine_ground: f32 = 400;
const dyes = [_][2][3]f32{
    .{ .{ 214, 120, 44 }, .{ 226, 216, 190 } },
    .{ .{ 92, 106, 66 }, .{ 52, 60, 46 } },
    .{ .{ 58, 86, 118 }, .{ 196, 200, 196 } },
    .{ .{ 150, 122, 84 }, .{ 92, 74, 54 } },
};

var plane: [3]?rl.Model = @splat(null);
var built = false;
var canopies: [dyes.len]rl.Mesh = undefined;
var cords: rl.Mesh = undefined;
var supplies: [4]?rl.Model = @splat(null);

fn vec(x: f32, y: f32, z: f32) Vec3 {
    return .{ .x = x, .y = y, .z = z };
}

fn hash(x: f32, y: f32, z: f32) f32 {
    const s = @sin(x * 12.9898 + y * 47.31 + z * 78.233) * 43758.5453;

    return s - @floor(s);
}

fn noise(p: Vec3) f32 {
    const c: Vec3 = .{ .x = @floor(p.x), .y = @floor(p.y), .z = @floor(p.z) };
    const f: Vec3 = .{ .x = p.x - c.x, .y = p.y - c.y, .z = p.z - c.z };
    const u: Vec3 = .{ .x = f.x * f.x * (3 - 2 * f.x), .y = f.y * f.y * (3 - 2 * f.y), .z = f.z * f.z * (3 - 2 * f.z) };
    var out: f32 = 0;

    for (0..8) |k| {
        const x: f32 = @floatFromInt(k & 1);
        const y: f32 = @floatFromInt(k >> 1 & 1);
        const z: f32 = @floatFromInt(k >> 2 & 1);
        const w = (if (x > 0) u.x else 1 - u.x) * (if (y > 0) u.y else 1 - u.y) * (if (z > 0) u.z else 1 - u.z);

        out += w * hash(c.x + x, c.y + y, c.z + z);
    }

    return out;
}

fn dyed(rgb: [3]f32, p: Vec3, k: f32) palette.Rgb {
    const soft = noise(p.scale(1.3)) * 0.6 + noise(p.scale(4.1)) * 0.4;
    const v = k * (0.84 + 0.3 * soft);

    return .{
        @intFromFloat(std.math.clamp(rgb[0] * v, 0, 255)),
        @intFromFloat(std.math.clamp(rgb[1] * v, 0, 255)),
        @intFromFloat(std.math.clamp(rgb[2] * v * (0.97 + 0.06 * soft), 0, 255)),
    };
}

fn foil(v: f32) f32 {
    return 0.42 * (1.48 * @sqrt(v) - 0.63 * v - 1.75 * v * v + 1.42 * v * v * v - 0.52 * v * v * v * v);
}

fn skinAt(s: f32, v: f32, top: bool) Vec3 {
    const u = s / @as(f32, cells * slices) * 2 - 1;
    const in_cell = @mod(s / slices, 1);
    const puff = @sin(in_cell * std.math.pi);
    const turn = u * arc;
    const radius = half_span / arc;
    const swell = 1 - 0.3 * u * u;
    const depth = if (top) foil(v) * swell + puff * 0.13 * (1 - v * 0.6) else -0.05 * swell - puff * 0.05 * (1 - v);
    const r = radius + depth;
    const sweep = u * u * 0.22;

    return .{ .x = @sin(turn) * r, .y = lift + @cos(turn) * r - radius - v * 0.24, .z = chord * (0.5 - v) - sweep };
}

fn normalAt(s: f32, v: f32, top: bool) Vec3 {
    const e: f32 = 0.12;
    const dv: f32 = 0.03;
    const across = skinAt(@min(s + e, cells * slices), v, top).sub(skinAt(@max(s - e, 0), v, top));
    const along = skinAt(s, @min(v + dv, 1), top).sub(skinAt(s, @max(v - dv, 0), top));
    const n = across.cross(along).normalize();

    return if ((n.y > 0) == top) n else n.neg();
}

fn weave(b: *Builder, dye: [2][3]f32) void {
    for ([_]bool{ true, false }) |top| {
        for (0..cells * slices) |i| {
            const cell = i / slices;
            const rgb = if (cell == 0 or cell == cells - 1 or cell == cells / 2) dye[1] else dye[0];

            for (0..ribs) |j| {
                var p: [4]Vec3 = undefined;
                var n: [4]Vec3 = undefined;
                var c: [4]palette.Rgb = undefined;

                for ([_][2]usize{ .{ 0, 0 }, .{ 1, 0 }, .{ 1, 1 }, .{ 0, 1 } }, 0..) |at, k| {
                    const s: f32 = @floatFromInt(i + at[0]);
                    const share = @as(f32, @floatFromInt(j + at[1])) / ribs;
                    const v = share * share * 0.45 + share * 0.55;
                    const seam: f32 = if ((i + at[0]) % slices == 0) 0.74 else 1;
                    const hem: f32 = if (v > 0.98) 0.82 else 1;

                    p[k] = skinAt(s, v, top);
                    n[k] = normalAt(s, @max(v, 0.03), top);
                    c[k] = dyed(rgb, p[k], seam * hem * @as(f32, if (top) 1 else 0.62));
                }

                b.shadedQuad(p, n, c, if (top) math.up else math.up.neg());
            }

            const lip = [4]Vec3{ skinAt(@floatFromInt(i), 0, false), skinAt(@floatFromInt(i + 1), 0, false), skinAt(@floatFromInt(i + 1), 0.05, true), skinAt(@floatFromInt(i), 0.05, true) };
            const dark = dyed(dye[0], lip[0], 0.24);
            const mid = dyed(dye[0], lip[2], 0.4);

            b.shadedQuad(lip, @splat(vec(0, 0, 1)), .{ dark, dark, mid, mid }, vec(0, 0, 1));
        }

        for ([_]f32{ 0, cells * slices }) |s| {
            const out = vec(if (s == 0) -1 else 1, -0.3, 0);

            if (!top) continue;

            for (0..ribs) |j| {
                const v0 = @as(f32, @floatFromInt(j)) / ribs;
                const v1 = @as(f32, @floatFromInt(j + 1)) / ribs;
                const q = [4]Vec3{ skinAt(s, v0, false), skinAt(s, v1, false), skinAt(s, v1, true), skinAt(s, v0, true) };

                b.shadedQuad(q, @splat(out.normalize()), .{ dyed(dye[1], q[0], 0.7), dyed(dye[1], q[1], 0.7), dyed(dye[1], q[2], 0.9), dyed(dye[1], q[3], 0.9) }, out);
            }
        }
    }
}

fn cord(b: *Builder, from: Vec3, to: Vec3, radius: f32, rgb: [3]f32) void {
    const way = to.sub(from).normalize();
    const side = way.cross(vec(0.3, 0.1, 1)).normalize();
    const other = way.cross(side);

    for (0..3) |k| {
        const a0 = @as(f32, @floatFromInt(k)) * std.math.tau / 3;
        const a1 = a0 + std.math.tau / 3.0;
        const d0 = side.scale(@cos(a0)).add(other.scale(@sin(a0)));
        const d1 = side.scale(@cos(a1)).add(other.scale(@sin(a1)));
        const c = dyed(rgb, from, 1);
        const e = dyed(rgb, to, 0.8);

        b.shadedQuad(.{ from.add(d0.scale(radius)), from.add(d1.scale(radius)), to.add(d1.scale(radius)), to.add(d0.scale(radius)) }, .{ d0, d1, d1, d0 }, .{ c, c, e, e }, d0.add(d1));
    }
}

fn rig(b: *Builder) void {
    for ([_]f32{ -1, 1 }) |side| {
        const shoulder = vec(side * 0.19, 1.42, 0.02);
        const front = vec(side * 0.36, 2.35, 0.14);
        const back = vec(side * 0.36, 2.35, -0.16);

        cord(b, shoulder, front, 0.02, .{ 58, 58, 52 });
        cord(b, shoulder, back, 0.02, .{ 58, 58, 52 });

        for (0..5) |k| {
            const s = @as(f32, @floatFromInt(k)) * slices;
            const at = if (side < 0) s else cells * slices - s;

            for ([_]f32{ 0.08, 0.36 }) |v| cord(b, front, skinAt(at, v, false), 0.009, .{ 214, 208, 190 });
            for ([_]f32{ 0.64, 0.92 }) |v| cord(b, back, skinAt(at, v, false), 0.009, .{ 214, 208, 190 });
        }
    }
}

pub fn ensure() void {
    if (built) return;

    built = true;
    load();

    for (&canopies, dyes) |*c, dye| {
        var b: Builder = .{};

        weave(&b, dye);
        c.* = b.finish();
    }

    var lines: Builder = .{};

    rig(&lines);
    cords = lines.finish();
}

fn partPath(buf: []u8, part: []const u8) ?[:0]const u8 {
    var name: [64]u8 = undefined;
    const path = assets.file(buf, std.fmt.bufPrint(&name, "air/duskwing/{s}.glb", .{part}) catch return null);

    return if (assets.exists(path)) path else null;
}

fn load() void {
    for (&supplies, [_][]const u8{ "ammo", "bandage", "light", "heavy" }) |*slot, item| {
        var name: [64]u8 = undefined;
        var buf: [512]u8 = undefined;
        const path = assets.file(&buf, std.fmt.bufPrint(&name, "supply/{s}.glb", .{item}) catch continue);

        if (!assets.exists(path)) continue;

        const m = rl.LoadModel(path.ptr);

        if (m.meshCount == 0) continue;

        rl.GenTextureMipmaps(&m.materials[@intCast(m.meshMaterial[0])].maps[0].texture);
        rl.SetTextureFilter(m.materials[@intCast(m.meshMaterial[0])].maps[0].texture, rl.TEXTURE_FILTER_TRILINEAR);
        mesh.dropCpu(m);
        slot.* = m;
    }

    for ([_][]const u8{ "body", "body.lod1", "body.lod2" }, 0..) |part, i| {
        var buf: [512]u8 = undefined;
        const path = partPath(&buf, part) orelse continue;
        const m = rl.LoadModel(path.ptr);

        if (m.meshCount == 0) continue;

        if (i == 0) etc.apply(m, path) else if (plane[0]) |body| {
            const mat = &m.materials[@intCast(m.meshMaterial[0])];

            mat.maps[0].texture = body.materials[@intCast(body.meshMaterial[0])].maps[0].texture;
        }

        mesh.smoothModel(m, 38);
        mesh.dropCpu(m);
        plane[i] = m;
    }
}

fn banked() Basis {
    const f = &battle.state.flight;

    return Basis.yawed(f.heading());
}

fn drawPlane(r: *gfx.Renderer, g: *const Game, eye: Vec3) void {
    const f = &battle.state.flight;

    if (f.over()) return;

    const at = battle.planeAt(g);
    const gap = at.sub(eye).length();

    if (gap > 900 or !gfx.sphereVisible(at, 24)) return;

    const pick: usize = if (gap < 90) 0 else if (gap < 260) 1 else 2;
    const model = plane[pick] orelse plane[0] orelse return;

    r.drawModelLit(model, mesh.transform(at, banked(), plane_scale));
}

pub const Pose = struct { basis: Basis, shift: Vec3 };

pub fn lean(i: usize, yaw: f32) ?Pose {
    const slot = @min(i, game_mod.you);

    if (!battle.active() or !battle.state.live) return null;

    const s = &battle.state.souls[slot];

    if (s.stage != .falling) return null;

    const flat = Basis.yawed(yaw);
    const flatness = (1 - s.fall.bloom) * math.clamp01(s.fall.time * 1.6);
    const push = std.math.clamp(s.fall.vel.dot(flat.z) / shared.battle.dive_drift, -1, 1);
    const side = std.math.clamp(s.fall.vel.dot(flat.x) / shared.battle.dive_drift, -1, 1);
    const pitch = flatness * (1.1 + 0.35 * push) + s.fall.bloom * push * 0.16;
    const sway = s.fall.bloom * 0.03 * @sin(s.fall.time * 1.7 + @as(f32, @floatFromInt(slot)));
    const basis = turned(turned(flat, flat.x, pitch), flat.z, -side * (0.4 * flatness + 0.2 * s.fall.bloom) + sway);
    const hang = 1 + 0.4 * s.fall.bloom;

    return .{ .basis = basis, .shift = math.up.sub(basis.y).scale(hang) };
}

fn turned(b: Basis, axis: Vec3, angle: f32) Basis {
    return .{ .x = spin(b.x, axis, angle), .y = spin(b.y, axis, angle), .z = spin(b.z, axis, angle) };
}

fn spin(v: Vec3, axis: Vec3, angle: f32) Vec3 {
    const c = @cos(angle);

    return v.scale(c).add(axis.cross(v).scale(@sin(angle))).add(axis.scale(axis.dot(v) * (1 - c)));
}

fn drawCanopies(r: *gfx.Renderer, g: *const Game, eye: Vec3) void {
    const alpha = g.accumulator / movement.dt;

    for (&battle.state.souls, 0..) |*s, i| {
        if (s.stage != .falling or s.fall.bloom <= 0.02) continue;

        const own = i == game_mod.you;
        const pos = if (own) g.prev_pos.lerp(g.player.pos, alpha) else g.bots.items[i].prev.lerp(g.bots.items[i].body.pos, alpha);
        const gap = pos.sub(eye).length();

        if (gap > canopy_reach or !gfx.sphereVisible(pos.add(.{ .y = 4 }), 7)) continue;

        const pose = lean(i, if (own) g.yaw else g.bots.items[i].yaw) orelse continue;
        const b = pose.basis;
        const k = s.fall.bloom;
        const open = 0.12 + 0.88 * k * (2 - k);
        const grown: Basis = .{ .x = b.x.scale(open), .y = b.y.scale(0.55 + 0.45 * open), .z = b.z.scale(0.3 + 0.7 * open) };
        const at = mesh.transform(pos.add(pose.shift), grown, 1);

        r.draw(canopies[if (own) 0 else 1 + i % (dyes.len - 1)], at, gap < 60);

        if (gap < 120) r.draw(cords, at, false);
    }
}

fn drawLoot(r: *gfx.Renderer, models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art, eye: Vec3) void {
    const casting = r.phase == .shadow;

    for (battle.state.loot[0..battle.state.count]) |l| {
        if (!l.active) continue;

        const to = l.pos.sub(eye);

        if (@abs(to.x) > loot_reach or @abs(to.z) > loot_reach) continue;

        const gap = to.length();
        const mid = l.pos.add(.{ .y = 0.4 });

        if (gap > loot_reach or (casting and !gfx.inDynamic(mid, 1))) continue;

        if (gap > 3 and !casting and (!gfx.sphereVisible(mid, 1) or !pvs.visible(eye, mid, 1))) continue;

        if (r.phase == .main and gap > 3 and occlude.around(mid, 0.8, 0.6, 1)) continue;

        const face = Basis.yawed(l.phase);

        if (l.item.kind == .gun) {
            const lying: Basis = .{ .x = face.y, .y = face.x.neg(), .z = face.z };

            render.skin = if (gap < 40) l.item.rarity else .common;
            render.drawGun(r, models, arts, l.item.weapon, l.pos.add(.{ .y = 0.09 }), lying, 1.35 * render.shownScale(l.item.weapon));
            render.skin = .common;

            if (gap < 45 and !casting) r.draw(models.beams[@backingInt(l.item.rarity)], mesh.transform(l.pos.add(.{ .y = 0.05 }), Basis.world, 0.8), false);

            continue;
        }

        const body = switch (l.item.kind) {
            .ammo => supplies[0],
            .heal => supplies[1],
            else => if (l.item.rarity == .common) supplies[2] else supplies[3],
        } orelse continue;

        r.drawModelLit(body, mesh.transform(l.pos, face, 1));
    }
}

pub fn draw(r: *gfx.Renderer, models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art, g: *const Game, eye: Vec3) void {
    if (battle.airborne()) render.chunk_near = fine_ground else if (render.chunk_near == fine_ground) render.chunk_near = 140;

    if (!battle.active() or !battle.state.live) return;

    ensure();

    r.setDetailMode(0);
    r.setSurface(.{ .roughness = 0.55 });
    drawPlane(r, g, eye);
    r.setSurface(.{ .roughness = 0.85 });
    drawCanopies(r, g, eye);
    r.setSurface(.{ .roughness = 0.6 });
    drawLoot(r, models, arts, eye);
}

fn ink(alpha: f32) void {
    rlgl.rlColor4ub(142, 204, 255, @intFromFloat(std.math.clamp(alpha, 0, 1) * 255));
}

fn stain(alpha: f32) void {
    rlgl.rlColor4ub(52, 140, 255, @intFromFloat(std.math.clamp(alpha, 0, 1) * 255));
}

fn footOf(p: Vec3) f32 {
    return @max(terrain.height(p.x, p.z), terrain.waterSurface(p.x, p.z) orelse -1e9);
}

pub fn wall(eye: Vec3, time: f32) void {
    if (!battle.active() or !battle.state.live) return;

    const now = battle.state.storm.now();
    const ring = now.circle;

    if (ring.r < 0.2 or ring.r > battle.state.storm.rings[0].r * 0.99) return;

    const whole = std.math.clamp(@round(std.math.tau * ring.r / wall_piece), 20, 4000);
    const step = std.math.tau / whole;
    const near = @min(std.math.tau, 2 * wall_reach / ring.r);
    const count: usize = @intFromFloat(@min(whole, @ceil(near * 2 / step)));
    const middle = @round(std.math.atan2(eye.x - ring.x, eye.z - ring.z) / step);
    const first = middle - @as(f32, @floatFromInt(count / 2));
    var p1 = vec(ring.x + @sin(first * step) * ring.r, 0, ring.z + @cos(first * step) * ring.r);
    var g1 = footOf(p1);

    rlgl.rlSetTexture(0);
    rlgl.rlBegin(rlgl.RL_QUADS);

    for (0..count) |i| {
        const a1 = (first + @as(f32, @floatFromInt(i + 1))) * step;
        const p0 = p1;
        const g0 = g1;

        p1 = vec(ring.x + @sin(a1) * ring.r, 0, ring.z + @cos(a1) * ring.r);

        const gap = p0.lerp(p1, 0.5).sub(eye).flatLength();

        g1 = if (gap > wall_reach) g0 else footOf(p1);

        if (gap > wall_reach) continue;

        const far = @min(1, (1 - gap / wall_reach) * 1.6);
        const levels = [_][2]f32{ .{ -1.5, 0.6 }, .{ 0.5, 0.46 }, .{ 9, 0.4 }, .{ 30, 0.3 }, .{ wall_tall, 0 } };

        for (levels[0 .. levels.len - 1], levels[1..]) |low, high| {
            stain(low[1] * far);
            rlgl.rlVertex3f(p0.x, g0 + low[0], p0.z);
            rlgl.rlVertex3f(p1.x, g1 + low[0], p1.z);
            stain(high[1] * far);
            rlgl.rlVertex3f(p1.x, g1 + high[0], p1.z);
            rlgl.rlVertex3f(p0.x, g0 + high[0], p0.z);
        }

        ink(0.85 * far);
        rlgl.rlVertex3f(p0.x, g0 + 0.02, p0.z);
        rlgl.rlVertex3f(p1.x, g1 + 0.02, p1.z);
        rlgl.rlVertex3f(p1.x, g1 + 0.16, p1.z);
        rlgl.rlVertex3f(p0.x, g0 + 0.16, p0.z);

        const rise = @mod(time * 1.6 + @mod(first + @as(f32, @floatFromInt(i)), 3) * 2.1, 6.3);

        ink(0.5 * far * (1 - rise / 6.3));
        rlgl.rlVertex3f(p0.x, g0 + rise, p0.z);
        rlgl.rlVertex3f(p1.x, g1 + rise, p1.z);
        rlgl.rlVertex3f(p1.x, g1 + rise + 0.12, p1.z);
        rlgl.rlVertex3f(p0.x, g0 + rise + 0.12, p0.z);
    }

    rlgl.rlEnd();
}
