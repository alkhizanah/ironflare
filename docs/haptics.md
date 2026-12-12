# Gamepad input and vibration

"Hall" in "Hall effect gamepad" names the sensor under each stick and trigger. A magnet moves past
a Hall sensor without touching anything, so the part does not wear and drift the way a carbon-track
potentiometer does. TMR sensors are a newer magnetic type and behave the same for us. Hall has
nothing to do with vibration: rumble comes from separate motors.

## Sticks and triggers

`client/padshape.zig` turns raw axes into game input. Settings are on the **Sticks** tab.

| Setting | Auto, Hall pad | Auto, other pad | Range |
|---|---|---|---|
| Left stick deadzone | 5% | 15% | 0 to 30% |
| Right stick deadzone | 4% | 12% | 0 to 30% |
| LT and RT deadzone | 2% | 8% | 0 to 30% |
| Trigger fire point | 12% | 25% | 0 to 90% |
| Left stick curve | linear | linear | 1.0 to 3.0 |
| Right stick curve | 1.8 | 1.8 | 1.0 to 3.0 |
| LT and RT curve | linear | linear | 1.0 to 3.0 |

- Deadzones are radial on the sticks. Travel is rescaled from the deadzone to 95%.
- The right stick keeps its edge boost, measured before the curve.
- RT and LT drive throttle and brake progressively in cars, bikes and aircraft.
- **Progressive aim** (Controller tab, on by default): LT sets how far the gun comes up, full at 70%
  pull. It is off for melee weapons (LT is block) and while driving.
- Digital actions (fire, block, double tap) press at the fire point and release about 8% lower, so a
  trigger resting on the point does not chatter.
- A pad's hair trigger mode reports the full pull after a short travel. Everything still works; pedals
  and progressive aim simply become on or off.
- A saved settings file with the old single deadzone at its default moves to Auto. A deadzone you had
  changed stays as the right stick value.

### Which pads count as Hall

Matched by name (`padshape.isHall`), on Linux also by the USB product and manufacturer strings:
GameSir (not the old T1, T2, T3, T4w, T4 Pro, G3, G4, G5, X1, X2), 8BitDo Ultimate 2, 2C, 3,
Ultimate Bluetooth and Pro 3, Flydigi Vader 3 to 5, Apex 4 and 5 and Direwolf, GuliKit, Machenike G5,
EasySMX X05, X15, D05 and D10, Mobapad, Turtle Beach Stealth Ultra, Razer Wolverine V3 and Nacon
Revolution 5 Pro. A pad that reports as a plain Xbox 360 or Switch pad cannot be told apart; set the
deadzones by hand. On Windows and Android only the name the system gives is used.

`DF_PADLOG=1` prints `hall=true` or `hall=false` when a pad connects.

## Vibration

| File | Job |
|---|---|
| `client/haptics.zig` | the patterns, a 12 voice mixer and the looping textures. No allocation, no system calls |
| `client/sense.zig` | reads the ridden vehicle and held weapon each frame: textures, crashes, landings |
| `client/motors.zig` | motor floors, send rate limit, the Linux force feedback structs |
| `client/rumble.zig` | output on a worker thread: Linux evdev, Windows XInput, Android |
| `client/pads.zig` | the Android vibration calls |

A pattern is a list of pulses (start, attack, hold, decay, heavy motor level, light motor level).
A frame takes the peak of each pulse over its whole length, so a 20 ms click survives a slow frame.
A repeated kind restarts its voice, so automatic fire does not stack. A blast or hit from one side is
moved toward that grip.

### Two uneven motors

Pads such as the GameSir G8+ have a large motor in the left grip (low, slow to spin up) and a small
one in the right grip (high, quick). Clicks and fast fire use the small motor only. Any pulse that
asks the large motor for more than 15% lasts at least 50 ms, and a unit test holds that rule. Levels
get a floor of 12% (large) and 8% (small) so quiet ones still turn the motor. Direction is a hint:
the two motors feel different, so a right-hand blast is sharper as well as further right.

### Output

- The main thread only mixes numbers (about 20 ns idle, 100 ns with everything playing, desktop) and
  wakes a worker. The worker does every system call.
- Desktop sends at most about 125 times a second, normally under 70, and refreshes a held level every
  100 ms. If the game stalls the motors stop by themselves within 400 ms.
- Android gets a waveform of up to 500 ms in 20 ms steps, rebuilt when something new happens, at most
  about 20 times a second, and every 120 ms while a texture runs.
- Pausing, menus and results stop everything. Moving **Vibration strength** plays a test pulse.

### Platforms

| Platform | State |
|---|---|
| Linux | evdev `FF_RUMBLE`. Needs a driver with force feedback (`xpad`, `hid-playstation`, `hid-nintendo`, `xpadneo`). A pad in a plain HID mode has none and the terminal says so |
| Windows | XInput pads only, loaded from the system DLL at run time. The most recently used XInput slot vibrates. DirectInput pads, including DualSense without a wrapper, get nothing |
| Android pad | two motors through `VibratorManager` on Android 12 and later, one vibrator before that. A pad that reports no vibrator uses the phone |
| Android phone | events only, no textures and no buzz per shot (reload steps still buzz). Without amplitude control, only the stronger pulses play |
| macOS | none. raylib's GLFW backend has no rumble and no Apple haptics framework is linked |

Trigger motors (Xbox impulse triggers) are not driven.

### Scenarios

Level is heavy / light motor, before the strength slider.

| Scenario | Pattern | Level | Length |
|---|---|---|---|
| Pistol, magnum | one kick | 22/55, 75/60 | 70, 125 ms |
| SMG, spinner | small motor tick per round | 0/40, 0/44 | 38 ms |
| Spinner spin up | rising hum | | while spinning up |
| Rifle, DMR | kick | 34/42, 55/55 | 62, 107 ms |
| LMG, aircraft gun | heavy tick | 50/30, 30/25 | 73, 50 ms |
| Sniper | kick, then settle | 100/75 | 360 ms |
| Shotgun | crack and thump | 100/90 | 205 ms |
| Rocket launch | crack, then push | 75/90 | 530 ms |
| Grenade | pin click, then throw swell | 40/55 | 350 ms |
| Thrown gun, fireball charge and cast | swell, rising hum | | |
| Blast, big blast | slam and rumble tail, scaled by distance and side | up to 100/100 | up to 0.57, 0.98 s |
| Dry fire, weapon swap, pickup | tiny click | 0/42, 0/24, 0/28 | under 50 ms |
| Magazine out, in, slap, rack, slide | one click per sound cue | | 40 to 150 ms |
| Shell, pump, bolt open and close, rocket in and seat | one click per sound cue | | 58 to 180 ms |
| Melee swing, heavy swing, charge | whoosh, rising hum | 0/22, 22/34 | 140, 240 ms |
| Hit, heavy hit, wall | thud | 45/52, 92/60, 15/36 | 100, 225, 45 ms |
| Block, parry, clash | sharp ring | 20/72, 30/82, 62/86 | 70 to 185 ms |
| Damage, heavy damage | thud from the attacker's side | 66/36, 96/52 | 190, 330 ms |
| Death | long slam, fading second beat | 100/62 | 0.96 s |
| Kill, knock-off dealt | double tick, double thud | 0/52, 72/50 | 140, 290 ms |
| Jump, soft and hard landing | tap, thud | 22/10, 38/12, 92/36 | 54, 92, 250 ms |
| Vehicle crash | slam scaled by impact | 90/65 | about 250 ms |
| Wall scrape | grain on the small motor | | while scraping |
| Wreck | three fading blasts | 100/82 | 1.05 s |
| Tyre shot out, then flat | snap and thud, then thumps at wheel speed | 56/100 | 375 ms, then while flat |
| Off road | rough low grain, stronger in races | | while off road |
| Drift | buzz on the small motor | | while sliding |
| Nitro yellow, blue, orange, shock | rising strength, shock has a wind-up | 26/30 to 100/82 | 0.16 to 0.79 s |
| Nitro burning | light hum by tier | | while boosting |
| Rival shockwave, rival wreck nearby | low wave from that side | | |
| Ramp launch, landing, spin, near miss | swell, double thud, swell, whisper | | |
| Grab, escape, disarm | clicks | | |
| Choke given, taken | slow squeeze, heartbeat, each strain | 30/10, 66/6 | 240, 355 ms |

Combat damage and death vibrate offline and online. `DF_GOD=1` keeps the player unhurt offline for
testing.

## GameSir G8+ MFi

Dual uneven motors, Hall sticks and triggers, hair trigger toggle (hold M and press LT or RT).
GameSir's manual lists an Xbox mode (green light) next to Android mode (dark blue light), picked
automatically on Windows, with a manual switch whose keys it does not print; the G8+ guide gives View
plus Menu. In its HID mode (USB 3537:0112, the mapping in `main.zig`) Linux has had no rumble for it.
Nothing below has been tried with the pad itself.

1. PC: plug it in and run `DF_PADLOG=1 ./combat.sh`. Expect `hall=true` on the pad line. Then the
   terminal says either `rumble: /dev/input/event...` or that the pad has no force feedback.
2. If it has none, switch the pad to Xbox mode and repeat step 1. Check that sticks, triggers and
   buttons still answer, since the pad then reports a different USB id.
3. `DF_HAPTICDEMO=1 ./combat.sh` and press a button: every pattern plays with its name printed.
   Left grip should carry thuds and blasts, right grip clicks and fire.
4. Android: plug it in, open the game, run `adb logcat | grep rumble:`. Expect `controller, two
   motors` or `controller, one vibrator`. `controller reports no vibrator, using the phone` means
   Android sees no motors in that mode.
5. If the log names the controller but you feel nothing, raise the pad's own vibration level and
   try the other mode.
6. Sticks tab: all Auto. A stick that creeps at rest needs a higher deadzone.
7. Triggers: half RT holds half throttle in a car; half LT holds the gun half raised. Then turn
   hair trigger on and check that firing and braking still release.

## Testing without a pad

| Variable | Android property | Effect |
|---|---|---|
| `DF_HAPTICLOG=1` | `debug.df.hapticlog` | prints every event, texture and motor level sent, with no pad needed |
| `DF_HAPTICDEMO=1` | `debug.df.hapticdemo` | plays every pattern and texture in turn, names printed, menus included |
| `DF_PADLOG=1` | | prints the pad and whether it counts as Hall |

`zig build test-input` runs the pattern, shaping and output tests.
