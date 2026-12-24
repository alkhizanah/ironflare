// Terrain-selected mixed stands. Generation is deterministic at map load and feeds the
// regular prop system, including static instance batches and per-tree LOD.
const std = @import("std");
const api = @import("api.zig");

pub const Species = struct {
    conifer: api.Kind,
    conifer_group: api.Kind,
    hardwoods: [2]api.Kind,
    pioneer: api.Kind,
    sapling: api.Kind,
};

// Match the p00–p11 diagonal used by terrainCell at both terrain resolutions.
fn surfaceY(x: f32, z: f32, half: f32, step: f32) f32 {
    const x0 = @floor((x + half) / step) * step - half;
    const z0 = @floor((z + half) / step) * step - half;
    const u = (x - x0) / step;
    const v = (z - z0) / step;
    const a = api.terrain.height(x0, z0);
    const d = api.terrain.height(x0 + step, z0 + step);
    if (u < v) return a * (1 - v) + api.terrain.height(x0, z0 + step) * (v - u) + d * u;
    return a * (1 - u) + api.terrain.height(x0 + step, z0) * (u - v) + d * v;
}

pub fn rootY(x: f32, z: f32, half: f32, scale: f32) f32 {
    const facet = api.terrain.facet;
    const ground = @min(surfaceY(x, z, half, facet), surfaceY(x, z, half, facet * 4));
    return @min(api.terrain.height(x, z), ground) - 0.17 * scale;
}

pub fn populate(b: *api.Builder, half: f32, spacing: f32, species: Species, density: *const fn (f32, f32) f32, thin: f32) void {
    var rng: api.Rng = .{ .state = 0x776f_6f64_6c61_6e64 };
    var x = -half;
    while (x + spacing <= half) : (x += spacing) {
        var z = -half;
        while (z + spacing <= half) : (z += spacing) {
            const px = x + spacing * rng.range(0.08, 0.92);
            const pz = z + spacing * rng.range(0.08, 0.92);
            const cover = density(px, pz);
            if (cover < 0.12 or rng.next() > cover) continue;

            const height = api.terrain.height(px, pz);
            // Low sheltered pockets support deciduous trees. The exposed upper
            // stands are mostly pine, with young growth breaking up their edges.
            const pocket = api.terrain.fbm(px * 0.022 + 11, pz * 0.019 - 4) -
                0.24 * api.terrain.smooth(17, 38, height);
            const pick = rng.next();
            const kind = if (cover < 0.45 and pick < 0.48)
                species.sapling
            else if (pocket > 0.47 and pick < 0.80)
                if (pocket > 0.59) species.hardwoods[@intFromBool(pick > 0.48)] else species.pioneer
            else if (pick < 0.77 and cover > 0.55)
                species.conifer_group
            else
                species.conifer;
            const scale = rng.range(0.85, 1.32) * (0.87 + cover * 0.29);
            const yaw = rng.range(0, std.math.tau);
            if (cover < 0.12 + thin) continue;
            // Decorative hillside coverage leaves the authored course colliders intact.
            b.scenery.append(b.gpa, .{
                .kind = kind,
                .pos = api.vec(px, rootY(px, pz, half, scale), pz),
                .yaw = yaw,
                .scale = scale * api.props.info(kind).scale,
            }) catch return;
        }
    }
}
