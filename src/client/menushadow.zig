const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const soldier = @import("soldier.zig");
const mesh = @import("mesh.zig");

const Vec3 = shared.math.Vec3;

const cols = 128;
const rows = 64;
const near: f32 = -0.75;
const far: f32 = 3.05;
const half: f32 = 0.95;

const Limb = struct { a: Vec3, b: Vec3, ra: f32, rb: f32 };
const Blob = struct { u0: f32, v0: f32, u1: f32, v1: f32, r0: f32, r1: f32, soft0: f32, soft1: f32 };

pub const Look = struct {
    cast: f32 = 0.78,
    contact: f32 = 0.62,
    ambient: f32 = 0.42,
    color: [3]u8 = .{ 16, 18, 24 },
};

var pixels: [cols * rows * 4]u8 = undefined;
var texture: ?rl.Texture2D = null;
pub var steady = false;
var painted_yaw: f32 = 100;
var age: u8 = 0;

fn unit(x: f32) f32 {
    const t = std.math.clamp(x, 0, 1);

    return t * t * (3 - 2 * t);
}

fn joint(rig: *const soldier.Rig, i: usize) Vec3 {
    const t = rig.pose[i].translation;

    return .{ .x = t.x * soldier.scale, .y = t.y * soldier.scale, .z = t.z * soldier.scale };
}

fn limbs(rig: *const soldier.Rig, basis: mesh.Basis, muzzle: Vec3, out: *[16]Limb) []const Limb {
    const s = &rig.sit;
    const head = joint(rig, rig.bones.head).add(.{ .y = 0.13 });
    const chest = joint(rig, rig.bones.chest);
    const hips = joint(rig, s.hips);
    var n: usize = 0;
    const add = struct {
        fn limb(list: *[16]Limb, count: *usize, a: Vec3, b: Vec3, ra: f32, rb: f32) void {
            list[count.*] = .{ .a = a, .b = b, .ra = ra, .rb = rb };
            count.* += 1;
        }
    }.limb;

    add(out, &n, head, head.add(.{ .y = 0.06 }), 0.12, 0.12);
    add(out, &n, chest.add(.{ .y = 0.1 }), hips, 0.19, 0.17);

    for (s.arms, s.legs) |arm, leg| {
        const foot = joint(rig, leg.end);

        add(out, &n, joint(rig, arm.root), joint(rig, arm.mid), 0.075, 0.06);
        add(out, &n, joint(rig, arm.mid), joint(rig, arm.end), 0.06, 0.05);
        add(out, &n, joint(rig, leg.root), joint(rig, leg.mid), 0.105, 0.08);
        add(out, &n, joint(rig, leg.mid), foot, 0.08, 0.055);
        add(out, &n, foot.add(.{ .y = -0.04 }), foot.add(.{ .y = -0.05 }), 0.06, 0.06);
    }

    const grip = joint(rig, s.arms[1].end);

    add(out, &n, grip, grip.add(muzzle.scale(0.55)), 0.035, 0.018);

    for (out[0..n]) |*limb| {
        limb.a = turned(basis, limb.a);
        limb.b = turned(basis, limb.b);
    }

    return out[0..n];
}

fn turned(basis: mesh.Basis, p: Vec3) Vec3 {
    return basis.x.scale(p.x).add(basis.y.scale(p.y)).add(basis.z.scale(p.z));
}

fn cover(blobs: []const Blob, u: f32, v: f32) f32 {
    var open: f32 = 1;

    for (blobs) |b| {
        const du = b.u1 - b.u0;
        const dv = b.v1 - b.v0;
        const len = du * du + dv * dv;
        const t = if (len < 1e-6) 0 else std.math.clamp(((u - b.u0) * du + (v - b.v0) * dv) / len, 0, 1);
        const x = u - b.u0 - du * t;
        const y = v - b.v0 - dv * t;
        const r = b.r0 + (b.r1 - b.r0) * t;
        const soft = b.soft0 + (b.soft1 - b.soft0) * t;
        const reach = r + soft;
        const d = x * x + y * y;

        if (d >= reach * reach) continue;

        open = @min(open, unit((@sqrt(d) - r + soft) / (2 * soft)));
        if (open <= 0) return 1;
    }

    return 1 - open;
}

fn paint(rig: *const soldier.Rig, basis: mesh.Basis, muzzle: Vec3, light: Vec3, along: Vec3, across: Vec3, look: Look) void {
    var store: [16]Limb = undefined;
    var blobs: [16]Blob = undefined;
    const list = limbs(rig, basis, muzzle, &store);
    const flat = @sqrt(light.x * light.x + light.z * light.z);
    const slope = flat / @max(light.y, 0.1);
    const squash = light.y;

    for (list, blobs[0..list.len]) |limb, *b| {
        b.* = .{
            .u0 = (limb.a.dot(along) + limb.a.y * slope) * squash,
            .v0 = limb.a.dot(across),
            .u1 = (limb.b.dot(along) + limb.b.y * slope) * squash,
            .v1 = limb.b.dot(across),
            .r0 = limb.ra,
            .r1 = limb.rb,
            .soft0 = 0.016 + 0.045 * @max(limb.a.y, 0),
            .soft1 = 0.016 + 0.045 * @max(limb.b.y, 0),
        };
    }

    var feet: [2][4]f32 = undefined;

    for (&feet, rig.sit.legs) |*out, leg| {
        const heel = turned(basis, joint(rig, leg.end));
        const shin = rig.pose[leg.end].rotation;
        const ahead = turned(basis, aheadOf(shin));

        out.* = .{ heel.dot(along) + ahead.dot(along) * 0.07, heel.dot(across) + ahead.dot(across) * 0.07, ahead.dot(along), ahead.dot(across) };
    }

    for (0..rows) |y| {
        const v = -half + 2 * half * (@as(f32, @floatFromInt(y)) + 0.5) / rows;

        for (0..cols) |x| {
            const u = near + (far - near) * (@as(f32, @floatFromInt(x)) + 0.5) / cols;
            const cast = cover(blobs[0..list.len], u * squash, v) * look.cast * (1 - 0.45 * unit(u / far));
            var contact: f32 = 0;
            var ambient: f32 = 0;

            for (feet) |f| {
                const du = u - f[0];
                const dv = v - f[1];
                const long = du * f[2] + dv * f[3];
                const wide = du * f[3] - dv * f[2];
                const d = @sqrt(long * long / (0.19 * 0.19) + wide * wide / (0.095 * 0.095));

                contact = @max(contact, 1 - unit((d - 0.45) / 0.95));
                ambient = @max(ambient, 1 - unit(@sqrt(du * du + dv * dv) / 0.52));
            }

            const edge = unit((half - @abs(v)) / 0.12) * unit((far - u) / 0.3) * unit((u - near) / 0.12);
            const open = (1 - cast) * (1 - contact * look.contact) * (1 - ambient * look.ambient);
            const at = (y * cols + x) * 4;

            pixels[at + 0] = look.color[0];
            pixels[at + 1] = look.color[1];
            pixels[at + 2] = look.color[2];
            pixels[at + 3] = @intFromFloat(@round(255 * std.math.clamp((1 - open) * edge, 0, 1)));
        }
    }
}

fn aheadOf(q: rl.Quaternion) Vec3 {
    const up: Vec3 = .{ .x = 2 * (q.x * q.y - q.w * q.z), .y = 1 - 2 * (q.x * q.x + q.z * q.z), .z = 2 * (q.y * q.z + q.w * q.x) };
    const flat: Vec3 = .{ .x = up.x, .z = up.z };

    return if (flat.length() > 0.2) flat.normalize() else .{ .z = 1 };
}

pub fn draw(rig: *const soldier.Rig, camera: rl.Camera3D, pos: Vec3, yaw: f32, muzzle: Vec3, light: Vec3, look: Look) void {
    if (!rig.ok or !rig.sit.ok or rig.pose.len != rig.tier.len) return;

    const basis = mesh.Basis.yawed(yaw);
    const along = (Vec3{ .x = -light.x, .z = -light.z }).normalize();
    const across: Vec3 = .{ .x = -along.z, .z = along.x };

    age +%= 1;

    const stale = !steady or texture == null or @abs(yaw - painted_yaw) > 0.012 or age >= 4;

    if (stale) {
        paint(rig, basis, muzzle, light, along, across, look);
        painted_yaw = yaw;
        age = 0;
    }

    const tex = texture orelse made: {
        const image: rl.Image = .{ .data = &pixels, .width = cols, .height = rows, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };
        const t = rl.LoadTextureFromImage(image);

        rl.SetTextureFilter(t, rl.TEXTURE_FILTER_BILINEAR);
        rl.SetTextureWrap(t, rl.TEXTURE_WRAP_CLAMP);
        texture = t;

        break :made t;
    };

    if (stale) rl.UpdateTexture(tex, &pixels);

    const corners = [4]Vec3{
        pos.add(along.scale(near)).add(across.scale(-half)),
        pos.add(along.scale(near)).add(across.scale(half)),
        pos.add(along.scale(far)).add(across.scale(half)),
        pos.add(along.scale(far)).add(across.scale(-half)),
    };
    const uvs = [4][2]f32{ .{ 0, 0 }, .{ 0, 1 }, .{ 1, 1 }, .{ 1, 0 } };

    rlgl.rlDrawRenderBatchActive();
    rlgl.rlSetClipPlanes(0.05, 400);
    rl.BeginMode3D(camera);
    rlgl.rlDisableDepthTest();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetTexture(tex.id);
    rlgl.rlBegin(rlgl.RL_QUADS);
    rlgl.rlColor4ub(255, 255, 255, 255);

    for (corners, uvs) |p, uv| {
        rlgl.rlTexCoord2f(uv[0], uv[1]);
        rlgl.rlVertex3f(p.x, p.y, p.z);
    }

    rlgl.rlEnd();
    rlgl.rlSetTexture(0);
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    rl.EndMode3D();
}

pub fn unload() void {
    if (texture) |t| rl.UnloadTexture(t);

    texture = null;
}
