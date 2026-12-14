"""Choreography generator (wayfinder tickets 'Choreography generator rules', 'Beat alignment').

    .venv/bin/python tools/choreo.py stayin-alive get-lucky levels all-i-want

Reads choreo/<song>.beatmap.json (+ optional choreo/<song>.overrides.toml) and writes
choreo/<song>.json: contiguous time segments the player executes. Deterministic.

A fixed story replaces the generator when choreo/<song>.story.json exists (see story()).

Overrides file:
    gain = 0.8
    [[override]]
    bar = 33          # 1-based bar after the beat lock; applies to the Phrase containing it
    move = "Scrape"   # a Custom Move (optionally energy = "high") or a Native Move
"""

import json
import math
import sys
import tomllib
from pathlib import Path

import numpy as np

# Native Move durations measured on the robot (Mac hello-world), seconds.
NATIVE_S = {"Hello": 4.7, "Stretch": 4.4, "Content": 4.0, "Heart": 6.0, "Scrape": 6.8}
SIT_S, RISESIT_S = 1.2, 0.7
NATIVE_SETTLE = 0.4  # the player fires Native Moves this long after their segment start (see player.py)
NATIVE_TAIL = 0.1    # extra time after a Native Move before the next command, so it is never cut short
POOLS = {"low": ["circle"], "med": ["circle4", "bounce"], "high": ["circlebounce", "circle2"]}
STORY_CUSTOM = {"strike", "look", "play_bow", "head_tilt", "bell", "wiggle", "bounce_half", "sniff", "shake", "sway",
                "circle4", "circlebounce", "circle", "bounce", "circle2", "tap"}
TAP_MIN_GAP = 0.38  # s between taps = the tap's own width: denser bell hits would only make the robot shiver
CUSTOM = {m for pool in POOLS.values() for m in pool} | STORY_CUSTOM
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


def story(bm, st, bells=None):
    """Compile a fixed story into segments. The song is split into len(parts) equal parts (bar-aligned
    once the beat is locked); parts 2.. open with a 1-bar in-place turn of +90°, then play their steps:
      ["Hello"]                 Native Move (or "RiseSit")      ["Sit"]       sit 2 bars, then RiseSit
      ["look", 4]               Custom Move for 4 bars           ["wait", 1]   1 s of stillness
      ["head_tilt", "lock"]     until the beat locks             ["sway", "fill"]  to the part's end
      ["Heart", "end"]          Native Move closing the part     optional 3rd item: energy override
      ["Heart", 60]             Native Move starting at song time 60 s (earlier Custom Moves stop for it)
      ["tap", "bells", 55]      light tap on each sleigh-bell hit from 55 s to the next pinned step
      ["twist", 4]              step in place turning ±25° around the part's heading, 4 bars (even, ≥ 2)
                                (hits from choreo/<song>.bells.json, written by tools/analyze.py)
    Before the beat lock there is no grid: Custom Moves run on a free 1 s beat and nothing is snapped.
    "window": [50, 180] in the story plays only that span of the song with the same choreography, cut.
    """
    period = 60.0 / bm["bpm"]
    factor = st.get("dance_factor", FAST_FACTOR if bm["bpm"] > FAST_BPM else 1.0)
    lock, end = bm["lock_s"], bm["duration_s"]
    bars = [t for t in bm["beats_s"][bm["downbeat_index"]::4] if t >= lock - 0.05]
    song_bar, free_beat = 4 * period, period / factor  # the intro moves on the same pulse as the dance

    def locked(t):
        return t >= lock - 0.05

    def snap(t):  # next bar line at or after t once locked
        return next((b for b in bars if b >= t - 0.05), t) if locked(t) else t

    def bar_floor(t):  # bar line at or before t: Custom Moves keep the grid's phase even when starting mid-bar
        return max([b for b in bars if b <= t + 0.05] or [t]) if locked(t) else t

    beat_t, beat_e = np.array(bm["beats_s"]), np.array(bm["energy_per_beat"])
    e_lo, e_hi = np.quantile(beat_e[beat_t >= lock], [1 / 3, 2 / 3])

    def level(t0, t1, wanted):  # "auto": follow the music's energy over the segment
        if wanted != "auto":
            return wanted
        e = beat_e[(beat_t >= t0) & (beat_t < t1)]
        e = float(e.mean()) if e.size else 0.0
        return "low" if e <= e_lo else "med" if e <= e_hi else "high"

    n = len(st["parts"])
    first = st.get("first_part_s")  # optional fixed length of part 1; the rest split equally
    if first:
        near = lambda x: min(bars, key=lambda b: abs(b - x))  # nearest bar line
        f = near(first)
        edges = [0.0, f] + [near(f + (end - f) * k / (n - 1)) for k in range(1, n - 1)] + [end]
    else:
        edges = [0.0] + [snap(end * k / n) for k in range(1, n)] + [end]
    segs, phrases = [], []
    for k, part in enumerate(st["parts"]):
        t, p_end = edges[k], edges[k + 1]
        phrases.append({"t0": t, "t1": p_end, "level": part["energy"], "move": None, "native": None,
                        "name": part["name"]})
        if k > 0:
            segs.append({"kind": "turn", "t0": t, "t1": t + song_bar, "from": 90 * (k - 1), "to": 90 * k})
            t = snap(t + song_bar)
        closer = next((st_[0] for st_ in part["steps"] if st_[1:2] == ["end"]), None)
        close_t = p_end
        if closer:
            room = NATIVE_SETTLE + NATIVE_S[closer]
            close_t = max([b for b in bars if b <= p_end - room] or [p_end - room])
        # Natives pinned to a song time: the gesture starts at that time, after the settle pause.
        pinned = {i: x[1] - NATIVE_SETTLE for i, x in enumerate(part["steps"])
                  if x[0] in NATIVE_S and len(x) > 1 and isinstance(x[1], (int, float))}
        pinned.update({i: x[2] for i, x in enumerate(part["steps"]) if x[0] == "tap"})
        for i, step in enumerate(part["steps"]):
            move, arg = step[0], (step[1] if len(step) > 1 else None)
            stop_at = min([v for j, v in pinned.items() if j > i] or [close_t])
            energy = step[2] if len(step) > 2 else part["energy"]
            if arg == "end":
                segs.append({"kind": "native", "move": move, "t0": close_t,
                             "t1": close_t + NATIVE_SETTLE + NATIVE_S[move]})
                continue
            if move == "wait":
                t += arg
            elif move == "tap":
                assert bells is not None, "tap needs choreo/<song>.bells.json (run tools/analyze.py)"
                assert pinned[i] >= t - 0.05, f"tap pinned at {step[2]}s but the part is already at {t:.1f}s"
                t, hits = pinned[i], []
                for h in bells:
                    if t <= h < stop_at - 0.2 and (not hits or h - hits[-1] >= TAP_MIN_GAP):
                        hits.append(h)
                segs.append({"kind": "custom", "move": "tap", "energy": "low", "t0": t, "t1": stop_at,
                             "beat0": t, "period": period / factor, "hits": hits})
                t = stop_at
            elif move in NATIVE_S or move == "RiseSit":
                dur = NATIVE_SETTLE + NATIVE_S.get(move, RISESIT_S) + NATIVE_TAIL
                if i in pinned:
                    assert pinned[i] >= t - 0.05, f"{move} pinned at {arg}s but the part is already at {t:.1f}s"
                    t = pinned[i]
                if t + dur > close_t:
                    print(f"  ! {part['name']}: no room for {move} at {t:.1f}s, skipped")
                    continue
                segs.append({"kind": "native", "move": move, "t0": t, "t1": t + dur})
                t = t + dur  # no wait for the bar line: the next Custom Move keeps the grid phase (bar_floor)
            elif move == "twist":  # legs step in place: Move on yaw, one ±25° cycle per 2 bars
                if segs and segs[-1]["kind"] == "native" and t - segs[-1]["t1"] < 0.5:
                    t = segs[-1]["t1"] + 0.5  # all four feet down after a Native Move before stepping (fall 2026-12-14)
                b2 = 2 * (song_bar if locked(t) else 4 * free_beat)
                t1 = min(t + b2 * max(1, round(arg / 2)), stop_at)
                t1 = t + b2 * int((t1 - t) / b2 + 1e-6)  # whole cycles only (it must end on the part's heading)
                if t1 > t:
                    segs.append({"kind": "twist", "t0": t, "t1": t1, "base": 90 * k, "amp": 25, "period": b2})
                    t = snap(t1)
            elif move == "Sit":
                b = song_bar if locked(t) else 4 * free_beat
                segs.append({"kind": "sit", "t0": t, "t1": t + 2 * b, "rise_at": t + 2 * b - RISESIT_S})
                t = t + 2 * b
            else:
                assert move in STORY_CUSTOM, f"unknown move {move}"
                if arg == "fill":
                    t1 = close_t
                elif arg == "lock":
                    t1 = bars[0]
                else:
                    t1 = bar_floor(t) + arg * (song_bar if locked(t) else 4 * free_beat)
                t1 = min(t1, close_t, stop_at)
                if t1 - t < 0.5:
                    continue
                segs.append({"kind": "custom", "move": move, "energy": level(t, t1, energy), "t0": t, "t1": t1,
                             "beat0": bar_floor(t), "groove": locked(t),
                             "period": period / factor if locked(t) else free_beat})
                t = t1
    # Optional window: the same choreography, cut to [begin, stop] of the song. Custom Moves are trimmed (they
    # keep their beat phase); Native Moves, turns, twists and sits are kept only if they fit entirely.
    begin, stop = st.get("window", [0.0, end])
    whole = lambda x: x["kind"] in ("native", "turn", "twist", "sit", "sit_rise")
    segs = [dict(x, t0=max(x["t0"], begin), t1=min(x["t1"], stop)) for x in segs
            if (x["t0"] >= begin and x["t1"] <= stop) or (not whole(x) and x["t1"] > begin and x["t0"] < stop)]
    segs = [x for x in segs if x["t1"] - x["t0"] >= 0.5]
    phrases = [dict(p, t0=max(p["t0"], begin), t1=min(p["t1"], stop)) for p in phrases
               if p["t1"] > begin and p["t0"] < stop]
    end = stop
    r = lambda v: round(float(v), 3)
    for x in segs + phrases:
        for key in ("t0", "t1", "beat0", "period", "rise_at"):
            if key in x:
                x[key] = r(x[key])
    return {"song": bm["song"], "bpm": bm["bpm"], "dance_factor": factor, "duration_s": end, "start_s": begin,
            "start_seated": st.get("start_seated", False) and begin == 0, "gain": st.get("gain", 0.8),
            "phrases": phrases, "segments": segs, "story": True}


def check(ch):
    """Invariants the player relies on."""
    segs = ch["segments"]
    for a, b in zip(segs, segs[1:]):
        assert a["t1"] <= b["t0"] + 0.06, (a, b)  # no overlap (small rounding slack)
    for s in segs:
        assert s["t1"] > s["t0"], s
        if s["kind"] == "native":
            assert s["move"] in NATIVE_S or s["move"] == "RiseSit", s
        if s["kind"] == "turn":
            assert abs(s["to"] - s["from"]) / (s["t1"] - s["t0"]) <= 90, s  # ≤ 1.57 rad/s on average
        if s["kind"] == "twist":
            assert math.radians(s["amp"]) * 2 * math.pi / s["period"] <= 1.2, s  # peak yaw rate, under the 1.5 cap
        if s["kind"] == "custom":
            assert s["move"] in CUSTOM, s
    names = [p["native"] for p in ch["phrases"]]
    assert names.count("Scrape") <= 1 and names.count("Content") <= 1, names


def main(songs):
    for song in songs:
        bm = json.loads(Path(f"choreo/{song}.beatmap.json").read_text())
        ov_path = Path(f"choreo/{song}.overrides.toml")
        ov = tomllib.loads(ov_path.read_text()) if ov_path.exists() else {}
        st_path = Path(f"choreo/{song}.story.json")
        if st_path.exists():
            bells_path = Path(f"choreo/{song}.bells.json")
            ch = story(bm, json.loads(st_path.read_text()),
                       json.loads(bells_path.read_text()) if bells_path.exists() else None)
            check(ch)
            Path(f"choreo/{song}.json").write_text(json.dumps(ch, indent=1))
            for p in ch["phrases"]:
                moves = [x.get("move") or x["kind"] for x in ch["segments"] if p["t0"] <= x["t0"] < p["t1"]]
                print(f"{song:13} {p['t0']:6.1f}–{p['t1']:6.1f}s  {p['name']:20} {' → '.join(moves)}")
            continue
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
