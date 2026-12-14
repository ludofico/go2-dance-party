"""Physics test of the show in MuJoCo, with the Go2 model from google-deepmind/mujoco_menagerie
(URDF masses/inertias, real torque limits, joint damping and friction, rubber-on-floor foot friction 0.8).

    .venv/bin/python tools/sim_show.py            # current choreography (choreo/all-i-want.json)
    .venv/bin/python tools/sim_show.py --validate # also replay the pre-fall `bell` and compare with the robot logs

What is simulated: Pose mode — the firmware keeps the feet planted and rotates the trunk to the commanded
Euler angles. Here: the exact Euler stream the player sends (same limiter, 20 Hz), a 0.08 s first-order lag
(the measured ~0.15 s response includes the network), 4-leg inverse kinematics with the feet fixed on the
floor, PD joint control at 500 Hz clipped to the motor torque limits.
Not simulated (firmware controllers we don't have): Native Moves, turns and twists — the robot holds its
stance there and those spans are reported as "not simulated".

Reports per move: minimum foot load (fraction of that foot's standing load), lift-offs (< 5 % for ≥ 25 ms),
foot slip, achieved tilt, falls.

VALIDATION (2026-12-14) — FAILS, use for RELATIVE comparisons only:
statics are right (foot loads sum to m·g = 149.2 N, stance stable, tilts tracked), but replaying the bell that
made the real robot fall gives no lift-off (min foot load 46-82 % depending on tracking lag/stiffness). The
firmware's Pose-mode controller (not public) moves the body differently from "feet fixed, trunk rotating about
its centre". The ranking is consistent (the pre-fall bell always loads the feet worse than today's bell), so it
can say "riskier than / safer than", not "safe". To make it faithful: record IMU + foot forces at 20 Hz on the
robot during a slow-to-fast tilt sweep and fit the trunk's rotation centre and tracking dynamics to it.

Setup: git clone --depth 1 --filter=blob:none --sparse https://github.com/google-deepmind/mujoco_menagerie.git
sim/menagerie && git -C sim/menagerie sparse-checkout set unitree_go2   (mujoco<3.4 on Intel Macs)
"""

import argparse
import json
import math
import sys
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import player as P  # noqa: E402

SCENE = Path(__file__).parent.parent / "sim/menagerie/unitree_go2/scene.xml"
FEET = ["FL", "FR", "RL", "RR"]
KP, KD = 100.0, 3.0      # joint PD (Unitree's own stand examples use kp 60-100, kd 2-5)
LAG = 0.08               # s, first-order lag of the firmware's body-orientation tracking
IK_HZ = 100


def rot(roll, pitch, yaw):
    """Body orientation R = Rz(yaw)·Ry(pitch)·Rx(roll); pitch > 0 = nose down (as the robot)."""
    q = np.zeros(4)
    mujoco.mju_euler2Quat(q, np.array([roll, pitch, yaw]), "XYZ")
    return q


class Go2:
    def __init__(self):
        self.m = mujoco.MjModel.from_xml_path(str(SCENE))
        self.d = mujoco.MjData(self.m)
        self.ik = mujoco.MjData(self.m)
        mujoco.mj_resetDataKeyframe(self.m, self.d, 0)
        self.feet = [mujoco.mj_name2id(self.m, mujoco.mjtObj.mjOBJ_GEOM, f) for f in FEET]
        self.q_des = self.d.qpos[7:].copy()
        for _ in range(int(1.0 / self.m.opt.timestep)):  # settle on the floor
            self.step()
        self.p0, self.quat0 = self.d.qpos[:3].copy(), self.d.qpos[3:7].copy()
        self.foot0 = np.array([self.d.geom_xpos[g].copy() for g in self.feet])
        self.load0 = self.foot_forces()

    def foot_forces(self):
        f, out = np.zeros(6), np.zeros(4)
        for i in range(self.d.ncon):
            c = self.d.contact[i]
            for k, g in enumerate(self.feet):
                if g in (c.geom1, c.geom2):
                    mujoco.mj_contactForce(self.m, self.d, i, f)
                    out[k] += f[0]
        return out

    def solve_ik(self, quat):
        """Joint angles that put the trunk at (p0, quat) with the feet on their standing spots."""
        ik, m = self.ik, self.m
        ik.qpos[:] = self.d.qpos
        ik.qpos[:3], ik.qpos[3:7] = self.p0, quat
        jac = np.zeros((3, m.nv))
        for _ in range(10):
            mujoco.mj_kinematics(m, ik)
            mujoco.mj_comPos(m, ik)  # mj_jacGeom needs the com-based quantities too, else the Jacobian is stale
            err = (self.foot0 - np.array([ik.geom_xpos[g] for g in self.feet])).ravel()
            if np.abs(err).max() < 1e-4:
                break
            J = []
            for g in self.feet:
                mujoco.mj_jacGeom(m, ik, jac, None, g)
                J.append(jac[:, 6:].copy())
            ik.qpos[7:] += np.linalg.lstsq(np.vstack(J), err, rcond=None)[0]
        return ik.qpos[7:].copy()

    def step(self):
        d = self.d
        tau = KP * (self.q_des - d.qpos[7:]) - KD * d.qvel[6:]
        d.ctrl[:] = np.clip(tau, self.m.actuator_ctrlrange[:, 0], self.m.actuator_ctrlrange[:, 1])
        mujoco.mj_step(self.m, d)

    def tilt(self):
        e = np.zeros(3)
        mujoco.mju_quat2Vel(e, self.d.qpos[3:7], 1.0)  # rotation vector ≈ (roll, pitch, yaw) for small angles
        return e


def run(stream, spans, duration, label):
    """stream: [(t, roll, pitch, yaw)] Euler commands (20 Hz) while in Pose mode; spans: [(t0, t1, name)]."""
    go2 = Go2()
    dt = go2.m.opt.timestep
    cmd, eul, i = np.zeros(3), np.zeros(3), 0
    stats, lift = {}, {}
    span_of = lambda t: next((n for a, b, n in spans if a <= t < b), "—")
    t, next_ik, fell = 0.0, 0.0, None
    a = dt / (LAG + dt)
    while t < duration:
        while i < len(stream) and stream[i][0] <= t:
            cmd = np.array(stream[i][1:])
            i += 1
        eul += a * (cmd - eul)
        if t >= next_ik:
            go2.q_des = go2.solve_ik(rot(*eul))
            next_ik += 1.0 / IK_HZ
        go2.step()
        t += dt
        name = span_of(t)
        loads = go2.foot_forces() / go2.load0
        slip = np.linalg.norm((np.array([go2.d.geom_xpos[g] for g in go2.feet]) - go2.foot0)[:, :2], axis=1).max()
        s = stats.setdefault(name, {"min_load": 9.0, "lift_ms": 0.0, "slip_mm": 0.0, "tilt": np.zeros(3)})
        s["min_load"] = min(s["min_load"], float(loads.min()))
        s["slip_mm"] = max(s["slip_mm"], 1000 * float(slip))
        s["tilt"] = np.maximum(s["tilt"], np.abs(go2.tilt()))
        lift[name] = lift.get(name, 0.0) + dt if loads.min() < 0.05 else 0.0
        s["lift_ms"] = max(s["lift_ms"], 1000 * lift[name])
        if go2.d.qpos[2] < 0.15 or np.abs(go2.tilt()[:2]).max() > 1.0:
            fell = t
            break
    print(f"\n== {label}: {'FELL at %.1f s' % fell if fell else 'no fall'}")
    print(f"{'move':16} {'min foot load':>13} {'lift-off':>9} {'slip':>7} {'roll':>6} {'pitch':>6}")
    for name, s in sorted(stats.items(), key=lambda kv: kv[1]["min_load"]):
        flag = "  ⚠ LIFT-OFF" if s["lift_ms"] >= 25 else ""
        print(f"{name:16} {100 * s['min_load']:12.0f}% {s['lift_ms']:7.0f}ms {s['slip_mm']:5.1f}mm "
              f"{math.degrees(s['tilt'][0]):5.1f}° {math.degrees(s['tilt'][1]):5.1f}°{flag}")
    return stats, fell


def show_stream(path="choreo/all-i-want.json"):
    """The exact Euler commands the player sends for the choreography (dry run, same limiter)."""
    pl = P.Player(None, None, dry=True)
    stream, pose = [], {"on": False}

    class Rec(P.DryConn):
        def publish_without_callback(self, topic, data=None, msg_type=None):
            api = data["header"]["identity"]["api_id"]
            p = json.loads(data["parameter"]) if data["parameter"] else None
            if api == P.CMD["Pose"]:
                pose["on"] = p["data"]
                if not p["data"]:
                    stream.append((sim["t"], 0.0, 0.0, 0.0))
            elif api == P.CMD["Euler"] and pose["on"]:
                stream.append((sim["t"], p["x"], p["y"], p["z"]))

    pl.conn = Rec()
    pl.ch = json.loads(Path(path).read_text())
    pl.t0s = [s["t0"] for s in pl.ch["segments"]]
    sim = {"t": 0.0}
    pl.audio.song_time = lambda now: sim["t"]
    pl.audio.finished = False
    pl.state, pl.seg_i = "playing", 0
    while pl.state == "playing":
        pl.tick()
        sim["t"] += 1 / P.RATE
    spans = []
    for s in pl.ch["segments"]:
        name = s.get("move") or s["kind"]
        if s["kind"] != "custom":
            name = f"({name}: not simulated)"
        elif s.get("energy"):
            name = f"{name}/{s['energy']}"
        spans.append((s["t0"], s["t1"], name))
    return stream, spans, pl.ch["duration_s"]


def old_bell_stream(bars=8, bpm=150.14):
    """Replay of the conditions of the fall: bell with the snap (|sin|^0.5), 0.72 rad roll cap, energy high,
    gain 1.0, speed-only limiter at 2.5 rad/s — the code as it was before 2026-12-14 16:27."""
    beat, prev, out = 60 / bpm, 0.0, []
    for k in range(int(bars * 4 * beat * 20)):
        t = k / 20
        x = math.sin(math.pi * t / beat)
        want = 0.72 * math.copysign(abs(x) ** 0.5, x)
        step = 2.5 / 20
        prev += max(-step, min(step, want - prev))
        out.append((t + 1.0, prev, 0.0, 0.0))
    return out, [(1.0, 1.0 + bars * 4 * beat, "old bell (fell)")], 1.0 + bars * 4 * beat + 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true", help="replay the pre-fall bell first")
    args = ap.parse_args()
    if args.validate:
        run(*old_bell_stream(), label="validation — pre-fall bell (the real robot fell)")
    stream, spans, dur = show_stream()
    run(stream, spans, dur, label="current show")


if __name__ == "__main__":
    main()
