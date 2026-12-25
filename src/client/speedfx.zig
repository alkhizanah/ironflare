const std = @import("std");

pub const chase_narrow: f32 = 0.24;
pub const chase_width: f32 = 0.3;
pub const boost_fov: f32 = 5.4;
pub const punch_fov: f32 = -3.5;
pub const pinch_time: f32 = 0.12;
pub const air_back: f32 = 0.16;

// Degrees of vertical field of view above the parked chase camera.
pub const fov_speed: f32 = 19;
pub const fov_surge: f32 = 1.8;
pub const fov_dive: f32 = 1.5;
pub const fov_kick: f32 = 1.2;
pub const fov_cap: f32 = 22;
pub const fov_in: f32 = 0.18;
pub const fov_out: f32 = 0.36;
pub const fov_wobble: f32 = 0;
pub const fov_spare: f32 = 0.8;
pub const chase_hold: f32 = 0.84;

pub const open_from: f32 = 9;
pub const open_full: f32 = 50;
pub const open_curve: f32 = 0.8;
pub const open_fov: f32 = 24;
pub const open_fov_cap: f32 = 27;
pub const open_lines_from: f32 = 20;
pub const open_lines_full: f32 = 38;

pub const lines_from: f32 = 14;
pub const lines_full: f32 = 38;
pub const lines_min: f32 = 14;
pub const lines_max: f32 = 36;
pub const lines_nitro: f32 = 8;
pub const lines_cap = 44;
pub const lines_alpha: f32 = 0.5;
pub const lines_inner: f32 = 0.7;
pub const lines_reach: f32 = 0.1;
pub const lines_reach_speed: f32 = 0.17;
pub const lines_reach_surge: f32 = 0.06;
pub const lines_width: f32 = 1.15;
pub const lines_top: f32 = -0.95;
pub const lines_bottom: f32 = 0.2;

pub const shake_nitro: f32 = 0.02;
pub const shake_kick: f32 = 0.2;
pub const shake_land: f32 = 0.5;
pub const shake_move: f32 = 0.14;
pub const shake_roll: f32 = 0;
pub const shake_roll_rate: f32 = 7;
pub const shake_fov_rate: f32 = 6;

pub const shake_rate_x: f32 = 5.3;
pub const shake_rate_y: f32 = 6.7;
pub const shake_rate_z: f32 = 8.1;
pub const cam_blend: f32 = 12;
pub const pace_settle: f32 = 0.2;

pub const kick_fall: f32 = 0.35;
pub const launch_below: f32 = 36;
pub const puff_life: f32 = 1.1;
pub const puff_every: f32 = 0.03;
pub const puff_cap = 28;
pub const puff_alpha: f32 = 0.85;
pub const puff_size: f32 = 1.25;

pub const flame_reach: f32 = 1;
pub const flame_root: f32 = 1;

pub const wind_audio_from: f32 = 8;
pub const wind_audio_full: f32 = 56;
pub const wind_audio_nitro: f32 = 0.25;
pub const wind_audio_pitch: f32 = 0.7;
pub const wind_audio_pitch_gain: f32 = 0.9;
pub const wind_audio_volume: f32 = 0.7;
pub const wind_audio_curve: f32 = 1.6;

pub fn smoothstep(a: f32, b: f32, x: f32) f32 {
    const t = std.math.clamp((x - a) / (b - a), 0, 1);

    return t * t * (3 - 2 * t);
}

pub fn windLevel(speed: f32, nitro: bool) f32 {
    return @min(1.2, smoothstep(wind_audio_from, wind_audio_full, @abs(speed)) + if (nitro) wind_audio_nitro else 0);
}
