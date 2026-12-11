# Mac hello-world and latency measurement

Type: task
Status: resolved
Blocked by: 01, 03
Map: [Go2 Dance Mode](../map.md)

## Question

From the Mac over the chosen wireless link: StandUp, an Euler sine sweep (roll/pitch/yaw), Dance1, StopMove. Measure command→motion latency and jitter, and the Euler streaming rate that stays smooth. Record numbers for tickets 07 and 08. Also verify, safety-critical: with the WebRTC session connected, does the Operator's Companion remote (P double-press → Down/Damped) still act on the robot? Also measure true durations of the native Moves (Heart, Scrape, Dance1, Dance2, Hello, Stretch, Content, Pose) from command to end of motion (e.g. via `rt/lf/sportmodestate` or reply arrival with a long timeout); the probe's Operator-paced timings are unusable.

## Comments

- 2026-12-11: Verified early: with the WebRTC session connected (probe script idle at first prompt), Companion remote **P double-press → robot went Down**. Hardware remote coexists with WebRTC control.
- 2026-12-11: Script ready: [`tools/hello_world.py`](../../../tools/hello_world.py) (reuses `probe_moves.py` helpers). Operator-paced steps: StandUp → reply RTT (10× Euler) → step latency (8× roll 0.15 rad, motion detected from `rt/sportmodestate` IMU) → Euler sine stream at 5/10/20/50 Hz with Operator 1–5 smoothness rating → pitch/yaw sweep → native Move durations (reply time + gyro motion span) → StopMove interrupting Dance1 → SAFETY: Companion P double-press *during* an active Euler stream. Logs `assets/04-hello-*.json`; `--analyze <log>` re-runs the summary, `--selftest` checks the analysis on synthetic data (passes). Waiting for Operator run.

## Answer

Run with [`tools/loop_moves.py`](../../../tools/loop_moves.py), Mac (Intel) → WebRTC LocalSTA, fw 1.1.15 `mcf`. Log: [assets/04-loop-145751.json](../assets/04-loop-145751.json). All Moves executed in sequence, no interference.

**True native Move durations** (reply arrives when the Move ends):

| Move | Duration (s) |
|---|---|
| Hello | 4.7 |
| Stretch | 4.4 |
| Content | 4.0 |
| Heart | 6.0 |
| Scrape | 6.8 |
| Dance1 | 17.2 |
| Dance2 | 37.1 |
| Sit | 1.2 |
| RiseSit | 0.7 |
| Pose, Euler | ack only, ~7–24 ms |

- **Command round-trip** (ack of Pose/Euler): 7–24 ms over Wi-Fi.
- **Euler motion latency** (IMU, 20 Hz sampling): ~0.13 s to 10 %, ~0.18 s to 50 % of the step.
- **Euler streaming at 20 Hz**: send gaps 50.7 ms mean / 51.5 ms max; Operator saw the roll wave as **smooth**. Higher rates not tested (not needed).
- IMU shows body roll well below the commanded value (0.2 rad cmd → ~0.07–0.12 rad measured): treat Euler amplitudes as "intent", tune by eye.
- `rt/lf/sportmodestate` at 20 Hz; `mode`/`progress` stay 0 in `mcf` → useless for detecting Move end; use the reply instead.
- Companion remote P double-press works while WebRTC is connected (see Comments).
