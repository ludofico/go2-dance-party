"""Mac hello-world + latency measurement over WebRTC (wayfinder ticket 04).

Operator-paced steps (Enter = run, s = skip, q = quit). Logs every command send/reply and the
robot's state stream to .scratch/go2-dance-mode/assets/04-hello-*.json, then prints a summary.

Run (Mac on the robot's Wi-Fi, Unitree app closed, Companion remote in hand, ~1 m clear):
    GO2_IP=192.168.x.y GO2_AES_KEY=<32 hex> .venv/bin/python tools/hello_world.py
Re-analyse a log:
    .venv/bin/python tools/hello_world.py --analyze .scratch/go2-dance-mode/assets/04-hello-XXXX.json
Self-check of the analysis on synthetic data:
    .venv/bin/python tools/hello_world.py --selftest
"""

import asyncio
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from probe_moves import ask, request, status_code

STREAM_RATES_HZ = [5, 10, 20, 50]
SWAY_HZ = 1.0          # roll sine frequency during the streaming test
SWAY_RAD = 0.15
STEP_RAD = 0.15
STEP_TRIALS = 8
STEP_THRESHOLD_RAD = 0.03   # roll change that counts as "motion started"
GYRO_MOVING = 0.3           # rad/s norm above which the body counts as moving
NATIVE_MOVES = ["Hello", "Stretch", "Content", "Heart", "Scrape", "Dance1", "Dance2", "Sit", "RiseSit"]

T0 = time.monotonic()
now = lambda: round(time.monotonic() - T0, 4)


# ---------------------------------------------------------------- live run
class Recorder:
    def __init__(self):
        self.state, self.events, self.first_state = [], [], None

    def on_state(self, msg):
        d = msg.get("data") or {}
        if self.first_state is None:
            self.first_state = d
        imu = d.get("imu_state") or {}
        rpy, gyro = imu.get("rpy") or [None] * 3, imu.get("gyroscope") or [None] * 3
        self.state.append([now(), *rpy, *gyro, d.get("mode"), d.get("progress"), d.get("body_height")])

    def event(self, kind, **kw):
        self.events.append({"t": now(), "kind": kind, **kw})


def send(conn, api_id, parameter=None):
    """Fire-and-forget request: exact send timestamp, reply ignored."""
    payload = {"header": {"identity": {"id": int(time.time() * 1e6) % 2147483648, "api_id": api_id}},
               "parameter": json.dumps(parameter) if parameter else ""}
    conn.datachannel.pub_sub.publish_without_callback("rt/api/sport/request", payload, "req")


async def stream_euler(conn, cmds, rec, rate_hz, seconds, axis=0, amp=SWAY_RAD, label=None):
    rec.event("stream_start", rate_hz=rate_hz, axis=axis, amp=amp, sway_hz=SWAY_HZ, label=label)
    t_start, n, period = time.monotonic(), 0, 1.0 / rate_hz
    while (el := time.monotonic() - t_start) < seconds:
        v = [0.0, 0.0, 0.0]
        v[axis] = amp * math.sin(2 * math.pi * SWAY_HZ * el)
        send(conn, cmds["Euler"], {"x": v[0], "y": v[1], "z": v[2]})
        rec.event("euler", v=v)
        n += 1
        await asyncio.sleep(max(0.0, t_start + n * period - time.monotonic()))
    send(conn, cmds["Euler"], {"x": 0.0, "y": 0.0, "z": 0.0})
    rec.event("stream_end", rate_hz=rate_hz, sent=n)


async def step(name):
    c = await ask(f"\n== {name} — Enter=run, s=skip, q=quit: ")
    if c == "q":
        raise KeyboardInterrupt
    return c != "s"


async def run():
    from unitree_webrtc_connect.constants import RTC_TOPIC, SPORT_CMD, SPORT_CMD_MCF, WebRTCConnectionMethod
    from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not ip or not key:
        sys.exit("Set GO2_IP and GO2_AES_KEY (see docstring).")
    conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=ip, aes_128_key=key)
    await conn.connect()
    rec, sport = Recorder(), RTC_TOPIC["SPORT_MOD"]
    mode = json.loads((await request(conn, RTC_TOPIC["MOTION_SWITCHER"], 1001))["data"]["data"]).get("name")
    cmds = SPORT_CMD if mode == "normal" else SPORT_CMD_MCF
    conn.datachannel.pub_sub.subscribe(RTC_TOPIC["SPORT_MOD_STATE"], rec.on_state)
    out = Path(".scratch/go2-dance-mode/assets") / f"04-hello-{time.strftime('%H%M%S')}.json"
    print(f"Motion mode {mode!r}. Logging to {out}")

    async def timed(name, api_id, param=None, timeout=60):
        rec.event("cmd", move=name, api_id=api_id)
        try:
            opts = {"api_id": api_id, **({"parameter": param} if param else {})}
            code = status_code(await conn.datachannel.pub_sub.publish_request_new(sport, opts, timeout=timeout))
        except Exception as e:
            code = repr(e)
        rec.event("reply", move=name, code=code)
        return code

    try:
        await asyncio.sleep(2)
        print(f"State stream: {len(rec.state)} msgs in 2 s. Keys: {sorted((rec.first_state or {}).keys())}")

        if await step("StandUp + BalanceStand"):
            await timed("StandUp", cmds["StandUp"], timeout=10)
            await asyncio.sleep(2)
            await timed("BalanceStand", cmds["BalanceStand"], timeout=10)

        if await step("Reply RTT: 10 × Euler(0) with reply"):
            for _ in range(10):
                await timed("Euler0", cmds["Euler"], {"x": 0.0, "y": 0.0, "z": 0.0}, timeout=5)
                await asyncio.sleep(0.2)

        if await step(f"Step latency: {STEP_TRIALS} × roll 0 → {STEP_RAD} rad → 0"):
            for _ in range(STEP_TRIALS):
                rec.event("step", v=STEP_RAD)
                send(conn, cmds["Euler"], {"x": STEP_RAD, "y": 0.0, "z": 0.0})
                await asyncio.sleep(1.5)
                rec.event("step", v=0.0)
                send(conn, cmds["Euler"], {"x": 0.0, "y": 0.0, "z": 0.0})
                await asyncio.sleep(1.5)

        for hz in STREAM_RATES_HZ:
            if await step(f"Euler stream {hz} Hz: roll sine {SWAY_RAD} rad @ {SWAY_HZ} Hz for 6 s"):
                await stream_euler(conn, cmds, rec, hz, 6)
                rec.event("operator", test=f"stream_{hz}", note=await ask("  Smooth? 1 (jerky) – 5 (fluid), + note: "))

        if await step("Pitch then yaw sweep at 20 Hz (6 s each)"):
            await stream_euler(conn, cmds, rec, 20, 6, axis=1, amp=0.12, label="pitch")
            await asyncio.sleep(1)
            await stream_euler(conn, cmds, rec, 20, 6, axis=2, amp=0.15, label="yaw")
            rec.event("operator", test="pitch_yaw", note=await ask("  Note: "))

        for name in NATIVE_MOVES:
            if await step(f"Native Move {name} (waits for reply, max 60 s)"):
                await timed(name, cmds[name])
                await asyncio.sleep(1.0)
                await timed("BalanceStand", cmds["BalanceStand"], timeout=10)
                rec.event("operator", test=name, note=await ask("  Note (Enter if fine): "))

        if await step("StopMove interrupt: Dance1, StopMove after 3 s"):
            rec.event("cmd", move="Dance1-interrupt", api_id=cmds["Dance1"])
            send(conn, cmds["Dance1"])
            await asyncio.sleep(3)
            rec.event("cmd", move="StopMove", api_id=cmds["StopMove"])
            send(conn, cmds["StopMove"])
            await asyncio.sleep(5)
            await timed("BalanceStand", cmds["BalanceStand"], timeout=10)
            rec.event("operator", test="stopmove", note=await ask("  Did it stop at once? Note: "))

        if await step("SAFETY: Euler stream 20 Hz for 20 s — press Companion P double DURING it"):
            await stream_euler(conn, cmds, rec, 20, 20, label="remote-during-stream")
            rec.event("operator", test="remote_during_stream", note=await ask("  Did the robot go Down while we streamed? "))
    except KeyboardInterrupt:
        pass
    finally:
        try:
            send(conn, cmds["StopMove"])
        finally:
            log = {"ip": ip, "motion_mode": mode, "first_state": rec.first_state,
                   "state_cols": ["t", "roll", "pitch", "yaw", "gx", "gy", "gz", "mode", "progress", "body_height"],
                   "state": rec.state, "events": rec.events}
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(log, default=str))
            print(f"\nLog: {out}\n")
            print(json.dumps(analyze(log), indent=2))
            await conn.disconnect()


# ---------------------------------------------------------------- analysis
def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    a = np.array(xs) * 1000
    return {"n": len(xs), "mean_ms": round(float(a.mean())), "std_ms": round(float(a.std())),
            "min_ms": round(float(a.min())), "max_ms": round(float(a.max()))}


def analyze(log):
    S = np.array([[np.nan if v is None else v for v in row[:7]] for row in log["state"]], dtype=float)
    ev = log["events"]
    r = {}
    if len(S) > 1:
        r["state_rate_hz"] = round(float((len(S) - 1) / (S[-1, 0] - S[0, 0])), 1)
    t, roll, gyro = (S[:, 0], S[:, 1], np.linalg.norm(S[:, 4:7], axis=1)) if len(S) else (np.empty(0),) * 3

    # request→reply round trip of short Euler(0) requests
    rtt = [b["t"] - a["t"] for a, b in zip(ev, ev[1:])
           if a["kind"] == "cmd" and a["move"] == "Euler0" and b["kind"] == "reply" and b["code"] == 0]
    r["reply_rtt"] = stats(rtt)

    # command→motion latency: first state sample after the send where roll moved STEP_THRESHOLD toward target
    lat = []
    for e in (e for e in ev if e["kind"] == "step"):
        before = roll[(t < e["t"]) & (t > e["t"] - 0.3)]
        if not len(before):
            continue
        base, sign = np.nanmean(before), np.sign(e["v"] - np.nanmean(before))
        hit = np.where((t > e["t"]) & (t < e["t"] + 1.4) & (sign * (roll - base) > STEP_THRESHOLD_RAD))[0]
        lat.append(t[hit[0]] - e["t"] if len(hit) else None)
    r["step_latency"] = stats(lat)

    # streaming: send-interval jitter and roll tracking (lag via cross-correlation, gain via std ratio)
    r["streams"] = []
    starts = [i for i, e in enumerate(ev) if e["kind"] == "stream_start"]
    for i in starts:
        s = ev[i]
        end = next(e for e in ev[i:] if e["kind"] == "stream_end")
        sends = np.array([e["t"] for e in ev[i:] if e["kind"] == "euler" and e["t"] <= end["t"]])
        row = {"rate_hz": s["rate_hz"], "axis": s["axis"], "label": s.get("label"), "sent": end.get("sent")}
        if len(sends) > 2:
            d = np.diff(sends) * 1000
            row["send_interval_ms"] = {"mean": round(float(d.mean()), 1), "std": round(float(d.std()), 1),
                                       "max": round(float(d.max()), 1)}
        m = (t > s["t"] + 1.0) & (t < end["t"])  # skip first second (transient)
        if m.sum() > 10:
            ts, meas = t[m], S[m, 1 + s["axis"]]
            meas = meas - np.nanmean(meas)
            lags = np.arange(0, 0.6, 0.01)
            corr = [np.nansum(meas * s["amp"] * np.sin(2 * np.pi * s["sway_hz"] * (ts - s["t"] - L))) for L in lags]
            best = float(lags[int(np.argmax(corr))])
            cmd = s["amp"] * np.sin(2 * np.pi * s["sway_hz"] * (ts - s["t"] - best))
            row["tracking_lag_ms"] = round(best * 1000)
            row["gain"] = round(float(np.nanstd(meas) / np.std(cmd)), 2)
            row["residual_rad"] = round(float(np.nanstd(meas - cmd * row["gain"])), 3)
        r["streams"].append(row)

    # native Moves: reply time, and gyro-based motion span until the next command
    r["moves"] = []
    cmd_ev = [e for e in ev if e["kind"] == "cmd"]
    for k, e in enumerate(cmd_ev):
        if e["move"] in ("Euler0", "StandUp", "BalanceStand"):
            continue
        reply = next((x for x in ev if x["kind"] == "reply" and x["move"] == e["move"] and x["t"] >= e["t"]), None)
        nxt = next((x["t"] for x in cmd_ev[k + 1:]), e["t"] + 60)
        m = (t > e["t"]) & (t < nxt) & (gyro > GYRO_MOVING)
        row = {"move": e["move"], "reply_s": round(reply["t"] - e["t"], 2) if reply else None,
               "code": reply["code"] if reply else None}
        if m.any():
            row["motion_start_ms"] = round((t[m][0] - e["t"]) * 1000)
            row["motion_span_s"] = round(float(t[m][-1] - t[m][0]), 2)
        r["moves"].append(row)
    r["operator_notes"] = {e["test"]: e["note"] for e in ev if e["kind"] == "operator"}
    return r


def selftest():
    """Synthetic log: 50 Hz state, roll follows commands with 120 ms delay."""
    delay, ev, state = 0.12, [], []
    target = lambda tt: next((e["v"] for e in reversed(ev) if e["kind"] == "step" and e["t"] <= tt - delay), 0.0)
    for k in range(4):
        ev += [{"t": 1 + 3 * k, "kind": "step", "v": 0.15}, {"t": 2.5 + 3 * k, "kind": "step", "v": 0.0}]
    ev.append({"t": 14.0, "kind": "stream_start", "rate_hz": 20, "axis": 0, "amp": 0.15, "sway_hz": 1.0})
    ev += [{"t": 14.0 + i / 20, "kind": "euler", "v": [0, 0, 0]} for i in range(120)]
    ev.append({"t": 20.0, "kind": "stream_end", "rate_hz": 20, "sent": 120})
    for i in range(int(21 * 50)):
        tt = i / 50
        r = target(tt) if tt < 14 else 0.15 * math.sin(2 * math.pi * (tt - 14 - 0.2)) if tt < 20 else 0.0
        state.append([tt, r, 0, 0, 0, 0, 0, 1, 0, 0.3])
    out = analyze({"state": state, "events": ev})
    assert out["state_rate_hz"] == 50.0, out
    assert out["step_latency"]["n"] == 8 and 120 <= out["step_latency"]["mean_ms"] <= 140, out["step_latency"]
    s = out["streams"][0]
    assert s["tracking_lag_ms"] == 200 and 0.95 <= s["gain"] <= 1.05 and s["send_interval_ms"]["mean"] == 50.0, s
    print("selftest ok", json.dumps(out["step_latency"]), json.dumps(s))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--analyze"]:
        print(json.dumps(analyze(json.loads(Path(sys.argv[2]).read_text())), indent=2))
    elif sys.argv[1:2] == ["--selftest"]:
        selftest()
    else:
        asyncio.run(run())
