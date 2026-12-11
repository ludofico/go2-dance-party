# Move Library

Type: grilling
Status: resolved
Blocked by: 03, 04
Map: [Go2 Dance Mode](../map.md)

## Question

Which Moves make the library: native sport Moves that survive the firmware check, plus custom parametric Moves (Euler/Move curves)? For each: duration in beats, energy level, safety class, entry/exit pose for Transitions.

## Answer

Two families: **Native Move** (firmware, fixed duration) and **Custom Move** (ours: parametric Euler curves streamed at 20 Hz, length in bars). Durations from the Mac hello-world.

**Native Moves (today)**

| Move | Duration | Energy | Notes |
|---|---|---|---|
| Hello | 4.7 s | medium | show opener |
| Stretch | 4.4 s | low | |
| Content | 4.0 s | low | |
| Heart | 6.0 s | medium | show closer |
| Scrape | 6.8 s | medium | |
| Sit + RiseSit | 1.2 + 0.7 s | high (accent) | on stops/breaks |

- **Removed**: Dance1, Dance2 (too long/rigid, they move the robot) → replaced later by Custom Moves; Pose (not needed for Euler); WiggleHips/BodyHeight (3203).
- Some Native Moves drift up to **~50 cm**; any drifting Native Move is used **at most once per song** (accumulation to be checked in Safety envelope).

**Custom Moves (today)**: only **Circle** (roll + pitch 90° out of phase, one cycle per bar), amplitude scaled by energy (low/medium/high). Bounce, Sway, Twist, Hit, Hold are candidates for the Custom Move set ticket. No translation, no Spin.

**Limits**: roll ±0.4, pitch ±0.3, yaw ±0.4 rad (API allows ±0.75/±0.6); tune by eye.

**Entry/exit**: every Move starts and ends neutral (Euler 0, balance stand). Custom→Custom: crossfade curves over the last beat (no return to zero). Before a Native Move: ease to neutral over 1 beat. After it: resume from neutral.

## Comments

- 2026-12-11 (from Custom Move set prototype): **correction** — Pose is *required*, not unneeded: streamed Euler only moves the body with `Pose {"data": true}` active. Custom Moves run inside Pose mode; Native Moves outside it (toggle Pose off before a Native Move). Amplitude caps under review in Custom Move set (Pose-mode roll tracks ~1:1, so the 0.4 rad cap is real ~23°).
