"""Spin test locked to the music: plays a song and turns the Go2 360° every N bars, in sync.

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/spin_sync.py all-i-want --bars 4 --spins 2 --click

The target angle comes from the audio clock (player.Audio: song time at the DAC), so the
spin is phase-locked to the beat grid, not just run at a speed: target = 360° × elapsed / (bars × bar).
Move {z} = feed-forward speed + correction from the IMU yaw error. Each bar start prints target
vs measured angle: a quarter turn per bar at --bars 4 should hit 90/180/270/360°.
--click plays the click-overlay version (accent on every bar's 1). Ctrl-C → StopMove.
Companion remote in hand: P double-press = Down.
"""

import argparse
import asyncio
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from player import Audio
from spin import send, wrap
from unitree_webrtc_connect.constants import RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

RATE, MAX_SPEED, K = 20.0, 1.5, 1.5  # Hz, rad/s cap, correction gain (1/s)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("song", nargs="?", default="all-i-want")
    ap.add_argument("--bars", type=int, default=4, help="bars per 360° turn")
    ap.add_argument("--spins", type=int, default=2)
    ap.add_argument("--at", type=float, default=0.0, help="start at the first bar after this song time (s)")
    ap.add_argument("--lead", type=float, default=0.15, help="command lead (s)")
    ap.add_argument("--cw", action="store_true", help="clockwise")
    ap.add_argument("--click", action="store_true", help="play the click-overlay audio")
    args = ap.parse_args()
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY.")

    bm = json.loads(Path(f"choreo/{args.song}.beatmap.json").read_text())
    bar = 4 * 60.0 / bm["bpm"]
    bars = [t for t in bm["beats_s"][bm["downbeat_index"]::4] if t >= max(bm["lock_s"], args.at)]
    start, period = bars[0], args.bars * bar
    total = args.spins * 2 * math.pi
    sign = -1.0 if args.cw else 1.0
    print(f"{args.song}: {bm['bpm']} BPM, bar {bar:.3f}s, 360° every {period:.2f}s "
          f"(feed-forward {2 * math.pi / period:.2f} rad/s), start at {start:.2f}s")

    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    imu = {"yaw": None, "t": 0.0}

    def on_state(msg):
        rpy = ((msg.get("data") or {}).get("imu_state") or {}).get("rpy")
        if rpy:
            imu["yaw"], imu["t"] = rpy[2], time.monotonic()

    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LF_SPORT_MOD_STATE"], on_state)
    audio = Audio()
    send(conn, "Pose", {"data": False})
    send(conn, "BalanceStand")
    path = f"assets/songs/{args.song}.click.wav" if args.click else f"assets/songs/{args.song}.mp3"
    await asyncio.to_thread(audio.load, path)
    audio.start(max(0.0, start - 2 * bar))  # two bars of pre-roll
    turned, last, next_bar, errors = 0.0, None, 1, []
    try:
        while True:
            now = time.monotonic()
            t = audio.song_time(now)
            if imu["yaw"] is None or now - imu["t"] > 0.5:
                if t > start:
                    print("\nno IMU state → stop")
                    break
            elif last is None:
                last = imu["yaw"]
            else:
                turned += sign * wrap(imu["yaw"] - last)
                last = imu["yaw"]
            if t >= start + total / (2 * math.pi) * period + 0.2:
                break
            if t >= start:
                target = min(total, 2 * math.pi * (t + args.lead - start) / period)
                v = 2 * math.pi / period + K * (target - turned) if target < total else K * (total - turned)
                send(conn, "Move", {"x": 0.0, "y": 0.0, "z": sign * float(np.clip(v, 0.0, MAX_SPEED))})
                if t >= start + next_bar * bar - 1e-3:  # report on each bar's beat 1 (without lead)
                    want = min(total, 2 * math.pi * next_bar * bar / period)
                    err = math.degrees(turned - want)
                    errors.append(err)
                    print(f"bar {next_bar:2d}  target {math.degrees(want):6.1f}°  measured {math.degrees(turned):6.1f}°"
                          f"  error {err:+6.1f}° ({err / 360 * period:+.2f}s)")
                    next_bar += 1
            await asyncio.sleep(1 / RATE)
    finally:
        send(conn, "StopMove")
        audio.fade(1.0)
        await asyncio.sleep(1.2)
        send(conn, "BalanceStand")
        if errors:
            print(f"mean error {np.mean(errors):+.1f}° ({np.mean(errors) / 360 * period:+.2f}s)  "
                  f"→ negative = robot late: raise --lead by that time")
        await conn.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
