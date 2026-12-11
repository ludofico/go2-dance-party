"""Beat Map + Energy Curve for a Song Edit (wayfinder ticket 'Beat Maps for the 3 Song Edits').

    .venv/bin/python tools/beatmap.py assets/songs/stayin-alive.mp3 [more.mp3 ...]

Writes choreo/<song>.beatmap.json and assets/songs/<song>.click.wav (song + click,
accent on each detected downbeat) to check the map by ear.
"""

import json
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf


def beat_map(path):
    y, sr = librosa.load(path, sr=22050, mono=True)
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    _, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, units="frames")
    # shortcut: downbeat = the beat phase (of 4) with the strongest onsets; fine for straight
    # 4/4 pop/dance, upgrade to beat_this if a song's bar phase sounds wrong by ear.
    phase = int(np.argmax([onset[beats[k::4]].mean() for k in range(4)]))
    rms = librosa.feature.rms(y=y)[0]
    energy = librosa.util.sync(rms[None, :], beats, aggregate=np.mean)[0][: len(beats)]
    energy = (energy - energy.min()) / (np.ptp(energy) or 1.0)
    times = librosa.frames_to_time(beats, sr=sr)
    # Tracked beats are quantized to the 23 ms hop. These songs have a steady tempo, so fit a
    # straight beat grid and use it when it stays within 40 ms of every tracked beat.
    idx = np.arange(len(times))
    period, t0 = np.polyfit(idx, times, 1)
    grid = t0 + period * idx
    resid = float(np.abs(grid - times).max())
    if resid < 0.04:
        times = grid
    # Beat lock: first beat after which 32 consecutive gaps stay within 6 % of the song's
    # period. Before it (e.g. a rubato intro) Moves must not be beat-locked.
    gaps = np.diff(times)
    steady = np.abs(gaps / period - 1) < 0.06
    lock = next((i for i in range(len(steady) - 32) if steady[i:i + 32].all()), 0)
    return {
        "song": Path(path).stem,
        "duration_s": round(len(y) / sr, 3),
        "bpm": round(60.0 / float(period), 2),  # librosa's global tempo estimate is biased
        "grid_fit_max_resid_s": round(resid, 3),
        "beats_s": [round(float(t), 3) for t in times],
        "downbeat_index": phase,  # beats_s[phase::4] are bar starts
        "lock_s": round(float(times[lock]), 3),  # beat-locked dancing starts here
        "energy_per_beat": [round(float(e), 3) for e in energy],
    }, y, sr


def click_overlay(y, sr, bm):
    out = 0.6 * y.copy()
    tone = np.arange(int(0.03 * sr)) / sr
    for i, t in enumerate(bm["beats_s"]):
        f, a = (1760, 0.5) if (i - bm["downbeat_index"]) % 4 == 0 else (880, 0.25)
        s = int(t * sr)
        click = a * np.sin(2 * np.pi * f * tone) * np.exp(-tone * 120)
        out[s:s + click.size] += click[: max(0, len(out) - s)]
    return out


def main(paths):
    Path("choreo").mkdir(exist_ok=True)
    for p in paths:
        bm, y, sr = beat_map(p)
        Path(f"choreo/{bm['song']}.beatmap.json").write_text(json.dumps(bm, indent=1))
        sf.write(Path(p).with_suffix(".click.wav"), click_overlay(y, sr, bm), sr)
        print(f"{bm['song']:14} {bm['duration_s']:6.1f}s  bpm {bm['bpm']:6.2f}  beats {len(bm['beats_s']):4d}  "
              f"grid resid {bm['grid_fit_max_resid_s']:.3f}s  first beat {bm['beats_s'][0]:.2f}s  "
              f"downbeat phase {bm['downbeat_index']}  lock {bm['lock_s']:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
