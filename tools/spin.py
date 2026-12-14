"""Spin the Go2 in place by a given angle, stopping on the IMU yaw (test tool, not part of the show).

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/spin.py --deg 360 --speed 1.0

Streams Move {x: 0, y: 0, z: vyaw} at 20 Hz (Move decays if not refreshed), integrates the
IMU yaw, slows down over the last 45° and sends StopMove. Ctrl-C or a lost state stream
also send StopMove. Companion remote in hand: P double-press = Down.
"""

import argparse
import asyncio
import json
import math
import os
import sys
import time

from unitree_webrtc_connect.constants import DATA_CHANNEL_TYPE, RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD_MCF as CMD
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

SPORT, RATE, MAX_SPEED = RTC_TOPIC["SPORT_MOD"], 20.0, 1.5  # rad/s cap, well under the 4 rad/s API limit


def send(conn, name, param=None):
    conn.datachannel.pub_sub.publish_without_callback(
        SPORT, {"header": {"identity": {"id": int(time.time() * 1000) % 2147483648, "api_id": CMD[name]}},
                "parameter": json.dumps(param) if param is not None else ""},
        DATA_CHANNEL_TYPE["REQUEST"])


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deg", type=float, default=360.0, help="angle; negative = clockwise")
    ap.add_argument("--speed", type=float, default=1.0, help="yaw rate rad/s (max 1.5)")
    args = ap.parse_args()
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY.")
    target, speed = math.radians(abs(args.deg)), min(abs(args.speed), MAX_SPEED)
    sign = 1.0 if args.deg >= 0 else -1.0

    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    imu = {"yaw": None, "t": 0.0}

    def on_state(msg):
        rpy = ((msg.get("data") or {}).get("imu_state") or {}).get("rpy")
        if rpy:
            imu["yaw"], imu["t"] = rpy[2], time.monotonic()

    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LF_SPORT_MOD_STATE"], on_state)
    turned = 0.0
    try:
        send(conn, "Pose", {"data": False})  # Move needs normal balance stand, not Pose mode
        send(conn, "BalanceStand")
        for _ in range(40):  # wait up to 2 s for the first IMU sample
            if imu["yaw"] is not None:
                break
            await asyncio.sleep(0.05)
        else:
            sys.exit("No IMU state from the robot.")
        last, t0 = imu["yaw"], time.monotonic()
        timeout = 2 * target / speed + 5
        while turned < target - math.radians(2):
            if time.monotonic() - imu["t"] > 0.5 or time.monotonic() - t0 > timeout:
                print("\nstate lost or timeout → stop")
                break
            turned += abs(wrap(imu["yaw"] - last))
            last = imu["yaw"]
            v = speed * min(1.0, max(0.25, (target - turned) / math.radians(45)))  # slow over the last 45°
            send(conn, "Move", {"x": 0.0, "y": 0.0, "z": sign * v})
            print(f"\r  turned {math.degrees(turned):6.1f}° / {math.degrees(target):.0f}°  vyaw {sign * v:+.2f}", end="")
            await asyncio.sleep(1 / RATE)
        print()
    finally:
        send(conn, "StopMove")
        await asyncio.sleep(0.5)
        send(conn, "BalanceStand")
        print(f"stopped after {math.degrees(turned):.1f}°")
        await conn.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
