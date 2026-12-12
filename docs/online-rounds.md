# Online rounds

Online Combat rooms play timed rounds. The server owns the clock; clients only display it.

## Creating and joining

- Online, Create room, then Match length: Quick (10 min, default), Standard (15) or Long (20).
  The choice is three cards in the menu kit, so arrows, D-pad, mouse and touch all work.
- The length travels inside the sealed login request (`login.Request.minutes`). The gate clamps
  it with `net.matchMinutes`: below 13 is 10, below 18 is 15, anything else is 20. A missing or
  zero value gives 10.
- After a join the room screen shows the code and the room's clock ("7:42 LEFT IN THIS ROUND",
  "NEXT ROUND IN 0:12", or the length while the clock has not started). Join match enters.
- `DF_ONLINE=create:<map>[:<minutes>]` picks the length for scripted runs.

## Clock

- A room's clock starts when its first player spawns, not when the room is made.
- Phases: `waiting`, `live`, `results`. `net.Clock` is 3 bytes: phase, length and a 4-bit round
  counter in one byte, then the time left in tenths of a second. It rides on every snapshot and
  on the `joined` reply, so a late joiner has the remaining time at once.
- The client keeps a local countdown and re-anchors it on every snapshot (snaps when the phase or
  round changes or the error is over 0.5 s, otherwise eases in). Lost packets only delay the next
  correction; the countdown never drifts.

## End of a round

- At zero the server stops damage and projectile events, freezes scores and reports each human's
  stats to the account database the usual way (one session, one match). Players who then leave
  or time out during the results are not reported twice.
- Clients stop movement, look and fire, and show Round over: players ordered by kills (fewest
  deaths breaks ties), the winner or a draw, and the next-round countdown. ESC or START opens the
  pause menu, so leaving works at any time.
- After 15 s (`net.results_s`) the round counter steps, scores reset, everyone revives with spawn
  protection, bots move to spawn points and clients respawn themselves.
- Empty rooms still close after 45 s without humans.

## HUD

The countdown is the first cell of the top info bar (time, room, ping, score). In the last
30 seconds it turns red with a blinking dot.

## Protocol

Version 14. Old clients are refused at the header with `bad_version` ("Server runs a different
game version"). The server and every client must ship together.
