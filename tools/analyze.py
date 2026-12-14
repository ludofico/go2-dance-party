"""Energy map of a song, to fit the choreography to its loud parts and crescendos.

    .venv/bin/python tools/analyze.py all-i-want

Writes choreo/<song>.analysis.png and prints the song's sections (structural boundaries from
librosa) with their energy level and trend. Overlays the story parts if a story exists.
Panels: waveform · energy (RMS, smoothed over 2 bars) with crescendos shaded · rhythmic
density (onset strength) · sections.
"""

import json
import sys
from pathlib import Path

import librosa
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def analyze(song, n_sections=10):
    bm = json.loads(Path(f"choreo/{song}.beatmap.json").read_text())
    y, sr = librosa.load(f"assets/songs/{song}.mp3", sr=22050, mono=True)
    hop = 512
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    n = min(len(rms), len(onset))
    t = librosa.frames_to_time(np.arange(n), sr=sr, hop_length=hop)
    rms, onset = rms[:n], onset[:n]
    bar_s = 4 * 60.0 / bm["bpm"]
    win = max(1, int(2 * bar_s * sr / hop))  # 2 bars
    kernel = np.ones(win) / win
    energy = np.convolve(rms, kernel, mode="same")
    energy = (energy - energy.min()) / (np.ptp(energy) or 1.0)
    density = np.convolve(onset, kernel, mode="same")
    density = (density - density.min()) / (np.ptp(density) or 1.0)
    slope = np.gradient(np.convolve(energy, np.ones(2 * win) / (2 * win), mode="same"), t)  # per second

    # Sections: agglomerative clustering on beat-synced chroma + MFCC of the danced part only (after the
    # beat lock); the rubato intro would otherwise swallow the clusters. Levels are terciles of that part too.
    locked = [b for b in bm["beats_s"] if b >= bm["lock_s"]]
    beats = librosa.time_to_frames(locked, sr=sr, hop_length=hop)
    feat = np.vstack([librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop),
                      librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13)])
    sync = librosa.util.sync(feat, beats)
    bounds = librosa.segment.agglomerative(sync, n_sections)
    edges = [0.0, bm["lock_s"]] + [locked[max(0, b - 1)] for b in bounds[2:]] + [float(t[-1])]
    lo, hi = np.quantile(energy[t >= bm["lock_s"]], [1 / 3, 2 / 3])
    sections = []
    for a, b in zip(edges, edges[1:]):
        m = (t >= a) & (t < b)
        if not m.any():
            continue
        e, s_ = float(energy[m].mean()), float(slope[m].mean())
        sections.append({"t0": round(a, 1), "t1": round(b, 1), "energy": round(e, 2),
                         "level": "low" if e <= lo else "med" if e <= hi else "high",
                         "trend": "crescendo" if s_ > 0.004 else "decrescendo" if s_ < -0.004 else "steady"})
    return bm, y, sr, t, energy, density, slope, sections


def bells(song):
    """Sleigh-bell hits: onsets on the 6-11 kHz mel bands only (the bells sit above voice and piano)."""
    y, sr = librosa.load(f"assets/songs/{song}.mp3", sr=22050, mono=True)
    hop = 256
    S = librosa.feature.melspectrogram(y=y, sr=sr, hop_length=hop, n_mels=64, fmin=6000, fmax=11000)
    env = librosa.onset.onset_strength(S=librosa.power_to_db(S), sr=sr, hop_length=hop)
    # local threshold: normalise in 10 s windows, else the loud bells after the band entry hide the intro ones
    w = int(10 * sr / hop)
    peak = np.array([env[max(0, i - w // 2):i + w // 2].max() for i in range(len(env))])
    env = env / np.maximum(peak, 1e-9)
    hits = librosa.onset.onset_detect(onset_envelope=env, sr=sr, hop_length=hop, units="time", delta=0.25, wait=4,
                                      normalize=False)
    return [round(float(h), 3) for h in hits]


def plot(song, bm, y, sr, t, energy, density, slope, sections):
    story_path = Path(f"choreo/{song}.json")
    parts = json.loads(story_path.read_text()).get("phrases", []) if story_path.exists() else []
    segs = json.loads(story_path.read_text()).get("segments", []) if story_path.exists() else []
    fig, ax = plt.subplots(5, 1, figsize=(18, 12), sharex=True,
                           gridspec_kw={"height_ratios": [1.2, 1.5, 0.8, 0.6, 0.9]})
    ty = np.arange(len(y)) / sr
    step = max(1, len(y) // 20000)
    ax[0].plot(ty[::step], y[::step], lw=0.3, color="#555")
    ax[0].set_ylabel("waveform")
    ax[1].plot(t, energy, color="#d62728", lw=1.5, label="energy (2-bar RMS)")
    ax[1].fill_between(t, 0, energy, where=slope > 0.004, color="#ff7f0e", alpha=0.35, label="crescendo")
    ax[1].fill_between(t, 0, energy, where=slope < -0.004, color="#1f77b4", alpha=0.25, label="decrescendo")
    lo, hi = np.quantile(energy[t >= bm["lock_s"]], [1 / 3, 2 / 3])
    for q, name in ((lo, "low|med"), (hi, "med|high")):
        ax[1].axhline(q, color="#999", ls=":", lw=0.8)
        ax[1].text(t[-1], q, f" {name}", va="center", fontsize=8, color="#666")
    ax[1].set_ylabel("energy")
    ax[1].legend(loc="upper left", fontsize=8)
    ax[2].plot(t, density, color="#2ca02c", lw=1)
    ax[2].set_ylabel("rhythmic\ndensity")
    colors = {"low": "#c6dbef", "med": "#fdd0a2", "high": "#fc9272"}
    for s in sections:
        ax[3].axvspan(s["t0"], s["t1"], color=colors[s["level"]], alpha=0.9)
        mark = {"crescendo": "↗", "decrescendo": "↘", "steady": ""}[s["trend"]]
        ax[3].text((s["t0"] + s["t1"]) / 2, 0.5, f"{s['level']}{mark}", ha="center", va="center", fontsize=8)
    ax[3].set_yticks([])
    ax[3].set_ylabel("sections")
    kind_color = {"custom": "#b5e7a0", "native": "#f6c85f", "turn": "#9467bd", "twist": "#c5b0d5", "sit": "#86bcb6", "sit_rise": "#86bcb6"}
    for i, sg in enumerate(segs):
        ec = colors.get(sg.get("energy"), kind_color.get(sg["kind"], "#ddd")) if sg["kind"] == "custom" else \
            kind_color.get(sg["kind"], "#ddd")
        ax[4].axvspan(sg["t0"], sg["t1"], ymin=0.05, ymax=0.95, color=ec, alpha=0.95)
        label = sg.get("move") or sg["kind"]
        ax[4].text((sg["t0"] + sg["t1"]) / 2, 0.25 + 0.5 * (i % 2), label, ha="center", va="center",
                   fontsize=7, rotation=0 if sg["t1"] - sg["t0"] > 6 else 90)
    ax[4].set_yticks([])
    ax[4].set_ylabel("choreo\n(custom by energy)")
    for a in ax:
        a.axvline(bm["lock_s"], color="k", lw=1, ls="--")
        for p in parts:
            a.axvline(p["t0"], color="#9467bd", lw=1.2)
    ax[0].text(bm["lock_s"], ax[0].get_ylim()[1], " beat lock", fontsize=8, va="top")
    for i, p in enumerate(parts):
        ax[0].text(p["t0"], ax[0].get_ylim()[0], f" {i + 1}. {p.get('name', '')}", fontsize=9,
                   color="#9467bd", va="bottom")
    ax[4].set_xlabel("seconds")
    ax[4].set_xticks(np.arange(0, t[-1], 10))
    fig.suptitle(f"{song} — {bm['bpm']} BPM — energy map")
    fig.tight_layout()
    out = Path(f"choreo/{song}.analysis.png")
    fig.savefig(out, dpi=110)
    return out


def main(song):
    bm, y, sr, t, energy, density, slope, sections = analyze(song)
    out = plot(song, bm, y, sr, t, energy, density, slope, sections)
    Path(f"choreo/{song}.sections.json").write_text(json.dumps(sections, indent=1))
    Path(f"choreo/{song}.bells.json").write_text(json.dumps(bells(song)))
    print(f"{out}\n{'from':>6} {'to':>6}  level  trend        energy")
    for s in sections:
        print(f"{s['t0']:6.1f} {s['t1']:6.1f}  {s['level']:5}  {s['trend']:11}  {s['energy']:.2f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all-i-want")
