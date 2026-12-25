const std = @import("std");
const rl = @import("raylib");
const rlgl = @import("rlgl");
const shared = @import("shared");
const assets = @import("assets.zig");
const gfx = @import("gfx.zig");
const gl = @import("skygl.zig");
const mesh = @import("mesh.zig");

const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;
const Basis = mesh.Basis;
const phone = assets.mobile;

pub const Piece = struct { model: rl.Model, at: Vec3 = .{}, basis: Basis = Basis.world };
pub const Room = struct { texture: gl.Id = 0, low: Vec3 = .{}, size: Vec3 = .{}, cell: f32 = 1 };

const steps = [_]i32{ 1, 2, 3, 4, 6, 8, 11, 15, 20 };
const reach: f32 = 26;
const margin = 3;
const ways = blk: {
    var out: [26][3]i32 = undefined;
    var n: usize = 0;

    for (0..27) |k| {
        if (k == 13) continue;

        out[n] = .{ @as(i32, k % 3) - 1, @as(i32, (k / 3) % 3) - 1, @as(i32, k / 9) - 1 };
        n += 1;
    }

    break :blk out;
};

fn span(way: [3]i32) f32 {
    return @sqrt(@as(f32, @floatFromInt(way[0] * way[0] + way[1] * way[1] + way[2] * way[2])));
}

fn worth(way: [3]i32) f32 {
    return 0.3 + 0.7 * @max(0, @as(f32, @floatFromInt(way[1])) / span(way));
}

pub const shares = blk: {
    var all: f32 = 0;
    var up: f32 = 0;
    var side: f32 = 0;
    var down: f32 = 0;

    for (ways) |way| {
        const w = worth(way);

        all += w;
        if (way[1] > 0) up += w;
        if (way[0] > 0) side += w;
        if (way[1] < 0) down += w;
    }

    break :blk [3]f32{ up / all, side / all, down / all };
};

const Grid = struct {
    n: [3]i32,
    solid: []u8,
    out: []u8,

    fn at(g: Grid, x: i32, y: i32, z: i32) usize {
        return @intCast((z * g.n[1] + y) * g.n[0] + x);
    }

    fn full(g: Grid, x: i32, y: i32, z: i32) bool {
        if (x < 0 or y < 0 or z < 0 or x >= g.n[0] or y >= g.n[1] or z >= g.n[2]) return false;

        return g.solid[g.at(x, y, z)] == 1;
    }

    fn open(g: Grid, x: i32, y: i32, z: i32) u8 {
        var seen: f32 = 0;
        var all: f32 = 0;

        for (ways) |way| {
            const w = worth(way);
            const long = span(way);

            all += w;
            seen += w;

            for (steps) |k| {
                if (!g.full(x + way[0] * k, y + way[1] * k, z + way[2] * k)) continue;

                seen -= w * @max(0, 1 - @as(f32, @floatFromInt(k)) * long / reach);

                break;
            }
        }

        return @intFromFloat(255 * std.math.clamp(seen / all, 0, 1));
    }

    fn slices(g: Grid, from: usize, stride: usize) void {
        var z: i32 = @intCast(from);

        while (z < g.n[2]) : (z += @intCast(stride)) {
            for (0..@intCast(g.n[1])) |y| {
                for (0..@intCast(g.n[0])) |x| {
                    const k = g.at(@intCast(x), @intCast(y), z);

                    if (g.solid[k] == 2) g.out[k] = g.open(@intCast(x), @intCast(y), z);
                }
            }
        }
    }
};

fn corner(m: rl.Mesh, k: usize) Vec3 {
    const i: usize = if (m.indices != null) m.indices[k] else k;

    return vec(m.vertices[i * 3], m.vertices[i * 3 + 1], m.vertices[i * 3 + 2]);
}

fn placed(p: Piece, v: Vec3) Vec3 {
    return p.at.add(p.basis.x.scale(v.x)).add(p.basis.y.scale(v.y)).add(p.basis.z.scale(v.z));
}

pub fn survey(pieces: []const Piece, low: Vec3, high: Vec3, across: usize) Room {
    const gpa = std.heap.c_allocator;
    const cell = (high.z - low.z) / @as(f32, @floatFromInt(across));
    const from = low.sub(vec(margin, margin, margin).scale(cell));
    const n = [3]i32{ @as(i32, @intFromFloat(@ceil((high.x - low.x) / cell))) + 2 * margin, @as(i32, @intFromFloat(@ceil((high.y - low.y) / cell))) + 2 * margin, @as(i32, @intCast(across)) + 2 * margin };
    const count: usize = @intCast(n[0] * n[1] * n[2]);
    const g: Grid = .{ .n = n, .solid = gpa.alloc(u8, count) catch return .{}, .out = gpa.alloc(u8, count) catch return .{} };

    defer {
        gpa.free(g.solid);
        gpa.free(g.out);
    }

    @memset(g.solid, 0);
    @memset(g.out, 255);

    for (pieces) |p| {
        for (p.model.meshes[0..@intCast(p.model.meshCount)]) |m| {
            if (m.vertices == null) continue;

            for (0..@intCast(m.triangleCount)) |t| {
                const a = placed(p, corner(m, t * 3)).sub(from).scale(1 / cell);
                const u = placed(p, corner(m, t * 3 + 1)).sub(from).scale(1 / cell).sub(a);
                const v = placed(p, corner(m, t * 3 + 2)).sub(from).scale(1 / cell).sub(a);
                const rows: usize = @intFromFloat(@ceil(@max(u.length(), @max(v.length(), v.sub(u).length())) * 1.6) + 1);
                const each = 1 / @as(f32, @floatFromInt(rows));

                for (0..rows + 1) |i| {
                    for (0..rows + 1 - i) |j| {
                        const q = a.add(u.scale(@as(f32, @floatFromInt(i)) * each)).add(v.scale(@as(f32, @floatFromInt(j)) * each));
                        const at = [3]i32{ @intFromFloat(@floor(q.x)), @intFromFloat(@floor(q.y)), @intFromFloat(@floor(q.z)) };

                        if (at[0] < 0 or at[1] < 0 or at[2] < 0 or at[0] >= n[0] or at[1] >= n[1] or at[2] >= n[2]) continue;

                        g.solid[g.at(at[0], at[1], at[2])] = 1;
                    }
                }
            }
        }
    }

    for (0..count) |k| {
        if (g.solid[k] != 1) continue;

        const at: i32 = @intCast(k);
        const x = @mod(at, n[0]);
        const y = @mod(@divTrunc(at, n[0]), n[1]);
        const z = @divTrunc(at, n[0] * n[1]);

        for (0..125) |j| {
            const q = [3]i32{ x + @as(i32, @intCast(j % 5)) - 2, y + @as(i32, @intCast((j / 5) % 5)) - 2, z + @as(i32, @intCast(j / 25)) - 2 };

            if (q[0] < 0 or q[1] < 0 or q[2] < 0 or q[0] >= n[0] or q[1] >= n[1] or q[2] >= n[2]) continue;

            const i = g.at(q[0], q[1], q[2]);

            if (g.solid[i] == 0) g.solid[i] = 2;
        }
    }

    var hands: [3]?std.Thread = @splat(null);

    for (&hands, 1..) |*hand, k| hand.* = std.Thread.spawn(.{}, Grid.slices, .{ g, k, hands.len + 1 }) catch null;

    g.slices(0, hands.len + 1);

    for (hands, 1..) |hand, k| if (hand) |h| h.join() else g.slices(k, hands.len + 1);

    for (0..count) |k| {
        if (g.solid[k] != 1) continue;

        const at: i32 = @intCast(k);
        const x = @mod(at, n[0]);
        const y = @mod(@divTrunc(at, n[0]), n[1]);
        const z = @divTrunc(at, n[0] * n[1]);
        var sum: u32 = 0;
        var near: u32 = 0;

        for (ways) |way| {
            const q = [3]i32{ x + way[0], y + way[1], z + way[2] };

            if (q[0] < 0 or q[1] < 0 or q[2] < 0 or q[0] >= n[0] or q[1] >= n[1] or q[2] >= n[2]) continue;

            const i = g.at(q[0], q[1], q[2]);

            if (g.solid[i] != 2) continue;

            sum += g.out[i];
            near += 1;
        }

        g.out[k] = @intCast(if (near > 0) sum / near else 90);
    }

    const room: Room = .{ .texture = gl.genTexture(), .low = from, .size = vec(@floatFromInt(n[0]), @floatFromInt(n[1]), @floatFromInt(n[2])).scale(cell), .cell = cell };

    gl.bind(room_unit, gl.volume, room.texture);
    gl.image3(gl.r8, n[0], n[1], n[2], gl.red, g.out.ptr);
    gl.filter(gl.volume, false, false);
    gl.param(gl.volume, 0x8072, 0x812f);
    gl.bind(room_unit, gl.volume, 0);
    gl.bind(0, gl.flat, 0);

    return room;
}

pub fn dropRoom(room: *Room) void {
    gl.dropTexture(&room.texture);
}

const room_unit = 9;
const shade_map = 10;
const shade_side: c_int = if (phone) 768 else 1536;
pub const shade_count = if (phone) 2 else 3;

pub const Shade = struct {
    target: [2]c_uint = .{ 0, 0 },
    owner: usize = 255,
    sun: Vec3 = .{},
    pose: f32 = 0,
    view: rl.Matrix = std.mem.zeroes(rl.Matrix),
    metres: [2]f32 = .{ 1, 1 },
};

pub fn fit(sun: Vec3, low: Vec3, high: Vec3) struct { rl.Matrix, [2]f32 } {
    const d = sun;
    const long = vec(0, 0, 1).sub(d.scale(d.z));
    const u = if (long.length() > 0.2) long.normalize() else vec(0, 1, 0).sub(d.scale(d.y)).normalize();
    const v = d.cross(u);
    var lo = vec(1e9, 1e9, 1e9);
    var hi = vec(-1e9, -1e9, -1e9);

    for (0..8) |k| {
        const p = vec(if (k & 1 == 0) low.x else high.x, if (k & 2 == 0) low.y else high.y, if (k & 4 == 0) low.z else high.z);
        const q = vec(p.dot(u), p.dot(v), -p.dot(d));

        lo = vec(@min(lo.x, q.x), @min(lo.y, q.y), @min(lo.z, q.z));
        hi = vec(@max(hi.x, q.x), @max(hi.y, q.y), @max(hi.z, q.z));
    }

    lo = lo.sub(vec(0.3, 0.3, 0.3));
    hi = hi.add(vec(0.3, 0.3, 0.3));

    const s = vec(1 / (hi.x - lo.x), 1 / (hi.y - lo.y), 1 / (hi.z - lo.z));

    return .{ .{
        .m0 = u.x * s.x,
        .m4 = u.y * s.x,
        .m8 = u.z * s.x,
        .m12 = -lo.x * s.x,
        .m1 = v.x * s.y,
        .m5 = v.y * s.y,
        .m9 = v.z * s.y,
        .m13 = -lo.y * s.y,
        .m2 = -d.x * s.z,
        .m6 = -d.y * s.z,
        .m10 = -d.z * s.z,
        .m14 = -lo.z * s.z,
        .m15 = 1,
    }, .{ hi.x - lo.x, hi.y - lo.y } };
}

fn clip(m: rl.Matrix) rlgl.Matrix {
    return .{
        .m0 = m.m0 * 2,
        .m4 = m.m4 * 2,
        .m8 = m.m8 * 2,
        .m12 = m.m12 * 2 - 1,
        .m1 = m.m1 * 2,
        .m5 = m.m5 * 2,
        .m9 = m.m9 * 2,
        .m13 = m.m13 * 2 - 1,
        .m2 = m.m2 * 2,
        .m6 = m.m6 * 2,
        .m10 = m.m10 * 2,
        .m14 = m.m14 * 2 - 1,
        .m3 = 0,
        .m7 = 0,
        .m11 = 0,
        .m15 = 1,
    };
}

pub fn cast(r: *gfx.Renderer, s: *Shade, sun: Vec3, low: Vec3, high: Vec3, pieces: []const Piece) void {
    if (s.target[0] == 0) s.target = gfx.Renderer.depthTarget(shade_side);

    s.sun = sun;
    s.view, s.metres = fit(sun, low, high);

    rlgl.rlDrawRenderBatchActive();

    const view = rlgl.rlGetMatrixModelview();
    const projection = rlgl.rlGetMatrixProjection();
    const port = gl.viewportNow();
    const frame = gl.frameNow();
    const tested = gl.enabled(gl.depth_test);

    rlgl.rlEnableFramebuffer(s.target[0]);
    rlgl.rlViewport(0, 0, shade_side, shade_side);
    rlgl.rlEnableDepthTest();
    rlgl.rlEnableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlClearScreenBuffers();
    rlgl.rlSetMatrixModelview(rlgl.rlGetMatrixTransform());
    rlgl.rlSetMatrixProjection(clip(s.view));

    for (pieces) |p| {
        for (p.model.meshes[0..@intCast(p.model.meshCount)]) |m| rl.DrawMesh(m, r.depth_material, mesh.transform(p.at, p.basis, 1));
    }

    rlgl.rlSetMatrixModelview(view);
    rlgl.rlSetMatrixProjection(projection);
    rlgl.rlEnableBackfaceCulling();
    gl.frame(frame);
    rlgl.rlViewport(port[0], port[1], port[2], port[3]);

    if (!tested) rlgl.rlDisableDepthTest();
}

const vs_src =
    \\in vec3 vertexPosition;
    \\in vec2 vertexTexCoord;
    \\in vec3 vertexNormal;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 matNormal;
    \\uniform mat4 toShip;
    \\uniform mat4 toShade;
    \\uniform vec3 eye;
    \\uniform vec4 roomLow;
    \\uniform vec3 roomFit;
    \\out vec2 uv;
    \\out vec3 nrm;
    \\out vec3 away;
    \\out vec3 room;
    \\out vec3 lay;
    \\out vec3 spot;
    \\void main() {
    \\    uv = vertexTexCoord;
    \\    vec4 world = matModel * vec4(vertexPosition, 1.0);
    \\    away = world.xyz - eye;
    \\    nrm = normalize(mat3(matModel) * vertexNormal);
    \\    spot = (toShip * world).xyz;
    \\    vec3 out1 = mat3(toShip) * nrm;
    \\    room = (spot + out1 * roomLow.w * 1.15 - roomLow.xyz) * roomFit;
    \\    lay = (toShade * vec4(spot + out1 * roomLow.w * 0.35, 1.0)).xyz;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const fs_src =
    \\in vec2 uv;
    \\in vec3 nrm;
    \\in vec3 away;
    \\in vec3 room;
    \\in vec3 lay;
    \\in vec3 spot;
    \\uniform sampler2D texture0;
    \\uniform mediump sampler3D openMap;
    \\uniform mediump sampler2DShadow shadeMap;
    \\uniform vec4 colDiffuse;
    \\uniform vec3 eye;
    \\uniform vec3 sunDir;
    \\uniform vec3 sunCol;
    \\uniform vec3 skyTop;
    \\uniform vec3 skyLow;
    \\uniform vec3 sea;
    \\uniform vec4 haze;
    \\uniform vec4 hull;
    \\uniform vec4 shadeFit;
    \\uniform vec3 shares;
    \\out vec4 finalColor;
    \\float sunSeen() {
    \\    if (shadeFit.x < 0.5) return 1.0;
    \\    vec3 q = vec3(lay.xy, min(lay.z, 1.0) - 0.0012);
    \\#ifdef PHONE
    \\    return texture(shadeMap, q);
    \\#else
    \\    vec2 t = shadeFit.yz;
    \\    float s = texture(shadeMap, q + vec3(t.x, t.y * 0.4, 0.0)) + texture(shadeMap, q + vec3(-t.x * 0.4, t.y, 0.0));
    \\    s += texture(shadeMap, q + vec3(-t.x, -t.y * 0.4, 0.0)) + texture(shadeMap, q + vec3(t.x * 0.4, -t.y, 0.0));
    \\    return s * 0.25;
    \\#endif
    \\}
    \\void main() {
    \\    float dist = length(away);
    \\    vec3 v = -away / max(dist, 0.001);
    \\    vec3 n = normalize(nrm);
    \\    if (dot(n, v) < 0.0) n = -n;
    \\    vec3 raw = texture(texture0, uv).rgb;
    \\    vec3 paint = pow(raw * colDiffuse.rgb, vec3(2.2));
    \\    float lum = dot(paint, vec3(0.3, 0.59, 0.11));
    \\    float most = max(raw.r, max(raw.g, raw.b));
    \\    float grey = 1.0 - (most - min(raw.r, min(raw.g, raw.b))) / max(most, 0.02);
    \\    float dark = smoothstep(0.022, 0.009, lum) * smoothstep(0.5, 0.9, grey);
    \\    float bare = smoothstep(0.17, 0.25, lum) * smoothstep(0.55, 0.45, lum) * smoothstep(0.75, 0.92, grey);
    \\    float glass = dark * smoothstep(0.75, 0.5, abs(n.y)) * step(hull.x, spot.y);
    \\    float side = smoothstep(0.7, 0.3, abs(n.y));
    \\#ifndef PHONE
    \\    vec3 px = dFdx(away);
    \\    vec3 py = dFdy(away);
    \\    vec3 a = cross(py, n);
    \\    vec3 b = cross(n, px);
    \\    float det = dot(px, a);
    \\    float height = sqrt(lum);
    \\    vec3 g = sign(det) * (dFdx(height) * a + dFdy(height) * b) * 0.03;
    \\    float cap = abs(det) * 0.45;
    \\    g *= min(1.0, cap / max(length(g), 1e-9)) * clamp(1.6 - dist * 0.012, 0.0, 1.0);
    \\    n = normalize(abs(det) * n - g + n * 1e-9);
    \\#endif
    \\    float plate = sin(spot.z * hull.w + 0.7 * sin(spot.y * hull.w * 0.9)) * sin(spot.y * hull.w * 1.3 + spot.z * hull.w * 0.13);
    \\    n = normalize(n + vec3(sunDir.z, 0.0, -sunDir.x) * plate * 0.022 * side * (1.0 - glass) + vec3(0.0, plate * 0.018 * side, 0.0));
    \\    float above = away.y + eye.y - hull.y;
    \\    float wet = smoothstep(hull.z * 1.1, hull.z * 0.45, above + hull.z * 0.06 * sin(spot.z * 9.0 / hull.z * 0.12 + 1.7 * sin(spot.z * 1.3 / hull.z)));
    \\    float rough = mix(0.40 + 0.07 * plate, 0.27, bare);
    \\    rough = mix(mix(rough, 0.62, dark), 0.10, max(glass, wet * 0.85));
    \\    paint *= mix(1.0, 0.42, wet);
    \\    float full = mix(shares.y, n.y > 0.0 ? shares.x : shares.z, abs(n.y));
    \\    float open = clamp(texture(openMap, room).r / full, 0.0, 1.0);
    \\    open *= open;
    \\    float seen = sunSeen();
    \\    float nv = max(dot(n, v), 0.0);
    \\    float nl = max(dot(n, sunDir), 0.0);
    \\    vec3 h = normalize(sunDir + v);
    \\    float nh = max(dot(n, h), 0.0);
    \\    float up = n.y * 0.5 + 0.5;
    \\    vec3 fill = mix(sea, mix(skyLow, skyTop, 0.45), smoothstep(0.05, 0.95, up));
    \\    fill += (sea * 1.2 + sunCol * vec3(0.006, 0.013, 0.016)) * exp(-max(above, 0.0) * 0.45) * (1.0 - up);
    \\    vec3 lit = fill * 1.2 * open + sunCol * nl * seen;
    \\    vec3 r = reflect(-v, n);
    \\    vec3 world = mix(sea, mix(skyLow, skyTop, smoothstep(0.0, 0.75, r.y)), smoothstep(-0.05 - rough * 0.5, 0.05 + rough * 0.5, r.y));
    \\    float edge = pow(1.0 - nv, 5.0);
    \\    float mirror = mix(0.045 + 0.5 * edge * (1.0 - rough), 0.30, bare);
    \\    mirror = mix(mirror, 0.10 + 0.8 * edge, max(glass, wet * 0.6)) * mix(0.25, 1.0, open);
    \\    float a2 = rough * rough * rough * rough;
    \\    float d = nh * nh * (a2 - 1.0) + 1.0;
    \\    float glint = min(a2 / (3.1416 * d * d), 9.0) * nl * seen * (0.14 + 0.6 * bare + 0.7 * edge);
    \\    vec3 c = paint * lit * (1.0 - mirror * 0.6) + world * mirror * mix(vec3(1.0), paint * 2.6, bare) + sunCol * glint;
    \\    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    \\    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    \\    c = mix(c, haze.rgb, 1.0 - exp(-max(dist - 60.0, 0.0) * haze.w));
    \\    finalColor = vec4(c, 1.0);
    \\}
;

const pool_vs =
    \\in vec3 vertexPosition;
    \\uniform mat4 mvp;
    \\uniform mat4 matModel;
    \\uniform mat4 toShip;
    \\uniform mat4 toShade;
    \\out vec3 lay;
    \\out vec2 spot;
    \\void main() {
    \\    vec4 own = toShip * matModel * vec4(vertexPosition, 1.0);
    \\    spot = own.xz;
    \\    lay = (toShade * own).xyz;
    \\    gl_Position = mvp * vec4(vertexPosition, 1.0);
    \\}
;

const pool_fs =
    \\in vec3 lay;
    \\in vec2 spot;
    \\uniform mediump sampler2DShadow shadeMap;
    \\uniform vec4 shadeFit;
    \\uniform vec4 hull;
    \\uniform vec4 pool;
    \\out vec4 finalColor;
    \\void main() {
    \\    float dark = 0.0;
    \\    if (shadeFit.x > 0.5 && lay.x > 0.0 && lay.y > 0.0 && lay.x < 1.0 && lay.y < 1.0) {
    \\        vec3 q = vec3(lay.xy, min(lay.z, 1.0) - 0.002);
    \\        vec2 t = shadeFit.yz * pool.w;
    \\        float s = texture(shadeMap, q + vec3(t.x, t.y * 0.4, 0.0)) + texture(shadeMap, q + vec3(-t.x, -t.y * 0.4, 0.0));
    \\#ifndef PHONE
    \\        s += texture(shadeMap, q + vec3(-t.x * 0.4, t.y, 0.0)) + texture(shadeMap, q + vec3(t.x * 0.4, -t.y, 0.0));
    \\        s += texture(shadeMap, q + vec3(t.x * 2.0, -t.y * 1.7, 0.0)) + texture(shadeMap, q + vec3(-t.x * 1.7, t.y * 2.0, 0.0));
    \\        s += texture(shadeMap, q + vec3(-t.x * 2.0, -t.y * 1.7, 0.0)) + texture(shadeMap, q + vec3(t.x * 1.7, t.y * 2.0, 0.0));
    \\        s *= 0.25;
    \\#endif
    \\        dark = 1.0 - s * 0.5;
    \\    }
    \\    float along = clamp(abs(spot.y) / hull.y, 0.0, 1.0);
    \\    float wide = hull.x * sqrt(max(1.0 - along * along * along, 0.0));
    \\    float gap = max(abs(spot.x) - wide, 0.0) + max(abs(spot.y) - hull.y, 0.0);
    \\    float near = exp(-gap * hull.z);
    \\    finalColor = vec4(pool.rgb, max(dark * 0.44, near * 0.5));
    \\}
;

const names = [_][:0]const u8{ "eye", "sunDir", "sunCol", "skyTop", "skyLow", "sea", "haze", "hull", "shadeFit", "shares", "roomLow", "roomFit", "toShip", "toShade", "openMap" };
const pool_names = [_][:0]const u8{ "shadeFit", "hull", "pool", "toShip", "toShade" };

var shader: ?rl.Shader = null;
var pool_shader: ?rl.Shader = null;
var pool_mesh: rl.Mesh = undefined;
var pool_material: rl.Material = undefined;
var locs: [names.len]c_int = undefined;
var pool_locs: [pool_names.len]c_int = undefined;
var blank: [2]c_uint = .{ 0, 0 };
var bound: ?*const Shade = null;

const head = if (phone) "#version 300 es\n#define PHONE\nprecision highp float;\n" else "#version 330\n";

fn made(vs: [:0]const u8, fs: [:0]const u8, wanted: []const [:0]const u8, out: []c_int) rl.Shader {
    var sh = rl.LoadShaderFromMemory(vs.ptr, fs.ptr);

    for (wanted, out) |name, *loc| loc.* = rl.GetShaderLocation(sh, name.ptr);

    sh.locs[@as(usize, @intCast(rl.SHADER_LOC_MAP_DIFFUSE)) + shade_map] = rl.GetShaderLocation(sh, "shadeMap");

    return sh;
}

fn linear(c: [3]f32, k: f32) [3]f32 {
    var out: [3]f32 = undefined;

    for (&out, c) |*o, x| o.* = std.math.pow(f32, @max(x, 0), 2.2) * k;

    return out;
}

fn send(sh: rl.Shader, loc: c_int, value: anytype) void {
    const v = value;

    rl.SetShaderValue(sh, loc, &v, switch (@TypeOf(v)) {
        [2]f32 => rl.SHADER_UNIFORM_VEC2,
        [3]f32 => rl.SHADER_UNIFORM_VEC3,
        else => rl.SHADER_UNIFORM_VEC4,
    });
}

fn plain(v: Vec3) [3]f32 {
    return .{ v.x, v.y, v.z };
}

pub fn begin(r: *gfx.Renderer, eye: Vec3) void {
    if (shader == null) {
        shader = made(comptime head ++ vs_src, comptime head ++ fs_src, &names, &locs);
        blank = gfx.Renderer.depthTarget(4);
    }

    const sh = shader.?;
    const night = r.environment.night;
    const low = linear(r.fog_color, 1);
    const top = linear(r.zenith, 1);
    const lift = std.math.lerp(1.25, 7, night);
    const glow = [3]f32{ 0.016 * night, 0.026 * night, 0.05 * night };
    var sea: [3]f32 = undefined;

    for (&sea, low, top, [_]f32{ 0.1, 0.17, 0.24 }) |*o, l, t, k| o.* = (l * 0.6 + t * 0.4) * k * lift + 0.004 + 0.006 * night;

    send(sh, locs[0], plain(eye));
    send(sh, locs[1], plain(r.sun_dir));
    send(sh, locs[2], linear(r.sun_light, std.math.lerp(3.8, 18, night)));
    send(sh, locs[3], [3]f32{ top[0] * lift + glow[0], top[1] * lift + glow[1], top[2] * lift + glow[2] });
    send(sh, locs[4], [3]f32{ low[0] * lift + glow[0], low[1] * lift + glow[1], low[2] * lift + glow[2] });
    send(sh, locs[5], sea);
    send(sh, locs[6], [4]f32{ r.fog_color[0], r.fog_color[1], r.fog_color[2], 0.00012 });
    send(sh, locs[9], shares);
    bound = null;
}

pub const Hull = struct { deck: f32, level: f32, wet: f32, plate: f32 };

pub fn ship(room: Room, shade: ?*const Shade, to_ship: rl.Matrix, h: Hull) void {
    const sh = shader.?;

    send(sh, locs[7], [4]f32{ h.deck, h.level, h.wet, h.plate });
    send(sh, locs[8], shadeFit(shade));
    send(sh, locs[10], [4]f32{ room.low.x, room.low.y, room.low.z, room.cell });
    send(sh, locs[11], [3]f32{ 1 / room.size.x, 1 / room.size.y, 1 / room.size.z });
    rl.SetShaderValueMatrix(sh, locs[12], to_ship);
    rl.SetShaderValueMatrix(sh, locs[13], if (shade) |s| s.view else mesh.identity);
    gl.bind(room_unit, gl.volume, room.texture);
    gl.bind(0, gl.flat, 0);
    rl.SetShaderValue(sh, locs[14], &@as(c_int, room_unit), rl.SHADER_UNIFORM_INT);
    bound = shade;
}

fn shadeFit(shade: ?*const Shade) [4]f32 {
    const s = shade orelse return .{ 0, 0, 0, 0 };

    return .{ 1, 0.045 / s.metres[0], 0.045 / s.metres[1], 0 };
}

pub fn draw(model: rl.Model, transform: rl.Matrix) void {
    for (model.meshes[0..@intCast(model.meshCount)], 0..) |m, i| {
        var material = model.materials[@intCast(model.meshMaterial[i])];
        const kept = material.maps[shade_map];

        material.shader = shader.?;
        material.maps[shade_map].texture = .{ .id = if (bound) |s| s.target[1] else blank[1], .width = shade_side, .height = shade_side, .mipmaps = 1, .format = 1 };
        rl.DrawMesh(m, material, transform);
        material.maps[shade_map] = kept;
        gfx.draw_calls += 1;
        gfx.draw_tris += @intCast(m.triangleCount);
    }
}

pub fn pool(shade: ?*const Shade, at: rl.Matrix, to_ship: rl.Matrix, half: [2]f32, tint: [3]f32, soft: f32) void {
    if (pool_shader == null) {
        pool_shader = made(comptime head ++ pool_vs, comptime head ++ pool_fs, &pool_names, &pool_locs);
        pool_mesh = rl.GenMeshPlane(1, 1, 1, 1);
        pool_material = rl.LoadMaterialDefault();
        pool_material.shader = pool_shader.?;
    }

    const sh = pool_shader.?;

    send(sh, pool_locs[0], shadeFit(shade));
    send(sh, pool_locs[1], [4]f32{ half[0], half[1], 1.6 / half[0], 0 });
    send(sh, pool_locs[2], [4]f32{ tint[0], tint[1], tint[2], soft });
    rl.SetShaderValueMatrix(sh, pool_locs[3], to_ship);
    rl.SetShaderValueMatrix(sh, pool_locs[4], if (shade) |s| s.view else mesh.identity);
    pool_material.maps[shade_map].texture = .{ .id = if (shade) |s| s.target[1] else blank[1], .width = shade_side, .height = shade_side, .mipmaps = 1, .format = 1 };
    rlgl.rlDrawRenderBatchActive();
    rlgl.rlDisableDepthMask();
    rlgl.rlDisableBackfaceCulling();
    rlgl.rlSetBlendMode(rl.BLEND_ALPHA);
    rl.DrawMesh(pool_mesh, pool_material, at);
    rlgl.rlEnableBackfaceCulling();
    rlgl.rlEnableDepthMask();
    gfx.draw_calls += 1;
}

pub fn drop() void {
    if (shader) |s| rl.UnloadShader(s);
    if (blank[0] != 0) gfx.Renderer.freeTarget(blank);

    if (pool_shader) |s| {
        rl.UnloadShader(s);
        rl.UnloadMesh(pool_mesh);
        rl.MemFree(pool_material.maps);
    }

    blank = .{ 0, 0 };
    shader = null;
    pool_shader = null;
}

pub fn dropShade(s: *Shade) void {
    if (s.target[0] != 0) gfx.Renderer.freeTarget(s.target);

    s.* = .{};
}

pub fn undo(at: Vec3, b: Basis) rl.Matrix {
    return .{
        .m0 = b.x.x,
        .m4 = b.x.y,
        .m8 = b.x.z,
        .m12 = -b.x.dot(at),
        .m1 = b.y.x,
        .m5 = b.y.y,
        .m9 = b.y.z,
        .m13 = -b.y.dot(at),
        .m2 = b.z.x,
        .m6 = b.z.y,
        .m10 = b.z.z,
        .m14 = -b.z.dot(at),
        .m15 = 1,
    };
}
