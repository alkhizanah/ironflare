# Gyro aim

Android only. Code in `src/client/gyro.zig`, settings in the Touch tab.

## Settings

- **Gyro aim**: Off (default), While aiming, Always.
- **Gyro sensitivity**: 1.0 turns the view as far as the phone turns.
- **Invert gyro**: flips up and down.

The three rows only show when the phone has a gyroscope (`ASensorManager_getDefaultSensor`
type 4). Many Samsung A21s units have none.

## How it works

- Uses the NDK `ASensorManager`, no Java. The event queue sits on the game thread's looper with
  a callback, so raylib's own poll loop drains it.
- The sensor is enabled only while playing with touch controls in a gyro mode (and, for While
  aiming, only while the aim input is held). It is disabled on pause, menus, a gamepad taking
  over, round end, or focus loss. With gyro off the frame cost is one branch.
- Samples arrive at 200 Hz and are integrated by timestamp, so the result does not depend on
  frame rate. Gaps longer than 50 ms are clamped.
- Axes: device rates are rotated into screen space using `Display.getRotation()` (read over JNI
  every half second while on), so both landscape orientations turn the same way. Screen Y is
  yaw, screen X is pitch, roll is ignored.
- Drift: when the corrected rate stays under 0.05 rad/s for half a second, the bias eases toward
  the raw rate (1 s time constant). The bias is kept for the session. Rates under 0.015 rad/s are
  scaled down smoothly to hide noise.

## Tests

`zig build test-input` covers axis mapping in both landscapes, invert, drift removal and long
gaps.

## Checking on a phone

```
adb logcat -s raylib | grep gyro
```

- `gyro: present 0` or `1` appears when the settings menu first opens.
- `gyro: on` and `gyro: off, bias x y z` follow the sensor state. Pause, home button and screen
  off must each print `off`.
- `adb shell dumpsys sensorservice | grep -A3 -i "active connections"` shows no gyro connection
  from `com.dronefire.game` while paused or with gyro off.
