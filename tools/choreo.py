"""Choreography generator (wayfinder tickets 'Choreography generator rules', 'Beat alignment').

    .venv/bin/python tools/choreo.py stayin-alive get-lucky levels all-i-want

Reads choreo/<song>.beatmap.json (+ optional choreo/<song>.overrides.toml) and writes
choreo/<song>.json: contiguous time segments the player executes. Deterministic.

Overrides file:
    gain = 0.8
    [[override]]
    bar = 33          # 1-based bar after the beat lock; applies to the Phrase containing it
    move = "Scrape"   # a Custom Move (optionally energy = "high") or a Native Move
"""

import json
import sys
import tomllib
from pathlib import Path

import numpy as np

# Native Move durations measured on the robot (Mac hello-world), seconds.
NATIVE_S = {"Hello": 4.7, "Stretch": 4.4, "Content": 4.0, "Heart": 6.0, "Scrape": 6.8}
SIT_S, RISESIT_S = 1.2, 0.7
POOLS = {"low": ["circle"], "med": ["circle4", "bounce"], "high": ["circlebounce", "circle2"]}
CUSTOM = {m for pool in POOLS.values() for m in pool}
FILLER_GAP = 3  # at most one filler Native Move every 3 Phrases
FAST_BPM, FAST_FACTOR = 130, 0.5  # songs above 130 BPM dance at half tempo (Operator choice, was 75 %)
FREE_MIN_S = 15.0  # a lock later than this means a Free Section (rubato intro), not tracker noise


def generate(bm, overrides=None):
    overrides = overrides or {}
    beats = np.array(bm["beats_s"])
    period = 60.0 / bm["bpm"]
    factor = FAST_FACTOR if bm["bpm"] > FAST_BPM else 1.0
    dance_period = period / factor
    energy = np.array(bm["energy_per_beat"])
    end = bm["duration_s"]

    bars = [t for t in beats[bm["downbeat_index"]::4] if t >= bm["lock_s"] - 0.05]
    bars.append(bars[-1] + 4 * period)
    phrases = []
    for i in range(0, len(bars) - 1, 4):
        t0, t1 = bars[i], bars[min(i + 4, len(bars) - 1)]
        if t1 - t0 >= 2 * period:  # drop a dangling half-bar at the very end
            e = energy[(beats >= t0) & (beats < t1)]
            phrases.append({"t0": t0, "t1": t1, "bars": bars[i:i + 4], "e": float(e.mean()) if e.size else 0.0})
    lo, hi = np.quantile([p["e"] for p in phrases], [1 / 3, 2 / 3])
    for p in phrases:
        p["level"] = "low" if p["e"] <= lo else "med" if p["e"] <= hi else "high"

    # Custom Move per Phrase: rotate within the level's pool, avoid repeating the previous Phrase.
    prev, turn = None, {k: 0 for k in POOLS}
    for p in phrases:
        pool = POOLS[p["level"]]
        move = pool[turn[p["level"]] % len(pool)]
        if move == prev and len(pool) > 1:
            turn[p["level"]] += 1
            move = pool[turn[p["level"]] % len(pool)]
        turn[p["level"]] += 1
        p["move"], prev = move, move

    # Native Moves at Phrase starts: opener, closer, breaks, rotating fillers.
    used, last_native = set(), -99
    fillers = ["Stretch", "Content", "Scrape"]
    # closer: Heart on the last Phrase long enough to hold it (the very last one may be truncated)
    closer = max(i for i, p in enumerate(phrases) if p["t1"] - p["t0"] >= NATIVE_S["Heart"])
    for i, p in enumerate(phrases):
        span = p["t1"] - p["t0"]
        if i > closer:
            p["native"] = None
        elif i == 0:
            p["native"] = "Hello"
        elif i == closer:
            p["native"] = "Heart"
        elif p["level"] == "low" and phrases[i - 1]["level"] == "high":
            p["native"] = "Sit"
        elif p["level"] in ("low", "med") and i - last_native >= FILLER_GAP and closer - i >= 2:
            for f in fillers:
                once = f in ("Content", "Scrape")  # drifting Natives: once per song
                if (once and f in used) or (f == "Scrape" and p["level"] != "med") or NATIVE_S[f] > span:
                    continue
                p["native"] = f
                fillers.append(fillers.pop(fillers.index(f)))  # rotate
                break
        if p.get("native"):
            used.add(p["native"])
            last_native = i

    for o in overrides.get("override", []):
        p = phrases[min(max((o["bar"] - 1) // 4, 0), len(phrases) - 1)]
        if o["move"] in CUSTOM:
            p["move"], p["level"] = o["move"], o.get("energy", p["level"])
        else:
            p["native"] = o["move"]

    segs = []
    first = phrases[0]["t0"]
    free = bm["lock_s"] > FREE_MIN_S
    if free:  # seated → RiseSit → Hello → free-running circle until the first locked bar
        segs.append({"kind": "sit_rise", "t0": 0.0, "t1": 1.0 + RISESIT_S})
        segs.append({"kind": "native", "move": "Hello", "t0": 2.0, "t1": 2.0 + NATIVE_S["Hello"]})
        segs.append({"kind": "custom", "move": "circle", "energy": "low", "t0": 2.0 + NATIVE_S["Hello"] + 1.0,
                     "t1": first, "beat0": 0.0, "period": 1.0})
        if phrases[0].get("native") == "Hello":
            phrases[0]["native"] = None
    elif first > 0.05:
        segs.append({"kind": "hold", "t0": 0.0, "t1": first})

    for p in phrases:
        t, native = p["t0"], p.get("native")
        if native == "Sit":
            segs.append({"kind": "sit", "t0": t, "t1": p["t1"], "rise_at": p["t1"] - period - RISESIT_S})
            continue
        if native:
            nd = NATIVE_S[native]
            segs.append({"kind": "native", "move": native, "t0": t, "t1": t + nd})
            nxt = next((b for b in p["bars"] if b >= t + nd - 0.05), p["t1"])
            if nxt > t + nd:
                segs.append({"kind": "hold", "t0": t + nd, "t1": nxt})
            t = nxt
        if t < p["t1"] - 0.05:
            segs.append({"kind": "custom", "move": p["move"], "energy": p["level"], "t0": t, "t1": p["t1"],
                         "beat0": p["t0"], "period": dance_period})
    if segs[-1]["t1"] < end:
        segs.append({"kind": "hold", "t0": segs[-1]["t1"], "t1": end})

    r = lambda v: round(float(v), 3)
    for s in segs:
        for k in ("t0", "t1", "beat0", "period", "rise_at"):
            if k in s:
                s[k] = r(s[k])
    return {
        "song": bm["song"], "bpm": bm["bpm"], "dance_factor": factor, "duration_s": end,
        "start_seated": free, "gain": overrides.get("gain", 0.8),
        "phrases": [{"t0": r(p["t0"]), "t1": r(p["t1"]), "level": p["level"], "move": p["move"],
                     "native": p.get("native")} for p in phrases],
        "segments": segs,
    }


def check(ch):
    """Invariants the player relies on."""
    segs = ch["segments"]
    for a, b in zip(segs, segs[1:]):
        assert a["t1"] <= b["t0"] + 0.06, (a, b)  # no overlap (small rounding slack)
    for s in segs:
        assert s["t1"] > s["t0"], s
        if s["kind"] == "native":
            assert s["move"] in NATIVE_S, s
        if s["kind"] == "custom":
            assert s["move"] in CUSTOM, s
    names = [p["native"] for p in ch["phrases"]]
    assert names.count("Scrape") <= 1 and names.count("Content") <= 1, names


def main(songs):
    for song in songs:
        bm = json.loads(Path(f"choreo/{song}.beatmap.json").read_text())
        ov_path = Path(f"choreo/{song}.overrides.toml")
        ov = tomllib.loads(ov_path.read_text()) if ov_path.exists() else {}
        ch = generate(bm, ov)
        check(ch)
        assert ch == generate(bm, ov), "generator must be deterministic"
        Path(f"choreo/{song}.json").write_text(json.dumps(ch, indent=1))
        natives = [f"{p['native']}@{i + 1}" for i, p in enumerate(ch["phrases"]) if p["native"]]
        levels = "".join(p["level"][0] for p in ch["phrases"])
        print(f"{song:13} phrases {len(ch['phrases']):2d}  levels {levels}  natives {' '.join(natives)}"
              f"{'  (seated start, free intro)' if ch['start_seated'] else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
