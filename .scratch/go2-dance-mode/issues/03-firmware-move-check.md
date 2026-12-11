# Firmware version and available Moves

Type: task
Status: resolved
Blocked by: 01
Map: [Go2 Dance Mode](../map.md)

## Question

What exact firmware version is on the robot, and which sport commands actually execute (vs. error 3203 'API not implemented')? Checklist for the Operator: read version in the Unitree app → device info; run a probe script that calls each candidate Move once with the robot standing in a clear area, logging return codes.

## Comments

- 2026-12-11: Operator read firmware **1.1.15** from the Unitree Go app. Matches `unitree_webrtc_connect` support (1.1.15+) and the community table tested at 1.1.15 (WiggleHips, BodyHeight, MoonWalk… → 3203). Probe of available Moves still to run.
- 2026-12-11: Probe ready: [`tools/probe_moves.py`](../../../tools/probe_moves.py). Env: `.venv` (uv-managed Python 3.12, **Intel Mac x86_64**), `unitree_webrtc_connect` 2.4.1 + `cryptography<48` (51.x has no Intel-mac wheel). Needs `GO2_IP` + `GO2_AES_KEY` (fw 1.1.15 per-device key, fetched once via `unitree-fetch-aes-key`). Logs to `assets/03-probe-*.json`. Waiting for Operator run.

## Answer

Firmware **1.1.15**, motion mode **`mcf`** (use `SPORT_CMD_MCF` ids). Probe log: [assets/03-probe-124714.json](../assets/03-probe-124714.json). Operator confirmed motion for every Move except the two legacy ones.

| Move | id | Reply | Works |
|---|---|---|---|
| Hello, Stretch, Content, Sit, RiseSit, Pose(true/false), Euler (roll/pitch/yaw 0.15 rad, reset 0) | 1016, 1017, 1020, 1009, 1010, 1028, 1007 | code 0 | yes |
| Heart, Scrape, Dance1, Dance2 | 1036, 1029, 1022, 1023 | **no reply within 5 s** (timeout) | yes |
| WiggleHips, BodyHeight | 1033, 1013 | **3203** not implemented | no |

- Long native Moves seem to reply only at the end (or never): the sequencer must not block on their reply.
- Logged durations are Operator-paced (include reaction time) → **not usable** as Move lengths; real durations to be measured in the Mac hello-world.
