"""PROTOTYPE (throwaway) — how do Custom Moves look on the robot, in time? Ticket 12.

Streams a Custom Move as Euler at 20 Hz while the Mac plays a metronome click
(accent on beat 1), so the Operator can judge shape, size and beat alignment.

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/proto_custom_moves.py

Prompt: `<move> <bpm> <energy> <bars>` e.g. `circle 104 med 4` (moves: circle = 1 turn/2 bars,
circle4 = 1 turn/bar, circle2 = 1 turn/2 beats, bounce, circlebounce), `all` = circlebounce at every song tempo × energy, `lead 0.2` sets command lead time, `maxrate 2` sets the combined body angular-speed limit (rad/s, ≤2.5;
circle2 is capped at 1.8),
`gain 0.7` scales the caps
(max 1.0 = caps), `pose on|off` toggles Pose mode (on at start: streamed Euler
only moves the body in Pose mode),
`q` quits (StopMove). Each beat prints the command and the IMU roll/pitch/yaw.
Companion remote in hand: P double-press = Down.
"""

import asyncio
import json
import math
import os
import sys
import time

import numpy as np
import sounddevice as sd

from probe_moves import request
from unitree_webrtc_connect.constants import DATA_CHANNEL_TYPE, RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD_MCF as CMD
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

SPORT = RTC_TOPIC["SPORT_MOD"]
RATE = 20.0
CAPS = {"roll": 0.72, "pitch": 0.54, "yaw": 0.72}  # Pose-mode caps (rad), roll tracks ~1:1; lower with `gain`
ENERGY = {"low": 0.4, "med": 0.7, "high": 1.0}  # fraction of caps
SONGS = {"stayin": 104, "lucky": 116, "levels": 126}


def circle_every(beats):
    """Body draws a circle (roll and pitch 90° apart), one turn every `beats`. b = beats elapsed."""
    def shape(b):
        p = (b / beats) % 1.0
        return {"roll": math.sin(2 * math.pi * p), "pitch": math.cos(2 * math.pi * p), "yaw": 0.0}
    return shape


circle = circle_every(8)  # fluid: one turn per 2 bars


def bounce(b):
    """Smooth pitch nod peaking on every beat (cos^4: narrow, no jerk at the wrap)."""
    return {"roll": 0.0, "pitch": math.cos(math.pi * (b % 1.0)) ** 4, "yaw": 0.0}


def circlebounce(b):
    c, n = circle(b), bounce(b)
    # bounce owns pitch so the nod reads clearly; circle mostly shows on roll
    return {"roll": 0.8 * c["roll"], "pitch": 0.25 * c["pitch"] + 0.75 * n["pitch"], "yaw": 0.0}


MOVES = {"circle": circle, "circle4": circle_every(4), "circle2": circle_every(2),
         "bounce": bounce, "circlebounce": circlebounce}
# Story moves from the player (ticket 'More Custom Moves'), adapted to this prototype's dict shape.
from player import STORY  # noqa: E402
MOVES.update({k: (lambda f: lambda b: dict(zip(("roll", "pitch", "yaw"), f(b))))(f) for k, f in STORY.items()})


def envelope(t, total, beat):
    """Ease in over the first beat and out over the last (neutral entry/exit)."""
    edge = min(t, total - t) / beat
    return 0.5 - 0.5 * math.cos(math.pi * min(max(edge, 0.0), 1.0))


def click_track(bpm, beats, sr=44100):
    out = np.zeros(int(sr * beats * 60 / bpm) + sr // 10, dtype=np.float32)
    tone = np.arange(int(0.03 * sr)) / sr
    for b in range(beats):
        f, a = (1760, 0.6) if b % 4 == 0 else (880, 0.35)
        s = int(b * 60 / bpm * sr)
        out[s:s + tone.size] += a * np.sin(2 * math.pi * f * tone) * np.exp(-tone * 120)
    return out, sr


def send_euler(conn, roll, pitch, yaw):
    conn.datachannel.pub_sub.publish_without_callback(
        SPORT,
        {"header": {"identity": {"id": int(time.time() * 1000) % 2147483648, "api_id": CMD["Euler"]}},
         "parameter": json.dumps({"x": roll, "y": pitch, "z": yaw})},
        DATA_CHANNEL_TYPE["REQUEST"])


IMU = {"rpy": None}
# max_rate: combined body angular-speed limit (rad/s, norm over roll/pitch/yaw).
# circle2 high @126 (~4.7 rad/s) lost balance on the rear right leg, and was still a bit
# unstable at 2.5 rad/s per axis (~3.5 combined); circle4 high @104 (~2 rad/s) was stable.
STATE = {"gain": 1.0, "max_rate": 2.5}
MOVE_MAX_RATE = {"circle2": 1.8}


async def play(conn, move, bpm, energy, bars, lead):
    shape = MOVES[move]
    beat = 60.0 / bpm
    beats = bars * 4
    total = beats * beat
    audio, sr = click_track(bpm, beats)
    print(f"▶ {move} @ {bpm} BPM, energy {energy}, {bars} bars ({total:.1f}s), lead {lead}s")
    sd.play(audio, sr)
    t0, last_beat = time.monotonic(), -1
    prev, limited = {ax: 0.0 for ax in CAPS}, False
    while (t := time.monotonic() - t0) < total:
        tc = min(t + lead, total)  # command where the body should be `lead` s from now
        k = ENERGY[energy] * envelope(tc, total, beat)
        pose = shape(tc / beat)
        step = min(STATE["max_rate"], MOVE_MAX_RATE.get(move, 9.9)) / RATE
        want = {ax: k * STATE["gain"] * CAPS[ax] * pose[ax] for ax in CAPS}
        delta = {ax: want[ax] - prev[ax] for ax in CAPS}
        norm = math.sqrt(sum(d * d for d in delta.values()))
        scale = min(1.0, step / norm) if norm else 1.0
        limited |= scale < 1.0
        cmd = {ax: round(prev[ax] + scale * delta[ax], 3) for ax in CAPS}
        prev = dict(cmd)
        send_euler(conn, cmd["roll"], cmd["pitch"], cmd["yaw"])
        if (b := int(t / beat)) != last_beat:
            last_beat = b
            imu = [round(v, 3) for v in IMU["rpy"]] if IMU["rpy"] else None
            print(f"  beat {b + 1:3d} {'|' if b % 4 == 0 else ' '} cmd {cmd}  imu rpy {imu}"
                  f"{'  ⚠ rate-limited' if limited else ''}")
            limited = False
        await asyncio.sleep(max(0.0, 1.0 / RATE - (time.monotonic() - t0 - t)))
    sd.wait()
    await request(conn, SPORT, CMD["Euler"], {"x": 0.0, "y": 0.0, "z": 0.0})


async def main():
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY (see tools/probe_moves.py).")
    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    conn.datachannel.pub_sub.subscribe(
        RTC_TOPIC["LF_SPORT_MOD_STATE"],
        lambda m: IMU.update(rpy=((m.get("data") or {}).get("imu_state") or {}).get("rpy")))
    lead = 0.15  # Euler motion latency measured in Mac hello-world
    try:
        await request(conn, SPORT, CMD["StandUp"])
        await asyncio.sleep(2)
        await request(conn, SPORT, CMD["BalanceStand"])
        await request(conn, SPORT, CMD["Pose"], {"data": True})
        while True:
            cmd = (await asyncio.to_thread(input, "\nmove bpm energy bars | all | lead <s> | q > ")).split()
            if not cmd:
                continue
            if cmd[0] == "q":
                break
            if cmd[0] == "lead":
                lead = float(cmd[1])
                print(f"lead = {lead}s")
            elif cmd[0] == "gain":
                STATE["gain"] = min(float(cmd[1]), 1.0)
                print(f"gain = {STATE['gain']} -> caps {({a: round(c * STATE['gain'], 2) for a, c in CAPS.items()})}")
            elif cmd[0] == "maxrate":
                STATE["max_rate"] = min(float(cmd[1]), 2.5)
                print(f"max_rate = {STATE['max_rate']} rad/s")
            elif cmd[0] == "pose" and len(cmd) == 2:
                r = await request(conn, SPORT, CMD["Pose"], {"data": cmd[1] == "on"})
                print(f"pose {cmd[1]} -> {r.get('data', {}).get('header', {}).get('status')}")
            elif cmd[0] == "all":
                for song, bpm in SONGS.items():
                    for energy in ENERGY:
                        print(f"\n— {song} —")
                        await play(conn, "circlebounce", bpm, energy, 4, lead)
                        await asyncio.sleep(1)
            elif cmd[0] in MOVES and len(cmd) == 4 and cmd[2] in ENERGY and cmd[1].replace(".", "").isdigit() and cmd[3].isdigit():
                await play(conn, cmd[0], float(cmd[1]), cmd[2], int(cmd[3]), lead)
            else:
                print(f"? moves={list(MOVES)} energy={list(ENERGY)}")
    finally:
        try:
            await request(conn, SPORT, CMD["Pose"], {"data": False})
            await request(conn, SPORT, CMD["StopMove"])
        finally:
            await conn.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
