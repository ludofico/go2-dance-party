"""Simulate full Performances in dry mode and check the safety invariants.

    PYTHONPATH=tools .venv/bin/python tools/test_player.py   # from the repo root
"""

import json
import math

import numpy as np

import player as P

SPORT_IDS = {v: k for k, v in P.CMD.items()}


class Recorder(P.DryConn):
    def __init__(self):
        super().__init__()
        self.log = []

    def publish_without_callback(self, topic, data=None, msg_type=None):
        name = SPORT_IDS[data["header"]["identity"]["api_id"]]
        self.log.append((self.t, name, json.loads(data["parameter"]) if data["parameter"] else None))


def perform(pl, rec, song_id):
    """One full dry Performance on an existing player (as when START is pressed again)."""
    pl.ch = json.load(open(f"choreo/{song_id}.json"))
    pl.t0s = [s["t0"] for s in pl.ch["segments"]]
    sim = {"t": pl.ch.get("start_s", 0.0)}
    pl.audio.song_time = lambda now: sim["t"]
    pl.audio.finished = False
    pl.state = "playing"
    pl.play_from(pl.ch.get("start_s", 0.0))
    pl.audio.start = lambda t=0.0: None
    while pl.state == "playing":
        rec.t = sim["t"]
        pl.tick()
        sim["t"] += 1 / P.RATE


for song in P.SONGS:
    pl = P.Player(None, None, dry=True)
    pl.conn = rec = Recorder()
    pl.ch = json.load(open(f"choreo/{song['id']}.json"))
    pl.t0s = [s["t0"] for s in pl.ch["segments"]]
    sim = {"t": pl.ch.get("start_s", 0.0)}
    pl.audio.song_time = lambda now: sim["t"]
    pl.audio.finished = False
    pl.state, pl.seg_i = "playing", 0
    while pl.state == "playing":
        rec.t = sim["t"]
        pl.tick()
        sim["t"] += 1 / P.RATE
    pose, prev, vel, eulers, natives, acc_use, last_z = False, np.zeros(3), np.zeros(3), 0, [], 0.0, 0.0
    for t, name, param in rec.log:
        if name == "Pose":
            pose, prev, vel = param["data"], np.zeros(3), np.zeros(3)
        elif name == "Euler":
            assert pose, f"{song['id']}: Euler outside Pose mode at {t:.2f}"
            v = np.array([param["x"], param["y"], param["z"]])
            assert np.all(np.abs(v) <= P.CAPS + 1e-6), (t, v)
            assert np.linalg.norm(v - prev) * P.RATE <= P.MAX_RATE + 0.05, (t, v, prev)
            nv = (v - prev) * P.RATE
            acc_use = max(acc_use, float(np.max(np.abs(nv - vel) * P.RATE / P.ACC_MAX)))
            assert acc_use <= 1.03, f"{song['id']}: angular acceleration over the ZMP budget at {t:.2f}s"
            prev, vel, eulers = v, nv, eulers + 1
        elif name == "Move":
            assert not pose and param["x"] == 0 and param["y"] == 0 and abs(param["z"]) <= P.TURN_MAX_RATE, (t, param)
            assert abs(param["z"] - last_z) * P.RATE <= P.TURN_ACC + 0.05, f"yaw-rate step at {t:.2f}s"
            last_z = param["z"]
        else:
            assert P.CMD[name] in P.ALLOWED
            if name == "StopMove":
                last_z = 0.0
            if name not in ("BalanceStand", "StopMove"):
                assert not pose or name == "RiseSit", f"{name} sent in Pose mode at {t:.2f}"
                natives.append(name)
    assert pl.state == "done" and rec.log[-1][1] == "BalanceStand"
    moves = sum(1 for _, n, _ in rec.log if n == "Move")
    natives = [n for n in natives if n != "Move"]
    print(f"{song['id']:13} ok  euler frames {eulers:5d}  move frames {moves:4d}  accel use {100 * acc_use:.0f}%"
          f"  commands {' '.join(natives)}")


# Regression (2026-12-14 run 3): a second Performance on the same player must re-enable Pose for its Custom Moves.
for song in P.SONGS:
    pl = P.Player(None, None, dry=True)
    pl.conn = rec = Recorder()
    pl.audio.start = lambda t=0.0: None
    perform(pl, rec, song["id"])
    n_first = len(rec.log)
    perform(pl, rec, song["id"])
    second = rec.log[n_first:]
    first_custom = next(s["t0"] for s in pl.ch["segments"] if s["kind"] == "custom")
    pose_on = [t for t, n, p in second if n == "Pose" and p["data"]]
    assert pose_on and pose_on[0] <= first_custom + 1.0, f"second run: Pose on at {pose_on[:1]}, first custom at {first_custom}"
    print(f"{song['id']:13} ok  second Performance re-enables Pose at {pose_on[0]:.1f}s")


# Regression (2026-12-14 fall): Euler flips while reared up (Heart) must not corrupt the heading.
pl = P.Player(None, None, dry=True)
for rpy in [(0.0, 0.0, 0.0), (0.0, -0.8, 0.02), (3.12, -1.40, 3.10), (-3.13, -1.45, -3.1), (0.0, -0.2, 0.03),
            (0.01, 0.0, 0.05), (0.0, 0.0, 1.2), (0.0, 0.0, 1.21)]:
    pl.on_state({"data": {"imu_state": {"rpy": list(rpy)}}})
assert abs(pl.heading - 0.03) < 0.01, f"heading corrupted by Euler flips: {math.degrees(pl.heading):.0f}°"
print(f"heading ok through a rear-up and a glitch: {math.degrees(pl.heading):.1f}°")
