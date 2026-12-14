"""Five-part dance: the song (from its first locked bar) is split into 5 equal parts, bar-aligned.

Part 1 faces the start heading; parts 2-5 first turn the robot in place with Move to 90°, 180°,
270° and 360° (2 bars per turn, locked to the beat on the IMU yaw), then play random moves from
probe_moves.CANDIDATES that fit the rest of the part, each starting on a bar's beat 1.

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/five_parts.py all-i-want [--seed 7] [--plan]

--plan prints the timeline and exits (no robot). Same --seed ⇒ same dance. Ctrl-C → StopMove.
Companion remote in hand: P double-press = Down. Dance1/Dance2/Scrape drift up to ~50 cm.
"""

import argparse
import asyncio
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import numpy as np

from choreo import NATIVE_S, RISESIT_S
from player import Audio
from probe_moves import CANDIDATES
from spin import send, wrap
from unitree_webrtc_connect.constants import RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

DURATION_S = {**NATIVE_S, "Dance1": 17.2, "Dance2": 37.1}  # measured in the Mac hello-world
SKIP = {"Move", "Pose", "RiseSit", "WiggleHips", "BodyHeight"}  # Move turns; Pose/RiseSit are paired; 3203s
RATE, MAX_SPEED, K, TURN_BARS = 20.0, 1.5, 1.5, 2


def pool(bar):
    """(label, duration_s, actions) from CANDIDATES; actions = [(offset_s, name, param)]."""
    out = []
    for name, param in CANDIDATES:
        if name in SKIP or (name == "Euler" and not any(param.values())):
            continue
        if name == "Euler":  # tilt held one bar inside Pose mode, then back to neutral
            out.append((f"Euler{param}", 2 * bar, [(0.0, "Pose", {"data": True}), (0.1, "Euler", param),
                                                    (bar, "Euler", {"x": 0.0, "y": 0.0, "z": 0.0}),
                                                    (2 * bar - 0.2, "Pose", {"data": False})]))
        elif name == "Sit":  # sit for two bars, stand back up before the next bar
            out.append(("Sit", 2 * bar, [(0.0, "Sit", None), (2 * bar - RISESIT_S, "RiseSit", None)]))
        else:
            out.append((name, DURATION_S[name], [(0.0, name, None)]))
    return out


def plan(bm, seed):
    bar = 4 * 60.0 / bm["bpm"]
    bars = [t for t in bm["beats_s"][bm["downbeat_index"]::4] if t >= bm["lock_s"]]
    bars = [b for b in bars if b + bar <= bm["duration_s"]]
    edges = [bars[round(k * (len(bars) - 1) / 5)] for k in range(6)]
    rng, moves, prev = random.Random(seed), pool(bar), None
    parts = []
    for k in range(5):
        t, end, items = edges[k], edges[k + 1], []
        turn = None
        if k > 0:  # turn to the next quarter heading over 2 bars, then dance
            turn = (t, t + TURN_BARS * bar, k * math.pi / 2)
            t += TURN_BARS * bar
        while True:
            fit = [m for m in moves if m[1] <= end - t and m[0] != prev] or [m for m in moves if m[1] <= end - t]
            if not fit:
                break
            label, dur, acts = rng.choice(fit)
            items.append((t, label, dur, acts))
            prev = label
            t = next((b for b in bars if b >= t + dur - 0.05), end)  # next move on a bar's beat 1
        parts.append({"start": edges[k], "end": end, "turn": turn, "items": items})
    return {"bar": bar, "start": edges[0], "end": edges[5], "parts": parts}


def show(p):
    for k, part in enumerate(p["parts"]):
        head = f"part {k + 1}  {part['start']:6.1f}–{part['end']:6.1f}s  heading {k * 90:3d}°"
        print(head + (f"  (turn {part['turn'][0]:.1f}–{part['turn'][1]:.1f}s)" if part["turn"] else ""))
        for t, label, dur, _ in part["items"]:
            print(f"    {t:6.1f}s  {label:32} {dur:4.1f}s")


async def run(p, song, lead):
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY (or use --plan).")
    events = sorted((t + off, name, param) for part in p["parts"] for t, _, _, acts in part["items"]
                    for off, name, param in acts)
    turns = [part["turn"] for part in p["parts"] if part["turn"]]
    audio = Audio()
    audio.load(f"assets/songs/{song}.mp3")  # decode before connecting: a busy loop starves the WebRTC session
    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    imu = {"yaw": None, "t": 0.0, "n": 0, "msgs": 0}

    def on_state(msg):
        imu["msgs"] += 1
        rpy = ((msg.get("data") or {}).get("imu_state") or {}).get("rpy")
        if rpy:
            imu["yaw"], imu["t"], imu["n"] = rpy[2], time.monotonic(), imu["n"] + 1

    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LF_SPORT_MOD_STATE"], on_state)
    send(conn, "Pose", {"data": False})
    send(conn, "BalanceStand")
    for _ in range(60):  # don't start the music before the robot's state stream is flowing
        if imu["yaw"] is not None:
            break
        await asyncio.sleep(0.05)
    else:
        await conn.disconnect()
        sys.exit(f"No IMU state from the robot in 3 s (state messages seen: {imu['msgs']}).")
    print(f"robot state OK ({imu['n']} samples so far)")
    audio.start(max(0.0, p["start"] - 2 * p["bar"]))  # two bars of pre-roll
    heading, last, i, turning = 0.0, None, 0, None
    try:
        while True:
            now = time.monotonic()
            t = audio.song_time(now)
            fresh = imu["yaw"] is not None and now - imu["t"] < 0.5
            if fresh:
                if last is not None:
                    heading += wrap(imu["yaw"] - last)
                last = imu["yaw"]
            elif t > p["start"] and now - imu["t"] > 3.0:  # real link loss, not a gap during a native move
                print(f"  {t:6.1f}s  no robot state for 3 s → stop")
                break
            if t >= p["end"] or audio.finished:
                print(f"  {t:6.1f}s  end of the dance")
                break
            while i < len(events) and events[i][0] <= t:
                _, name, param = events[i]
                send(conn, name, param)
                print(f"  {t:6.1f}s  {name} {param or ''}")
                i += 1
            turn = next((tr for tr in turns if tr[0] <= t < tr[1]), None)
            if turn and not fresh:  # short state gap: hold still instead of turning blind
                send(conn, "StopMove")
            elif turn:  # heading target moves linearly across the turn, locked to the audio clock
                t0, t1, goal = turn
                target = goal - math.pi / 2 + (math.pi / 2) * min(1.0, (t + lead - t0) / (t1 - t0))
                v = (math.pi / 2) / (t1 - t0) + K * (target - heading)
                send(conn, "Move", {"x": 0.0, "y": 0.0, "z": float(np.clip(v, -MAX_SPEED, MAX_SPEED))})
                turning = turn
            elif turning:
                send(conn, "StopMove")
                send(conn, "BalanceStand")
                print(f"  turn to {math.degrees(turning[2]):.0f}° done: heading {math.degrees(heading):.1f}°")
                turning = None
            await asyncio.sleep(1 / RATE)
    except Exception as e:
        print(f"\nstopped by error: {e!r}")
        raise
    finally:
        send(conn, "StopMove")
        send(conn, "Pose", {"data": False})
        send(conn, "BalanceStand")
        audio.fade(1.0)
        await asyncio.sleep(1.2)
        print(f"final heading {math.degrees(heading):.1f}° (target 360°)  state samples {imu['n']}, "
              f"messages {imu['msgs']}, last {time.monotonic() - imu['t']:.1f}s ago")
        await conn.disconnect()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("song", nargs="?", default="all-i-want")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--lead", type=float, default=0.04, help="turn lead (s), measured with spin_sync")
    ap.add_argument("--plan", action="store_true", help="print the timeline only")
    args = ap.parse_args()
    seed = args.seed if args.seed is not None else random.randrange(1000)
    bm = json.loads(Path(f"choreo/{args.song}.beatmap.json").read_text())
    p = plan(bm, seed)
    print(f"{args.song}  seed {seed}  bar {p['bar']:.3f}s  dance {p['start']:.1f}–{p['end']:.1f}s")
    show(p)
    if not args.plan:
        asyncio.run(run(p, args.song, args.lead))


if __name__ == "__main__":
    main()
