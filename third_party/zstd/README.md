# zstd decoder

Decompression part of the official zstd 1.5.7 library (`lib/zstd.h`, `lib/zstd_errors.h`, `lib/common/`, `lib/decompress/`), BSD license (`LICENSE`). The compression side, legacy formats, dictionary builder and assembly files are left out.

- archive: `zstd-1.5.7.tar.gz` from https://github.com/facebook/zstd/releases/tag/v1.5.7
- archive SHA-256: `eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3`

Compiled into the game (`addZstd` in `build.zig`) to unpack the `.zst` and `.tar.zst` assets in `src/client/pack.zig`.
