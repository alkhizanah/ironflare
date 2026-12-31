const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const mesh = @import("mesh.zig");
const assets = @import("assets.zig");
const soldier = @import("soldier.zig");
const gunart = @import("gunart.zig");
const render = @import("render.zig");
const theme = @import("theme.zig");
const build_info = @import("build_info");

const Vec3 = shared.math.Vec3;
const Basis = mesh.Basis;
const max_bones = 56;
const default_gun = "Liner";

extern fn glUniformMatrix4fv(location: c_int, count: c_int, transpose: u8, value: [*]const f32) callconv(.c) void;

const View = struct {
    name: []const u8,
    turn: f32,
    focus: enum { body, head, torso, hands, hand_right, hand_left, legs },
};

const views = [_]View{
    .{ .name = "front", .turn = 0, .focus = .body },
    .{ .name = "front34", .turn = 40, .focus = .body },
    .{ .name = "left", .turn = -90, .focus = .body },
    .{ .name = "back34", .turn = 140, .focus = .body },
    .{ .name = "back", .turn = 180, .focus = .body },
    .{ .name = "right", .turn = 90, .focus = .body },
    .{ .name = "head", .turn = 25, .focus = .head },
    .{ .name = "headback", .turn = 155, .focus = .head },
    .{ .name = "torso", .turn = 0, .focus = .torso },
    .{ .name = "torsoback", .turn = 180, .focus = .torso },
    .{ .name = "hands", .turn = 0, .focus = .hands },
    .{ .name = "legs", .turn = 25, .focus = .legs },
    .{ .name = "legsback", .turn = 155, .focus = .legs },
    .{ .name = "handright", .turn = 50, .focus = .hand_right },
    .{ .name = "handleft", .turn = -50, .focus = .hand_left },
};

const standard_views = "front,front34,left,back34,back,right,head,headback,torso,handright,handleft,legs";

const Mode = enum(c_int) {
    texture = 0,
    base,
    geometry,
    vertexnormal,
    worldnormal,
    normalmap,
    tangent,
    uv,
    mask,
    vertexcolor,
    vertexrough,
    material,
    lod,
    wire,
    final,
    direct,
    ambient,
    albedo,
    normal,
    metal,
    rough,
    ao,
    diffuse,
    specular,

    fn debug(m: Mode) bool {
        return @backingInt(m) <= @backingInt(Mode.wire);
    }

    fn pbrView(m: Mode) c_int {
        const first = @backingInt(Mode.albedo);

        return if (@backingInt(m) < first) 0 else @backingInt(m) - first + 1;
    }
};

const vs: [:0]const u8 =
    \\#version 330
    \\in vec3 vertexPosition;
    \\in vec3 vertexNormal;
    \\in vec4 vertexColor;
    \\in vec2 vertexTexCoord;
    \\in vec4 vertexBoneWeights;
    \\in vec4 vertexBoneIndices;
    \\uniform mat4 boneMatrices[56];
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 matNormal;
    \\uniform float lift;
    \\out vec3 worldPos;
    \\out vec3 worldNormal;
    \\out vec4 tint;
    \\out vec2 uv;
    \\void main() {
    \\    mat4 s = boneMatrices[int(vertexBoneIndices.x)] * vertexBoneWeights.x
    \\        + boneMatrices[int(vertexBoneIndices.y)] * vertexBoneWeights.y
    \\        + boneMatrices[int(vertexBoneIndices.z)] * vertexBoneWeights.z
    \\        + boneMatrices[int(vertexBoneIndices.w)] * vertexBoneWeights.w;
    \\    vec4 p = s * vec4(vertexPosition, 1.0);
    \\    mat3 b = mat3(s);
    \\    mat3 cof = mat3(cross(b[1], b[2]), cross(b[2], b[0]), cross(b[0], b[1]));
    \\    worldPos = (matModel * p).xyz;
    \\    worldNormal = normalize(mat3(matNormal) * (cof * vertexNormal));
    \\    tint = vertexColor;
    \\    uv = vertexTexCoord;
    \\    gl_Position = mvp * p;
    \\    gl_Position.z -= lift * gl_Position.w;
    \\}
;

const fs: [:0]const u8 =
    \\#version 330
    \\in vec3 worldPos;
    \\in vec3 worldNormal;
    \\in vec4 tint;
    \\in vec2 uv;
    \\uniform sampler2D texture0;
    \\uniform sampler2D normalMap;
    \\uniform sampler2D partMask;
    \\uniform vec3 eye;
    \\uniform int mode;
    \\uniform int hasNormal;
    \\uniform int hasMask;
    \\uniform vec3 flatColor;
    \\out vec4 finalColor;
    \\void main() {
    \\    vec4 texel = texture(texture0, uv);
    \\    vec3 n = normalize(worldNormal);
    \\    if (!gl_FrontFacing) n = -n;
    \\    vec3 dp1 = dFdx(worldPos);
    \\    vec3 dp2 = dFdy(worldPos);
    \\    vec2 du1 = dFdx(uv);
    \\    vec2 du2 = dFdy(uv);
    \\    vec3 p2 = cross(dp2, n);
    \\    vec3 p1 = cross(n, dp1);
    \\    vec3 tt = p2 * du1.x + p1 * du2.x;
    \\    vec3 bb = p2 * du1.y + p1 * du2.y;
    \\    float im = inversesqrt(max(max(dot(tt, tt), dot(bb, bb)), 1e-12));
    \\    vec3 nm = hasNormal > 0 ? texture(normalMap, uv).xyz : vec3(0.5, 0.5, 1.0);
    \\    vec3 bent = nm.b > 0.3 ? normalize(tt * im * (nm.x * 2.0 - 1.0) + bb * im * (nm.y * 2.0 - 1.0) + n * (nm.z * 2.0 - 1.0)) : n;
    \\    vec3 view = normalize(eye - worldPos);
    \\    float facing = 0.35 + 0.65 * clamp(dot(n, view), 0.0, 1.0);
    \\    vec3 c = vec3(1.0, 0.0, 1.0);
    \\    if (mode == 0) c = texel.rgb;
    \\    else if (mode == 1) c = texel.rgb * tint.rgb;
    \\    else if (mode == 2) c = normalize(cross(dp1, dp2)) * 0.5 + 0.5;
    \\    else if (mode == 3) c = n * 0.5 + 0.5;
    \\    else if (mode == 4) c = bent * 0.5 + 0.5;
    \\    else if (mode == 5) c = nm;
    \\    else if (mode == 6) c = normalize(tt) * 0.5 + 0.5;
    \\    else if (mode == 7) {
    \\        vec2 cell = floor(uv * 32.0);
    \\        c = vec3(fract(uv), 0.35) * (mod(cell.x + cell.y, 2.0) < 0.5 ? 1.0 : 0.6);
    \\    }
    \\    else if (mode == 8) c = hasMask > 0 ? texture(partMask, uv).rgb : vec3(0.0);
    \\    else if (mode == 9) c = tint.rgb;
    \\    else if (mode == 10) c = vec3(tint.a);
    \\    else if (mode == 11 || mode == 12) c = flatColor * facing;
    \\    else if (mode == 13) c = flatColor.r < 0.0 ? vec3(0.05) : flatColor * facing;
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const Debug = struct {
    shader: rl.Shader,
    bones: c_int,
    lift: c_int,
    mode: c_int,
    normal: c_int,
    mask: c_int,
    flat: c_int,
    eye: c_int,

    fn load() Debug {
        const sh = gfx.shader(vs, fs);

        sh.locs[@intCast(rl.SHADER_LOC_MAP_ALBEDO + rl.MATERIAL_MAP_NORMAL)] = rl.GetShaderLocation(sh, "normalMap");
        sh.locs[@intCast(rl.SHADER_LOC_MAP_ALBEDO + rl.MATERIAL_MAP_ROUGHNESS)] = rl.GetShaderLocation(sh, "partMask");

        return .{
            .shader = sh,
            .bones = rl.GetShaderLocation(sh, "boneMatrices"),
            .lift = rl.GetShaderLocation(sh, "lift"),
            .mode = rl.GetShaderLocation(sh, "mode"),
            .normal = rl.GetShaderLocation(sh, "hasNormal"),
            .mask = rl.GetShaderLocation(sh, "hasMask"),
            .flat = rl.GetShaderLocation(sh, "flatColor"),
            .eye = rl.GetShaderLocation(sh, "eye"),
        };
    }

    fn draw(d: Debug, model: rl.Model, mask: ?rl.Texture2D, transform: rl.Matrix, eye: rl.Vector3, mode: Mode, color: [3]f32, lift: f32) void {
        const count: usize = @intCast(@min(model.skeleton.boneCount, max_bones));
        const kind: c_int = @backingInt(mode);
        const masked: c_int = @intFromBool(mask != null);
        var bones: [max_bones][16]f32 = undefined;

        for (bones[0..count], model.boneMatrices[0..count]) |*out, m| out.* = .{ m.m0, m.m1, m.m2, m.m3, m.m4, m.m5, m.m6, m.m7, m.m8, m.m9, m.m10, m.m11, m.m12, m.m13, m.m14, m.m15 };

        rl.SetShaderValue(d.shader, d.mode, &kind, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(d.shader, d.mask, &masked, rl.SHADER_UNIFORM_INT);
        rl.SetShaderValue(d.shader, d.lift, &lift, rl.SHADER_UNIFORM_FLOAT);
        rl.SetShaderValue(d.shader, d.flat, &color, rl.SHADER_UNIFORM_VEC3);
        rl.SetShaderValue(d.shader, d.eye, &eye, rl.SHADER_UNIFORM_VEC3);
        rlgl.rlEnableShader(d.shader.id);
        glUniformMatrix4fv(d.bones, @intCast(count), 0, @ptrCast(&bones));

        for (model.meshes[0..@intCast(model.meshCount)], model.meshMaterial[0..@intCast(model.meshCount)]) |part, index| {
            var maps: [12]rl.MaterialMap = @splat(std.mem.zeroes(rl.MaterialMap));
            const own = model.materials[@intCast(index)];
            const bumped: c_int = @intFromBool(own.maps[rl.MATERIAL_MAP_NORMAL].texture.id != 0);

            maps[rl.MATERIAL_MAP_ALBEDO] = own.maps[rl.MATERIAL_MAP_ALBEDO];
            maps[rl.MATERIAL_MAP_NORMAL] = own.maps[rl.MATERIAL_MAP_NORMAL];

            if (mask) |m| maps[rl.MATERIAL_MAP_ROUGHNESS].texture = m;

            if (mode == .material) {
                const hue = palette[@as(usize, @intCast(index)) % palette.len];

                rl.SetShaderValue(d.shader, d.flat, &hue, rl.SHADER_UNIFORM_VEC3);
            }

            rl.SetShaderValue(d.shader, d.normal, &bumped, rl.SHADER_UNIFORM_INT);
            rl.DrawMesh(part, .{ .shader = d.shader, .maps = &maps, .params = own.params }, transform);
        }
    }
};

const palette = [_][3]f32{ .{ 0.30, 0.75, 0.35 }, .{ 0.95, 0.80, 0.25 }, .{ 0.95, 0.50, 0.20 }, .{ 0.85, 0.25, 0.30 }, .{ 0.55, 0.35, 0.85 } };

const Pose = struct {
    joints: []const rl.Transform,
    bones: [*c]rl.Matrix,
    raw: bool = false,
    gun: ?Basis = null,
    grip: Vec3 = .{},
};

const identity: rl.Matrix = .{ .m0 = 1, .m5 = 1, .m10 = 1, .m15 = 1, .m1 = 0, .m2 = 0, .m3 = 0, .m4 = 0, .m6 = 0, .m7 = 0, .m8 = 0, .m9 = 0, .m11 = 0, .m12 = 0, .m13 = 0, .m14 = 0 };
var still: [max_bones]rl.Matrix = @splat(identity);
var stored: [max_bones]rl.Transform = undefined;

fn unfit(m: rl.Matrix, p: rl.Vector3) rl.Vector3 {
    const x: Vec3 = .{ .x = m.m0, .y = m.m1, .z = m.m2 };
    const y: Vec3 = .{ .x = m.m4, .y = m.m5, .z = m.m6 };
    const z: Vec3 = .{ .x = m.m8, .y = m.m9, .z = m.m10 };
    const d: Vec3 = .{ .x = p.x - m.m12, .y = p.y - m.m13, .z = p.z - m.m14 };
    const volume = x.dot(y.cross(z));

    if (@abs(volume) < 1e-9) return p;

    return .{ .x = d.dot(y.cross(z)) / volume, .y = d.dot(z.cross(x)) / volume, .z = d.dot(x.cross(y)) / volume };
}

const Scene = struct {
    r: *gfx.Renderer,
    rig: *soldier.Rig,
    arts: *const [shared.weapons.count]gunart.Art,
    debug: Debug,
    weapon: u8,
    armed: bool,
    colors: u16,
    shadow: bool,
    sun: ?[2]f32,
    background: [3]f32,
    look: usize = 0,

    fn pose(s: Scene, spec: []const u8) ?Pose {
        const rig = s.rig;
        const bind = rig.model.skeleton.bindPose[0..@intCast(rig.model.skeleton.boneCount)];

        if (std.mem.eql(u8, spec, "rest")) return .{ .joints = bind, .bones = &still };

        if (std.mem.eql(u8, spec, "raw")) {
            for (stored[0..bind.len], bind, 0..) |*out, at, i| {
                out.* = at;

                if (rig.looks[s.look].fit) |fit| out.translation = unfit(fit[i], at.translation);
            }

            return .{ .joints = stored[0..bind.len], .bones = &still, .raw = true };
        }

        if (std.mem.eql(u8, spec, "ready")) return s.ready();

        var it = std.mem.splitScalar(u8, spec, '@');
        const clip = std.meta.stringToEnum(soldier.Clip, it.first()) orelse return null;
        const at = std.fmt.parseInt(usize, it.next() orelse "0", 10) catch 0;
        const anim = rig.anims[rig.clips[@backingInt(clip)]];
        const key = at % @as(usize, @intCast(@max(anim.keyframeCount, 1)));
        const frame: f32 = @floatFromInt(key);

        rl.UpdateModelAnimationEx(rig.model, anim, frame, anim, frame, 1);

        return .{ .joints = anim.keyframePoses[key][0..bind.len], .bones = rig.model.boneMatrices };
    }

    fn ready(s: Scene) Pose {
        const rig = s.rig;
        const class = shared.weapons.specs[s.weapon].class;
        const center = soldier.chestAt(rig, 0);
        const chest: Vec3 = .{ .x = center.x, .y = center.y, .z = center.z };
        const aim: Vec3 = switch (class) {
            .pistol => .{ .x = 0.31, .y = -0.64, .z = 0.67 },
            .melee => .{ .x = -0.44, .y = -0.82, .z = 0.36 },
            .launcher => .{ .x = 0.79, .y = -0.18, .z = 0.58 },
            else => .{ .x = 0.73, .y = -0.40, .z = 0.55 },
        };
        const grip = chest.add(if (class == .melee) .{ .x = -0.29, .y = -0.46, .z = 0.18 } else .{ .x = -0.145, .y = -0.160, .z = 0.335 });

        s.r.skip = true;
        soldier.drawReady(s.r, rig, s.arts, s.look, 0, .{}, 0, 0, .{
            .drop = 0.03,
            .feet = .{ .{ .x = 0.34, .y = 0, .z = 0.07 }, .{ .x = -0.32, .y = 0, .z = -0.06 } },
            .toes = .{ 0.55, -0.3 },
            .head = 0.04,
        }, s.weapon, grip, aim, .{}, .{ 1, 1, 1 });
        s.r.skip = false;

        return .{ .joints = rig.pose, .bones = rig.model.boneMatrices, .gun = Basis.facing(aim), .grip = render.carrySockets(s.arts, s.weapon).right };
    }

    fn body(s: Scene, p: Pose, level: usize) rl.Model {
        if (!p.raw) return s.rig.wear(s.look, level, p.bones);

        const l = &s.rig.looks[s.look];
        var model = l.lods[@min(level, l.count - 1)];

        model.boneMatrices = p.bones;

        return model;
    }

    fn shoot(s: Scene, view: View, p: Pose, level: usize, mode: Mode, file: [:0]const u8) void {
        const r = s.r;
        const turned = std.math.degreesToRadians(view.turn);
        const basis = Basis.yawed(turned);
        const world = mesh.transform(.{}, basis, soldier.scale);
        const cam = s.camera(view, p, basis);
        const eye: Vec3 = .{ .x = cam.position.x, .y = cam.position.y, .z = cam.position.z };
        const before = r.*;
        const keep = [2]f32{ gfx.pbr_sun, gfx.pbr_env };
        const model = s.body(p, level);

        defer {
            r.sun_dir = before.sun_dir;
            r.ground_fill = before.ground_fill;
            gfx.pbr_sun = keep[0];
            gfx.pbr_env = keep[1];
            gfx.pbr_view = 0;
        }

        if (s.sun) |angle| {
            const yaw = std.math.degreesToRadians(angle[0]);
            const up = std.math.degreesToRadians(angle[1]);

            r.sun_dir = .{ .x = @cos(up) * @sin(yaw), .y = @sin(up), .z = @cos(up) * @cos(yaw) };
        }

        if (mode == .direct) {
            gfx.pbr_env = 0;
            r.ground_fill = @splat(0);
        }

        if (mode == .ambient) gfx.pbr_sun = 0;

        gfx.pbr_view = mode.pbrView();
        r.dyn_on = false;
        rl.BeginDrawing();

        if (s.shadow and level < 4) {
            r.beginDynamic(.{ .y = 1, .z = 1 }, .{ .z = -1 }, null);
            r.drawModel(s.body(p, 3), world);
            r.endShadow();
        }

        rl.ClearBackground(shade(s.background));
        r.keep_color = true;
        r.begin(cam, 0);
        r.setSurface(.{ .roughness = 0.9, .metallic = 0 });

        if (level == 4) {
            s.card(basis, eye);
        } else if (mode.debug()) {
            const mask = s.rig.looks[s.look].mask;
            const color: [3]f32 = if (mode == .wire) .{ 0.78, 0.80, 0.82 } else palette[level];

            s.debug.draw(model, mask, world, cam.position, mode, color, 0);

            if (mode == .wire) {
                rlgl.rlDrawRenderBatchActive();
                rlgl.rlEnableWireMode();
                s.debug.draw(model, mask, world, cam.position, mode, @splat(-1), 0.0002);
                rlgl.rlDisableWireMode();
            }
        } else {
            const dressed = soldier.dress(r, s.rig, s.look, s.colors);

            r.drawModel(model, world);

            if (dressed) soldier.undress(r);

            if (s.armed) s.gun(p, basis);
        }

        r.setSurface(.{ .roughness = 1, .metallic = 0 });
        r.end();
        rlgl.rlDrawRenderBatchActive();
        theme.screenshot(file.ptr);
        rl.EndDrawing();
    }

    fn gun(s: Scene, p: Pose, basis: Basis) void {
        const held = p.gun orelse return;
        const wrist = p.joints[s.rig.sit.arms[1].end].translation;
        const at = (Vec3{ .x = wrist.x, .y = wrist.y, .z = wrist.z }).scale(soldier.scale).sub(into(held, p.grip));
        const facing: Basis = .{ .x = into(basis, held.x), .y = into(basis, held.y), .z = into(basis, held.z) };
        const art = s.arts[s.weapon];

        if (art.bare orelse art.body) |model| render.drawEquipment(s.r, model, mesh.transform(into(basis, at), facing, 1), true);
    }

    fn card(s: Scene, basis: Basis, eye: Vec3) void {
        const l = &s.rig.looks[s.look];
        const c = if (l.card) |*c| c else return;
        const face = (Vec3{ .x = eye.x, .z = eye.z }).normalize();
        const up: Vec3 = .{ .y = 1 };
        const frames: f32 = @floatFromInt(c.quads.len);
        const frame: i32 = @intFromFloat(@round(std.math.atan2(face.dot(basis.x), face.dot(basis.z)) * frames / std.math.tau));
        const tinted = s.colors != 0 and c.mask != null;
        var material = c.material;

        material.shader = s.r.lit;

        if (tinted) s.r.setParts(s.r.lit, c.mask, soldier.tints(s.colors), c.mean);

        rl.DrawMesh(c.quads[@intCast(@mod(frame, @as(i32, @intCast(c.quads.len))))], material, mesh.transform(.{}, .{ .x = up.cross(face), .y = up, .z = face }, soldier.scale));

        if (tinted) s.r.setParts(s.r.lit, null, undefined, undefined);
    }

    fn camera(s: Scene, view: View, p: Pose, basis: Basis) rl.Camera3D {
        const sit = &s.rig.sit;
        const right = joint(p, sit.arms[1].end, basis);
        const left = joint(p, sit.arms[0].end, basis);
        const head = joint(p, s.rig.bones.head, basis);
        const chest = joint(p, s.rig.bones.chest, basis);
        const apart = right.sub(left).length();
        const screen: f32 = @as(f32, @floatFromInt(rl.GetScreenWidth())) / @as(f32, @floatFromInt(rl.GetScreenHeight()));
        var target: Vec3 = switch (view.focus) {
            .body => .{ .y = 0.93 },
            .head => .{ .x = head.x, .y = head.y + 0.04, .z = head.z },
            .torso => .{ .x = chest.x, .y = chest.y - 0.10, .z = chest.z },
            .hands => right.lerp(left, 0.5),
            .hand_right => right,
            .hand_left => left,
            .legs => .{ .y = 0.46 },
        };
        const span: f32 = switch (view.focus) {
            .body => @max(2.08, (apart + 0.42) / screen),
            .head => 0.66,
            .torso => 0.92,
            .hands => @max(0.5, (apart + 0.34) / screen),
            .hand_right, .hand_left => 0.42,
            .legs => 1.1,
        };
        const away = span / (2 * @tan(std.math.degreesToRadians(fovy) / 2));

        if (view.focus == .body) target.x = 0;

        return .{
            .position = .{ .x = target.x, .y = target.y, .z = target.z + away },
            .target = .{ .x = target.x, .y = target.y, .z = target.z },
            .up = .{ .x = 0, .y = 1, .z = 0 },
            .fovy = fovy,
            .projection = rl.CAMERA_PERSPECTIVE,
        };
    }
};

const fovy: f32 = 20;

fn joint(p: Pose, index: usize, basis: Basis) Vec3 {
    const at = p.joints[index].translation;

    return into(basis, .{ .x = at.x * soldier.scale, .y = at.y * soldier.scale, .z = at.z * soldier.scale });
}

fn into(basis: Basis, v: Vec3) Vec3 {
    return basis.x.scale(v.x).add(basis.y.scale(v.y)).add(basis.z.scale(v.z));
}

fn shade(c: [3]f32) rl.Color {
    return .{ .r = @intFromFloat(c[0]), .g = @intFromFloat(c[1]), .b = @intFromFloat(c[2]), .a = 255 };
}

fn text(name: [:0]const u8, default: []const u8) []const u8 {
    const value = std.c.getenv(name.ptr) orelse return default;

    return std.mem.span(value);
}

fn numbers(name: [:0]const u8, out: []f32) bool {
    const value = std.c.getenv(name.ptr) orelse return false;
    var it = std.mem.tokenizeScalar(u8, std.mem.span(value), ',');

    for (out) |*o| o.* = std.fmt.parseFloat(f32, it.next() orelse break) catch o.*;

    return true;
}

var studio = [2]f32{ 100, 160 };

fn softbox() void {
    var buf: [768]u8 = undefined;
    const file = std.fmt.bufPrintSentinel(&buf, "{s}/studio.png", .{text("DF_INSPECT_OUT", ".")}, 0) catch return;
    const image = rl.GenImageGradientLinear(512, 256, 0, shade(@splat(studio[1])), shade(@splat(studio[0])));

    defer rl.UnloadImage(image);

    if (!rl.ExportImage(image, file.ptr)) return;

    gfx.Renderer.usePhoto(file, 0.5);
    _ = std.c.unlink(file.ptr);
}

fn light(r: *gfx.Renderer, name: []const u8) bool {
    r.post = false;
    r.ssao = false;
    r.fxaa = false;

    if (std.mem.eql(u8, name, "neutral")) {
        r.sun_dir = (Vec3{ .x = -0.45, .y = 0.6, .z = 0.66 }).normalize();
        r.sun_light = .{ 0.74, 0.74, 0.74 };
        r.sky_fill = .{ 0.72, 0.72, 0.72 };
        r.ground_fill = .{ 0.50, 0.50, 0.50 };
        _ = numbers("DF_INSPECT_STUDIO", &studio);
        r.fog_color = @splat(studio[0] / 255);
        r.zenith = @splat(studio[1] / 255);
        softbox();
    } else {
        const menu = std.mem.eql(u8, name, "menu");
        const map = if (menu) .desert else shared.terrain.selected(name) orelse return false;

        shared.terrain.current = map;

        if (shared.maps.get(map)) |d| r.applyPalette(d.palette);

        if (menu) {
            r.sun_dir = (Vec3{ .x = -0.78, .y = 0.62, .z = 0.25 }).normalize();
            r.sun_light = .{ 0.80, 0.77, 0.77 };
            r.sky_fill = .{ 0.27, 0.29, 0.35 };
            r.ground_fill = .{ 0.14, 0.14, 0.17 };
        } else {
            r.clearCombatAir();
            r.applyEnvironment(shared.environment.Id.named(text("DF_TOD", "midday")) orelse .midday);
        }
    }

    _ = numbers("DF_INSPECT_SUNLIGHT", &r.sun_light);
    _ = numbers("DF_INSPECT_SKYFILL", &r.sky_fill);
    _ = numbers("DF_INSPECT_GROUNDFILL", &r.ground_fill);
    r.fog = 0;
    r.haze = 0;
    return true;
}

fn gunNamed(name: []const u8) ?u8 {
    for (shared.weapons.specs, 0..) |spec, i| {
        if (std.ascii.eqlIgnoreCase(spec.name, name)) return @intCast(i);
    }

    return null;
}

fn eachView(s: Scene, p: Pose, level: usize, mode: Mode, stem: []const u8) void {
    var it = std.mem.tokenizeScalar(u8, text("DF_INSPECT_VIEWS", standard_views), ',');

    while (it.next()) |name| {
        if (std.mem.startsWith(u8, name, "turn")) {
            const steps = std.math.clamp(std.fmt.parseInt(usize, name[4..], 10) catch 12, 1, 72);

            for (0..steps) |i| {
                const angle = @as(f32, @floatFromInt(i)) * 360 / @as(f32, @floatFromInt(steps));
                var label: [16]u8 = undefined;

                save(s, .{ .name = std.fmt.bufPrint(&label, "turn{d:0>3.0}", .{angle}) catch "turn", .turn = angle, .focus = .body }, p, level, mode, stem);
            }

            continue;
        }

        for (views) |view| {
            if (std.mem.eql(u8, view.name, name)) save(s, view, p, level, mode, stem);
        }
    }
}

fn save(s: Scene, view: View, p: Pose, level: usize, mode: Mode, stem: []const u8) void {
    var buf: [768]u8 = undefined;
    const file = std.fmt.bufPrintSentinel(&buf, "{s}.{s}.png", .{ stem, view.name }, 0) catch return;

    s.shoot(view, p, level, mode, file);
    std.debug.print("INSPECT {s} {d}\n", .{ file, gfx.draw_tris });
    gfx.draw_tris = 0;
}

pub fn run() void {
    var char_buf: [1024]u8 = undefined;
    var sky_buf: [1024]u8 = undefined;
    var gun_buf: [1024]u8 = undefined;
    const path = assets.file(&char_buf, "characters/soldier.glb");
    const out = text("DF_INSPECT_OUT", ".");
    const gun = text("DF_INSPECT_GUN", "none");
    const wanted = text("DF_INSPECT", "all");
    var r = gfx.Renderer.init(assets.file(&sky_buf, "sky/sky.hdr"), .{});
    var rig = soldier.Rig.loadOnly(path, shared.robots.first_look);
    var arts: [shared.weapons.count]gunart.Art = @splat(.{});
    var sun: [2]f32 = .{ -35, 40 };
    var background: [3]f32 = .{ 206, 207, 209 };
    const weapon = gunNamed(gun) orelse gunNamed(default_gun) orelse 0;

    if (!rig.ok) return;

    const plain = std.mem.eql(u8, text("DF_INSPECT_SHADER", "current"), "old");

    if (@hasField(@TypeOf(r.scenery), "actors")) {
        if (plain) r.scenery.actors = @splat(null);
    }

    if (!light(&r, text("DF_INSPECT_LIGHT", "neutral"))) return;
    r.enableSkinning(&rig.model);
    gunart.loadWeapon(assets.dir(&gun_buf, "guns"), &arts, weapon);

    const palette_sun = std.mem.eql(u8, text("DF_INSPECT_SUN", ""), "own");

    if (!palette_sun) _ = numbers("DF_INSPECT_SUN", &sun);

    _ = numbers("DF_INSPECT_BG", &background);

    var scene: Scene = .{
        .r = &r,
        .rig = &rig,
        .arts = &arts,
        .debug = Debug.load(),
        .weapon = weapon,
        .armed = gunNamed(gun) != null,
        .colors = std.fmt.parseInt(u16, text("DF_INSPECT_COLORS", "0"), 16) catch 0,
        .shadow = std.mem.eql(u8, text("DF_INSPECT_SHADOW", "0"), "1"),
        .sun = if (palette_sun) null else sun,
        .background = background,
    };

    std.debug.print("INSPECT settings light {s} sun {d:.1},{d:.1} own {} sunlight {any} sky {any} ground {any} fov {d} window {d}x{d} gun {s} shadow {} msaa {} shader {s}\n", .{ text("DF_INSPECT_LIGHT", "neutral"), sun[0], sun[1], palette_sun, r.sun_light, r.sky_fill, r.ground_fill, fovy, rl.GetScreenWidth(), rl.GetScreenHeight(), gun, scene.shadow, rl.IsWindowState(rl.FLAG_MSAA_4X_HINT), if (plain) "old" else "current" });

    for (soldier.looks, shared.characters.wire_ids) |name, i| {
        if (!picked(wanted, name, i)) continue;

        rig.loadLookAt(path, i);

        if (!rig.looks[i].ok) {
            std.debug.print("INSPECT failed to load {s}\n", .{name});

            continue;
        }

        scene.look = i;
        everyPose(scene, out, name);
    }
}

fn picked(wanted: []const u8, name: []const u8, index: usize) bool {
    if (std.mem.eql(u8, wanted, "all")) return true;

    var it = std.mem.tokenizeScalar(u8, wanted, ',');

    while (it.next()) |token| {
        if (std.mem.eql(u8, token, name)) return true;

        if (std.fmt.parseInt(usize, token, 10) catch null) |n| {
            if (n == index) return true;
        }
    }

    return false;
}

fn everyPose(s: Scene, out: []const u8, name: []const u8) void {
    var poses = std.mem.tokenizeScalar(u8, text("DF_INSPECT_POSE", "ready"), ',');

    while (poses.next()) |spec| {
        const p = s.pose(spec) orelse {
            std.debug.print("INSPECT unknown pose {s}\n", .{spec});

            continue;
        };
        var lods = std.mem.tokenizeScalar(u8, text("DF_INSPECT_LOD", "0"), ',');

        while (lods.next()) |lod| {
            const level: usize = if (std.mem.eql(u8, lod, "card")) 4 else @min(std.fmt.parseInt(usize, lod, 10) catch 0, 3);
            var modes = std.mem.tokenizeScalar(u8, text("DF_INSPECT_MODE", "final"), ',');

            while (modes.next()) |kind| {
                const mode = std.meta.stringToEnum(Mode, kind) orelse {
                    std.debug.print("INSPECT unknown mode {s}\n", .{kind});

                    continue;
                };

                if (mode.pbrView() > 0 and !build_info.fx_switches) {
                    std.debug.print("INSPECT mode {s} needs a build with -Dfx-switches\n", .{kind});

                    continue;
                }

                var stem: [640]u8 = undefined;

                eachView(s, p, level, mode, std.fmt.bufPrint(&stem, "{s}/{s}.{s}.lod{s}.{s}", .{ out, name, spec, lod, kind }) catch continue);
            }
        }
    }
}
