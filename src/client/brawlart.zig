const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const mesh = @import("mesh.zig");
const gfx = @import("gfx.zig");
const brawl = @import("brawl.zig");
const brawlpose = @import("brawlpose.zig");
const brawlanim = @import("brawlanim.zig");
const render = @import("render.zig");
const gunart = @import("gunart.zig");
const models_mod = @import("models.zig");
const pvs = @import("pvs.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const Tool = shared.brawl.Tool;
const B = mesh.Builder;

const woodgrain: u8 = 11;
const metal: u8 = 3;
const paintmetal: u8 = 15;
const rustplate: u8 = 27;
const fabric: u8 = 7;
const detail: u8 = 0;

var meshes: [shared.brawl.tool_count]?rl.Mesh = @splat(null);

fn taper(b: *B, z0: f32, z1: f32, r0: f32, r1: f32, steps: u32, sides: u32) void {
    var k: u32 = 0;

    while (k < steps) : (k += 1) {
        const a = @as(f32, @floatFromInt(k)) / @as(f32, @floatFromInt(steps));
        const c = @as(f32, @floatFromInt(k + 1)) / @as(f32, @floatFromInt(steps));

        b.cylinder(.{ .z = z0 + (z1 - z0) * a }, .{ .z = z0 + (z1 - z0) * c }, r0 + (r1 - r0) * (a + c) * 0.5, sides, k == 0 or k + 1 == steps);
    }
}

fn wrap(b: *B, z0: f32, z1: f32, r: f32) void {
    b.style = .{ .color = .{ 38, 34, 32 }, .layer = fabric };
    b.cylinder(.{ .z = z0 }, .{ .z = z1 }, r, 8, true);

    var z = z0 + 0.03;

    b.style = .{ .color = .{ 26, 24, 22 }, .layer = fabric };

    while (z < z1 - 0.01) : (z += 0.05) b.cylinder(.{ .z = z }, .{ .z = z + 0.012 }, r + 0.003, 8, false);
}

fn bat() rl.Mesh {
    var b: B = .{};

    wrap(&b, -0.06, 0.2, 0.0185);
    b.style = .{ .color = .{ 120, 84, 52 }, .layer = woodgrain };
    b.cylinder(.{ .z = -0.09 }, .{ .z = -0.06 }, 0.027, 10, true);
    taper(&b, 0.2, 0.52, 0.018, 0.031, 4, 10);
    b.style = .{ .color = .{ 138, 98, 60 }, .layer = woodgrain };
    taper(&b, 0.52, 0.8, 0.032, 0.036, 2, 10);
    b.style = .{ .color = .{ 104, 72, 46 }, .layer = woodgrain };
    b.sphere(.{ .z = 0.8 }, 0.036, 4, 10);
    b.style = .{ .color = .{ 92, 90, 86 }, .layer = metal };

    const nails = [_][3]f32{ .{ 0.03, 0.0, 0.58 }, .{ -0.02, 0.025, 0.64 }, .{ 0.0, -0.034, 0.7 }, .{ 0.026, 0.02, 0.75 }, .{ -0.03, -0.012, 0.69 } };

    for (nails) |n| {
        const out = Vec3{ .x = n[0], .y = n[1] };
        const dir = out.normalize();

        b.cylinder(.{ .x = n[0] * 0.8, .y = n[1] * 0.8, .z = n[2] }, .{ .x = n[0] + dir.x * 0.035, .y = n[1] + dir.y * 0.035, .z = n[2] + 0.01 }, 0.0035, 4, false);
    }

    return b.finish();
}

fn axe() rl.Mesh {
    var b: B = .{};

    wrap(&b, -0.05, 0.16, 0.019);
    b.style = .{ .color = .{ 112, 80, 50 }, .layer = woodgrain };
    b.box(.{ .z = -0.07 }, Basis.world, .{ .x = 0.017, .y = 0.024, .z = 0.025 });
    taper(&b, 0.16, 0.64, 0.019, 0.016, 3, 8);
    b.style = .{ .color = .{ 62, 62, 64 }, .layer = paintmetal };
    b.box(.{ .z = 0.58 }, Basis.world, .{ .x = 0.026, .y = 0.035, .z = 0.05 });
    b.slab(0, &.{ .{ 0.54, 0.03 }, .{ 0.5, 0.11 }, .{ 0.49, 0.19 }, .{ 0.68, 0.19 }, .{ 0.66, 0.11 }, .{ 0.62, 0.03 } }, 0.013, 0.004);
    b.style = .{ .color = .{ 176, 176, 170 }, .layer = metal };
    b.slab(0, &.{ .{ 0.49, 0.185 }, .{ 0.47, 0.22 }, .{ 0.7, 0.22 }, .{ 0.68, 0.185 } }, 0.006, 0.002);
    b.style = .{ .color = .{ 54, 52, 52 }, .layer = paintmetal };
    b.slab(0, &.{ .{ 0.55, -0.03 }, .{ 0.57, -0.09 }, .{ 0.6, -0.09 }, .{ 0.61, -0.03 } }, 0.016, 0.004);

    return b.finish();
}

fn hammer() rl.Mesh {
    var b: B = .{};

    wrap(&b, -0.05, 0.18, 0.02);
    b.style = .{ .color = .{ 186, 132, 40 }, .layer = paintmetal };
    taper(&b, 0.18, 0.62, 0.02, 0.018, 3, 8);
    b.style = .{ .color = .{ 70, 70, 72 }, .layer = rustplate };
    b.box(.{ .z = 0.66 }, Basis.world, .{ .x = 0.055, .y = 0.11, .z = 0.055 });
    b.style = .{ .color = .{ 96, 96, 98 }, .layer = metal };
    b.box(.{ .y = 0.12, .z = 0.66 }, Basis.world, .{ .x = 0.05, .y = 0.012, .z = 0.05 });
    b.box(.{ .y = -0.12, .z = 0.66 }, Basis.world, .{ .x = 0.05, .y = 0.012, .z = 0.05 });
    b.style = .{ .color = .{ 52, 52, 54 }, .layer = metal };
    b.box(.{ .z = 0.6 }, Basis.world, .{ .x = 0.03, .y = 0.03, .z = 0.012 });

    return b.finish();
}

fn sword() rl.Mesh {
    var b: B = .{};

    wrap(&b, -0.04, 0.12, 0.016);
    b.style = .{ .color = .{ 70, 64, 56 }, .layer = paintmetal };
    b.sphere(.{ .z = -0.06 }, 0.026, 4, 8);
    b.box(.{ .z = 0.135 }, Basis.world, .{ .x = 0.018, .y = 0.09, .z = 0.014 });
    b.style = .{ .color = .{ 150, 152, 150 }, .layer = metal };
    b.slab(0, &.{ .{ 0.15, -0.024 }, .{ 0.8, -0.02 }, .{ 0.9, 0.0 }, .{ 0.8, 0.02 }, .{ 0.15, 0.024 } }, 0.006, 0.003);
    b.style = .{ .color = .{ 112, 114, 112 }, .layer = metal };
    b.slab(0, &.{ .{ 0.16, -0.006 }, .{ 0.76, -0.004 }, .{ 0.76, 0.004 }, .{ 0.16, 0.006 } }, 0.0075, 0.001);

    return b.finish();
}

fn chain() rl.Mesh {
    var b: B = .{};

    wrap(&b, -0.05, 0.1, 0.022);

    var k: u32 = 0;

    while (k < 12) : (k += 1) {
        const z = 0.1 + @as(f32, @floatFromInt(k)) * 0.05;
        const turned = k % 2 == 0;
        const half: Vec3 = if (turned) .{ .x = 0.006, .y = 0.019, .z = 0.03 } else .{ .x = 0.019, .y = 0.006, .z = 0.03 };

        b.style = .{ .color = if (k % 3 == 0) .{ 84, 76, 70 } else .{ 104, 100, 96 }, .layer = rustplate };
        b.box(.{ .z = z + 0.03 }, Basis.world, half);
    }

    b.style = .{ .color = .{ 70, 66, 62 }, .layer = rustplate };
    b.box(.{ .z = 0.72 }, Basis.world, .{ .x = 0.03, .y = 0.03, .z = 0.035 });

    return b.finish();
}

pub fn preload() void {
    if (meshes[@backingInt(Tool.bat)] == null) load();
}

pub fn pickups(r: *gfx.Renderer, models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art, eye: Vec3, time: f32) void {
    if (r.phase == .shadow) return;

    for (brawl.field.onRoad(), 0..) |p, k| {
        if (!p.ready()) continue;

        const centre = p.pos.add(.{ .y = 0.82 });
        const gap = centre.sub(eye).length();
        if (gap > 80 or (gap > 6 and (!gfx.sphereVisible(centre, 1.2) or !pvs.visible(eye, centre, 1)))) continue;

        const turn = Basis.yawed(time * 1.9 + @as(f32, @floatFromInt(k)) * 1.7);
        const bob: Vec3 = .{ .y = @sin(time * 2.4 + @as(f32, @floatFromInt(k))) * 0.07 };

        if (r.phase == .main and gap < 55) r.draw(models.beams[tier(p.tool)], mesh.transform(p.pos.add(.{ .y = 0.47 * ring_size + 0.04 }), Basis.world, ring_size), false);

        if (p.tool.gun()) {
            const weapon = p.tool.weapon();
            const z = turn.z.scale(0.93).add(.{ .y = 0.36 }).normalize();
            const basis: Basis = .{ .x = turn.x, .y = z.cross(turn.x).normalize(), .z = z };
            const box = arts[weapon].box;
            const middle: f32 = if (box) |b| (b.min.z + b.max.z) * 0.5 else -0.25;

            render.drawGunBare(r, models, arts, weapon, centre.add(bob).sub(z.scale(middle * gun_pickup_size)), basis, gun_pickup_size, false);

            continue;
        }

        preload();

        const m = meshes[@backingInt(p.tool)] orelse continue;
        const along = turn.z.scale(0.72).add(.{ .y = 0.69 }).normalize();
        const x = turn.x;
        const y = along.cross(x).normalize();

        r.draw(m, mesh.transform(centre.add(bob).sub(along.scale(0.38 * pickup_size)), .{ .x = x, .y = y, .z = along }, pickup_size), true);
    }
}

pub fn tier(tool: Tool) usize {
    if (!tool.gun()) return 1;

    const weight = shared.brawl.gunSpec(tool).rarity;

    return if (weight >= 5) 0 else if (weight >= 3) 1 else if (weight >= 2) 2 else if (weight >= 1) 3 else 4;
}

pub fn rockets(r: *gfx.Renderer, models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art, ahead: f32, time: f32) void {
    for (brawl.field.rockets) |rocket| {
        if (!rocket.active) continue;

        const k = shared.math.clamp01(ahead / shared.movement.dt);
        const at = rocket.prev.lerp(rocket.pos, k);

        render.drawRocketAt(r, models, arts, at, rocket.vel.normalize(), time * 14);
    }
}

const pickup_size: f32 = 1.65;
const gun_pickup_size: f32 = 1.5;
const ring_size: f32 = 1.7;

pub var loaded = false;
pub var job: ?brawlpose.Job = null;
pub var racing = false;
pub var look: usize = 0;

pub fn load() void {
    meshes[@backingInt(Tool.bat)] = bat();
    meshes[@backingInt(Tool.axe)] = axe();
    meshes[@backingInt(Tool.hammer)] = hammer();
    meshes[@backingInt(Tool.sword)] = sword();
    meshes[@backingInt(Tool.chain)] = chain();
}

pub var back_at: Vec3 = .{};
pub var origin_at: Vec3 = .{};
pub var joints_at: [brawlpose.joint_count]Vec3 = @splat(.{});

const Arms = struct { models: *const models_mod.Models, arts: *const [shared.weapons.count]gunart.Art };

pub var guns: ?Arms = null;

fn drawGun(r: *gfx.Renderer, slot: usize, grips: [2]Vec3, basis: Basis, f: shared.brawl.Fighter) void {
    const g = brawlpose.grip(slot);
    const arms = guns orelse return;

    if (!g.held or gfx.pixelSize(grips[g.hand], 0.35) < 8) return;

    const local = brawlpose.barrel(slot);
    const dir = basis.x.scale(local.x).add(basis.y.scale(local.y)).add(basis.z.scale(local.z)).normalize();
    const weapon = f.tool.weapon();
    const mounted = shared.brawl.gunSpec(f.tool).pose == .shoulder;
    const shoulder = joints_at[brawlanim.index(-1) * 4];
    const held = if (mounted) render.shoulderGun(arms.arts, weapon, look, shoulder, basis.x.neg(), dir).held else render.heldGun(arms.arts, weapon, grips[g.hand].add(basis.y.scale(0.015)), dir);
    const size = render.raceScale(weapon);
    const player = slot == shared.race.player_slot;

    if (brawlpose.work(slot)) |w| {
        const turned: Basis = .{ .x = placed(basis, w.basis.x), .y = placed(basis, w.basis.y), .z = placed(basis, w.basis.z) };
        const at: render.Held = if (w.fixed) .{ .origin = back_at.add(placed(basis, w.origin)), .basis = turned, .muzzle = held.muzzle } else render.seatedGun(arms.arts, weapon, grips[g.hand].add(basis.y.scale(0.015)), turned);
        const near = player or gfx.pixelSize(back_at, 1) >= parts_pixels;

        render.drawReloadGun(r, arms.models, arms.arts, weapon, at, w.job.kind, w.job.pose, near);
    } else {
        render.barrel_turn = brawlpose.barrelTurn(slot);
        defer render.barrel_turn = 0;

        render.drawGunBare(r, arms.models, arms.arts, weapon, held.origin, held.basis, size, player);

        if (f.rounds() > 0) render.drawLoaded(r, arms.arts, weapon, held.origin, held.basis, size);
    }

    if (r.phase == .main) brawlpose.muzzle(slot, held.muzzle, back_at);
}

const parts_pixels: f32 = 70;

fn placed(basis: Basis, v: Vec3) Vec3 {
    return basis.x.scale(v.x).add(basis.y.scale(v.y)).add(basis.z.scale(v.z));
}

fn tipAt(t: Tool) f32 {
    return switch (t) {
        .bat => 0.82,
        .chain => 0.76,
        .axe => 0.7,
        .hammer => 0.7,
        .sword => 0.9,
        else => 0,
    };
}

pub fn draw(r: *gfx.Renderer, slot: usize, grips: [2]Vec3, basis: Basis) void {
    const f = brawl.fighter(slot);

    brawlpose.body(slot, look, origin_at, back_at, joints_at);

    if (r.phase == .shadow) return;

    if (f.tool.gun() and !f.out) drawGun(r, slot, grips, basis, f);

    if (brawlpose.tangled(slot)) return;

    const h = brawl.held(slot, basis.x, basis.y, basis.z) orelse return;

    if (h.carried and f.tool == shared.brawl.boomer) return;

    if (meshes[@backingInt(Tool.bat)] == null) load();

    const m = meshes[@backingInt(h.tool)] orelse return;
    const at = if (h.carried) back_at.sub(basis.z.scale(0.2)).sub(basis.y.scale(0.2)).sub(basis.x.scale(h.side * 0.16)) else grips[h.hand];

    if (gfx.pixelSize(at, 0.9) < (if (h.carried) @as(f32, 32) else 12)) return;

    const up = basis.y.sub(h.dir.scale(basis.y.dot(h.dir)));
    const y = if (up.length() > 0.05) up.normalize() else basis.z;
    const x = y.cross(h.dir).normalize();

    r.draw(m, mesh.transform(at, .{ .x = x, .y = y, .z = h.dir }, 1), true);

    if (!h.carried and r.phase == .main) brawlpose.track(slot, back_at, at.add(h.dir.scale(0.1)), at.add(h.dir.scale(tipAt(h.tool))));
}
