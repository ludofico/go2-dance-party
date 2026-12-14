# Build the Performance player

Type: task
Status: claimed
Blocked by: 09, 10, 11, 14
Map: [Go2 Dance Mode](../map.md)

## Question

Build the single-process player on the Mac per Host topology: load a Choreography, play its Song Edit on the wired speaker with the audio clock as master (dynamic DAC↔Mac anchoring), stream Custom Moves (Pose mode, 20 Hz, lead, caps, rate limit) and trigger Native Moves on time, expose the Operator Remote, and enforce the Safety envelope. Done when all 3 Performances run end to end on the robot without intervention.

## Comments

- 2026-12-11: Built: [`tools/choreo.py`](../../../tools/choreo.py) (generator, deterministic, invariant check), [`tools/player.py`](../../../tools/player.py) (single process: WebRTC + audio master clock + Flask remote + safety), [`tools/player_remote.html`](../../../tools/player_remote.html) (variants A/B/C from the Operator Remote prototype, wired; added RIPRENDI, Rialza, sync ±20 ms, EMERGENZA = StandDown), [`tools/test_player.py`](../../../tools/test_player.py) (full dry Performances: all 4 songs pass safety invariants), [`PLAYER.md`](../../../PLAYER.md) (checklist + run). Dry-run via HTTP API OK. **Next: run on the robot.**
- 2026-12-14: ⚠ **Fall** during the story's part 4 (Party): `bell` (roll pendulum with a snap, 0.72 rad cap, energy high, 2.5 rad/s limit) lifted the back legs; the robot then lost balance and fell. Fix: caps roll 0.5 / pitch 0.45 / yaw 0.6, combined rate 1.8 rad/s, per-move bell 1.2, shake/wiggle/circle2 1.5, bell smooth (no snap). Rate limit bounds speed, not acceleration: avoid snapping shapes.
- 2026-12-14: Show = All I Want story (choreo/all-i-want.story.json). Not done: no clean end-to-end robot run yet (fall in part 4).
- 2026-12-14 (2nd log): full run completed; turns/twists end within 2–6° of target; twist min foot load 29% (natives 24–31%). Bug: circlebounce/bounce_half after a twist measured ~1–2° — Pose on sent in the same tick as the twist's StopMove was ignored → Pose on now deferred 0.4 s after any turn/twist.
- 2026-12-14 (3rd run of the 18:12 log): Custom Moves still (0.4–1°) after START pressed again without restarting the player — settle_until (song time) left at ~134 s by the previous Performance deferred every Pose on. Fixed (reset per Performance), regression test added, operator actions now logged.
- 2026-12-14: Show cut to the song window 50→180 s (2:10, Operator): same choreography trimmed (`window` in the story), audio starts at 50 s and fades at 180 s; ends on the strike after Heart@172, facing 270°.
- 2026-12-14 19:18 ⚠ **2nd fall**, at 164 s, twist starting right after Hello (roll −41° within 1 s, then rolled over). Contributing bugs: (1) heading corrupted by Euler flips while reared up in Heart (−363°), so turns/twists spun up to ~320° at 1.5 rad/s; (2) guards ran only in Pose mode, never during turn/twist. Fixes: heading ignores yaw when tilted > 45° and jumps > 0.2 rad/sample; tilt guard 25° during turn/twist (StopMove); yaw-rate ramp 2 rad/s²; 0.5 s settle between a Native Move and a twist. Regression tests added.
