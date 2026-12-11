# Custom Move set

Type: prototype
Status: resolved
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

What Custom Moves make the robot look like it is dancing (replacing Dance1/Dance2)? Start by running **Circle** on the robot at each song's bar length (2.31 / 2.07 / 1.90 s) and low/medium/high amplitude; react; then prototype the next candidates (Bounce, Sway, Twist, Hit, Hold, others proposed by the agent) one at a time. Output: the parametric definition of each accepted Custom Move (curves per axis, cycle length in beats, amplitude per energy level).

## Comments

- 2026-12-11: Prototype [`tools/proto_custom_moves.py`](../../../tools/proto_custom_moves.py) (Circle + metronome, IMU per beat). Finding: **streamed Euler only moves the body in Pose mode** (`Pose {"data": true}`). Without it IMU stays flat (cmd ±0.64 → IMU -0.045 constant). With Pose on, roll tracks ~1:1 (0.635 → 0.61–0.66), pitch ~70 % (0.49 → 0.34). Operator: with pose on + gain 1.8 "quasi una danza, ampiezza ok, giro abbastanza a tempo" (lead 0.15 s).
- 2026-12-11: Circle slowed to 1 turn / 2 bars ("fluido"); caps raised to roll 0.72 / pitch 0.54 cmd (Operator: lower via gain if excessive). **Bounce validated**: nods correctly on the beat (lead 0.15 s, pitch sign OK). CircleBounce v1: bounce not readable → v2 gives pitch mostly to bounce (0.75) and circle mostly roll. Added circle4 (1 turn/bar) and circle2 (1 turn/2 beats) as rhythmic variants.
- 2026-12-11: ⚠ **Balance loss**: circle2 high @126 BPM (peak ~4.7 rad/s roll) → robot lost balance on rear-right leg. circle4 high @104 (~2 rad/s) was stable. Added per-axis **slew-rate limiter, max 2.5 rad/s** (configurable down only); circle2/bounce high @126 now clipped to 2.5 rad/s.
- 2026-12-11: With limiter (2.5 rad/s/axis): circle2 med @126 stable ("tranquillamente").
- 2026-12-11: circle2 still a bit unstable (rear right leg) at 2.5 rad/s/axis. Limiter switched to **combined** body angular speed (norm) ≤2.5 rad/s, plus per-move cap **circle2 ≤1.8 rad/s** (high @126 → peak roll 0.39). Operator: bounce readable in circlebounce v2; keep both circle4 and circle2, **circle4 preferred**.

## Answer

Prototype captured on branch `prototype/custom-move-set` (commit 8c55481, `tools/proto_custom_moves.py`). Validated on the robot by the Operator.

**Execution rules (all Custom Moves)**
- Run in **Pose mode** (`Pose {"data": true}`); streamed Euler does nothing outside it. Pose off before Native Moves.
- Euler streamed at **20 Hz**, commands computed for `t + lead`, **lead = 0.15 s**.
- Caps (commanded): roll 0.72, pitch 0.54, yaw 0.72 rad; × energy (low 0.4, med 0.7, high 1.0) × global gain (≤1, lower if excessive).
- **Combined body angular-speed limit ≤ 2.5 rad/s** (norm of per-frame delta × 20); per-move tighter caps below. 4.7 rad/s caused a rear-right-leg balance loss.
- Ease in over the first beat, out over the last (`0.5 − 0.5·cos`), neutral entry/exit.

**Accepted Custom Moves** (b = beats elapsed, values in [−1, 1] before scaling)

| Move | Shape | Cycle | Rate cap | Verdict |
|---|---|---|---|---|
| circle | roll = sin 2πp, pitch = cos 2πp | 8 beats (2 bars), "fluido" | 2.5 | ok |
| circle4 | same | 4 beats (1 bar) | 2.5 | **preferred** rhythmic circle |
| circle2 | same | 2 beats | **1.8** | stable only with 1.8 cap (high @126 → peak roll 0.39) |
| bounce | pitch = cos⁴(π·frac(b)), peak on every beat | 1 beat | 2.5 | nods on the beat, sign correct |
| circlebounce | roll = 0.8·circle; pitch = 0.25·circle + 0.75·bounce | 8 beats + 1 | 2.5 | bounce readable |

Not yet built: Sway, Twist, Hit, Hold (next iteration).
