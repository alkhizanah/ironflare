const shared = @import("shared");

const terrain = shared.terrain;
const Vec3 = shared.math.Vec3;
const vec = shared.math.vec;

const facet: f32 = 2.5;

pub fn foot(x: f32, z: f32) Vec3 {
    const cx = @floor(x / facet) * facet;
    const cz = @floor(z / facet) * facet;
    const u = (x - cx) / facet;
    const v = (z - cz) / facet;
    const a = terrain.height(cx, cz);
    const f = terrain.height(cx + facet, cz + facet);

    if (u < v) {
        const side = terrain.height(cx, cz + facet);

        return vec(x, a + (side - a) * v + (f - side) * u, z);
    }

    const side = terrain.height(cx + facet, cz);

    return vec(x, a + (side - a) * u + (f - side) * v, z);
}
