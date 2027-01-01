const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const rm = @import("raymath");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const assets = @import("assets.zig");
const etc = @import("etc.zig");
const gunmag = @import("gunmag.zig");
const settings = @import("settings.zig");
const soldier = @import("soldier.zig");

const weapons = shared.weapons;
const Vec3 = shared.math.Vec3;

pub const Pose = enum { grip_r, guard_l, cup_l, fist_r, mag_l, grip_low_r, pistol_r, vgrip_l, guard_liner, stock_r };

pub fn left(pose: Pose) bool {
    return switch (pose) {
        .grip_r, .fist_r, .grip_low_r, .pistol_r, .stock_r => false,
        else => true,
    };
}

pub fn wrist(pose: Pose) Vec3 {
    // Wrist pivots for the full-body carry sockets in weapon coordinates.
    return switch (pose) {
        .grip_r, .grip_low_r, .pistol_r, .stock_r => .{ .x = 0.0550, .y = -0.0324, .z = 0.0367 },
        .guard_l => .{ .x = -0.0490, .y = -0.0330, .z = 0.0560 },
        .guard_liner => .{ .x = -0.0470, .y = -0.0390, .z = 0.0720 },
        .vgrip_l => .{ .x = -0.0550, .y = -0.0324, .z = 0.0367 },
        .cup_l => .{ .x = -0.0560, .y = -0.0300, .z = 0.0280 },
        .fist_r => .{ .x = 0.0169, .y = -0.0618, .z = 0.0040 },
        .mag_l => .{ .x = -0.0330, .y = -0.0120, .z = 0.0700 },
    };
}

pub const Palm = struct { fingers: Vec3, thumb: Vec3 };

// Metacarpal and thumb-side axes from the same poses as the wrist pivots.
pub fn palm(pose: Pose) Palm {
    return switch (pose) {
        .guard_l => .{ .fingers = .{ .x = 0.7330, .y = 0.1882, .z = -0.6537 }, .thumb = .{ .x = -0.6801, .y = 0.1842, .z = -0.7096 } },
        .guard_liner => .{ .fingers = .{ .x = 0.6778, .y = 0.1595, .z = -0.7177 }, .thumb = .{ .x = -0.6917, .y = 0.4693, .z = -0.5490 } },
        .cup_l => .{ .fingers = .{ .x = -0.0540, .y = -0.4722, .z = -0.8798 }, .thumb = .{ .x = 0.2414, .y = 0.8488, .z = -0.4704 } },
        .vgrip_l => .{ .fingers = .{ .x = 0.3429, .y = -0.2589, .z = -0.9030 }, .thumb = .{ .x = 0.1866, .y = 0.9609, .z = -0.2047 } },
        .fist_r => .{ .fingers = .{ .x = -0.3397, .y = 0.9285, .z = -0.1502 }, .thumb = .{ .x = 0.1470, .y = -0.1053, .z = -0.9835 } },
        else => .{ .fingers = .{ .x = -0.3429, .y = -0.2589, .z = -0.9030 }, .thumb = .{ .x = -0.1866, .y = 0.9609, .z = -0.2047 } },
    };
}

pub fn pivot(pose: Pose) Vec3 {
    return binds[@backingInt(pose)].joint;
}

pub const Rim = struct { at: Vec3, axis: Vec3 };

pub fn rim(pose: Pose) Rim {
    return rims[@backingInt(pose)];
}

pub fn bentRim(pose: Pose, shoulder: Vec3, pole: Vec3, stocked: f32, follow: f32) Rim {
    const bind = binds[@backingInt(pose)];
    const still = rims[@backingInt(pose)];
    const parts = bend(bind, shoulder, pole, stocked, follow);
    const turned = @as(*const rm.Matrix, @ptrCast(&parts[1])).*;
    const k = smooth((still.at.sub(bind.joint).dot(bind.axis) + 0.008) / 0.118);
    const at = rm.Vector3Transform(v3(still.at), turned);
    const tip = rm.Vector3Transform(v3(still.at.add(still.axis)), turned);
    const moved: Vec3 = .{ .x = at.x, .y = at.y, .z = at.z };
    const ahead: Vec3 = .{ .x = tip.x, .y = tip.y, .z = tip.z };

    return .{ .at = still.at.lerp(moved, k), .axis = still.axis.lerp(ahead.sub(moved), k).normalize() };
}

pub fn wristAxis(pose: Pose) Vec3 {
    return binds[@backingInt(pose)].axis;
}

pub fn wristJoint(pose: Pose) Vec3 {
    return binds[@backingInt(pose)].joint;
}

pub const Matrix = rl.Matrix;

pub fn reached(pose: Pose, fore: Vec3, shoulder: Vec3) [3]Matrix {
    const bind = binds[@backingInt(pose)];
    const bent = bind.joint.add(fore.scale(forearm));
    const upper = shoulder.sub(bent);

    return .{
        mesh.identity,
        segment(bind.joint, bind.joint, bind.axis, fore, bind.seam, 1),
        segment(bind.joint.add(bind.axis.scale(forearm)), bent, bind.axis, upper.normalize(), null, 1),
    };
}

pub fn guard(h: Hold) Pose {
    return if (h.slim) .guard_liner else .guard_l;
}

pub fn grip(h: Hold) Pose {
    return if (h.stock) .stock_r else .grip_r;
}

pub fn hilt(weapon: usize) Vec3 {
    return if (std.mem.eql(u8, weapons.specs[weapon].name, "Scimitar")) .{ .y = 0.215 } else .{};
}

pub const Haft = struct { at: Vec3, along: Vec3, seat: Vec3 };

pub fn haft(weapon: usize) ?Haft {
    const name = weapons.specs[weapon].name;

    if (std.mem.eql(u8, name, "Scimitar")) return .{ .at = .{ .y = 0.214, .z = 0.082 }, .along = .{ .y = -0.347, .z = -0.938 }, .seat = .{ .x = -0.004, .y = 0.0085, .z = -0.0031 } };
    if (std.mem.eql(u8, name, "Machete")) return .{ .at = .{ .y = -0.019, .z = 0.033 }, .along = .{ .y = 0.177, .z = -0.984 }, .seat = .{ .x = -0.004, .y = 0.0019, .z = -0.0007 } };

    return null;
}

pub const model_rake: f32 = 16.0 * std.math.pi / 180.0;

pub const Hold = struct {
    grip: Vec3,
    rake: f32,
    fore: Vec3,
    fps_fore_setback: f32 = 0,
    hip_offset: Vec3 = .{},
    hip_shift: Vec3 = .{},
    tuck: f32 = 0,
    support: Pose = .guard_l,
    slim: bool = false,
    stock: bool = false,
    vertical: bool = false,
    under: ?Vec3 = null,
    fore_rake: f32 = model_rake,
};

pub var holds: [weapons.count]?Hold = @splat(null);
pub const Adjustment = struct { grip: Vec3 = .{}, fore: Vec3 = .{}, rake: f32 = 0, fore_rake: f32 = 0 };
pub var adjustments: [weapons.count]Adjustment = @splat(.{});
pub var log = false;

pub fn adjusted(weapon: usize) ?Hold {
    var h = holds[weapon] orelse return null;
    const a = adjustments[weapon];
    h.grip = h.grip.add(a.grip);
    h.fore = h.fore.add(a.fore);
    h.rake += a.rake;
    h.fore_rake += a.fore_rake;
    return h;
}

const files = [_][:0]const u8{
    "characters/vmhand_grip_r.glb",   "characters/vmhand_guard_l.glb", "characters/vmhand_cup_l.glb",
    "characters/vmhand_fist_r.glb",   "characters/vmhand_mag_l.glb",   "characters/vmhand_grip_low_r.glb",
    "characters/vmhand_pistol_r.glb", "characters/vmhand_vgrip_l.glb", "characters/vmhand_guard_liner.glb",
    "characters/vmhand_stock_r.glb",
};
const pose_count = files.len;

var models: [pose_count]rl.Model = undefined;
var rigs: [pose_count]?Sleeve = @splat(null);
var state: enum { untried, ready, missing } = .untried;
var texture: ?rl.Texture2D = null;
var mask: ?rl.Texture2D = null;
var mean = [3]f32{ 0.5, 0.5, 0.5 };

const Sleeve = struct { joint: Vec3, axis: Vec3, seam: ?Vec3 };

const binds = [pose_count]Sleeve{
    .{ .joint = .{ .x = 0.0585, .y = -0.0523, .z = 0.0849 }, .axis = .{ .x = 0.3519, .y = -0.3820, .z = 0.8545 }, .seam = .{ .x = -0.0343, .y = 0.9994, .z = -0.0067 } },
    .{ .joint = .{ .x = -0.1040, .y = -0.0057, .z = 0.0697 }, .axis = .{ .x = -0.7232, .y = -0.4520, .z = 0.5223 }, .seam = .{ .x = -0.4222, .y = 0.7847, .z = -0.4538 } },
    .{ .joint = .{ .x = -0.0676, .y = -0.0747, .z = 0.0576 }, .axis = .{ .x = -0.3995, .y = -0.4494, .z = 0.7990 }, .seam = .{ .x = -0.1896, .y = 0.9710, .z = 0.1452 } },
    .{ .joint = .{ .x = 0.0491, .y = 0.1164, .z = -0.0440 }, .axis = .{ .x = 0.3505, .y = 0.8211, .z = 0.4506 }, .seam = .{ .x = -0.1611, .y = 0.0890, .z = -0.9829 } },
    .{ .joint = .{ .x = -0.0626, .y = -0.0775, .z = 0.0772 }, .axis = .{ .x = -0.4508, .y = -0.6411, .z = 0.6211 }, .seam = .{ .x = -0.1550, .y = 0.8941, .z = 0.4201 } },
    .{ .joint = .{ .x = 0.0426, .y = -0.0736, .z = 0.0942 }, .axis = .{ .x = 0.2999, .y = -0.5199, .z = 0.7998 }, .seam = .{ .x = 0.0112, .y = 0.9940, .z = 0.1089 } },
    .{ .joint = .{ .x = 0.0454, .y = -0.0397, .z = 0.0913 }, .axis = .{ .x = 0.2009, .y = -0.4620, .z = 0.8638 }, .seam = .{ .x = 0.0206, .y = 0.9993, .z = 0.0318 } },
    .{ .joint = .{ .x = -0.0633, .y = -0.0657, .z = 0.0869 }, .axis = .{ .x = -0.4194, .y = -0.5792, .z = 0.6990 }, .seam = .{ .x = 0.0193, .y = 0.9772, .z = 0.2114 } },
    .{ .joint = .{ .x = -0.0983, .y = -0.0280, .z = 0.0673 }, .axis = .{ .x = -0.7232, .y = -0.4520, .z = 0.5223 }, .seam = .{ .x = -0.3112, .y = 0.9350, .z = -0.1699 } },
    .{ .joint = .{ .x = 0.0562, .y = -0.0809, .z = 0.0710 }, .axis = .{ .x = 0.3563, .y = -0.4581, .z = 0.8144 }, .seam = .{ .x = -0.2053, .y = 0.3481, .z = 0.9147 } },
};

const rims = [pose_count]Rim{
    .{ .at = .{ .x = 0.0643, .y = -0.0609, .z = 0.0995 }, .axis = .{ .x = 0.1092, .y = 0.0377, .z = 0.9933 } },
    .{ .at = .{ .x = -0.1147, .y = -0.0156, .z = 0.0792 }, .axis = .{ .x = -0.791, .y = -0.0191, .z = 0.6115 } },
    .{ .at = .{ .x = -0.0739, .y = -0.0854, .z = 0.0696 }, .axis = .{ .x = -0.2761, .y = -0.1493, .z = 0.9495 } },
    .{ .at = .{ .x = 0.0553, .y = 0.1304, .z = -0.0342 }, .axis = .{ .x = 0.0409, .y = 0.9971, .z = 0.0645 } },
    .{ .at = .{ .x = -0.0706, .y = -0.09, .z = 0.086 }, .axis = .{ .x = -0.2608, .y = -0.4131, .z = 0.8725 } },
    .{ .at = .{ .x = 0.0473, .y = -0.0846, .z = 0.1078 }, .axis = .{ .x = 0.0665, .y = -0.0916, .z = 0.9936 } },
    .{ .at = .{ .x = 0.0489, .y = -0.0499, .z = 0.1059 }, .axis = .{ .x = 0.0142, .y = -0.0046, .z = 0.9999 } },
    .{ .at = .{ .x = -0.07, .y = -0.0776, .z = 0.0986 }, .axis = .{ .x = -0.2031, .y = -0.1786, .z = 0.9627 } },
    .{ .at = .{ .x = -0.11, .y = -0.037, .z = 0.0759 }, .axis = .{ .x = -0.6842, .y = -0.0555, .z = 0.7272 } },
    .{ .at = .{ .x = 0.0609, .y = -0.088, .z = 0.0863 }, .axis = .{ .x = 0.2708, .y = -0.8071, .z = 0.5247 } },
};

const forearm: f32 = 0.255;
const upper_arm: f32 = 0.315;
pub const fore_length = forearm;
pub const upper_length = upper_arm;
pub const rim_radius: f32 = 0.044;
pub const swing: f32 = 0.22;
pub const fist_swing: f32 = 0.6;
pub const support_swing_start: f32 = 0.9;
pub var support_swing = support_swing_start;

const Garment = struct { sleeve: [3]f32, palm: ?[3]f32 = null, back: ?[3]f32 = null };

const garments = [soldier.looks.len]Garment{
    .{ .sleeve = .{ 104, 140, 119 } },
    .{ .sleeve = .{ 146, 102, 68 }, .palm = .{ 58, 38, 30 }, .back = .{ 66, 43, 33 } },
    .{ .sleeve = .{ 68, 40, 88 } },
    .{ .sleeve = .{ 78, 53, 53 } },
    .{ .sleeve = .{ 40, 53, 61 } },
    .{ .sleeve = .{ 118, 115, 111 } },
    .{ .sleeve = .{ 74, 60, 50 } },
    .{ .sleeve = .{ 152, 124, 98 }, .palm = .{ 55, 43, 38 }, .back = .{ 63, 49, 43 } },
};

fn dye(rgb: ?[3]f32) [4]f32 {
    const c = rgb orelse return .{ 0, 0, 0, -1 };
    const peak = @max(c[0], c[1], c[2]) / 255;

    return .{ c[0] / 255, c[1] / 255, c[2] / 255, std.math.clamp((peak - 0.55) * 1.9, 0, 0.72) };
}

fn tints(colors: u16) [3][4]f32 {
    const worn = garments[shared.characters.index(settings.character)];
    const chosen = soldier.tints(colors);

    return .{
        if (chosen[0][3] >= 0) chosen[0] else dye(worn.sleeve),
        if (chosen[2][3] >= 0) chosen[2] else dye(worn.palm),
        if (chosen[2][3] >= 0) chosen[2] else dye(worn.back),
    };
}

fn smooth(t: f32) f32 {
    const k = std.math.clamp(t, 0, 1);
    return k * k * (3 - 2 * k);
}

fn bindSleeve(model: rl.Model, bind: Sleeve) bool {
    const indices = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_BONEINDICES;
    const weights = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_BONEWEIGHTS;

    for (model.meshes[0..@intCast(model.meshCount)]) |m| {
        if (m.vaoId == 0 or m.vboId == null or m.vertices == null) return false;
    }

    for (model.meshes[0..@intCast(model.meshCount)]) |m| {
        const n: usize = @intCast(m.vertexCount);
        const ids = std.heap.page_allocator.alloc([4]u8, n) catch return false;
        defer std.heap.page_allocator.free(ids);
        const skin = std.heap.page_allocator.alloc([4]f32, n) catch return false;
        defer std.heap.page_allocator.free(skin);

        for (ids, skin, 0..) |*joints, *w, i| {
            const p: Vec3 = .{ .x = m.vertices[3 * i], .y = m.vertices[3 * i + 1], .z = m.vertices[3 * i + 2] };
            const along = p.sub(bind.joint).dot(bind.axis);
            // Include the cuff lip in the transition. Both meshes receive
            // the same weights through their overlapping wrist seam.
            // Keep the palm rigid at the socket, then distribute the bend
            // along the cuff instead of hinging at the glove edge.
            const sleeve = smooth((along + 0.008) / 0.118);
            const elbow = smooth((along - (forearm - 0.067)) / 0.134);
            joints.* = .{ 0, 1, 2, 0 };
            w.* = .{ 1 - sleeve, sleeve * (1 - elbow), sleeve * elbow, 0 };
        }

        if (!rlgl.rlEnableVertexArray(m.vaoId)) return false;
        m.vboId[indices] = rlgl.rlLoadVertexBuffer(ids.ptr, @intCast(n * @sizeOf([4]u8)), false);
        rlgl.rlSetVertexAttribute(indices, 4, rlgl.RL_UNSIGNED_BYTE, false, 0, 0);
        rlgl.rlEnableVertexAttribute(indices);
        m.vboId[weights] = rlgl.rlLoadVertexBuffer(skin.ptr, @intCast(n * @sizeOf([4]f32)), false);
        rlgl.rlSetVertexAttribute(weights, 4, rlgl.RL_FLOAT, false, 0, 0);
        rlgl.rlEnableVertexAttribute(weights);
        rlgl.rlDisableVertexArray();
        rlgl.rlDisableVertexBuffer();
        if (m.vboId[indices] == 0 or m.vboId[weights] == 0) return false;
    }

    return true;
}

fn v3(v: Vec3) rm.Vector3 {
    return .{ .x = v.x, .y = v.y, .z = v.z };
}

fn projected(v: Vec3, axis: Vec3) Vec3 {
    return v.sub(axis.scale(v.dot(axis))).normalize();
}

fn segment(from: Vec3, to: Vec3, bind_axis: Vec3, axis: Vec3, seam: ?Vec3, stretch: f32) rl.Matrix {
    var q = rm.QuaternionFromVector3ToVector3(v3(bind_axis), v3(axis));
    if (seam) |side| {
        // Register the cuff cross-section to the palm after the forearm
        // swings. This controls pronation as well as the segment direction.
        const old = rm.Vector3RotateByQuaternion(v3(projected(side, bind_axis)), q);
        const wanted = v3(projected(side, axis));
        q = rm.QuaternionMultiply(rm.QuaternionFromVector3ToVector3(old, wanted), q);
    }
    var mat = rm.QuaternionToMatrix(q);
    const extra = axis.scale(stretch - 1);
    const x = extra.scale(bind_axis.x);
    const y = extra.scale(bind_axis.y);
    const z = extra.scale(bind_axis.z);
    mat.m0 += x.x;
    mat.m1 += x.y;
    mat.m2 += x.z;
    mat.m4 += y.x;
    mat.m5 += y.y;
    mat.m6 += y.z;
    mat.m8 += z.x;
    mat.m9 += z.y;
    mat.m10 += z.z;
    const p = rm.Vector3Transform(v3(from), mat);
    mat.m12 = to.x - p.x;
    mat.m13 = to.y - p.y;
    mat.m14 = to.z - p.z;
    return @as(*const rl.Matrix, @ptrCast(&mat)).*;
}

fn bend(bind: Sleeve, shoulder: Vec3, pole: Vec3, stocked: f32, follow: f32) [3]rl.Matrix {
    const joint = bind.joint;
    const reach = shoulder.sub(joint);
    const distance = reach.length();
    const axis = if (distance > 0.0001) reach.scale(1 / distance) else bind.axis;
    // Ease into full extension. A hard clamp makes the elbow flick as
    // movement or a reload takes the shoulder just through the reach limit.
    const start = upper_arm + forearm - 0.065;
    const excess = @max(0, distance - start);
    const d = @max(@abs(upper_arm - forearm) + 0.01, @min(distance, start) + 0.055 * excess / (0.055 + excess));
    var offset = projected(pole, axis);
    if (offset.dot(offset) < 0.5) offset = projected(bind.axis, axis);
    // Select an elbow on the reach circle that follows the authored wrist
    // more closely. Keep a downward pole for stability through other poses.
    if (bind.seam != null and stocked > 0) {
        const wrist_plane = projected(bind.axis, axis);
        const agreement = smooth((wrist_plane.dot(offset) + 0.35) / 0.88);
        offset = offset.lerp(wrist_plane, 0.72 * stocked * agreement).normalize();
    }
    const along = (forearm * forearm - upper_arm * upper_arm + d * d) / (2 * d);
    const elbow = joint.add(axis.scale(along)).add(offset.scale(@sqrt(@max(0, forearm * forearm - along * along))));
    const fore = bind.axis.lerp(elbow.sub(joint).normalize(), follow).normalize();
    const bent = joint.add(fore.scale(forearm));
    const upper = shoulder.sub(bent);
    const span = upper.length();

    return .{
        mesh.identity,
        segment(joint, joint, bind.axis, fore, bind.seam, 1),
        segment(joint.add(bind.axis.scale(forearm)), bent, bind.axis, upper.normalize(), null, std.math.clamp(span / upper_arm, 1, 2.5)),
    };
}

fn load() bool {
    switch (state) {
        .ready => return true,
        .missing => return false,
        .untried => {},
    }

    state = .missing;

    for (files, 0..) |name, i| {
        var buf: [512]u8 = undefined;
        const path = assets.file(&buf, name);

        if (!assets.exists(path)) {
            if (i != @backingInt(Pose.guard_liner)) return false;

            models[i] = models[@backingInt(Pose.guard_l)];
            rigs[i] = rigs[@backingInt(Pose.guard_l)];
            continue;
        }

        const model = rl.LoadModel(path.ptr);

        if (model.meshCount == 0) return false;

        const bind = binds[i];
        if (bindSleeve(model, bind)) rigs[i] = bind;
        mesh.dropCpu(model);
        models[i] = model;
    }

    dress();
    state = .ready;

    return true;
}

pub fn warm() void {
    _ = load();
}

fn loadTexture(comptime stem: []const u8) ?rl.Texture2D {
    var buf: [512]u8 = undefined;
    const path = assets.file(&buf, "characters/" ++ stem ++ if (assets.mobile) ".etc" else ".jpg");

    if (!assets.exists(path)) return null;
    if (assets.mobile) return etc.load(path);

    var t = rl.LoadTexture(path.ptr);

    if (t.id == 0) return null;

    rl.GenTextureMipmaps(&t);
    @import("mips.zig").surface(t);
    if (assets.mobile) rl.SetTextureFilter(t, rl.TEXTURE_FILTER_ANISOTROPIC_8X);

    return t;
}

fn dress() void {
    var dir_buf: [512]u8 = undefined;
    const dir = assets.dir(&dir_buf, "characters");

    texture = loadTexture("vmhands");
    mask = soldier.loadMask(dir, "vmhands");
    mean = soldier.loadMeans(dir, "vmhands");

    const relief = if (assets.mobile) null else loadTexture("vmhands.normal");
    const fallback: rl.Texture2D = .{ .id = rlgl.rlGetTextureIdDefault(), .width = 1, .height = 1, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    for (&models) |*m| {
        for (m.materials[0..@intCast(m.materialCount)]) |*mat| {
            mat.maps[rl.MATERIAL_MAP_ALBEDO].texture = texture orelse fallback;
            if (relief) |t| mat.maps[rl.MATERIAL_MAP_NORMAL].texture = t;
        }
    }
}

pub fn draw(r: *gfx.Renderer, pose: Pose, transform: rl.Matrix, shoulder: Vec3, pole: Vec3, stocked: f32, follow: f32) bool {
    if (!load()) return false;

    show(r, pose, transform, bend(binds[@backingInt(pose)], shoulder, pole, stocked, follow));

    return true;
}

pub fn drawReached(r: *gfx.Renderer, pose: Pose, transform: rl.Matrix, chain: [3]Matrix) bool {
    if (!load()) return false;

    show(r, pose, transform, chain);

    return true;
}

fn show(r: *gfx.Renderer, pose: Pose, transform: rl.Matrix, bones: [3]Matrix) void {
    const tinted = texture != null and mask != null and r.phase != .shadow;
    if (tinted) r.setParts(r.lit_open, mask, tints(settings.outfit()), mean);
    defer if (tinted) soldier.undress(r);

    const i = @backingInt(pose);
    var model = models[i];
    var chain = bones;

    if (rigs[i] != null) {
        if (r.drawHands(model, transform, &chain)) return;
        model.skeleton.boneCount = chain.len;
        model.boneMatrices = &chain;
    }

    r.gloveLight(true);
    defer r.gloveLight(false);
    r.drawModel(model, transform);
}

const slices = 96;

fn isMag(m: rl.Mesh, mag: ?gunmag.Mag) bool {
    const g = mag orelse return false;

    for (g.part.meshes[0..@intCast(g.part.meshCount)]) |p| {
        if (p.vertices == m.vertices) return true;
    }

    return false;
}

fn sliceOf(z: f32, box: rl.BoundingBox) usize {
    const t = (z - box.min.z) / @max(box.max.z - box.min.z, 1e-4);

    return @intFromFloat(std.math.clamp(t * slices, 0, slices - 1));
}

fn zOf(k: usize, box: rl.BoundingBox) f32 {
    return box.min.z + (@as(f32, @floatFromInt(k)) + 0.5) / slices * (box.max.z - box.min.z);
}

fn corner(m: rl.Mesh, t: usize, k: usize) Vec3 {
    const i: usize = if (m.indices != null) m.indices[t * 3 + k] else t * 3 + k;

    return .{ .x = m.vertices[i * 3], .y = m.vertices[i * 3 + 1], .z = m.vertices[i * 3 + 2] };
}

fn visit(body: rl.Model, mag: ?gunmag.Mag, step: f32, ctx: anytype) void {
    for (body.meshes[0..@intCast(body.meshCount)]) |m| {
        if (m.vertices == null or isMag(m, mag)) continue;

        const v = m.vertices[0..@intCast(m.vertexCount * 3)];
        var i: usize = 0;

        while (i < v.len) : (i += 3) ctx.add(.{ .x = v[i], .y = v[i + 1], .z = v[i + 2] });

        for (0..@intCast(m.triangleCount)) |t| {
            const a = corner(m, t, 0);
            const b = corner(m, t, 1);
            const c = corner(m, t, 2);
            const edge = @max(b.sub(a).length(), @max(c.sub(b).length(), a.sub(c).length()));
            const n: usize = @intFromFloat(@min(16, @ceil(edge / step)));

            if (n < 2) continue;

            const nf: f32 = @floatFromInt(n);

            for (0..n + 1) |ii| {
                for (0..n + 1 - ii) |jj| {
                    const u = @as(f32, @floatFromInt(ii)) / nf;
                    const w = @as(f32, @floatFromInt(jj)) / nf;

                    ctx.add(a.add(b.sub(a).scale(u)).add(c.sub(a).scale(w)));
                }
            }
        }
    }
}

const Span = struct {
    mid_y: f32,
    lo: f32 = 1e9,
    hi: f32 = -1e9,

    fn add(s: *Span, p: Vec3) void {
        if (p.y <= s.mid_y) return;

        s.lo = @min(s.lo, p.x);
        s.hi = @max(s.hi, p.x);
    }
};

const Profile = struct {
    box: rl.BoundingBox,
    xc: f32,
    low: [slices]f32 = @splat(1e9),

    fn add(s: *Profile, p: Vec3) void {
        if (@abs(p.x - s.xc) > 0.04) return;

        const k = sliceOf(p.z, s.box);

        s.low[k] = @min(s.low[k], p.y);
    }
};

const Width = struct {
    box: rl.BoundingBox,
    xc: f32,
    low: *const [slices]f32,
    wide: [slices]f32 = @splat(0),

    fn add(s: *Width, p: Vec3) void {
        if (@abs(p.x - s.xc) > 0.04) return;

        const k = sliceOf(p.z, s.box);

        if (p.y <= s.low[k] + 0.025) s.wide[k] = @max(s.wide[k], @abs(p.x - s.xc));
    }
};

const Rear = struct {
    xc: f32,
    y: f32,
    z0: f32,
    z1: f32,
    best: ?f32 = null,

    fn add(s: *Rear, p: Vec3) void {
        if (@abs(p.x - s.xc) > 0.04 or @abs(p.y - s.y) > 0.007 or p.z < s.z0 or p.z > s.z1) return;

        s.best = @max(s.best orelse p.z, p.z);
    }
};

fn rearEdge(body: rl.Model, mag: ?gunmag.Mag, step: f32, xc: f32, y: f32, z0: f32, z1: f32) ?f32 {
    var r: Rear = .{ .xc = xc, .y = y, .z0 = z0, .z1 = z1 };

    visit(body, mag, step, &r);

    return r.best;
}

const Fixed = struct { name: []const u8, hold: Hold };

const fixed = [_]Fixed{
    .{ .name = "Nine", .hold = .{ .grip = .{ .x = 0, .y = 0.022, .z = -0.024 }, .rake = 0.33, .fore = .{ .x = 0, .y = 0.022, .z = -0.124 } } },
    .{ .name = "Hand Cannon", .hold = .{ .grip = .{ .x = 0, .y = 0.022, .z = -0.026 }, .rake = 0.33, .fore = .{ .x = 0, .y = 0.022, .z = -0.126 } } },
    .{ .name = "Wheelgun", .hold = .{ .grip = .{ .x = 0, .y = 0.006, .z = -0.022 }, .rake = 0.42, .fore = .{ .x = 0, .y = 0.006, .z = -0.122 } } },
    .{ .name = "Buzz", .hold = .{ .grip = .{ .x = 0, .y = 0.012, .z = -0.245 }, .rake = 0.5, .fore = .{ .x = 0.002, .y = 0.040, .z = -0.440 }, .hip_shift = .{ .x = -0.02, .y = 0.045 } } },
    .{ .name = "Whip", .hold = .{ .grip = .{ .x = 0.004, .y = 0.075, .z = -0.237 }, .rake = 0.32, .fore = .{ .x = 0.006, .y = 0.035, .z = -0.478 }, .vertical = true, .fore_rake = 0 } },
    .{ .name = "Tri-Shot", .hold = .{ .grip = .{ .x = -0.003, .y = -0.012, .z = -0.312 }, .rake = 0.55, .fore = .{ .x = -0.009, .y = 0.005, .z = -0.560 } } },
    .{ .name = "Liner", .hold = .{
        .grip = .{ .x = -0.004, .y = 0.028, .z = -0.283 },
        .rake = 0.34,
        .fore = .{ .x = 0.002, .y = 0.021, .z = -0.603 },
        .fps_fore_setback = 0.062,
        .hip_offset = .{ .x = 0.024, .y = 0.035, .z = -0.030 },
        .support = .guard_liner,
    } },
    .{ .name = "Brick", .hold = .{ .grip = .{ .x = -0.007, .y = 0.030, .z = -0.260 }, .rake = 0.28, .fore = .{ .x = -0.008, .y = 0.058, .z = -0.550 }, .fps_fore_setback = 0.05, .tuck = 0.032, .slim = true } },
    .{ .name = "Scout Carbine", .hold = .{ .grip = .{ .x = -0.006, .y = 0.002, .z = -0.246 }, .rake = 0.52, .fore = .{ .x = -0.006, .y = 0.012, .z = -0.521 }, .vertical = true, .fore_rake = 0, .hip_shift = .{ .x = 0.01, .y = -0.03, .z = 0.03 } } },
    .{ .name = "Bruiser", .hold = .{ .grip = .{ .x = 0, .y = 0.0478, .z = -0.2291 }, .rake = 0.3735, .fore = .{ .x = -0.011, .y = 0.0563, .z = -0.5539 }, .slim = true } },
    .{ .name = "Relic", .hold = .{ .grip = .{ .x = 0, .y = 0.042, .z = -0.265 }, .rake = 0.5, .fore = .{ .x = 0.002, .y = 0.083, .z = -0.550 }, .slim = true } },
    .{ .name = "Marksman", .hold = .{ .grip = .{ .x = -0.003, .y = 0, .z = -0.160 }, .rake = 0.32, .fore = .{ .x = 0.002, .y = 0.010, .z = -0.520 }, .slim = true } },
    .{ .name = "Tapper", .hold = .{ .grip = .{ .x = -0.004, .y = -0.008, .z = -0.140 }, .rake = 0.52, .fore = .{ .x = -0.004, .y = 0, .z = -0.500 } } },
    .{ .name = "Ranger", .hold = .{ .grip = .{ .x = -0.005, .y = 0, .z = -0.258 }, .rake = 0.2, .fore = .{ .x = -0.003, .y = 0.012, .z = -0.600 } } },
    .{ .name = "Longshot", .hold = .{ .grip = .{ .x = 0, .y = 0, .z = -0.300 }, .rake = 0.25, .fore = .{ .x = -0.008, .y = 0.028, .z = -0.620 } } },
    .{ .name = "Scatter", .hold = .{ .grip = .{ .x = 0.015, .y = 0.012, .z = -0.27 }, .rake = 0.45, .fore = .{ .x = -0.001, .y = 0.018, .z = -0.620 }, .fps_fore_setback = 0.05, .tuck = 0.022, .slim = true, .stock = true } },
    .{ .name = "Breacher", .hold = .{ .grip = .{ .x = 0.006, .y = 0, .z = -0.270 }, .rake = 0.38, .fore = .{ .x = -0.005, .y = 0.010, .z = -0.610 }, .fps_fore_setback = 0.03, .tuck = 0.018, .slim = true } },
    .{ .name = "Chatter", .hold = .{ .grip = .{ .x = 0.005, .y = -0.006, .z = -0.305 }, .rake = 0.45, .fore = .{ .x = 0.003, .y = -0.022, .z = -0.580 } } },
    .{ .name = "Spinner", .hold = .{ .grip = .{ .x = -0.015, .y = 0.035, .z = -0.235 }, .rake = 0.25, .fore = .{ .x = -0.014, .y = 0.025, .z = -0.560 }, .vertical = true, .under = .{ .x = -0.075, .y = -0.1, .z = -0.56 }, .fore_rake = 0 } },
    .{ .name = "Bazooka", .hold = .{ .grip = .{ .x = 0, .y = -0.0065, .z = -0.5318 }, .rake = -0.05, .fore = .{ .x = 0, .y = -0.0065, .z = -0.8118 }, .fps_fore_setback = 0.14, .hip_offset = .{ .y = -0.045 }, .slim = true } },
    .{ .name = "Farsight", .hold = .{ .grip = .{ .x = 0.010, .y = 0.004, .z = -0.29 }, .rake = 0.1, .fore = .{ .x = 0.012, .y = 0.004, .z = -0.66 }, .fps_fore_setback = 0.03, .tuck = 0.034 } },
    .{ .name = "Prism", .hold = .{ .grip = .{ .x = 0, .y = 0.022, .z = -0.115 }, .rake = 0.5, .fore = .{ .x = 0, .y = 0.018, .z = -0.560 }, .hip_shift = .{ .x = 0.06, .y = 0.045, .z = 0.13 } } },
    .{ .name = "Needle", .hold = .{ .grip = .{ .x = 0, .y = 0.030, .z = -0.186 }, .rake = 0.35, .fore = .{ .x = 0, .y = 0.022, .z = -0.365 }, .vertical = true, .fore_rake = 0, .hip_shift = .{ .x = 0.01, .y = 0.06, .z = 0.04 } } },
    .{ .name = "Coil", .hold = .{ .grip = .{ .x = 0, .y = -0.004, .z = -0.240 }, .rake = 0.15, .fore = .{ .x = 0, .y = -0.034, .z = -0.590 }, .hip_shift = .{ .x = -0.02, .y = 0.03 } } },
    .{ .name = "Quartet", .hold = .{ .grip = .{ .x = 0, .y = 0.018, .z = -0.300 }, .rake = 0.55, .fore = .{ .x = 0, .y = -0.016, .z = -0.500 }, .stock = true, .hip_shift = .{ .x = 0.02, .y = -0.05, .z = 0.07 } } },
    .{ .name = "Redline", .hold = .{ .grip = .{ .x = 0, .y = -0.002, .z = -0.214 }, .rake = 0.35, .fore = .{ .x = 0, .y = -0.048, .z = -0.520 }, .hip_shift = .{ .x = -0.03, .y = 0.03, .z = 0.05 } } },
    .{ .name = "Lancet", .hold = .{ .grip = .{ .x = 0, .y = -0.004, .z = -0.380 }, .rake = 0.15, .fore = .{ .x = 0, .y = -0.035, .z = -0.690 }, .hip_shift = .{ .x = 0.01, .y = -0.03, .z = 0.03 } } },
    .{ .name = "Twinrail", .hold = .{ .grip = .{ .x = 0, .y = -0.020, .z = -0.245 }, .rake = 0.4, .fore = .{ .x = 0, .y = -0.082, .z = -0.600 }, .hip_shift = .{ .x = 0.03, .y = -0.05, .z = 0.1 } } },
    .{ .name = "Spark", .hold = .{ .grip = .{ .x = 0, .y = -0.002, .z = -0.018 }, .rake = 0.3, .fore = .{ .x = 0, .y = -0.002, .z = -0.118 } } },
    .{ .name = "Scorch", .hold = .{ .grip = .{ .x = 0, .y = 0.022, .z = -0.285 }, .rake = 0.5, .fore = .{ .x = 0, .y = -0.062, .z = -0.560 }, .hip_shift = .{ .x = 0.03, .y = -0.05, .z = 0.1 } } },
    .{ .name = "Murmur", .hold = .{ .grip = .{ .x = 0, .y = 0.022, .z = -0.060 }, .rake = 0.5, .fore = .{ .x = 0, .y = 0.044, .z = -0.330 }, .vertical = true, .fore_rake = 0, .hip_shift = .{ .x = 0.02, .y = -0.06, .z = 0.09 } } },
    .{ .name = "Zenith", .hold = .{ .grip = .{ .x = 0, .y = -0.014, .z = -0.232 }, .rake = 0.5, .fore = .{ .x = 0, .y = -0.062, .z = -0.580 }, .hip_shift = .{ .x = 0.01, .y = -0.05, .z = 0.05 } } },
    .{ .name = "Harrow", .hold = .{ .grip = .{ .x = 0, .y = -0.028, .z = -0.300 }, .rake = 0.45, .fore = .{ .x = 0, .y = -0.003, .z = -0.640 }, .hip_shift = .{ .x = 0.01, .y = -0.02, .z = 0.03 } } },
};

fn hug(at: Vec3, p: Vec3, size: Vec3) f32 {
    const d = p.sub(at);
    const x = d.x / size.x;
    const y = d.y / size.y;
    const z = d.z / size.z;

    return @exp(-(x * x + y * y + z * z));
}

pub fn contact(weapon: usize, model: rl.Model) void {
    const spec = weapons.specs[weapon];
    const h = adjusted(weapon) orelse return;

    if (spec.class == .melee) return;

    const color = rlgl.RL_DEFAULT_SHADER_ATTRIB_LOCATION_COLOR;

    for (model.meshes[0..@intCast(model.meshCount)]) |m| {
        if (m.vaoId == 0 or m.vboId == null or m.vertices == null or m.colors != null) continue;

        const n: usize = @intCast(m.vertexCount);
        const shade = std.heap.page_allocator.alloc([4]u8, n) catch return;
        defer std.heap.page_allocator.free(shade);

        for (shade, 0..) |*c, i| {
            const p: Vec3 = .{ .x = m.vertices[3 * i], .y = m.vertices[3 * i + 1], .z = m.vertices[3 * i + 2] };
            const grip_at = hug(h.grip.add(.{ .y = 0.004 }), p, .{ .x = 0.09, .y = 0.05, .z = 0.05 });
            const fore_at = if (spec.class == .pistol) 0 else hug(h.fore.add(.{ .y = -0.006, .z = h.fps_fore_setback }), p, .{ .x = 0.09, .y = 0.036, .z = 0.062 });
            const k = 1 - 0.55 * @max(grip_at, fore_at);
            const level: u8 = @intFromFloat(@round(k * 255));
            c.* = .{ level, level, level, 255 };
        }

        if (!rlgl.rlEnableVertexArray(m.vaoId)) return;

        m.vboId[color] = rlgl.rlLoadVertexBuffer(shade.ptr, @intCast(n * @sizeOf([4]u8)), false);
        rlgl.rlSetVertexAttribute(color, 4, rlgl.RL_UNSIGNED_BYTE, true, 0, 0);
        rlgl.rlEnableVertexAttribute(color);
        rlgl.rlDisableVertexArray();
        rlgl.rlDisableVertexBuffer();
    }
}

pub fn measure(weapon: usize, body: rl.Model, box: rl.BoundingBox, spec: weapons.Spec, mag: ?gunmag.Mag) void {
    if (spec.class == .melee) return;

    for (fixed) |f| {
        if (!std.mem.eql(u8, f.name, spec.name)) continue;

        holds[weapon] = f.hold;

        return;
    }

    const len = box.max.z - box.min.z;

    if (len < 0.05) return;

    const step = len / slices;
    var span_x: Span = .{ .mid_y = (box.min.y + box.max.y) / 2 };

    visit(body, mag, step, &span_x);

    const xc = if (span_x.hi > span_x.lo) (span_x.lo + span_x.hi) / 2 else 0;
    var profile: Profile = .{ .box = box, .xc = xc };

    visit(body, mag, step, &profile);

    const low = &profile.low;
    const pistol = spec.class == .pistol;
    const from: usize = if (pistol) slices * 3 / 10 else slices / 4;
    const to: usize = if (pistol) slices else slices * 82 / 100;

    var width: Width = .{ .box = box, .xc = xc, .low = low };

    visit(body, mag, step, &width);

    const wide = &width.wide;

    var narrow: ?usize = null;
    var any = from;

    for (from..to) |k| {
        if (low[k] < low[any]) any = k;

        if (wide[k] > 0.026) continue;

        if (narrow == null or low[k] < low[narrow.?]) narrow = k;
    }

    const deepest = narrow orelse any;
    const bottom = low[deepest];

    if (bottom > 1e8) {
        if (log) std.debug.print("HOLD {s} no vertices\n", .{spec.name});

        return;
    }

    var top: f32 = -1e9;
    const reach: usize = @intFromFloat(@min(24.0, 0.06 / len * slices));

    for (deepest -| reach..@min(slices, deepest + reach + 1)) |k| {
        if (low[k] < 1e8) top = @max(top, low[k]);
    }

    top = std.math.clamp(top, bottom + 0.05, bottom + 0.11);

    const span = top - bottom;
    const hi_y = top - span * 0.35;
    const lo_y = bottom + span * 0.2;
    const cut = top - span * 0.2;
    var first = deepest;
    var last = deepest;

    while (first > from and low[first - 1] <= cut) first -= 1;

    while (last + 1 < to and low[last + 1] <= cut) last += 1;

    const za = zOf(first, box) - step;
    const zb = zOf(last, box) + step;
    const hi_z = rearEdge(body, mag, step, xc, hi_y, za, zb) orelse zOf(last, box);
    const lo_z = rearEdge(body, mag, step, xc, lo_y, za, zb) orelse zOf(last, box);
    const rake = std.math.clamp(std.math.atan2(lo_z - hi_z, hi_y - lo_y), -0.05, 0.6);
    const back = hi_z + (hi_z - lo_z) / @max(hi_y - lo_y, 0.01) * (top - hi_y);
    var fore_z = back - if (spec.class == .launcher) 0.28 else std.math.clamp(0.5 * (back - box.min.z), 0.17, 0.4);

    if (mag) |g| {
        if (spec.class != .launcher and @abs(fore_z - g.seat.z) < 0.09) fore_z = g.seat.z - 0.09;
    }

    fore_z = @max(fore_z, box.min.z + 0.05);

    var under: f32 = 1e9;
    const fk = sliceOf(fore_z, box);

    for (fk -| 1..@min(slices, fk + 2)) |k| under = @min(under, low[k]);

    if (under > 1e8) under = bottom + span;

    holds[weapon] = .{
        .grip = .{ .x = xc, .y = top, .z = back },
        .rake = rake,
        .fore = .{ .x = xc, .y = under, .z = fore_z },
    };

    if (log) std.debug.print("HOLD {s} len={d:.2} grip=({d:.3},{d:.3}) bottom={d:.3} rake={d:.1}deg fore=({d:.3},{d:.3})\n", .{ spec.name, len, top, back, bottom, rake * 180 / std.math.pi, under, fore_z });
}
