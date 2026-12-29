// Additional shoots on the near mesh only. Preserve whole UV islands, donor
// normals and the original material, including the alpha-tested stem bases.
const std = @import("std");
const rl = @import("raylib");
const ext = @import("meshext.zig");
const math = @import("shared").math;

pub fn refine(model: rl.Model, file: []const u8, detail: u8, cap: usize) void {
    const fern = std.mem.eql(u8, file, "forest/fern.glb");
    const sage = std.mem.eql(u8, file, "frontier/sage.glb");
    if ((!fern and !sage) or detail == 0 or model.meshCount != 1) return;
    const part: *rl.Mesh = @ptrCast(&model.meshes[0]);
    if (part.indices == null or part.normals == null or part.texcoords == null or part.colors == null) return;
    const triangles: usize = @intCast(part.triangleCount);
    const vertices: usize = @intCast(part.vertexCount);
    const budget = @min(triangles, cap -| triangles);
    if (sage) return sageForks(part, budget);
    // The fronds are ordered root to tip. Do not truncate a leaf when
    // Medium runs out of space. The break must separate disjoint indices.
    var count: usize = 0;
    var high: usize = 0;
    for (0..budget) |t| {
        for (part.indices[3 * t ..][0..3]) |id| high = @max(high, id);
        if (t + 1 == triangles or part.indices[(t + 1) * 3] > high) count = t + 1;
    }
    if (count == 0) return;
    var used: usize = 0;
    for (part.indices[0 .. count * 3]) |id| used = @max(used, @as(usize, id) + 1);
    if (used > vertices) return;
    var next = ext.begin(part, used, count) orelse return;
    const turn: f32 = 0.57;
    const cs = @cos(turn);
    const sn = @sin(turn);
    for (0..used) |i| {
        const j = vertices + i;
        const p = part.vertices[i * 3 ..][0..3];
        const n = part.normals[i * 3 ..][0..3];
        const r = @sqrt(p[0] * p[0] + p[2] * p[2]);
        // Young fern fronds unfurl more vertically at the centre.
        const width: f32 = 0.61;
        const height = p[1] * 0.79 + 0.21 * r;
        next.vertices[j * 3 ..][0..3].* = .{ width * (cs * p[0] - sn * p[2]), height, width * (sn * p[0] + cs * p[2]) };
        next.normals[j * 3 ..][0..3].* = .{ cs * n[0] - sn * n[2], n[1], sn * n[0] + cs * n[2] };
        next.texcoords[j * 2 ..][0..2].* = part.texcoords[i * 2 ..][0..2].*;
        if (next.texcoords2 != null) next.texcoords2[j * 2 ..][0..2].* = part.texcoords2[i * 2 ..][0..2].*;
        if (next.tangents != null) {
            const u = part.tangents[i * 4 ..][0..4];
            next.tangents[j * 4 ..][0..4].* = .{ cs * u[0] - sn * u[2], u[1], sn * u[0] + cs * u[2], u[3] };
        }
        const tint: [3]f32 = .{ 0.89, 0.96, 0.77 };
        for (next.colors[j * 4 ..][0..3], part.colors[i * 4 ..][0..3], tint) |*dst, src, light| {
            const shade = std.math.clamp(0.76 + height * 0.64, 0.74, 1.09);
            dst.* = @intFromFloat(@min(255.0, @as(f32, @floatFromInt(src)) * light * shade));
        }
        next.colors[j * 4 + 3] = part.colors[i * 4 + 3];
    }
    for (part.indices[0 .. count * 3], 0..) |id, k| next.indices[triangles * 3 + k] = @intCast(vertices + id);
    ext.finish(part, &next);
}

fn point(part: *const rl.Mesh, i: usize) math.Vec3 {
    const a = part.vertices[i * 3 ..][0..3];
    return math.vec(a[0], a[1], a[2]);
}

// Each shoot starts on a real woody fork. Interleave low outward branches
// and taller stems, leaving sight through to the trunk below the forks.
// Height and reach are metres from the attachment, angle is around Y.
const Shoot = struct { fork: usize, angle: f32, reach: f32, lift: f32, span: f32 };
const sprays = [_]Shoot{
    .{ .fork = 1, .angle = -1.18, .reach = 0.183, .lift = 0.171, .span = 0.153 },
    .{ .fork = 2, .angle = -2.39, .reach = 0.122, .lift = 0.256, .span = 0.162 },
    .{ .fork = 2, .angle = -0.75, .reach = 0.078, .lift = 0.303, .span = 0.151 },
    .{ .fork = 4, .angle = 1.03, .reach = 0.143, .lift = 0.223, .span = 0.176 },
    .{ .fork = 5, .angle = 0.55, .reach = 0.103, .lift = 0.294, .span = 0.168 },
    .{ .fork = 5, .angle = 1.94, .reach = 0.147, .lift = 0.201, .span = 0.133 },
    .{ .fork = 7, .angle = -0.71, .reach = 0.096, .lift = 0.202, .span = 0.167 },
    .{ .fork = 7, .angle = -1.31, .reach = 0.182, .lift = 0.147, .span = 0.122 },
    .{ .fork = 8, .angle = 0.11, .reach = 0.118, .lift = 0.264, .span = 0.138 },
    .{ .fork = 8, .angle = 0.84, .reach = 0.119, .lift = 0.194, .span = 0.137 },
    .{ .fork = 10, .angle = 2.29, .reach = 0.137, .lift = 0.156, .span = 0.148 },
    .{ .fork = 11, .angle = -2.61, .reach = 0.071, .lift = 0.232, .span = 0.139 },
    .{ .fork = 11, .angle = 2.98, .reach = 0.092, .lift = 0.271, .span = 0.142 },
};

fn sageForks(part: *rl.Mesh, budget: usize) void {
    if (budget < 2 * sprays.len or part.triangleCount != 52) return;
    // The wood samples only a narrow strip of the atlas. Recover its axes
    // from the donor triangles without depending on exported vertex numbers.
    var forks: [12]math.Vec3 = undefined;
    var found: usize = 0;
    for (0..@intCast(part.triangleCount)) |i| {
        const tri = part.indices[i * 3 ..][0..3];
        const first_u = part.texcoords[2 * tri[0]];
        const second_u = part.texcoords[2 * tri[1]];
        const third_u = part.texcoords[2 * tri[2]];
        if (@max(first_u, second_u, third_u) - @min(first_u, second_u, third_u) > 0.02) continue;
        if (found == forks.len) return;
        const base = point(part, tri[0]).lerp(point(part, tri[1]), 0.5);
        forks[found] = base.lerp(point(part, tri[2]), 0.88);
        found += 1;
    }
    if (found != forks.len) return;
    // Medium preserves the same fork positions. High bends the leafy ends
    // back upward and twists them away from the plane of the woody base.
    const segments: usize = if (budget >= 4 * sprays.len) 2 else 1;
    var next = ext.begin(part, sprays.len * (segments + 1) * 2, sprays.len * segments * 2) orelse return;
    var at: usize = @intCast(part.vertexCount);
    var idx: usize = @intCast(part.triangleCount * 3);
    for (sprays, 0..) |shoot, i| {
        // Four lateral sprays grow lower on the old stems. Their dry
        // twigs break up the empty band below the taller green shoots.
        const low = i == 0 or i == 5 or i == 7 or i == 10;
        const root = if (low) forks[shoot.fork / 3 * 3].scale(0.49) else forks[shoot.fork];
        const outward = math.flatDir(shoot.angle);
        const sign: f32 = if (i % 2 == 0) -1 else 1;
        const offset: f32 = if (i % 3 == 1) 0.1875 else 0;
        for (0..segments + 1) |row| {
            const t = @as(f32, @floatFromInt(row)) / @as(f32, @floatFromInt(segments));
            const curl = t * (1 - t);
            const spine = root.add(outward.scale((shoot.reach + @as(f32, if (low) 0.077 else 0)) * (t + 0.62 * curl))).add(math.up.scale(shoot.lift * (t - 0.22 * curl)));
            const side = math.up.cross(math.flatDir(shoot.angle + sign * (0.65 * t - 0.21)));
            const light = 0.70 + 0.30 * t + 0.27 * curl;
            for (0..2) |edge| {
                const lane: f32 = if (edge == 0) -1 else 1;
                const p = spine.add(side.scale(lane * shoot.span * (0.35 + 0.225 * t + 0.30 * curl)));
                const n = math.up.scale(0.59 + 0.38 * t).add(outward.scale(0.68 - 0.34 * t)).add(side.scale(0.23 * lane)).normalize();
                next.vertices[at * 3 ..][0..3].* = .{ p.x, p.y, p.z };
                next.normals[at * 3 ..][0..3].* = .{ n.x, n.y, n.z };
                const uv = [2]f32{ offset + 0.09375 + 0.0926 * lane * sign, 0.490 - t * 0.239 };
                next.texcoords[at * 2 ..][0..2].* = uv;
                if (next.texcoords2 != null) next.texcoords2[at * 2 ..][0..2].* = uv;
                if (next.tangents != null) next.tangents[at * 4 ..][0..4].* = .{ side.x * sign, 0, side.z * sign, sign };
                for (next.colors[at * 4 ..][0..3], [_]f32{ 255, 251, 238 }) |*dst, pigment| dst.* = @intFromFloat(pigment * light);
                next.colors[at * 4 + 3] = 255;
                at += 1;
            }
            if (row == 0) continue;
            const a: u16 = @intCast(at - 4);
            next.indices[idx..][0..6].* = .{ a, a + 1, a + 3, a, a + 3, a + 2 };
            idx += 6;
        }
    }
    ext.finish(part, &next);
}
