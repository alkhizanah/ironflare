const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const gfx = @import("gfx.zig");
const propart = @import("propart.zig");
const render = @import("render.zig");

const Vec3 = shared.math.Vec3;

pub const first_unit: c_int = 24;
pub const names = [_][*:0]const u8{ "snowGrain", "snowFoot", "snowRock", "snowMap", "snowRoad", "snowPond", "snowMirror" };
const sizes = [_]c_int{ 1024, 1024, 1024, 1024, 1024, 2048 };
const mirror_part = sizes.len;
const face: usize = 1024;
const heart: rl.Vector3 = .{ .x = 56, .y = 2.75, .z = -6 };
const road_part = 4;

var pictures: [names.len]c_uint = @splat(0);
var due = false;

pub fn drop() void {
    for (&pictures) |*id| {
        if (id.* != 0) rlgl.rlUnloadTexture(id.*);
        id.* = 0;
    }

    due = false;
}

pub fn make(ground: c_uint, xf: [3]f32, sun: [3]f32) void {
    const started = rl.GetTime();

    inline for (0..sizes.len) |i| {
        if (i == road_part or pictures[i] == 0) {
            if (pictures[i] != 0) rlgl.rlUnloadTexture(pictures[i]);
            pictures[i] = draw(i, ground, xf, sun);
        }
    }

    due = true;
    bind();
    std.log.info("snow pictures {d:.0} ms", .{(rl.GetTime() - started) * 1000});
}

fn bind() void {
    for (pictures, 0..) |id, i| {
        rlgl.rlActiveTextureSlot(first_unit + @as(c_int, @intCast(i)));
        rlgl.rlEnableTexture(id);
    }

    rlgl.rlActiveTextureSlot(0);
}

pub fn mirror(r: *gfx.Renderer, set: anytype, scenery: anytype) void {
    if (!due) return;

    due = false;

    const started = rl.GetTime();
    const gpa = std.heap.page_allocator;
    const wide = face * 4;
    const tall = face / 2;
    const sheet = gpa.alloc([4]u8, wide * tall) catch return;
    defer gpa.free(sheet);
    const depth = gpa.alloc(f32, face * face) catch return;
    defer gpa.free(depth);
    const colour = gpa.alloc([4]u8, face * face) catch return;
    defer gpa.free(colour);
    const target = rl.LoadRenderTexture(face, face);

    if (target.id == 0) return;

    defer rl.UnloadRenderTexture(target);

    const had = .{ r.post, r.render_scale, r.dyn_on, r.car_on };

    r.post = false;
    r.render_scale = 1;
    r.dyn_on = false;
    r.car_on = false;

    const looks = [4]Vec3{ .{ .x = -1 }, .{ .z = -1 }, .{ .x = 1 }, .{ .z = 1 } };
    const eye: Vec3 = .{ .x = heart.x, .y = shared.terrain.height(heart.x, heart.z) + 0.35, .z = heart.z };

    defer propart.invalidateViewHistory();
    for (looks, 0..) |look, k| {
        propart.invalidateViewHistory();
        const cam: rl.Camera3D = .{ .position = .{ .x = eye.x, .y = eye.y, .z = eye.z }, .target = .{ .x = eye.x + look.x, .y = eye.y, .z = eye.z + look.z }, .up = .{ .x = 0, .y = 1, .z = 0 }, .fovy = 90, .projection = rl.CAMERA_PERSPECTIVE };

        rl.BeginTextureMode(target);

        for (0..2) |_| {
            rl.ClearBackground(.{ .r = 0, .g = 0, .b = 0, .a = 255 });
            r.begin(cam, 0);
            render.panorama(r, .{ .world = set.world, .backdrop = set.backdrop, .sky = set.backdrop }, scenery, .{ .eye = eye, .forward = look, .right = look.cross(.{ .y = 1 }).normalize(), .up = .{ .y = 1 }, .muzzle = eye });
            r.end();
        }

        rlgl.rlDrawRenderBatchActive();
        glReadPixels(0, 0, face, face, 0x1908, 0x1401, colour.ptr);
        glReadPixels(0, 0, face, face, 0x1902, 0x1406, depth.ptr);
        rl.EndTextureMode();

        const near: f32 = gfx.near_plane;
        const far: f32 = gfx.far_plane;

        for (0..tall) |y| {
            for (0..face) |x| {
                const from = (face / 2 + y) * face + x;
                const side = (@as(f32, @floatFromInt(x)) + 0.5) / (face / 2) - 1;
                const deep = near * far / (far - depth[from] * (far - near));
                const c = colour[from];

                sheet[y * wide + k * face + x] = .{ c[0], c[1], c[2], @intFromFloat(std.math.clamp(deep * @sqrt(1 + side * side) / 128, 0.02, 1) * 255) };
            }
        }
    }

    r.post, r.render_scale, r.dyn_on, r.car_on = had;

    if (pictures[mirror_part] != 0) rlgl.rlUnloadTexture(pictures[mirror_part]);

    soften(sheet, wide, tall);
    pictures[mirror_part] = rlgl.rlLoadTexture(sheet.ptr, wide, tall, rlgl.RL_PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, 1);

    const picture: rl.Texture2D = .{ .id = pictures[mirror_part], .width = wide, .height = tall, .mipmaps = 1, .format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8 };

    rl.SetTextureFilter(picture, rl.TEXTURE_FILTER_BILINEAR);
    rl.SetTextureWrap(picture, rl.TEXTURE_WRAP_CLAMP);
    bind();
    std.log.info("snow mirror {d:.0} ms", .{(rl.GetTime() - started) * 1000});
}

fn soften(sheet: [][4]u8, wide: usize, tall: usize) void {
    var walls: [face * 4]f32 = undefined;

    for (0..wide) |x| {
        var seen: [24]u8 = undefined;

        for (&seen, 0..) |*v, k| v.* = sheet[(tall * 3 / 100 + k * 2) * wide + x][3];

        std.mem.sort(u8, &seen, {}, std.sort.asc(u8));
        walls[x] = @floatFromInt(seen[seen.len / 3]);
    }

    for (0..wide) |x| {
        var sum: f32 = 0;
        var weight: f32 = 0;

        for (0..41) |k| {
            const step = @as(f32, @floatFromInt(k)) - 20;
            const w = 21 - @abs(step);

            sum += walls[(x + wide + k - 20) % wide] * w;
            weight += w;
        }

        for (0..tall) |y| sheet[y * wide + x][3] = @intFromFloat(std.math.clamp(sum / weight, 1, 255));
    }
}

extern fn glReadPixels(x: c_int, y: c_int, w: c_int, h: c_int, format: c_uint, kind: c_uint, data: ?*anyopaque) callconv(.c) void;

fn draw(comptime part: usize, ground: c_uint, xf: [3]f32, sun: [3]f32) c_uint {
    const sh = rl.LoadShaderFromMemory(vs, "#version 330\n#define PART " ++ std.fmt.comptimePrint("{d}", .{part}) ++ "\n" ++ fs);
    const size = sizes[part];
    const format: c_int = if (part == road_part) rlgl.RL_PIXELFORMAT_UNCOMPRESSED_R16G16B16A16 else rlgl.RL_PIXELFORMAT_UNCOMPRESSED_R8G8B8A8;
    const id = rlgl.rlLoadTexture(null, size, size, format, 1);
    const frame = rlgl.rlLoadFramebuffer();
    const unit: c_int = 2;
    const light = [4]f32{ sun[0], sun[1], sun[2], 1 };

    defer rl.UnloadShader(sh);

    rlgl.rlFramebufferAttach(frame, id, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "groundLit"), &unit, rl.SHADER_UNIFORM_INT);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "groundXf"), &xf, rl.SHADER_UNIFORM_VEC3);
    rl.SetShaderValue(sh, rl.GetShaderLocation(sh, "sunLight"), &light, rl.SHADER_UNIFORM_VEC4);

    const target: rl.RenderTexture2D = .{ .id = frame, .texture = .{ .id = id, .width = size, .height = size, .mipmaps = 1, .format = format }, .depth = .{} };

    rl.BeginTextureMode(target);
    rlgl.rlDisableColorBlend();
    rl.BeginShaderMode(sh);
    rlgl.rlActiveTextureSlot(unit);
    rlgl.rlEnableTexture(ground);
    rlgl.rlActiveTextureSlot(0);
    rl.DrawRectangle(0, 0, size, size, rl.WHITE);
    rl.EndShaderMode();
    rlgl.rlEnableColorBlend();
    rl.EndTextureMode();
    rlgl.rlActiveTextureSlot(unit);
    rlgl.rlDisableTexture();
    rlgl.rlActiveTextureSlot(0);
    rlgl.rlFramebufferAttach(frame, 0, rlgl.RL_ATTACHMENT_COLOR_CHANNEL0, rlgl.RL_ATTACHMENT_TEXTURE2D, 0);
    rlgl.rlUnloadFramebuffer(frame);

    var picture = target.texture;

    rl.GenTextureMipmaps(&picture);
    rl.SetTextureFilter(picture, rl.TEXTURE_FILTER_TRILINEAR);
    rl.SetTextureWrap(picture, if (part < 3) rl.TEXTURE_WRAP_REPEAT else rl.TEXTURE_WRAP_CLAMP);

    return id;
}

const vs =
    \\#version 330
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\void main() { gl_Position = mvp * vec4(vertexPosition, 1.0); }
;

const fs =
    \\uniform sampler2D groundLit;
    \\uniform vec3 groundXf;
    \\uniform vec4 sunLight;
    \\out vec4 finalColor;
    \\vec3 swell(highp vec2 p) {
    \\    highp vec2 c = floor(p);
    \\    vec2 f = p - c;
    \\    ivec2 i = ivec2(c);
    \\    uvec4 k = uvec4(ivec4(i.x, i.x + 1, i.x, i.x + 1)) * 374761393u + uvec4(ivec4(i.y, i.y, i.y + 1, i.y + 1)) * 668265263u;
    \\    k = (k ^ (k >> 13u)) * 1274126177u;
    \\    vec4 h = vec4((k ^ (k >> 16u)) & 1023u) / 1023.0;
    \\    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    \\    vec2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
    \\    float e = h.x - h.y - h.z + h.w;
    \\    return vec3(h.x + (h.y - h.x) * u.x + (h.z - h.x) * u.y + e * u.x * u.y, du * vec2(h.y - h.x + e * u.y, h.z - h.x + e * u.x));
    \\}
    \\vec2 hash2(highp ivec2 i) {
    \\    uint k = uint(i.x) * 374761393u + uint(i.y) * 668265263u;
    \\    k = (k ^ (k >> 13u)) * 1274126177u;
    \\    k ^= k >> 16u;
    \\    return vec2(uvec2(k, k >> 12u) & 4095u) / 4095.0;
    \\}
    \\float worn(highp vec2 p) {
    \\    const vec4 way[11] = vec4[11](vec4(-26.0, -34.0, -18.0, -23.0), vec4(-44.0, -43.0, -55.0, -8.0), vec4(-55.0, -8.0, -49.0, 22.0), vec4(17.0, -4.0, 44.0, -20.0), vec4(44.0, -20.0, 59.0, -25.0), vec4(39.0, 58.0, -8.0, 62.0), vec4(-7.0, -25.0, 7.0, -53.0), vec4(7.0, -53.0, 39.0, -57.0), vec4(18.0, -68.6, -6.0, -69.0), vec4(-69.5, -14.0, -71.5, 26.0), vec4(-63.0, 28.0, -60.0, 52.0));
    \\    highp vec2 q = p + vec2(sin(p.y * 0.21), sin(p.x * 0.17)) * 1.1;
    \\    float best = 1e4;
    \\    for (int i = 0; i < 11; i++) {
    \\        vec2 run = way[i].zw - way[i].xy;
    \\        vec2 off = q - way[i].xy;
    \\        off -= run * clamp(dot(off, run) / dot(run, run), 0.0, 1.0);
    \\        best = min(best, dot(off, off));
    \\    }
    \\    return sqrt(best);
    \\}
    \\vec3 fold(highp vec2 p) {
    \\    vec3 w = swell(p);
    \\    float s = w.x * 2.0 - 1.0;
    \\    float side = s < 0.0 ? -2.0 : 2.0;
    \\    return vec3(abs(s), w.yz * side);
    \\}
    \\vec3 round2(vec2 p, int n) {
    \\    vec2 c = floor(p);
    \\    vec2 f = p - c;
    \\    ivec2 i = ((ivec2(c) % n) + n) % n;
    \\    ivec2 j = (i + 1) % n;
    \\    uvec4 k = uvec4(ivec4(i.x, j.x, i.x, j.x)) * 374761393u + uvec4(ivec4(i.y, i.y, j.y, j.y)) * 668265263u + uint(n) * 2246822519u;
    \\    k = (k ^ (k >> 13u)) * 1274126177u;
    \\    vec4 h = vec4((k ^ (k >> 16u)) & 1023u) / 1023.0;
    \\    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    \\    vec2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
    \\    float e = h.x - h.y - h.z + h.w;
    \\    return vec3(h.x + (h.y - h.x) * u.x + (h.z - h.x) * u.y + e * u.x * u.y, du * vec2(h.y - h.x + e * u.y, h.z - h.x + e * u.x));
    \\}
    \\vec4 tread(vec2 p, float rad, int n) {
    \\    ivec2 c = ivec2(floor(p));
    \\    float cell = 8.0 / float(n);
    \\    uint k = uint((c.x % n + n) % n) * 374761393u + uint((c.y % n + n) % n) * 668265263u + uint(n) * 2246822519u;
    \\    k = (k ^ (k >> 13u)) * 1274126177u;
    \\    k ^= k >> 16u;
    \\    vec3 h = vec3(uvec3(k, k >> 10u, k >> 20u) & 1023u) / 1023.0;
    \\    vec2 inside = abs(p - vec2(c) - 0.5);
    \\    float window = 1.0 - smoothstep(0.36, 0.49, max(inside.x, inside.y));
    \\    vec2 d = (p - (vec2(c) + 0.5 + (h.xy - 0.5) * 0.36)) * cell;
    \\    float turn = h.x * 6.283;
    \\    vec2 along = vec2(cos(turn), sin(turn));
    \\    vec2 e = vec2(dot(d, along) * 0.6, dot(d, vec2(-along.y, along.x))) / rad;
    \\    float r2 = dot(e, e);
    \\    vec2 g = e * r2 * exp(-r2 * r2) * 3.6;
    \\    return vec4(vec3(along * g.x * 0.6 + vec2(-along.y, along.x) * g.y, exp(-r2 * r2 * 1.2)) * (0.6 + 0.4 * h.y) * window, h.z);
    \\}
    \\vec4 grain(vec2 uv) {
    \\    vec2 warp = (vec2(round2(uv * 13.0, 13).x, round2(uv * 14.0, 14).x) - 0.5) * 0.035 + (vec2(round2(uv * 37.0, 37).x, round2(uv * 38.0, 38).x) - 0.5) * 0.010;
    \\    int cells[4] = int[4](17, 42, 102, 232);
    \\    float slope[4] = float[4](0.15, 0.17, 0.19, 0.17);
    \\    vec3 sum = vec3(0.0);
    \\    for (int i = 0; i < 4; i++) {
    \\        vec3 w = round2((uv + warp) * float(cells[i]) + sum.xy * 0.35, cells[i]);
    \\        sum += vec3(w.yz, 0.5 - w.x) * slope[i];
    \\    }
    \\    float value = round2((uv + warp) * 8.0, 8).x * 0.42 + round2((uv + warp) * 16.0, 16).x * 0.28 + round2((uv + warp) * 32.0, 32).x * 0.18 + round2((uv + warp) * 65.0, 65).x * 0.12;
    \\    return vec4(sum.xy * 0.5 + 0.5, sum.z * 1.4 + 0.5, (value - 0.5) * 1.5 + 0.5);
    \\}
    \\vec4 foot(vec2 uv) {
    \\    vec2 q = uv + ((vec2(round2(uv * 38.0, 38).x, round2(uv * 43.0, 43).x) - 0.5) * 0.17 + (vec2(round2(uv * 112.0, 112).x, round2(uv * 99.0, 99).x) - 0.5) * 0.05) / 8.0;
    \\    vec4 a = tread(q * 11.0, mix(0.09, 0.17, round2(uv * 7.0, 7).x), 11);
    \\    vec4 b = tread(q * 17.0, mix(0.045, 0.11, round2(uv * 10.0, 10).x), 17);
    \\    b.w *= 1.26;
    \\    b.xy *= 0.8;
    \\    vec4 best = length(a.xy) + a.z > length(b.xy) + b.z ? a : b;
    \\    return vec4(best.xy * 0.25 + 0.5, best.zw);
    \\}
    \\vec4 rock(vec2 uv) {
    \\    int cells[6] = int[6](2, 5, 11, 25, 63, 157);
    \\    float slope[6] = float[6](0.40, 0.48, 0.50, 0.46, 0.38, 0.28);
    \\    vec2 lean = vec2(0.0);
    \\    float gap = 0.0;
    \\    for (int i = 0; i < 6; i++) {
    \\        vec3 f = round2(uv * float(cells[i]) + lean * 0.30 + (vec2(round2(uv * 7.0, 7).x, round2(uv * 8.0, 8).x) - 0.5) * 0.5, cells[i]);
    \\        float s = f.x * 2.0 - 1.0;
    \\        f = vec3(abs(s), f.yz * (s < 0.0 ? -2.0 : 2.0));
    \\        lean += f.yz * slope[i] * 0.5;
    \\        float width = 0.055 + float(cells[i]) * 0.0009;
    \\        float crease = 1.0 - smoothstep(0.0, width, f.x / max(length(f.yz), 0.35));
    \\        gap += crease * min(0.07 / width, 1.0) * (i < 2 ? 0.12 : 0.5) + (0.42 - f.x) * 0.16;
    \\    }
    \\    return vec4(lean * 0.25 + 0.5, clamp(gap, 0.0, 1.0), 1.0);
    \\}
    \\vec4 lay(vec2 p) {
    \\    const mat2 turn = mat2(0.80, 0.60, -0.60, 0.80);
    \\    float tread = 1.0 - smoothstep(0.55, 1.5, worn(p) + (swell(p * 1.3).x - 0.5) * 0.8);
    \\    float loose = smoothstep(0.36, 0.64, swell(p * 0.23 + 8.4).x * 0.55 + swell(turn * p * 0.71 + 2.9).x * 0.45 + tread * 0.10);
    \\    vec3 a = swell(p * 0.31);
    \\    vec2 tilt = a.yz * 0.13;
    \\    vec3 b = swell(p * turn * 0.83 + 13.7 + tilt * 0.35);
    \\    tilt += turn * b.yz * 0.10;
    \\    const mat2 wind = mat2(0.94, 0.34, -0.34, 0.94);
    \\    vec2 q = wind * p * vec2(0.24, 0.78) + (vec2(swell(p * 0.19 + 3.1).x, swell(p * 0.23 + 9.6).x) - 0.5) * 2.6;
    \\    vec3 crest = fold(q);
    \\    vec3 lip = fold(q * vec2(2.1, 1.9) + 5.3);
    \\    float drift = smoothstep(0.30, 0.62, swell(p * 0.11 + 41.0).x) * (1.0 - tread * 0.7);
    \\    tilt -= ((crest.yz * vec2(0.24, 0.78)) * wind * (1.0 - smoothstep(0.05, 0.55, crest.x)) * 0.20 + (lip.yz * vec2(0.24, 0.78)) * wind * (1.0 - smoothstep(0.05, 0.5, lip.x)) * 0.09) * drift;
    \\    float stray = 1.0 - smoothstep(0.03, 0.08, abs(swell(p * 0.075 + 5.1).x - 0.5));
    \\    float crowd = max(tread, stray * 0.85) * smoothstep(0.40, 0.66, swell(p * 0.47 + 33.0).x * 0.6 + swell(p * 1.13 + 5.0).x * 0.4);
    \\    return vec4(tilt + 0.5, loose, crowd);
    \\}
    \\vec3 sunStain(vec3 baked, float lat) {
    \\    float mean = max(dot(baked, vec3(0.3333)), 0.03);
    \\    float warmth = (baked.r - baked.b) / mean;
    \\    vec3 hue = sunLight.rgb / max(dot(sunLight.rgb, vec3(0.3333)), 0.01);
    \\    float low = smoothstep(0.18, 0.55, 1.0 - sunLight.b / max(sunLight.r, 0.01));
    \\    vec3 stain = mix(vec3(1.0), hue, low * smoothstep(0.12, 0.6, warmth / max(hue.r - hue.b, 0.1)));
    \\    float night = smoothstep(0.0, 0.3, 1.0 - sunLight.r / max(sunLight.b, 0.01)) * smoothstep(4.4, 5.4, lat) * smoothstep(0.0, 0.1, warmth);
    \\    return mix(stain, baked / mean, night);
    \\}
    \\float earthAt(highp vec2 at, vec3 stain, inout float bright) {
    \\    highp vec2 fuv = (at + groundXf.x) * groundXf.y;
    \\    vec3 b = textureLod(groundLit, vec2(fuv.x, 1.0 - fuv.y), 0.0).rgb / stain;
    \\    float mean = max(dot(b, vec3(0.3333)), 0.04);
    \\    bright = max(bright, mean);
    \\    float day = 1.0 - smoothstep(0.08, 0.35, (sunLight.b - sunLight.r) / max(sunLight.b, 0.01));
    \\    return max(smoothstep(0.03, 0.10, (b.r - b.b) / mean) * smoothstep(1.02, 0.66, mean), day * (1.0 - smoothstep(0.20, 0.31, mean)));
    \\}
    \\vec4 road(vec2 p) {
    \\    const vec2 bend[15] = vec2[15](vec2(-84.0, -72.0), vec2(-68.9, -60.4), vec2(-52.0, -48.0), vec2(-38.6, -40.4), vec2(-26.0, -34.0), vec2(-12.5, -27.2), vec2(0.0, -20.0), vec2(9.9, -11.6), vec2(18.0, -2.0), vec2(24.6, 9.5), vec2(30.0, 22.0), vec2(34.5, 34.4), vec2(38.0, 48.0), vec2(40.4, 65.8), vec2(42.0, 82.0));
    \\    float best = 1e4;
    \\    float lat = 40.0;
    \\    float run = 0.0;
    \\    vec2 across = vec2(1.0, 0.0);
    \\    for (int i = 0; i < 14; i++) {
    \\        vec2 leg = bend[i + 1] - bend[i];
    \\        float len = length(leg);
    \\        leg /= len;
    \\        vec2 off = p - bend[i];
    \\        float u = clamp(dot(off, leg), 0.0, len);
    \\        vec2 gap = off - leg * u;
    \\        float d = dot(gap, gap);
    \\        if (d < best) {
    \\            best = d;
    \\            across = vec2(-leg.y, leg.x);
    \\            lat = dot(off, across);
    \\            run = float(i) * 15.0 + u;
    \\        }
    \\    }
    \\    float x = lat + (swell(vec2(run * 0.11, 3.7)).x - 0.5) * 1.1 + (swell(p * 1.7).x - 0.5) * 0.22;
    \\    if (abs(lat) > 7.5) return vec4(clamp(x, -20.0, 20.0), 0.0, across.x, 0.5);
    \\    vec2 fuv = (p + groundXf.x) * groundXf.y;
    \\    vec3 baked = textureLod(groundLit, vec2(fuv.x, 1.0 - fuv.y), 0.0).rgb;
    \\    vec3 stain = sunStain(baked, abs(lat));
    \\    float bright = dot(baked / stain, vec3(0.3333));
    \\    float field = earthAt(p, stain, bright) * 0.12;
    \\    for (int i = 0; i < 4; i++) {
    \\        float turn = float(i) * 1.5708 + 0.4;
    \\        vec2 ray = vec2(cos(turn), sin(turn));
    \\        field += earthAt(p + ray * 0.34, stain, bright) * 0.13 + earthAt(p + vec2(ray.x - ray.y, ray.x + ray.y) * 0.62, stain, bright) * 0.09;
    \\    }
    \\    float crown = 1.0 - 0.55 * exp(-x * x / 0.22) * smoothstep(0.35, 0.6, swell(vec2(run * 0.16, 8.1)).x);
    \\    float thaw = mix(0.60, 0.95, smoothstep(0.30, 0.55, swell(p * 0.23 + 6.0).x)) * crown * (1.0 - smoothstep(2.9, 4.4, abs(x))) * (1.0 - smoothstep(26.0, 36.0, p.y));
    \\    field = max(field, thaw);
    \\    return vec4(x, field * (1.0 - smoothstep(4.7, 5.7, abs(lat))), across.x, bright);
    \\}
    \\float fissure(highp vec2 p) {
    \\    highp vec2 c = floor(p);
    \\    vec2 f = p - c;
    \\    vec2 near = vec2(0.0);
    \\    vec2 pick = vec2(0.0);
    \\    float best = 9.0;
    \\    for (int k = 0; k < 9; k++) {
    \\        vec2 o = vec2(k % 3 - 1, k / 3 - 1);
    \\        vec2 d = o + hash2(ivec2(c + o)) - f;
    \\        float r = dot(d, d);
    \\        if (r < best) { best = r; near = d; pick = o; }
    \\    }
    \\    float edge = 9.0;
    \\    for (int k = 0; k < 25; k++) {
    \\        vec2 o = pick + vec2(k % 5 - 2, k / 5 - 2);
    \\        vec2 d = o + hash2(ivec2(c + o)) - f;
    \\        if (dot(d - near, d - near) > 1e-4) edge = min(edge, dot(0.5 * (near + d), normalize(d - near)));
    \\    }
    \\    return edge;
    \\}
    \\vec4 pond(vec2 p) {
    \\    float px = 0.007;
    \\    vec2 eddy = vec2(swell(p * 0.21 + 7.7).x, swell(p * 0.19 + 31.4).x) - 0.5;
    \\    float deep = swell(p * 0.13 + 4.0).x * 0.65 + swell(p * 0.41 + 9.0).x * 0.35;
    \\    highp vec2 bent = p + eddy * 2.4 + (vec2(swell(p * 0.83).x, swell(p * 0.77 + 13.0).x) - 0.5) * 0.9 + (vec2(swell(p * 3.7).x, swell(p * 4.1 + 13.0).x) - 0.5) * 0.10;
    \\    float big = fissure(bent * 0.13 + 2.3) / 0.13;
    \\    float small = fissure(bent * 0.52 + 11.0) / 0.52;
    \\    float open = smoothstep(0.40, 0.58, swell(p * 0.17 + 21.0).x);
    \\    float some = smoothstep(0.52, 0.66, swell(p * 0.31 + 2.0).x);
    \\    float w1 = 0.009 + px * 0.8;
    \\    float w2 = 0.006 + px * 0.8;
    \\    float line = (1.0 - smoothstep(w1 * 0.3, w1, big)) * mix(0.20, 0.72, open) + (1.0 - smoothstep(w2 * 0.3, w2, small)) * mix(0.06, 0.30, some);
    \\    float halo = (1.0 - smoothstep(0.0, 0.13, big)) * 0.16 * open;
    \\    const mat2 veer = mat2(0.80, 0.60, -0.60, 0.80);
    \\    highp vec2 drag = mat2(0.94, 0.34, -0.34, 0.94) * p + eddy * 1.6;
    \\    highp vec2 g = veer * p;
    \\    float bed = swell(drag * vec2(0.11, 0.62) + 14.0).x * 0.62 + swell(drag * vec2(0.55, 1.35) + 3.0).x * 0.38;
    \\    float fleck = swell(drag * vec2(2.6, 6.4) + 5.0).x * 0.46 + swell(veer * g * 13.0).x * 0.34 + swell(g * 24.0 + 1.7).x * 0.20;
    \\    float gather = smoothstep(0.52, 0.72, bed);
    \\    float dust = smoothstep(-0.10, 0.26, fleck - mix(0.80, 0.50, gather)) * mix(0.25, 0.80, gather);
    \\    float rake = swell(veer * drag * vec2(0.7, 7.5) + 8.0).x * 0.6 + swell(drag * vec2(11.0, 0.9) + 2.0).x * 0.4;
    \\    dust = max(dust, smoothstep(0.44, 0.80, rake) * 0.24 + smoothstep(0.40, 0.62, bed) * 0.10 * fleck);
    \\    float hem = swell(p * 1.1 + 2.0).x * 0.55 + swell(p * 3.7 + 6.0).x * 0.3 + swell(p * 11.0).x * 0.15;
    \\    return vec4(min(line * 0.85 + halo, 1.0), min(dust, 1.0), smoothstep(0.3, 0.72, deep), hem);
    \\}
    \\void main() {
    \\#if PART == 0
    \\    finalColor = grain(gl_FragCoord.xy / 1024.0);
    \\#elif PART == 1
    \\    finalColor = foot(gl_FragCoord.xy / 1024.0);
    \\#elif PART == 2
    \\    finalColor = rock(gl_FragCoord.xy / 1024.0);
    \\#elif PART == 3
    \\    finalColor = lay(gl_FragCoord.xy / 1024.0 * 176.0 - 88.0);
    \\#elif PART == 4
    \\    finalColor = road(gl_FragCoord.xy / 1024.0 * 176.0 - 88.0);
    \\#else
    \\    finalColor = pond(gl_FragCoord.xy / 2048.0 * 36.0 - 18.0);
    \\#endif
    \\}
;
