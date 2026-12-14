"""Isolated real-robot test of a firmware pose (default BackStand), with 20 Hz telemetry.

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/test_pose.py                 # BackStand, hold 3 s
    .venv/bin/python tools/test_pose.py --move BackStand --hold 2

Safety: clear 2 m around the robot, soft/flat non-slippery floor, Companion remote in hand
(P double-press = down), nobody near. The pose is sent only after you press Enter. It is released after
--hold seconds, on Ctrl-C, or automatically if the IMU reads |roll| > 45° or the stream stops for 0.5 s.

Writes logs/pose-<move>-<time>.csv (t, roll, pitch, yaw in degrees, FL/FR/RL/RR foot load as a fraction of
the standing load) and prints a summary: firmware reply code, peak tilt, lowest load per foot, upright at end.
"""

import argparse
import asyncio
import math
import os
import sys
import time
from pathlib import Path

from unitree_webrtc_connect.constants import RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD_MCF as CMD
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

SPORT = RTC_TOPIC["SPORT_MOD"]
ROLL_ABORT = math.radians(45)


async def request(conn, name, param=None, timeout=3.0):
    opts = {"api_id": CMD[name]}
    if param is not None:
        opts["parameter"] = param
    try:
        r = await conn.datachannel.pub_sub.publish_request_new(SPORT, opts, timeout=timeout)
        return (r.get("data") or {}).get("header", {}).get("status", {}).get("code")
    except Exception as e:  # long poses may only reply when done
        return f"no reply ({type(e).__name__})"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", default="BackStand", help="SPORT_CMD_MCF name, e.g. BackStand, HandStand")
    ap.add_argument("--hold", type=float, default=3.0, help="seconds before releasing")
    args = ap.parse_args()
    if args.move not in CMD:
        sys.exit(f"unknown move {args.move}")
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY (e.g. set -a; . ./.env; set +a).")

    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    st = {"rpy": None, "t": 0.0, "feet": None}

    def on_state(msg):
        rpy = ((msg.get("data") or {}).get("imu_state") or {}).get("rpy")
        if rpy:
            st["rpy"], st["t"] = rpy, time.monotonic()

    def on_low(msg):
        f = (msg.get("data") or {}).get("foot_force")
        if f and len(f) == 4:
            st["feet"] = f

    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LF_SPORT_MOD_STATE"], on_state)
    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LOW_STATE"], on_low)
    rows, ref, released = [], None, False
    Path("logs").mkdir(exist_ok=True)
    out = Path(f"logs/pose-{args.move}-{time.strftime('%Y%m%d-%H%M%S')}.csv")
    try:
        await request(conn, "Pose", {"data": False})
        await request(conn, "StandUp")
        await asyncio.sleep(2)
        await request(conn, "BalanceStand")
        await asyncio.sleep(1)
        samples = []
        for _ in range(20):  # standing load per foot: mean over 1 s
            if st["feet"]:
                samples.append(st["feet"])
            await asyncio.sleep(0.05)
        ref = [sum(c) / len(c) for c in zip(*samples)] if samples else None
        print(f"standing foot forces (raw): {[round(r) for r in ref] if ref else 'n/a'}")
        await asyncio.to_thread(input, f"\nClear area, remote in hand. Enter = send {args.move} (Ctrl-C to abort) ")
        t0 = time.monotonic()
        code = asyncio.create_task(request(conn, args.move, {"data": True}, timeout=args.hold + 5))
        print(f"{args.move} sent")
        while True:
            now, t = time.monotonic(), time.monotonic() - t0
            r = st["rpy"]
            loads = [f / q if q else None for f, q in zip(st["feet"], ref)] if st["feet"] and ref else [None] * 4
            if r:
                rows.append([round(t, 3)] + [round(math.degrees(v), 2) for v in r] +
                            [round(x, 3) if x is not None else "" for x in loads])
            why = ("hold done" if t >= args.hold else
                   "roll beyond 45°" if r and abs(r[0]) > ROLL_ABORT else
                   "state stream lost" if now - st["t"] > 0.5 else None)
            if why:
                print(f"release: {why} at {t:.1f}s")
                break
            await asyncio.sleep(0.05)
        await request(conn, args.move, {"data": False}, timeout=5)
        released = True
        print(f"{args.move} reply: {await code}")
        await asyncio.sleep(3)
        await request(conn, "BalanceStand")
        await asyncio.sleep(1)
    finally:
        if not released:
            await request(conn, args.move, {"data": False}, timeout=2)
            await request(conn, "StopMove")
        out.write_text("t,roll,pitch,yaw,FL,FR,RL,RR\n" + "\n".join(",".join(map(str, x)) for x in rows))
        if rows:
            peak = lambda i: max(abs(x[i]) for x in rows)
            low = [min((x[4 + k] for x in rows if x[4 + k] != ""), default=None) for k in range(4)]
            end = st["rpy"]
            print(f"\npeak roll {peak(1):.0f}°  pitch {peak(2):.0f}°   lowest load FL/FR/RL/RR "
                  f"{['n/a' if v is None else f'{v:.0%}' for v in low]}")
            print(f"upright at end: {'yes' if end and max(abs(end[0]), abs(end[1])) < math.radians(15) else 'NO'}"
                  f"   log: {out}")
        await conn.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
