// Raylib reserves slot zero. These are one-based BODY material IDs shared by
// the three GLBs. Wheels, glass, suspension and forks use their own draws.
// Keep these modes in sync with paintmask.glsl.
pub fn mode(kind: usize, material: c_int) f32 {
    return switch (kind) {
        0 => if (material == 4) 2 else 0, // Trevita
        1 => flat(material, 3, 10, 1), // Vayanne
        2 => if (material == 1) 3 else 0, // Supercar GT
        3 => if (material == 3) 9 else 0, // Zerouno
        4 => if (material == 4) 2 else 0, // Veneno
        5 => if (material == 5) 3 else 0, // Zonda, Material.001
        6 => if (material == 3) 9 else 0, // 918
        7 => if (material == 5 or material == 6) 4 else 0, // Chiron
        8 => if (material == 5) 3 else 0, // CSL Hommage
        9 => flat(material, 9, 38, 1), // W1
        10 => if (material == 6) 4 else 0, // Venom F5
        11 => if (material == 3) 2 else 0, // GSX-R
        12 => if (material == 2) 3 else 0, // GSX-R 750
        13 => if (material == 3) 2 else 0, // XDiavel
        14 => flat(material, 3, 8, 5), // Iron 883
        15 => if (material == 1) 3 else 0, // Motocompo
        16 => if (material == 3 or material == 4) 3 else 0, // DT125
        17 => if (material == 1) 5 else 0, // Fat Boy
        18 => if (material == 1) 3 else 0, // SX125
        19 => flat(material, 1, 20, 1), // FZ16
        20 => if (material == 2) 5 else 0, // Night Rod
        21 => if (material == 4) 3 else 0, // Strada
        22 => flat(material, 4, 36, 1), // Vesper
        23 => if (material == 3) 1 else 0, // Cinnabar
        24 => if (material == 1) 6 else 0, // Dune
        25 => if (material == 1) 7 else 0, // Ridgeback
        26 => if (material == 1) 8 else 0, // Sandviper
        27, 28, 29 => if (material == 1) 1 else 0,
        else => 0,
    };
}

// vehicleart.joined stores each flat material's original ID at the centre
// of a texel in a one-row atlas. Carry its expected U in the fractional part.
fn flat(material: c_int, comptime id: c_int, comptime width: c_int, comptime direct: f32) f32 {
    if (material == id) return direct;
    if (material != width) return 0;
    const u = (@as(f32, @floatFromInt(id)) + 0.5) / @as(f32, @floatFromInt(width));
    return (if (direct == 5) @as(f32, 11) else 10) + u;
}
