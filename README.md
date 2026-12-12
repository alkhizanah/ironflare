


<div align="center">

![Ironflare](docs/images/logo.png)

# Ironflare

A fast stylised FPS with vehicles, aircraft and swords, built in Zig with raylib for Linux and Android.

![Ironflare gameplay on Android](docs/images/gameplay.webp)



## Racing mode (WIP)

- You can use weapons
  
 

 

https://github.com/user-attachments/assets/a859e3ea-aa82-4244-aa6b-381a6b65cfa0





</div>

# Communities
- Discord https://discord.gg/rem7qYxSqA

## Build

```
zig build -Drelease
./zig-out/bin/ironflare
```

Android needs the SDK and JDK 17 on `PATH`. Run `zig build -Dandroid -Drelease` to produce `zig-out/ironflare.apk`.

Android builds also generate the ETC2 textures that are not stored in git, so they need Python 3 with `python3 -m pip install -r tools/etcgen-requirements.txt` (etcpak, Pillow, numpy). Use `-Dpython=<path>` to pick another interpreter. Desktop builds do not need Python.

## Credits

Models used under CC BY 4.0 and modified for the game, by:
- DanielZhabotinsky
- Sidramax
- symetrik_games
- roh3d
- nabeelashrafphotography
- carlcapu9
- spartanmelon
- MadCatD
- S1Priv
- s0h1o9b
- anathlyst
- sharkycat109
- MrTjk
- vloneswrldx
- ehab60252
- UneebPlazs
- ddiaz-design
- Lambo_SC04
- kamijokhio11
- duanesmind
- TastyTony
- irons
- joshuawatt811
- Frostoise
- bumstrum
- Mince
- milinam2002
- valterjherson1
- Rohit3Dasset
- Artem.Goyko
- pasquill
- tnnv
- soidev
- FlukierJupiter
- yudhamfr
- junglebird
- Polyfork

CC0 assets by:
- Quaternius
- Kenney
- AurynSky
- ambientCG
- Poly Haven
