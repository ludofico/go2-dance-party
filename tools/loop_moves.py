"""Run every working Move in a loop and measure it (wayfinder ticket 04).

Unattended: after a 5 s countdown it runs the whole list, then repeats --loops times.
Keep the Companion remote in hand (P double-press = Down). Ctrl-C sends StopMove.

Per Move it logs the reply latency (or timeout) plus the 20 Hz sport state stream, so
true durations can be read from state changes afterwards. Ends with an Euler roll wave
streamed at --rate Hz to see how smooth continuous streaming is.

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/loop_moves.py --loops 2 --rate 20
"""

import argparse
import asyncio
import json
import math
import os
import sys
import time
from pathlib import Path

from probe_moves import request, status_code
from unitree_webrtc_connect.constants import DATA_CHANNEL_TYPE, RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD_MCF as CMD
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

SPORT = RTC_TOPIC["SPORT_MOD"]

# (name, parameter, min_wait_s, max_wait_s). Moves that reply at once are held for
# min_wait; Moves that reply at the end are released on reply (capped at max_wait).
# shortcut: waits are guesses from the probe, tune after the first run's state log.
SEQUENCE = [
    ("Hello", {}, 6, 15),
    ("Stretch", {}, 6, 15),
    ("Content", {}, 6, 15),
    ("Heart", {}, 6, 20),
    ("Scrape", {}, 6, 20),
    ("Dance1", {}, 10, 40),
    ("Dance2", {}, 10, 60),
    ("Pose", {"data": True}, 3, 5),
    ("Euler", {"x": 0.2, "y": 0.0, "z": 0.0}, 2, 5),
    ("Euler", {"x": 0.0, "y": 0.2, "z": 0.0}, 2, 5),
    ("Euler", {"x": 0.0, "y": 0.0, "z": 0.2}, 2, 5),
    ("Euler", {"x": 0.0, "y": 0.0, "z": 0.0}, 2, 5),
    ("Pose", {"data": False}, 3, 5),
    ("Sit", {}, 3, 8),
    ("RiseSit", {}, 3, 8),
]


async def run_move(conn, name, param, min_wait, max_wait):
    t0 = time.monotonic()
    try:
        resp = await request(conn, SPORT, CMD[name], param, timeout=max_wait)
        code, reply_s = status_code(resp), round(time.monotonic() - t0, 3)
    except TimeoutError:
        code, reply_s = "timeout", None
    remaining = min_wait - (time.monotonic() - t0)
    if remaining > 0:
        await asyncio.sleep(remaining)
    return {"move": name, "param": param, "code": code, "reply_s": reply_s,
            "t_start": round(t0, 3), "t_end": round(time.monotonic(), 3)}


async def euler_wave(conn, rate, seconds=6.0, amp=0.2, hz=0.5):
    """Stream roll = amp*sin(2*pi*hz*t) at `rate` Hz, fire-and-forget; return send-gap stats."""
    period, sends, t0 = 1.0 / rate, [], time.monotonic()
    while (t := time.monotonic() - t0) < seconds:
        conn.datachannel.pub_sub.publish_without_callback(
            SPORT,
            {"header": {"identity": {"id": int(time.time() * 1000) % 2147483648, "api_id": CMD["Euler"]}},
             "parameter": json.dumps({"x": amp * math.sin(2 * math.pi * hz * t), "y": 0.0, "z": 0.0})},
            DATA_CHANNEL_TYPE["REQUEST"])
        sends.append(time.monotonic())
        await asyncio.sleep(max(0.0, period - (time.monotonic() - sends[-1])))
    gaps = [b - a for a, b in zip(sends, sends[1:])]
    await request(conn, SPORT, CMD["Euler"], {"x": 0.0, "y": 0.0, "z": 0.0})
    return {"rate_hz": rate, "sent": len(sends),
            "gap_ms_mean": round(1000 * sum(gaps) / len(gaps), 2),
            "gap_ms_max": round(1000 * max(gaps), 2)}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loops", type=int, default=1)
    ap.add_argument("--rate", type=float, default=20.0, help="Euler wave streaming rate (Hz)")
    args = ap.parse_args()
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY (see tools/probe_moves.py).")

    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    states, results, wave = [], [], None

    def on_state(msg):
        d = msg.get("data") or {}
        states.append({"t": round(time.monotonic(), 3), "mode": d.get("mode"), "progress": d.get("progress"),
                       "gait_type": d.get("gait_type"), "rpy": (d.get("imu_state") or {}).get("rpy")})

    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LF_SPORT_MOD_STATE"], on_state)
    out = Path(".scratch/go2-dance-mode/assets") / f"04-loop-{time.strftime('%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        for i in range(5, 0, -1):
            print(f"Starting in {i}… (remote ready: P double-press = Down)")
            await asyncio.sleep(1)
        await request(conn, SPORT, CMD["StandUp"])
        await asyncio.sleep(2)
        await request(conn, SPORT, CMD["BalanceStand"])
        for loop in range(1, args.loops + 1):
            for name, param, lo, hi in SEQUENCE:
                print(f"[loop {loop}] {name} {param}", end=" ", flush=True)
                r = await run_move(conn, name, param, lo, hi)
                results.append({**r, "loop": loop})
                print(f"-> code {r['code']} reply {r['reply_s']}s held {r['t_end'] - r['t_start']:.1f}s")
                await request(conn, SPORT, CMD["BalanceStand"])
                await asyncio.sleep(1)
        print(f"Euler wave at {args.rate} Hz…")
        wave = await euler_wave(conn, args.rate)
        print(f"  {wave}")
    finally:
        try:
            await request(conn, SPORT, CMD["StopMove"])
        finally:
            out.write_text(json.dumps({"ip": ip, "results": results, "euler_wave": wave, "states": states},
                                      indent=1, default=str))
            print(f"\nLog: {out} ({len(states)} state samples)")
            await conn.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
