"""Performance player (wayfinder ticket 'Build the Performance player').

One process: WebRTC to the Go2, the Song Edit on the wired speaker (audio clock is master),
the Choreography from choreo/<song>.json, and the Operator Remote on the phone.

    GO2_IP=... GO2_AES_KEY=... .venv/bin/python tools/player.py      # robot
    .venv/bin/python tools/player.py --dry                            # no robot: logs commands
    phone → http://<mac-ip>:8080/?variant=A|B|C

Safety (ticket 'Safety envelope') is enforced here and cannot be changed from files:
command whitelist, Euler caps, combined angular-speed limit, link-loss stop with
Operator-confirmed resume. The Companion remote (P double-press) stays the hardware stop.
"""

import argparse
import asyncio
import bisect
import itertools
import json
import logging
import math
import os
import socket
import threading
import time
from pathlib import Path

import librosa
import numpy as np
import sounddevice as sd
from flask import Flask, jsonify, request, send_file
from unitree_webrtc_connect.constants import DATA_CHANNEL_TYPE, RTC_TOPIC, WebRTCConnectionMethod
from unitree_webrtc_connect.constants import SPORT_CMD_MCF as CMD
from unitree_webrtc_connect.webrtc_driver import UnitreeWebRTCConnection

SONGS = [  # the show is one song; the other mapped songs (stayin-alive, get-lucky, levels) are kept out
    {"id": "all-i-want", "title": "All I Want for Christmas Is You", "artist": "Mariah Carey"},
]
SPORT = RTC_TOPIC["SPORT_MOD"]
RATE = 20.0                                       # Euler stream rate (Hz)
CAPS = np.array([0.5, 0.45, 0.6])                 # roll, pitch, yaw (rad), Pose-mode; 0.72 roll made it fall
ENERGY = {"low": 0.65, "med": 0.85, "high": 1.0}  # raised: 0.4/0.7 read as imperceptible in the story
# combined body angular speed (rad/s). 2.5 was an estimate: bell at 2.5 lifted the back legs and the robot
# fell in part 4 (2026-12-14); 2.0 was the last speed measured stable, so stay under it.
MAX_RATE = 1.8
MOVE_MAX_RATE = {"circle2": 1.5, "bell": 1.2, "shake": 1.5, "wiggle": 1.5}
LEAD_EULER, LEAD_NATIVE = 0.15, 0.0               # seconds (ticket 'Beat alignment')
LINK_TIMEOUT, RECONNECT_S = 0.5, 30.0
NATIVE_SETTLE = 0.4  # s after Pose off / a turn before a Native Move, else the robot ignores it (Hello skipped)
TURN_MAX_RATE, TURN_K, LEAD_TURN = 1.5, 1.5, 0.04  # in-place turns: rad/s cap, IMU gain (1/s), lead (spin_sync)
RISESIT_S = 0.7
ALLOWED = {CMD[k] for k in ("Hello", "Stretch", "Content", "Heart", "Scrape", "Sit", "RiseSit", "Pose",
                            "Euler", "BalanceStand", "StopMove", "StandUp", "StandDown",
                            "Move")}  # Move only from turn segments, yaw only, |z| <= TURN_MAX_RATE
CFG = Path("choreo/show.json")  # {"sync_offset_ms": 0}


def circle_every(n):
    def shape(b):
        p = 2 * math.pi * ((b / n) % 1.0)
        return np.array([math.sin(p), math.cos(p), 0.0])
    return shape


def bounce(b):
    return np.array([0.0, math.cos(math.pi * (b % 1.0)) ** 4, 0.0])


def circlebounce(b):
    c, n = circle_every(8)(b), bounce(b)
    return np.array([0.8 * c[0], 0.25 * c[1] + 0.75 * n[1], 0.0])


# Story moves (ticket 'More Custom Moves'), b = dance beats; pitch + = nose down. Not yet validated on the robot.
STORY = {
    "look": lambda b: np.array([0.0, -0.6, math.sin(2 * math.pi * b / 8)]),               # scan the audience
    "play_bow": lambda b: np.array([0.0, (0.5 - 0.5 * math.cos(2 * math.pi * b / 8)) ** 0.6, 0.0]),  # dog bow
    "head_tilt": lambda b: np.array([math.tanh(3 * math.sin(2 * math.pi * b / 8)) / math.tanh(3), 0.0, 0.0]),
    "bell": lambda b: np.array([0.8 * math.sin(math.pi * b), 0.0, 0.0]),  # smooth swing / 2 beats (the snap made it fall)
    "wiggle": lambda b: np.array([0.0, 0.0, math.sin(2 * math.pi * b)]),                  # tail wag, 1 / beat
    "bounce_half": lambda b: bounce(b / 2),
    "sniff": lambda b: np.array([0.0, 0.5 + 0.5 * math.cos(2 * math.pi * b), 0.0]),       # nose down on each beat
    "shake": lambda b: np.array([math.sin(2 * math.pi * b), 0.0, 0.0]),                   # shake off water, 1 / beat
    "sway": lambda b: np.array([math.sin(2 * math.pi * b / 4), 0.0, 0.0]),                # side to side per bar
}

# Validated on the robot in ticket 'Custom Move set' (values in [-1, 1] before scaling).
SHAPES = {"circle": circle_every(8), "circle4": circle_every(4), "circle2": circle_every(2),
          "bounce": bounce, "circlebounce": circlebounce, **STORY}


def ease(x):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(x, 0.0), 1.0))


class Audio:
    """Plays one song; song_time() maps the Mac clock to the sample at the DAC (master clock)."""

    def __init__(self):
        self.y, self.sr, self.pos = None, 44100, 0
        self.gain, self.step, self.paused, self.finished = 1.0, 0.0, True, False
        self.anchor = None  # (song seconds of the buffer's first sample, Mac monotonic when it hits the DAC)
        self.stream, self.mute, self.underflows = None, False, 0

    def load(self, path):
        y, sr = librosa.load(path, sr=44100, mono=False)
        y = y.T if y.ndim == 2 else np.stack([y, y], 1)
        self.y, self.sr = np.ascontiguousarray(y, dtype=np.float32), sr

    def start(self, t=0.0):
        self.pos, self.gain, self.step = int(t * self.sr), 1.0, 0.0
        self.anchor, self.paused, self.finished = None, False, False
        if self.stream is None:
            # big buffer: "low" latency underran (clicks) while the GIL was busy with WebRTC; the DAC-time
            # anchor below already compensates the extra latency, so sync is unaffected
            self.stream = sd.OutputStream(samplerate=self.sr, channels=2, dtype="float32", blocksize=2048,
                                          latency="high", callback=self._callback)
            self.stream.start()

    def fade(self, seconds):
        self.step = 1.0 / (max(seconds, 0.005) * self.sr)

    def song_time(self, now):
        if self.anchor is None:
            return self.pos / self.sr
        t0, m0 = self.anchor
        return t0 if self.paused else t0 + (now - m0)

    def _callback(self, out, frames, ti, status):
        if status.output_underflow:
            self.underflows += 1
        if self.paused or self.y is None:
            out.fill(0)
            return
        chunk = self.y[self.pos:self.pos + frames]
        out[:len(chunk)] = chunk
        out[len(chunk):] = 0
        if self.step:
            g = np.clip(self.gain - self.step * np.arange(frames), 0.0, 1.0)
            out *= g[:, None]
            self.gain = float(g[-1])
            if self.gain <= 0.0:
                self.paused = True
        dac = ti.outputBufferDacTime or (ti.currentTime + self.stream.latency)
        self.anchor = (self.pos / self.sr, time.monotonic() + (dac - ti.currentTime))
        self.pos += frames
        if self.mute:
            out.fill(0)
        if self.pos >= len(self.y):
            self.finished, self.paused = True, True


class DryConn:
    """Stand-in for the robot: logs every command."""

    def __init__(self):
        self.datachannel = type("DC", (), {"pub_sub": self})()

    def publish_without_callback(self, topic, data=None, msg_type=None):
        api = data["header"]["identity"]["api_id"]
        if api != CMD["Euler"]:
            name = next(k for k, v in CMD.items() if v == api)
            print(f"  [dry] {name} {data['parameter']}")

    def subscribe(self, topic, cb):
        pass

    async def disconnect(self):
        pass


class Player:
    def __init__(self, ip, key, dry):
        self.ip, self.key, self.dry = ip, key, dry
        self.conn, self.audio, self.queue = None, Audio(), None
        self.ids = itertools.count(int(time.time() * 1000) % 1_000_000_000)
        self.cfg = json.loads(CFG.read_text()) if CFG.exists() else {"sync_offset_ms": 0}
        self.state, self.msg, self.song, self.done = "connecting", "", 0, []
        self.ch, self.seg_i, self.t0s, self.pending = None, 0, [], []
        self.pose_on, self.prev, self.last_state, self.battery = False, np.zeros(3), time.monotonic(), None
        self.yaw, self.heading, self.turning = None, 0.0, None  # IMU yaw, integrated heading (rad), active turn
        self.resume_t, self.stop_at, self.t = 0.0, 0.0, 0.0
        self.snapshot = {}

    # ---- robot I/O (never awaits a reply: the loop must not block)
    def fire(self, name, param=None):
        api = CMD[name]
        assert api in ALLOWED, f"{name} not in the show whitelist"
        msg = {"header": {"identity": {"id": next(self.ids) % 2147483648, "api_id": api}},
               "parameter": json.dumps(param) if param is not None else ""}
        try:
            self.conn.datachannel.pub_sub.publish_without_callback(SPORT, msg, DATA_CHANNEL_TYPE["REQUEST"])
        except Exception as e:  # link down: the watchdog handles it
            logging.warning("send %s failed: %s", name, e)

    def set_pose(self, on):
        if on != self.pose_on:
            self.fire("Pose", {"data": on})
            self.pose_on, self.prev = on, np.zeros(3)

    def on_state(self, msg):
        self.last_state = time.monotonic()
        rpy = ((msg.get("data") or {}).get("imu_state") or {}).get("rpy")
        if rpy:
            if self.yaw is not None:
                self.heading += (rpy[2] - self.yaw + math.pi) % (2 * math.pi) - math.pi
            self.yaw = rpy[2]

    def on_low(self, msg):
        soc = ((msg.get("data") or {}).get("bms_state") or {}).get("soc")
        if soc is not None:
            self.battery = soc

    async def connect(self):
        if self.dry:
            self.conn = DryConn()
        else:
            self.conn = UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip=self.ip, aes_128_key=self.key)
            await asyncio.wait_for(self.conn.connect(), 15)
            self.conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LF_SPORT_MOD_STATE"], self.on_state)
            self.conn.datachannel.pub_sub.subscribe(RTC_TOPIC["LOW_STATE"], self.on_low)
        self.last_state = time.monotonic()
        self.pose_on = True  # force the Pose off below
        self.set_pose(False)
        self.fire("BalanceStand")

    # ---- Operator actions (from the phone, via the queue)
    async def act(self, name, arg):
        if name == "pick" and self.state in ("idle", "done"):
            self.song, self.msg = int(arg), ""
        elif name == "start" and self.state in ("idle", "done"):
            await self.start()
        elif name == "stop" and self.state == "playing":
            if self.turning:
                self.end_turn()
            self.audio.fade(1.0)
            self.state, self.stop_at, self.msg = "stopping", time.monotonic(), "Fermato dall'Operator"
        elif name == "estop":
            self.turning = None
            self.audio.fade(0.005)
            self.fire("StopMove")
            self.set_pose(False)
            self.fire("StandDown")
            self.state, self.msg = "estopped", "EMERGENZA: robot a terra (StandDown)"
        elif name == "rise" and self.state in ("estopped", "idle", "done"):
            self.fire("StandUp")
            await asyncio.sleep(2)
            self.fire("BalanceStand")
            self.state, self.msg = "idle", ""
        elif name == "resume" and self.state == "resume_ready":
            self.play_from(self.resume_t)
            self.msg = ""
        elif name == "offset":
            self.cfg["sync_offset_ms"] += int(arg)
            CFG.write_text(json.dumps(self.cfg))

    async def safe_act(self, name, arg):
        try:
            await self.act(name, arg)
        except Exception as e:
            logging.exception("action %s failed", name)
            if self.state == "loading":
                self.state = "idle"
            self.msg = f"Errore in {name}: {e}"

    async def start(self):
        sid = SONGS[self.song]["id"]
        self.state, self.msg = "loading", "Caricamento…"
        self.ch = json.loads(Path(f"choreo/{sid}.json").read_text())
        await asyncio.to_thread(self.audio.load, f"assets/songs/{sid}.mp3")
        self.t0s = [s["t0"] for s in self.ch["segments"]]
        self.heading, self.turning = 0.0, None  # turns are relative to where the robot faces at START
        if self.ch["start_seated"]:
            self.set_pose(False)
            self.fire("Sit")
            await asyncio.sleep(2)
        self.play_from(0.0)
        self.msg = ""

    def play_from(self, t):
        self.seg_i = bisect.bisect_right(self.t0s, t + 1e-3) - 1
        seg = self.ch["segments"][max(self.seg_i, 0)]
        self.seg_i = max(self.seg_i, 0) + (1 if seg["t0"] < t - 1e-3 else 0)  # skip a segment already underway
        self.pending, self.prev = [], np.zeros(3)
        self.audio.start(t)
        self.state = "playing"

    # ---- the show loop
    def phrase_start(self, t):
        starts = [p["t0"] for p in self.ch["phrases"]]
        i = bisect.bisect_right(starts, t) - 1
        return starts[i] if i >= 0 else 0.0

    def on_enter(self, s):
        k = s["kind"]
        if k == "turn":
            self.set_pose(False)
            self.turning = s
        elif k == "custom":
            self.set_pose(True)
        elif k == "native":
            self.set_pose(False)
            self.pending.append((s["t0"] + NATIVE_SETTLE, s["move"]))
        elif k == "sit":
            self.set_pose(False)
            self.pending.append((s["t0"] + NATIVE_SETTLE, "Sit"))
            self.pending.append((s["rise_at"], "RiseSit"))
        elif k == "sit_rise":
            self.pending.append((s["t1"] - RISESIT_S, "RiseSit"))

    def pose_at(self, te):
        segs = self.ch["segments"]
        i = bisect.bisect_right(self.t0s, te) - 1
        if i < 0 or segs[i]["kind"] != "custom" or te >= segs[i]["t1"]:
            return np.zeros(3), None
        s = segs[i]
        gain = self.ch["gain"]

        def val(seg):
            return SHAPES[seg["move"]]((te - seg["beat0"]) / seg["period"]) * ENERGY[seg["energy"]] * gain * CAPS

        v, per = val(s), s["period"] / 2  # half-beat fades: full-beat ones read as dead time
        prev = segs[i - 1] if i > 0 else None
        nxt = segs[i + 1] if i + 1 < len(segs) else None
        if not (prev and prev["kind"] == "custom" and abs(prev["t1"] - s["t0"]) < 0.06):
            v = v * ease((te - s["t0"]) / per)  # ease in from neutral
        if te > s["t1"] - per:
            w = ease((te - (s["t1"] - per)) / per)
            if nxt and nxt["kind"] == "custom" and abs(nxt["t0"] - s["t1"]) < 0.06:
                v = (1 - w) * v + w * val(nxt)  # crossfade, no return to zero
            else:
                v = v * (1 - w)  # ease out to neutral before a Native Move / hold
        return v, s["move"]

    def send_euler(self, target, move):
        step = min(MAX_RATE, MOVE_MAX_RATE.get(move, MAX_RATE)) / RATE
        d = target - self.prev
        n = float(np.linalg.norm(d))
        cmd = np.clip(self.prev + (d * min(1.0, step / n) if n else d), -CAPS, CAPS)
        self.prev = cmd
        self.fire("Euler", {"x": round(float(cmd[0]), 3), "y": round(float(cmd[1]), 3), "z": round(float(cmd[2]), 3)})

    def tick(self):
        now = time.monotonic()
        if self.state in ("playing", "stopping") and now - self.last_state > LINK_TIMEOUT and not self.dry:
            return self.on_link_lost()
        if self.state == "playing":
            self.t = self.audio.song_time(now) + self.cfg["sync_offset_ms"] / 1000.0
            segs = self.ch["segments"]
            if self.turning and self.t >= self.turning["t1"]:
                self.end_turn()
            while self.seg_i < len(segs) and segs[self.seg_i]["t0"] <= self.t + LEAD_NATIVE:
                self.on_enter(segs[self.seg_i])
                self.seg_i += 1
            for item in [p for p in self.pending if p[0] <= self.t]:
                self.pending.remove(item)
                self.fire(item[1])
            if self.pose_on:
                self.send_euler(*self.pose_at(self.t + LEAD_EULER))
            if self.turning:
                self.drive_turn()
            if self.audio.finished or self.t >= self.ch["duration_s"]:
                self.finish()
        elif self.state == "stopping":
            if self.pose_on:
                self.send_euler(np.zeros(3), None)
            if now - self.stop_at > 0.6:
                self.set_pose(False)
                self.fire("BalanceStand")
                self.state = "idle"

    def drive_turn(self):
        """Heading target moves linearly across the turn, locked to the audio clock; IMU closes the loop."""
        s = self.turning
        a, b = math.radians(s["from"]), math.radians(s["to"])
        target = a + (b - a) * min(max((self.t + LEAD_TURN - s["t0"]) / (s["t1"] - s["t0"]), 0.0), 1.0)
        if self.dry:
            self.heading = target  # no IMU in dry mode
        v = (b - a) / (s["t1"] - s["t0"]) + TURN_K * (target - self.heading)
        self.fire("Move", {"x": 0.0, "y": 0.0, "z": round(float(np.clip(v, -TURN_MAX_RATE, TURN_MAX_RATE)), 3)})

    def end_turn(self):
        self.fire("StopMove")
        self.fire("BalanceStand")
        logging.info("turn to %d° done: heading %.1f°", self.turning["to"], math.degrees(self.heading))
        self.turning = None

    def finish(self):
        if self.audio.underflows:
            logging.warning("audio underflows during the song: %d", self.audio.underflows)
        if self.turning:
            self.end_turn()
        self.set_pose(False)
        self.fire("BalanceStand")
        if self.song not in self.done:
            self.done.append(self.song)
        self.state, self.msg = "done", "Performance completata"
        self.song = min(self.song + 1, len(SONGS) - 1)

    def on_link_lost(self):
        self.turning = None  # cannot command the robot now; reconnect sends neutral + BalanceStand
        self.audio.fade(0.3)
        self.resume_t = self.phrase_start(self.t)
        self.state, self.msg = "link_lost", "LINK PERSO: musica in pausa, riconnessione…"
        logging.warning("robot link lost at song t=%.2f, resume point %.2f", self.t, self.resume_t)
        asyncio.get_running_loop().create_task(self.reconnect())

    async def reconnect(self):
        deadline = time.monotonic() + RECONNECT_S
        while time.monotonic() < deadline:
            try:
                await self.conn.disconnect()
            except Exception:
                pass
            try:
                await self.connect()
                self.fire("Euler", {"x": 0.0, "y": 0.0, "z": 0.0})
                self.state, self.msg = "resume_ready", f"Riconnesso. RIPRENDI dalla frase a {self.resume_t:.0f}s"
                return
            except Exception as e:
                logging.warning("reconnect failed: %s", e)
                await asyncio.sleep(1)
        self.state, self.msg = "down", "Riconnessione fallita: riavvia il player"

    def snap(self):
        seg = None
        if self.ch and self.state in ("playing", "stopping"):
            i = bisect.bisect_right(self.t0s, self.t) - 1
            seg = self.ch["segments"][i] if i >= 0 else None
        songs = []
        for s in SONGS:
            p = Path(f"choreo/{s['id']}.json")
            meta = json.loads(p.read_text()) if p.exists() else {}
            songs.append({**s, "bpm": round(meta.get("bpm", 0)), "dur": round(meta.get("duration_s", 0))})
        self.snapshot = {
            "state": self.state, "msg": self.msg, "song": self.song, "done": self.done, "songs": songs,
            "t": round(self.t, 1) if self.state in ("playing", "stopping", "link_lost", "resume_ready") else 0,
            "link": "lost" if self.state in ("link_lost", "down") else "connected" if self.conn else "connecting",
            "move": (seg.get("move") or seg["kind"]) if seg else "—",
            "offset_ms": self.cfg["sync_offset_ms"], "battery": self.battery, "dry": self.dry,
        }

    async def run(self):
        self.queue = asyncio.Queue()
        await self.connect()
        self.state = "idle"
        while True:
            t_next = time.monotonic() + 1.0 / RATE
            while not self.queue.empty():
                name, arg = self.queue.get_nowait()
                asyncio.get_running_loop().create_task(self.safe_act(name, arg))
            try:
                self.tick()
            except Exception:
                logging.exception("tick failed")  # keep the loop alive; Operator still has STOP/E-STOP
            self.snap()
            await asyncio.sleep(max(0.0, t_next - time.monotonic()))


def serve(player, loop, port):
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    page = Path(__file__).with_name("player_remote.html")

    @app.get("/")
    def index():
        return send_file(page)

    @app.get("/api/state")
    def state():
        return jsonify(player.snapshot)

    @app.post("/api/<name>")
    def action(name):
        arg = (request.get_json(silent=True) or {}).get("arg")
        loop.call_soon_threadsafe(player.queue.put_nowait, (name, arg))
        return jsonify(ok=True)

    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=port, threaded=True), daemon=True).start()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="no robot: log commands instead of sending")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--mute", action="store_true", help="silence the speaker (testing only)")
    args = ap.parse_args()
    ip, key = os.environ.get("GO2_IP"), os.environ.get("GO2_AES_KEY")
    if not args.dry and not (ip and key):
        raise SystemExit("Set GO2_IP and GO2_AES_KEY, or use --dry.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    player = Player(ip, key, args.dry)
    player.audio.mute = args.mute
    loop = asyncio.new_event_loop()
    serve(player, loop, args.port)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("8.8.8.8", 80))
        print(f"\nOperator Remote: http://{s.getsockname()[0]}:{args.port}/?variant=A\n")
    try:
        loop.run_until_complete(player.run())
    except KeyboardInterrupt:
        player.set_pose(False)
        player.fire("StopMove")
        player.fire("BalanceStand")


if __name__ == "__main__":
    main()
