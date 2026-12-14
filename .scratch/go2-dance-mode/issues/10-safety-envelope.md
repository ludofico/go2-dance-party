# Safety envelope

Type: grilling
Status: resolved
Blocked by: 07
Map: [Go2 Dance Mode](../map.md)

## Question

Given the chosen topology: how does the phone E-stop reach the robot, what heartbeat/timeout triggers StopMove or Damp on comms loss, what footprint and speed limits are enforced in software, and what is the pre-show checklist? The Operator's hardware remote is the Go2 Companion remote, whose only stop is P double-press cycling Down → Damped → Stand up: is that an acceptable hardware stop near a crowd, or is a full handheld remote / other kill path required?

## Comments

- 2026-12-11: Companion remote P double-press works while WebRTC is connected (robot went Down from standing).
- 2026-12-11: Custom Move speed limit needed: Euler peak angular rate ~4.7 rad/s (circle2 high @126) caused a rear-right leg balance loss; ~2 rad/s stable. Prototype now clamps every axis to ≤2.5 rad/s — the show player must enforce an equivalent limit.

## Answer

**Hardware stop**: Companion remote **P double-press** (cycles Down → Damped → Stand up; works while WebRTC is connected) stays in the Operator's hand at all times. It is the only path to Damp.

**Phone buttons (Operator Remote)**
- **STOP**: music fades over 1 s, body eased to neutral, Pose off, BalanceStand (robot stands still).
- **EMERGENCY** (big, red): music stops instantly, `StopMove`, then **StandDown** (controlled lie-down). No `Damp` from the phone (abrupt collapse).

**Robot link loss (Mac ↔ robot)**
- Detected in **~0.5 s**: no `rt/lf/sportmodestate` sample (20 Hz) for 0.5 s ⇒ link lost (heartbeat timeout as a backstop).
- Music pauses with a 0.3 s fade. The robot keeps its last pose or finishes a running Native Move (≤ 6.8 s); Operator uses P if needed.
- Auto-reconnect attempts for 30 s. On reconnect: Euler 0, Pose off, BalanceStand.
- Phone shows **RESUME**; **only on Operator confirmation** music + Choreography restart together from the **start of the interrupted Phrase**, clock re-anchored to audio. Never auto-resumes.

**Phone link loss**: show continues (phone is only a remote; no dead-man switch).

**Area**: clear zone **1.5 m radius** taped on the floor, crowd outside. No translation commands in the show (`Move` forbidden). Operator re-centres the robot between songs if Scrape/Content drifted it.

**Hard limits in the player** (not overridable by files or Overrides)
- Command **whitelist**: Library Moves + Pose, Euler, BalanceStand, StopMove, StandUp, StandDown, Sit/RiseSit. No jumps, flips, pounces, Move, Damp.
- Combined body angular speed ≤ 2.5 rad/s; circle2 ≤ 1.8 rad/s.
- Amplitude caps roll 0.72 / pitch 0.54 / yaw 0.72 rad.
- **Show gain 0.8** by default (rear-right-leg balance losses); raise only after a clean rehearsal.

**Pre-show checklist** (to print in the player README)
1. Battery ≥ 60 % (4 full songs ≈ 16 min of dancing).
2. Flat, **non-slippery** floor.
3. Unitree app closed; Companion remote on; test P double-press.
4. Speaker wired to the Mac; volume checked.
5. Mac and phone on the show Wi-Fi; remote page open.
6. Zone taped and clear.

## Comments

- 2026-12-14: Operator amendment: `Move` allowed in the show **only for in-place turns** (story segments `turn`): yaw only, x=y=0, |z| ≤ 1.5 rad/s, Pose off, 1 bar per 90°, IMU closed loop, StopMove + BalanceStand at the end. Enforced in player.py and test_player.py.
- 2026-12-14: ⚠ **Fall** during the story's part 4 (Party): `bell` (roll pendulum with a snap, 0.72 rad cap, energy high, 2.5 rad/s limit) lifted the back legs; the robot then lost balance and fell. Fix: caps roll 0.5 / pitch 0.45 / yaw 0.6, combined rate 1.8 rad/s, per-move bell 1.2, shake/wiggle/circle2 1.5, bell smooth (no snap). Rate limit bounds speed, not acceleration: avoid snapping shapes.
- 2026-12-14: **Physics-based limits**: ZMP margin model (PLAYER.md 'Safety model') → per-axis angular-acceleration limits ≈ 9.7/11.5/10 rad/s² with a 2nd-order limiter (bell before the fall needed ~44). Live guards: IMU tilt > caps + 0.15 rad, foot force < 20 % of standing load > 0.1 s ⇒ safety stop. Foot-force availability over WebRTC not yet verified on the robot.
- 2026-12-14: Foot-force telemetry confirmed available over WebRTC (rt/lf/lowstate foot_force): foot-lift guard is live. Margin raised to K=0.6 on log evidence; `twist` uses the turn machinery (Move yaw only, ≤ 1.2 rad/s peak).
- 2026-12-14 19:18 ⚠ **2nd fall**, at 164 s, twist starting right after Hello (roll −41° within 1 s, then rolled over). Contributing bugs: (1) heading corrupted by Euler flips while reared up in Heart (−363°), so turns/twists spun up to ~320° at 1.5 rad/s; (2) guards ran only in Pose mode, never during turn/twist. Fixes: heading ignores yaw when tilted > 45° and jumps > 0.2 rad/sample; tilt guard 25° during turn/twist (StopMove); yaw-rate ramp 2 rad/s²; 0.5 s settle between a Native Move and a twist. Regression tests added.
