const std = @import("std");
const rl = @import("raylib");
const shared = @import("shared");
const assets = @import("assets.zig");
const fx_mod = @import("fx.zig");
const game_mod = @import("game.zig");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const ride = @import("ride.zig");
const soldier = @import("soldier.zig");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const Quat = rl.Quaternion;

pub const first: u8 = shared.robots.first_look;

comptime {
    for (shared.characters.wire_ids) |id| std.debug.assert(id < first);
}
pub const names = [_][:0]const u8{ "trooper", "heavy", "runner" };
pub const titles = shared.robots.names;
pub const trooper: u8 = first;
pub const heavy: u8 = first + 1;
pub const runner: u8 = first + 2;

pub const Body = struct {
    size: f32,
    gun: f32 = 1,
    lean: f32 = 0,
    arms: f32 = 0,
    legs: f32 = 0,
    drop: f32 = 0,
    sling: f32 = 0,
    cheek: f32 = 1,
    fore: f32 = 0,
    blades: bool = false,
    lens: Vec3,
    glare: f32 = 0.07,
};

const plain: Body = .{ .size = soldier.scale, .lens = .{} };

const bodies = [names.len]Body{
    .{ .size = 1.0, .lens = .{ .y = 0.156, .z = 0.12 } },
    .{ .size = 1.24, .gun = 1.42, .lean = 0.04, .arms = 0.105, .legs = 0.05, .lens = .{ .y = 0.051, .z = 0.215 }, .sling = 0.15, .cheek = 0, .glare = 0.1 },
    .{ .size = 1.05, .lean = 0.24, .arms = -0.058, .fore = 0.041, .drop = 0.085, .blades = true, .lens = .{ .y = 0.115, .z = 0.114 }, .sling = 0.03, .cheek = 0.4, .glare = 0.08 },
};

pub fn isRobot(look: usize) bool {
    return look >= first and look < first + names.len;
}

pub fn bodyOf(look: usize) *const Body {
    return if (isRobot(look)) &bodies[look - first] else &plain;
}

pub fn sizeOf(look: usize) f32 {
    return bodyOf(look).size;
}

pub var alarm: [17]?f32 = @splat(null);

const Eye = struct {
    heat: f32 = 0,
    power: f32 = 1,
    at: Vec3 = .{},
    front: Vec3 = .{ .z = 1 },
    glare: f32 = 0,
    far: f32 = 0,
    lit: bool = false,
    fresh: u8 = 0,
};

var eyes: [17]Eye = @splat(.{});
var glows: [names.len]?rl.Model = @splat(null);

pub fn sensorAt(slot: usize) ?Vec3 {
    const e = eyes[slot % eyes.len];

    return if (e.fresh > 0) e.at else null;
}

pub fn load(dir: []const u8, i: usize) void {
    if (glows[i] != null) return;

    var buf: [512]u8 = undefined;
    const path = std.fmt.bufPrintSentinel(&buf, "{s}/{s}.glow.glb", .{ dir, names[i] }, 0) catch return;

    if (!assets.exists(path)) return;

    const model = rl.LoadModel(path.ptr);

    if (model.meshCount == 0 or model.materialCount < 2 or model.boneMatrices == null) {
        rl.UnloadModel(model);

        return;
    }

    model.materials[1].maps[rl.MATERIAL_MAP_ALBEDO].color = .{ .r = 20, .g = 9, .b = 4, .a = 255 };
    model.materials[1].maps[rl.MATERIAL_MAP_ROUGHNESS].value = 0.35;
    mesh.dropCpu(model);
    glows[i] = model;
}

pub fn tick(slot: usize, look: usize, b: game_mod.Bot, dt: f32) void {
    const e = &eyes[slot % eyes.len];

    e.fresh -|= 1;

    if (!isRobot(look)) {
        if (e.fresh != 0 or e.lit) e.* = .{};

        return;
    }

    const want: f32 = alarm[slot % alarm.len] orelse if (b.seen > 0 or b.shot > 0) 1 else 0;

    e.heat += (shared.math.clamp01(want) - e.heat) * (1 - @exp(-dt * 11));

    if (b.dead < 0) {
        e.power = 1;

        return;
    }

    const t = b.dead;
    const beat = @sin(t * 61) + @sin(t * 37 + 1.3);

    e.power = if (t > 1.15) 0 else (1 - t / 1.15) * @as(f32, if (beat > 0.1) 1 else 0.12);
}

fn hue(heat: f32) [3]f32 {
    return .{ 1, 0.47 - 0.42 * heat, 0.07 - 0.04 * heat };
}

fn qrot(q: Quat, p: Vec3) Vec3 {
    const u: Vec3 = .{ .x = q.x, .y = q.y, .z = q.z };
    const c = u.cross(p).scale(2);

    return p.add(c.scale(q.w)).add(u.cross(c));
}

fn since(joint: rl.Transform, bind: rl.Transform) Quat {
    const a = joint.rotation;
    const b = bind.rotation;

    return .{
        .x = -a.w * b.x + a.x * b.w - a.y * b.z + a.z * b.y,
        .y = -a.w * b.y + a.x * b.z + a.y * b.w - a.z * b.x,
        .z = -a.w * b.z - a.x * b.y + a.y * b.x + a.z * b.w,
        .w = a.w * b.w + a.x * b.x + a.y * b.y + a.z * b.z,
    };
}

pub fn shine(r: *gfx.Renderer, slot: usize, look: usize, bones: [*c]rl.Matrix, world: rl.Matrix, joint: rl.Transform, bind: rl.Transform, pos: Vec3, basis: Basis, eye: Vec3) void {
    if (!isRobot(look) or r.phase != .main) return;

    const e = &eyes[slot % eyes.len];
    const body = bodyOf(look);
    const turned = since(joint, bind);
    const local = vec(joint.translation);
    const at = local.add(qrot(turned, body.lens)).scale(body.size);
    const front = qrot(turned, .{ .z = 1 });

    e.at = pos.add(basis.x.scale(at.x)).add(basis.y.scale(at.y)).add(basis.z.scale(at.z));
    e.front = basis.x.scale(front.x).add(basis.y.scale(front.y)).add(basis.z.scale(front.z));
    e.far = e.at.sub(eye).length();
    e.glare = body.glare;
    e.fresh = 2;
    e.lit = e.power > 0.02;

    if (bones == null or e.power < 0.02 or e.far > 13) return;

    var model = glows[look - first] orelse return;
    const c = hue(e.heat);
    const map = &model.materials[1].maps[rl.MATERIAL_MAP_EMISSION];

    map.color = .{ .r = @intFromFloat(c[0] * 255), .g = @intFromFloat(c[1] * 255), .b = @intFromFloat(c[2] * 255), .a = 255 };
    map.value = 2.6 * e.power;
    model.boneMatrices = bones;
    r.drawAuthoredModel(model, world);
}

pub fn flares(fx: fx_mod.Fx, v: fx_mod.View) void {
    for (&eyes) |*e| {
        if (e.fresh == 0 or !e.lit) continue;

        const to = v.eye.sub(e.at);
        const far = @max(to.length(), 0.1);
        const facing = e.front.dot(to.scale(1 / far));

        if (facing <= 0.05) continue;

        const c = hue(e.heat);
        const k = @min(1, facing * 1.6) * e.power;
        const away = std.math.clamp((far - 9) / 9, 0, 1);
        const size = @max(e.glare * (0.8 + 0.5 * e.heat), far * (0.0075 + 0.006 * away));
        const tint = [3]f32{ c[0] * 255, c[1] * 255, c[2] * 255 };

        fx_mod.sprite(fx, v, e.at.add(to.scale(0.05 / far)), size, tint, (0.34 + 0.22 * e.heat + 0.3 * away) * k);
    }
}

pub fn widen(sk: *const ride.Skeleton, bind: []const rl.Transform, joints: []rl.Transform, look: usize, part: enum { arms, legs }) void {
    const body = bodyOf(look);
    const pair: struct { roots: [2]usize, by: f32, fore: f32 = 0, from: usize } = switch (part) {
        .arms => .{ .roots = .{ sk.arms[0].root, sk.arms[1].root }, .by = body.arms, .fore = body.fore, .from = sk.chest },
        .legs => .{ .roots = .{ sk.legs[0].root, sk.legs[1].root }, .by = body.legs, .from = sk.hips },
    };

    if (pair.by == 0) return;

    const turned = since(joints[pair.from], bind[pair.from]);

    for (pair.roots, [2]f32{ 1, -1 }) |root, side| {
        const by = qrot(turned, .{ .x = side * pair.by, .z = pair.fore });
        var rest = sk.under[root];

        while (rest != 0) : (rest &= rest - 1) {
            const p = &joints[@ctz(rest)].translation;

            p.x += by.x;
            p.y += by.y;
            p.z += by.z;
        }
    }
}

fn qmul(a: Quat, b: Quat) Quat {
    return .{
        .x = a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y,
        .y = a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
        .z = a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w,
        .w = a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z,
    };
}

fn vec(p: rl.Vector3) Vec3 {
    return .{ .x = p.x, .y = p.y, .z = p.z };
}

fn pitch(angle: f32) Quat {
    return .{ .x = @sin(angle * 0.5), .y = 0, .z = 0, .w = @cos(angle * 0.5) };
}

fn place(sk: *const ride.Skeleton, bind: []const rl.Transform, joints: []rl.Transform, bone: usize, turned: Quat, at: Vec3) void {
    const old = since(joints[bone], bind[bone]);
    const step = qmul(turned, .{ .x = -old.x, .y = -old.y, .z = -old.z, .w = old.w });
    const from = vec(joints[bone].translation);
    var rest = sk.under[bone];

    while (rest != 0) : (rest &= rest - 1) {
        const p = &joints[@ctz(rest)];
        const to = at.add(qrot(step, vec(p.translation).sub(from)));

        p.translation = .{ .x = to.x, .y = to.y, .z = to.z };
        p.rotation = qmul(step, p.rotation);
    }
}

const blade = struct {
    const hip: Vec3 = .{ .x = 0.018, .y = 0.026, .z = -0.001 };
    const knee: Vec3 = .{ .x = 0.0592, .y = -0.2514 };
    const heel: Vec3 = .{ .y = -0.665, .z = -0.121 };
    const tip: Vec3 = .{ .y = -0.668, .z = -0.036 };
    const middle: Vec3 = .{ .y = -0.33, .z = -0.286 };
    const sole = 0.104;
};

fn flexed(p: Vec3, bend: f32) Vec3 {
    return blade.middle.add(qrot(pitch(-bend), p.sub(blade.middle)));
}

pub fn spring(sk: *const ride.Skeleton, bind: []const rl.Transform, joints: []rl.Transform, look: usize, alive: f32) void {
    const body = bodyOf(look);

    if (!body.blades) return;

    for (joints) |*p| p.translation.y -= body.drop * alive;

    const hips = since(joints[sk.hips], bind[sk.hips]);
    const flip: Quat = .{ .x = -hips.x, .y = -hips.y, .z = -hips.z, .w = hips.w };

    for (sk.legs, [2]f32{ 1, -1 }) |limb, side| {
        const foot = joints[limb.end];
        const turned = since(foot, bind[limb.end]);
        const hip = vec(joints[limb.root].translation).add(qrot(hips, .{ .x = blade.hip.x * side, .y = blade.hip.y, .z = blade.hip.z }));
        const ahead = qrot(turned, .{ .z = 1 });
        const sole = vec(foot.translation).add(.{ .y = body.drop * alive }).add(qrot(turned, .{ .y = -blade.sole, .z = 0.05 })).add(qrot(hips, .{ .x = 0.045 * side }));
        const reach = sole.z - hip.z;
        const compression = alive * std.math.clamp(1 - sole.y / 0.07, 0, 1) * @exp(-(reach - 0.06) * (reach - 0.06) / 0.07);
        const bend = 0.17 * compression;
        var roll: f32 = 0.5;
        var thigh: f32 = 0;
        var shin: f32 = 0;
        var tilt: f32 = 0;

        for (0..3) |_| {
            const touch = flexed(blade.heel.lerp(blade.tip, roll), bend);
            const to = qrot(flip, sole.add(ahead.scale((roll - 0.5) * 0.085)).sub(hip));
            const flat = @sqrt(to.x * to.x + to.y * to.y);
            const wide = std.math.clamp(blade.knee.x * side / @max(flat, 0.1), -0.9, 0.9);

            tilt = std.math.clamp(std.math.atan2(to.x, -to.y) - std.math.asin(wide), -0.7, 0.7);

            const down = @sqrt(@max(flat * flat - blade.knee.x * blade.knee.x, 1e-4));
            const upper = -blade.knee.y;
            const lower = @sqrt(touch.y * touch.y + touch.z * touch.z);
            const span = std.math.clamp(@sqrt(down * down + to.z * to.z), lower - upper + 0.02, lower + upper - 0.002);
            const line = std.math.atan2(to.z, down);
            const open = std.math.acos(std.math.clamp((upper * upper + span * span - lower * lower) / (2 * upper * span), -1, 1));
            const fold = std.math.acos(std.math.clamp((lower * lower + span * span - upper * upper) / (2 * lower * span), -1, 1));

            thigh = -(line + open);
            shin = -(line - fold) + std.math.atan2(touch.z, -touch.y);
            roll = std.math.clamp(0.5 + shin * 2.2, 0, 1);
        }

        const base = qmul(hips, .{ .x = 0, .y = 0, .z = @sin(tilt * 0.5), .w = @cos(tilt * 0.5) });
        const upper = qmul(base, pitch(thigh));
        const lower = qmul(base, pitch(shin));
        const knee = hip.add(qrot(upper, .{ .x = blade.knee.x * side, .y = blade.knee.y }));
        const ankle = vec(bind[limb.end].translation).sub(vec(bind[limb.mid].translation));

        place(sk, bind, joints, limb.root, upper, hip);
        place(sk, bind, joints, limb.mid, lower, knee);
        place(sk, bind, joints, limb.end, qmul(lower, pitch(-bend)), knee.add(qrot(lower, flexed(ankle, bend))));
    }
}
