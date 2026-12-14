# Go2 Dance Party — Performance player

## Pre-show checklist

1. Battery ≥ 40 % (the show is one song, ~4 min).
2. Flat, **non-slippery** floor.
3. Unitree app **closed** (the robot accepts one WebRTC peer); Companion remote on; test **P double-press** (= robot down).
4. Speaker wired to the Mac (jack/USB, never Bluetooth); volume checked.
5. Mac and phone on the show Wi-Fi; Operator Remote open on the phone.
6. Zone of 1.5 m radius taped and clear; crowd outside.

## Run

```sh
# everything in one go (beat maps if missing → choreographies → player)
printf 'GO2_IP=192.168.11.113\nGO2_AES_KEY=<key>\n' > .env   # once; .env is gitignored
./start.sh            # or ./start.sh --dry
```

Step by step:

```sh
# once per song change (beat map → choreography)
.venv/bin/python tools/beatmap.py assets/songs/<song>.mp3
.venv/bin/python tools/choreo.py all-i-want    # uses choreo/all-i-want.story.json

# the show
GO2_IP=192.168.11.113 GO2_AES_KEY=<key> .venv/bin/python tools/player.py
# phone: the URL printed at start, e.g. http://<mac-ip>:8080/?variant=A   (A/B/C layouts)
# every show is logged to logs/show-<date-time>.log (moves with song time + 1 Hz telemetry)

# without the robot
.venv/bin/python tools/player.py --dry
PYTHONPATH=tools .venv/bin/python tools/test_player.py
```

## On the phone

- **START / STOP**: STOP fades the music and leaves the robot standing.
- **EMERGENZA**: music cut, StopMove, StandDown. **Rialza** stands it up again.
- **Reset posizione** (not while dancing): RecoveryStand (also from lying on a side), neutral stand, and the
  direction the robot faces becomes the new front for the show's turns.
- **RIPRENDI** appears after a robot link loss + reconnect; restarts from the interrupted Phrase. Never automatic.
- **−20 / +20 ms**: sync offset (saved in `choreo/show.json`). Raise it if the robot is late on the beat.

## The story (All I Want for Christmas Is You)

`choreo/all-i-want.story.json`: `"window": [50, 180]` plays 50 s → 180 s of the song (2:10, music fades out at
the end) with the same choreography cut to it. The full story has 5 parts of ~48 s, each opened by a 1-bar 90° turn (parts 2-5) and Hello.
Edit the steps, then re-run `choreo.py` (or `./start.sh`). Step forms are documented in `tools/choreo.py` → `story()`.
Try a single move with the metronome: `.venv/bin/python tools/proto_custom_moves.py` → `look 75 med 4`.

## Rehearsal tuning

- Watch bounce land on the kick; adjust the sync offset.
- Per-song amplitude: `choreo/<song>.overrides.toml` → `gain = 0.8` (default), then re-run `choreo.py`.
- Swap a Phrase's move: `[[override]] bar = 33  move = "circle4"` (or a Native Move), then re-run `choreo.py`.
- The hardware stop is always the Companion remote: **P double-press**.

## Safety model (why the limits are what they are)

A foot lifts when the **zero-moment point** (ZMP) leaves the support polygon of the feet. Two things
move it: the **static tilt** of the body (the centre of mass shifts) and the **angular acceleration**
of the body (inertial torque I·α). We keep the ZMP within **60 %** of the support (margin K = 0.6; it was 0.5 until the show logs showed the
firmware's own moves loading a foot down to 24–38 % while ours never went under 46 %):

    K·m·g·b  ≥  m·g·d·sin(φ_cap)  +  I·α_max     →     α_max = (K·m·g·b − m·g·d·sin φ_cap) / I

| | value | source |
|---|---|---|
| mass m | 15 kg | Unitree Go2 spec |
| feet from trunk centre b | ±0.142 m across (roll), ±0.193 m along (pitch) | go2_description URDF (hip + thigh offsets) |
| CoM lever d | 0.10 m | deliberately large (conservative) |
| inertia I | 0.30 (roll), 0.68 (pitch) kg·m² | box model of the robot + m·d² |
| tilt caps φ_cap | 0.55 roll, 0.45 pitch, 0.6 yaw rad | after the fall of 2026-12-14 |

→ **α_max ≈ 13.9 (roll), 15.6 (pitch), 10 (yaw) rad/s²**, speed ≤ 1.8 rad/s combined.
The `bell` that made the robot fall needed ~44 rad/s² — 3× the budget.

At 150 BPM a move that reverses every beat can only be small inside this budget (A ≤ α/ω²); the story
gets its size from per-bar moves and its life from `twist` (stepping in place, Move on yaw ±25°).

Every Euler command goes through `player.limit_step`: a second-order limiter (acceleration ≤ α_max per
axis, combined speed ≤ ω_max, discrete-time braking so it never overshoots). `test_player.py` checks the
whole show stays within the budget; `proto_custom_moves.py` uses the same limiter, so metronome tests
are physically identical to the show.

**Turns and twists** (Move on yaw): the yaw rate ramps at ≤ 2 rad/s² (a 0→0.86 rad/s step right after Hello
tipped the robot over on 2026-12-14), a twist starts ≥ 0.5 s after a Native Move ends, and a measured
roll/pitch above 25° during a turn/twist stops it at once. The heading ignores the IMU yaw while the robot is
tilted beyond 45° (Heart rears to 80°, where Euler angles flip) and any jump > 0.2 rad per sample.

**Live guards on the robot's sensors** (player): measured roll/pitch beyond the caps + 0.15 rad, or a
foot below 20 % of its standing load for > 0.1 s (`foot_force` in `rt/lf/lowstate`) ⇒ music fades,
body back to neutral, Pose off, robot stands. If the robot does not send foot forces the player logs
"foot-lift guard OFF" and only the tilt guard is active.

Limits of the model: rigid-body approximation, estimated d and I, firmware balance not modelled.
It explains the fall and gives conservative numbers, but it is not a substitute for testing each move
on the robot with clear space and the Companion remote in hand.
