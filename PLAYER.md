# Go2 Dance Party — Performance player

## Pre-show checklist

1. Battery ≥ 60 % (4 full songs ≈ 16 min of dancing).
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
.venv/bin/python tools/choreo.py stayin-alive get-lucky levels all-i-want

# the show
GO2_IP=192.168.11.113 GO2_AES_KEY=<key> .venv/bin/python tools/player.py
# phone: the URL printed at start, e.g. http://<mac-ip>:8080/?variant=A   (A/B/C layouts)

# without the robot
.venv/bin/python tools/player.py --dry
PYTHONPATH=tools .venv/bin/python tools/test_player.py
```

## On the phone

- **START / STOP**: STOP fades the music and leaves the robot standing.
- **EMERGENZA**: music cut, StopMove, StandDown. **Rialza** stands it up again.
- **RIPRENDI** appears after a robot link loss + reconnect; restarts from the interrupted Phrase. Never automatic.
- **−20 / +20 ms**: sync offset (saved in `choreo/show.json`). Raise it if the robot is late on the beat.

## Rehearsal tuning

- Watch bounce land on the kick; adjust the sync offset.
- Per-song amplitude: `choreo/<song>.overrides.toml` → `gain = 0.8` (default), then re-run `choreo.py`.
- Swap a Phrase's move: `[[override]] bar = 33  move = "circle4"` (or a Native Move), then re-run `choreo.py`.
- The hardware stop is always the Companion remote: **P double-press**.
