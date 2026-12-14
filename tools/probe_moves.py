"""Probe which Go2 sport Moves this firmware accepts (wayfinder ticket 03).

Operator-paced: each Move runs only after Enter, so the Operator watches the robot
and times it. Press Enter again when the Move has finished; the gap is logged as
its approximate duration. Ctrl-C or 'q' sends StopMove.

Run (Mac on the same Wi-Fi as the robot, Unitree app closed, handheld remote in hand):
    GO2_IP=192.168.x.y GO2_AES_KEY=<32 hex> .venv/bin/python tools/probe_moves.py
Get the key once (needs internet + Unitree account):
    .venv/bin/unitree-fetch-aes-key --email you@x --password '...' --device-type Go2
"""

import asyncio
import json
import os
import sys
import time
from pathlib import Path

from unitree_webrtc_connect.constants import RTC_TOPIC, SPORT_CMD, SPORT_CMD_MCF, WebRTCConnectionMethod
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

# Safe-near-crowd candidates only: no flips, jumps, pounces, handstands, walking gaits.
CANDIDATES = [
    ("Move", {"x": 0.0, "y": 0.0, "z": 0.0}),
    ("Hello", {}),
    ("Stretch", {}),
    ("Heart", {}),
    ("Scrape", {}),
    ("Content", {}),
    ("Dance1", {}),
    ("Dance2", {}),
    ("Pose", {"data": True}),
    ("Pose", {"data": False}),
    ("Euler", {"x": 0.15, "y": 0.0, "z": 0.0}),
    ("Euler", {"x": 0.0, "y": 0.15, "z": 0.0}),
    ("Euler", {"x": 0.0, "y": 0.0, "z": 0.15}),
    ("Euler", {"x": 0.0, "y": 0.0, "z": 0.0}),
    ("Sit", {}),
    ("RiseSit", {}),
    # Legacy ids reported removed on fw >=1.1.7 (expect 3203, no motion).
    ("WiggleHips", {}),
    ("BodyHeight", {"data": 0.0}),
]
LEGACY_IDS = {"WiggleHips": 1033, "BodyHeight": 1013}


def status_code(resp):
    try:
        return resp["data"]["header"]["status"]["code"]
    except (KeyError, TypeError):
        return None


async def request(conn, topic, api_id, parameter=None, timeout=5):
    opts = {"api_id": api_id}
    if parameter:
        opts["parameter"] = parameter
    return await conn.datachannel.pub_sub.publish_request_new(topic, opts, timeout=timeout)


async def ask(prompt):
    return (await asyncio.to_thread(input, prompt)).strip().lower()


async def main():
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY (see docstring).")

    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    sport = RTC_TOPIC["SPORT_MOD"]
    log = {"ip": ip, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "results": []}

    mode_resp = await request(conn, RTC_TOPIC["MOTION_SWITCHER"], 1001)
    try:
        mode = json.loads(mode_resp["data"]["data"]).get("name")
    except (KeyError, TypeError, ValueError):
        mode = None
    log["motion_mode"], log["motion_mode_raw"] = mode, mode_resp
    cmds = SPORT_CMD if mode == "normal" else SPORT_CMD_MCF
    print(f"Motion mode: {mode!r} -> using {'SPORT_CMD' if cmds is SPORT_CMD else 'SPORT_CMD_MCF'}")

    out = Path(".scratch/go2-dance-mode/assets") / f"03-probe-{time.strftime('%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        print("StandUp + BalanceStand first.")
        await request(conn, sport, cmds["StandUp"])
        await asyncio.sleep(2)
        await request(conn, sport, cmds["BalanceStand"])
        for name, param in CANDIDATES:
            api_id = cmds.get(name) or SPORT_CMD.get(name) or LEGACY_IDS.get(name)
            if api_id is None:
                log["results"].append({"move": name, "param": param, "skipped": "no api_id"})
                continue
            choice = await ask(f"\n{name} {param} (id {api_id}) — Enter=run, s=skip, q=quit: ")
            if choice == "q":
                break
            if choice == "s":
                log["results"].append({"move": name, "api_id": api_id, "param": param, "skipped": "operator"})
                continue
            t0 = time.monotonic()
            try:
                resp = await request(conn, sport, api_id, param)
                code = status_code(resp)
            except Exception as e:  # timeout = no reply; record, keep going
                resp, code = repr(e), "error"
            print(f"  -> code {code}")
            note = await ask("  Enter when motion has ended (or type a note, e.g. 'nothing happened'): ")
            log["results"].append({
                "move": name, "api_id": api_id, "param": param, "code": code,
                "duration_s": round(time.monotonic() - t0, 2), "note": note, "raw": resp,
            })
            await request(conn, sport, cmds["BalanceStand"])
    finally:
        try:
            await request(conn, sport, cmds["StopMove"])
        finally:
            out.write_text(json.dumps(log, indent=2, default=str))
            print(f"\nLog: {out}")
            await conn.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
