# More Custom Moves

Type: prototype
Status: open
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

Which further Custom Moves (Sway, Twist on yaw, Hit accent, Hold, others the agent proposes) earn a place in the show, under the Custom Move set's rules (Pose mode, 20 Hz, lead 0.15 s, caps, ≤2.5 rad/s combined)? Prototype each on the robot with the metronome and record shape, cycle, rate cap and verdict. Nice-to-have for today: the generator can start with the five accepted moves.

## Comments

- 2026-12-14: 9 story moves defined in `player.STORY` (look, play_bow, head_tilt, bell, wiggle, bounce_half, sniff, shake, sway); dry-checked within caps and 2.5 rad/s (shake/wiggle get trimmed small). **Not yet validated on the robot** — test with `proto_custom_moves.py`.
- 2026-12-14: ⚠ **Fall** during the story's part 4 (Party): `bell` (roll pendulum with a snap, 0.72 rad cap, energy high, 2.5 rad/s limit) lifted the back legs; the robot then lost balance and fell. Fix: caps roll 0.5 / pitch 0.45 / yaw 0.6, combined rate 1.8 rad/s, per-move bell 1.2, shake/wiggle/circle2 1.5, bell smooth (no snap). Rate limit bounds speed, not acceleration: avoid snapping shapes.
- 2026-12-14: Added `tap` (bell taps, 0.4 s cos² bumps on detected sleigh-bell hits, story step ["tap","bells",55]); prototype now shares the show's limiter. All moves verified ≤ ZMP acceleration budget in simulation; still unvalidated on the robot.
- 2026-12-14: Show log analysis: native moves reach 24–38 % min foot load, Custom Moves 46–97 % (wiggle/shake/bell nearly invisible: 1–5°). Margin K 0.5→0.6 (α ≈ 14–16 rad/s²), roll cap 0.55, bell one swing per bar (~22°), new `twist` (Move yaw ±25° stepping in place, 2 bars per cycle, IMU closed loop) replaces wiggle/shake in the story.
- 2026-12-14: MuJoCo physics sim (tools/sim_show.py, menagerie Go2): statics validated (Σ foot forces = m·g), but it does NOT reproduce the real fall (pre-fall bell → no lift-off) → relative ranking only, not a safety certificate. Next for fidelity: 20 Hz IMU+foot-force recording of a tilt sweep on the robot to identify the firmware's Pose-mode dynamics. Added `strike` (1-bar max-lean hold) and Heart pinned at 172 s; BackStand (2050) cannot be simulated (firmware controller) — needs a real-robot probe.
