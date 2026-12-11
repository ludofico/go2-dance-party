# Offline beat / downbeat / energy analysis for Go2 dance choreography (macOS Apple Silicon, CPU-only)

## Summary / Recommendation

**Primary: `librosa`.** It ships a pure-Python wheel (no C/Cython build step), the current release (`librosa==1.0.1`, Nov 2026) declares native NumPy 2.x support, and it gives you `beat_track` (beats + tempo) and `feature.rms` / `onset.onset_strength` (energy curve) out of the box ([PyPI](https://pypi.org/project/librosa/), [GitHub](https://github.com/librosa/librosa)). Its one real gap for this task: **no native downbeat/bar detector.** For 4/4 pop/dance tracks a "every 4th beat is a downbeat" heuristic (shown below) is usually serviceable for a dance-robot cue sheet, and it needs zero extra installs — which matters most under a "must work today" deadline.

**Fallback (when downbeat accuracy matters more than install speed): `beat_this` (CPJKU).** It's MIT-licensed, pure PyTorch (`pip install beat-this`, CPU works, no Cython/madmom/NATTEN build chain), gives **native, SOTA beat + downbeat output** in one call, and reports strong F-measures on Ballroom/RWC-Pop/Beatles — closer to pop/dance material than classical-heavy benchmark sets ([GitHub](https://github.com/CPJKU/beat_this), [paper](https://arxiv.org/html/2407.21658)). The added install cost is PyTorch (~200MB+) and one extra dependency, which is why it's the fallback rather than the primary under a same-day deadline — but it is the thing to reach for if the librosa heuristic produces visibly wrong bar boundaries.

**Avoid for this deadline:** `madmom` (effectively unmaintained — last PyPI release 2018, no wheels, Cython build required, unresolved numpy-2 patches sitting unmerged as of the issues checked, and an **unresolved high-severity pickle deserialization vulnerability**, CVSS 7.8, filed Nov 2026 and still open — see below). `essentia` (AGPL-3.0, and Apple-Silicon wheels exist only as unstable, unpinned dev builds, never under a stable release tag). `allin1`/`BeatNet` (both pull in the broken `madmom` as a hard dependency, dragging the same install risk into your pipeline, unless you use the unofficial `openmirlab` forks, which are promising but very new/unverified track records).

## Comparison table

| Library | Install friction (Apple Silicon, Python 3.11/3.12) | Downbeat support | Accuracy rep on pop/EDM | Runtime / 3-min song (CPU) | License |
|---|---|---|---|---|---|
| **librosa** | Low. Pure-Python wheel, no compiled extensions. Latest (1.0.1) requires `numpy>=2.1`, `python>=3.12` — native numpy 2 support, but check your numpy/Python pin before upgrading ([PyPI](https://pypi.org/project/librosa/)). | None native; heuristic only (group beats into bars) | No pop/EDM-specific benchmark published by the project itself | Not benchmarked in primary docs; DSP-only (STFT + dynamic programming), expected fast but **no concrete published number found** | ISC (permissive) |
| **madmom** | High / broken. Last PyPI release 0.16.1 (2018), source-only, targets Python 2.7/3.5–3.7; Cython build required; numpy-2 fixes exist only as scattered, apparently-unmerged GitHub issues/PRs; **open CVE-class pickle RCE issue (#563, filed Nov 2026, unresolved)** ([GitHub](https://github.com/CPJKU/madmom), [PyPI](https://pypi.org/project/madmom/)) | Native (`DBNDownBeatTracker`) | No concrete number verified in this pass | Not found | BSD (code) / CC BY-NC-SA 4.0 (bundled models) |
| **essentia** | Medium-high. AGPL-licensed; PyPI wheels for macOS arm64 only exist under unstable dated **dev** builds (e.g. `essentia==2.1b6.dev1389` for cp311/cp312), never a stable release tag; the "latest" default (`2.1b6.dev1438`) only ships a `cp314` wheel, so you must pin an exact dev version to match your Python ([PyPI](https://pypi.org/project/essentia/)) | None native (`RhythmExtractor2013`/`BeatTrackerMultiFeature` are beat/tempo only — [essentia docs](https://essentia.upf.edu/streaming_extractor_music.html)) | Not verified in this pass | Not found | AGPL-3.0 (commercial license available from UPF MTG); default FFT backend (FFTW) is GPL, swappable ([licensing page](https://essentia.upf.edu/licensing_information.html)) |
| **BeatNet** | High — depends on `madmom` for feature extraction, inheriting its build/numpy-2 problems; README itself documents madmom 0.16.1 breaking on Python ≥3.10 / numpy ≥1.24 ([GitHub](https://github.com/mjhydri/BeatNet)) | Native (joint beat/downbeat/meter, CRNN + particle filter) | GTZAN/Ballroom numbers exist (see detail section) but sourced from a later comparison paper, not BeatNet's own paper directly | Supports CPU via `device` param; no concrete seconds-per-track number found | CC-BY-4.0 |
| **beat_this (CPJKU)** | Low-medium. `pip install beat-this`; pure PyTorch (>=2.0), no Cython/madmom; CPU supported via `device="cpu"` ([GitHub](https://github.com/CPJKU/beat_this)) | Native (`File2Beats` returns `beats, downbeats`) | Strong on Ballroom/RWC-Pop/Beatles (F1 ≈ 94–97 beat, 89–95 downbeat); weaker on GTZAN test (89.1 beat / 78.3 downbeat) and SMC (62.7 beat) — see detail section ([paper](https://arxiv.org/html/2407.21658)) | **Not published** — paper gives GPU training time only, no inference benchmark | MIT (code + weights) |
| **allin1 / all-in-one** | High. `pip install allin1` plus a separate `pip install git+https://github.com/CPJKU/madmom` is explicitly required by the README; also needs Demucs + NATTEN ([GitHub](https://github.com/mir-aidj/all-in-one)) | Native (beats, downbeats, + section/segment labels in one pass) | Not verified in this pass (paper not fetched directly) | 73s GPU for 10 songs (~33 min) ≈ 27x real-time on RTX 4090 + i9-10940X — **GPU number, no CPU figure published** | MIT (code); weights licensing not independently verified in this pass |

## Per-library detail

### librosa

- Pure-Python, platform-independent wheel (`librosa-1.0.1-py3-none-any.whl`), no compiled extension to build — the single lowest-friction option on this list ([PyPI](https://pypi.org/project/librosa/)).
- Current release metadata (pulled from PyPI JSON) pins `requires_python: >=3.12` and `numpy>=2.1.0, scipy>=1.15.0, numba>=0.61.0, scikit-learn>=1.6.0, soundfile>=0.12.1` — i.e. the *latest* librosa has dropped numpy<2 and Python<3.12 support entirely. If your environment is still on numpy 1.x or Python 3.11, you'd need an older librosa (0.10.x series historically supported both numpy 1.x and 2.x and Python ≥3.9) — **verify which librosa version your actual numpy/Python combo resolves to before relying on this**, since I could not independently confirm the 0.10.x compatibility matrix in this pass.
- License: ISC (permissive, essentially MIT-equivalent) — PyPI classifier confirms "OSI Approved."
- `librosa.beat.beat_track` is the beat-tracking entry point (Ellis 2007 dynamic-programming beat tracker, per long-standing librosa documentation) and returns a tempo estimate plus beat positions. **I could not load the live docs page for this function in this pass** (`librosa.org/doc/main/generated/librosa.beat.beat_track.html` returned HTTP 404 at fetch time, likely a doc-path change in the 1.0.1 restructure) — verify the exact signature/return types against your installed version's docstring (`help(librosa.beat.beat_track)`) before shipping.
- No native downbeat or bar/phrase detector exists anywhere in librosa's public API (no `librosa.beat.downbeat_track` or equivalent) — confirmed by the complete absence of such a function in the project's own GitHub README and PyPI description.
- Energy curve: `librosa.feature.rms` (per-frame RMS) and `librosa.onset.onset_strength` are both native, standard, well-documented functions; `librosa.util.sync` aggregates any frame-rate feature onto a coarser grid (e.g. one value per beat) — this is the mechanism named in the task brief and used in the code snippet below.

### madmom

- GitHub repo shows 1,753 commits and 61 open issues but **no visible recent release** in the content fetched — the PyPI record confirms the last actual release is **0.16.1, dated November 14, 2018** ([PyPI](https://pypi.org/project/madmom/)).
- PyPI ships **source distribution only** (no wheels for any platform/architecture), and declares support only for Python 2.7 and 3.5–3.7 — all end-of-life. Installing on Python 3.11/3.12 on Apple Silicon means fighting a 2018-era `setup.py develop` + Cython build against a toolchain the project never targeted.
- License: BSD for code, but the **bundled pretrained models are CC BY-NC-SA 4.0 (non-commercial)** — a real constraint if this ever becomes a commercial product, not just a hobby robot ([GitHub README license section](https://github.com/CPJKU/madmom)).
- NumPy 2 compatibility: GitHub issues #542 ("replace deprecated `np.int`/`np.float`"), #549 ("use numpy 2.0 infinities"), #551 ("fix numpy INFINITY import") all exist, indicating numpy-2 breakage was recognized — but I found no confirmation these are merged *and* released; the PyPI package still predates all of them. Installing from `git+https://github.com/CPJKU/madmom` (master) may or may not include working fixes — treat this as unverified.
- **Security**: GitHub issue **#563** (filed Nov 15, 2026, open/unresolved at research time) reports that `madmom.processors.Processor.load()` calls `pickle.load()` on untrusted input with no safeguards, allowing arbitrary code execution (CWE-502, CVSS 3.1 score 7.8). This affects 0.16.1 and earlier. This alone is a reason to avoid madmom for anything loading third-party/downloaded model or processor files.
- Downbeat support: native, via `DBNBeatTracker`/`DBNDownBeatTracker` (joint beat/downbeat RNN + dynamic Bayesian network), which is *why* several other tools (BeatNet, allin1) depend on it — but that dependency imports all of the above risk into those tools too.
- A community reimplementation, **`openmirlab/madmom-infer`**, exists specifically to route around this: a from-scratch, inference-only, pure-NumPy (no Cython) reimplementation, BSD-2-Clause code license, declaring "numpy 2.x ready" and Python 3.9–3.13 support ([GitHub](https://github.com/openmirlab/madmom-infer)). It is explicitly *not* an official fork and I could not verify its accuracy parity with original madmom or its real-world maturity beyond the README's own claims (91 commits) — flagged as unverified but worth a look if you need madmom-style downbeat DBN output without the build pain.

### essentia

- License: **AGPL-3.0** (confirmed via GitHub badge and the project's own licensing page), with a commercial license available on request from UPF's Music Technology Group; the default FFT backend (FFTW) is GPL and can be swapped for the permissive KissFFT or Apple's Accelerate framework to reduce copyleft exposure, but this is a build-time choice, not the PyPI wheel default ([licensing page](https://essentia.upf.edu/licensing_information.html)).
- Apple Silicon wheel availability is the critical finding: **there is no stable release tag with an arm64 macOS wheel.** The PyPI "latest" metadata at research time pointed to `2.1b6.dev1438` (May 19, 2026), which on inspection only ships a `cp314` (Python 3.14) wheel set (`macosx_15_0_arm64`, `macosx_15_0_x86_64`, and a `manylinux2014_x86_64` build) — no 3.11/3.12 wheel under that specific version. Walking the full PyPI release history shows arm64 macOS wheels for `cp311`/`cp312`/`cp313` *do* exist, but only under earlier, differently-numbered dev builds (e.g. `2.1b6.dev1389`, `2.1b6.dev1177`, `2.1b6.dev1110`). In practice this means: `pip install essentia` alone may resolve to a wheel for the wrong Python version or fail outright, and reliably installing on Apple Silicon Python 3.11/3.12 requires explicitly pinning something like `essentia==2.1b6.dev1389` — a moving target with no stability guarantee between dev builds (verified directly against PyPI JSON metadata, not a secondary source).
- Downbeat support: **none native.** The rhythm/beat API (`RhythmExtractor2013`, wrapping `BeatTrackerMultiFeature` or `BeatTrackerDegara`) returns tempo, beat positions, and a confidence value — beats and tempo only, no bar/downbeat concept, per essentia's own algorithm reference and tutorial pages ([streaming extractor docs](https://essentia.upf.edu/streaming_extractor_music.html)).
- Accuracy specifically on pop/EDM: not verified in this research pass (would require fetching essentia's own benchmark pages/papers, which I did not reach); treat as **unverified**, not absent.

### BeatNet

- Performs joint beat, downbeat, tempo, and meter tracking in streaming, real-time, online, or offline modes ([GitHub](https://github.com/mjhydri/BeatNet)).
- Dependency chain: PyTorch, **madmom** (explicitly, "for input feature extraction and raw state-space generation"), librosa, PyAudio. The README itself documents that madmom 0.16.1 breaks under Python ≥3.10 with numpy ≥1.24, requiring manual workarounds — i.e. BeatNet inherits essentially all of madmom's install risk described above, on top of adding PyTorch.
- License: CC-BY-4.0.
- Paper: Heydari, Cwitkowitz & Duan, ISMIR 2021, arXiv:2108.03576 ("BeatNet: CRNN and Particle Filtering for Online Joint Beat, Downbeat, and Meter Tracking").
- Accuracy: a later comparison table (found via the `beat_this`/`BeatFM` literature search, not BeatNet's own paper directly, so treat as **secondary-sourced**) reports BeatNet at F-measure ≈75.4 (beat) / 46.5 (downbeat) on GTZAN and ≈77.4 (beat) / 47.4 (downbeat) on Ballroom — noticeably weaker on downbeats than `beat_this`'s own reported numbers on the same/similar sets. No pop/EDM-specific validation was found.
- CPU feasibility: the `device` constructor parameter supports both CPU and CUDA, so CPU operation is clearly supported by the API — but no concrete per-track runtime number was found in the README.

### beat_this (CPJKU)

- Purpose-built, transformer-based beat and downbeat tracker that explicitly removes the DBN post-processing step other trackers (madmom, BeatNet) depend on ([GitHub](https://github.com/CPJKU/beat_this), [paper](https://arxiv.org/html/2407.21658)).
- License: **MIT**, for both code and published model weights — the cleanest licensing position of any downbeat-capable tool reviewed.
- Install: `pip install beat-this`. Dependencies are PyTorch ≥2.0, `tqdm`, `einops`, `soxr`, `rotary-embedding-torch` — no Cython, no madmom, no NATTEN. This is a plain `pip install` on Apple Silicon; PyTorch itself ships arm64 macOS wheels, so the whole chain installs cleanly today.
- API (from the README): 
  ```python
  from beat_this.inference import File2Beats
  file2beats = File2Beats(checkpoint_path="final0", device="cuda", dbn=False)
  beats, downbeats = file2beats("path/to/audio.file")
  ```
  (set `device="cpu"` for this use case).
- Accuracy (from the paper, Tables 1–2, 8-fold cross-validation unless noted): Ballroom 97.5/95.3 (beat/downbeat F1), Hainsworth 91.9/80.0, RWC-Pop **96.1/93.7**, Beatles 94.5/88.8, SMC 62.7 (beat only, no downbeat reported), GTZAN test set 89.1±0.3 (beat) / 78.3±0.4 (downbeat). RWC-Pop and Ballroom are the closest proxies to pop/dance material in this set and both score highest — a reasonable (if indirect) basis for confidence on pop/EDM, but there is **no dataset in the paper specifically labeled EDM/dance**, so treat "great on pop/EDM" as an inference from adjacent genres, not a direct claim.
- Runtime: **confirmed absent.** The paper states GPU training time (4–8 hours depending on GPU) but gives no inference-time or CPU benchmark anywhere in the text I fetched. Do not assume a specific seconds-per-song number for this tool without benchmarking it yourself.

### allin1 / all-in-one

- Outputs tempo (BPM), beats, downbeats, **and** functional segment boundaries + labels (intro/verse/chorus/bridge/outro) in a single pass — the only tool reviewed that gives all of (a)+(b) plus structure in one call ([GitHub](https://github.com/mir-aidj/all-in-one)).
- Paper: Kim & Nam, **WASPAA 2023** (not ISMIR 2023 as hinted in the brief — the GitHub repo itself cites WASPAA 2023), arXiv:2307.16425, "All-In-One Metrical and Functional Structure Analysis with Neighborhood Attentions on Demixed Audio."
- Dependency chain is the real problem for a same-day Apple Silicon CPU deadline: it requires **Demucs** (source separation into 4 stems before analysis), **NATTEN** (neighborhood attention; the README says it's required on Linux/Windows and auto-installed on macOS, but is a compiled extension historically finicky on arm64), and explicitly **`pip install git+https://github.com/CPJKU/madmom`** — i.e. it reintroduces every install/build/numpy-2/security concern documented above for madmom, on top of Demucs and NATTEN's own build surface.
- License: MIT (code). I did not independently verify the license of the released checkpoint weights for the original repo in this pass (the fork's weights are separately CC BY-NC-SA 4.0 — whether the original's are the same is **unverified**).
- Runtime: the only number found is a GPU benchmark — RTX 4090 + Intel i9-10940X processing 10 songs (33 minutes total) in 73 seconds, ≈27x real-time. This is a GPU number; **no CPU benchmark was found**, and given the Demucs separation step alone, CPU runtime for a 3-minute song is very plausibly tens of seconds to a few minutes, but that is my inference, not a cited figure — flagged explicitly.
- A community fork, **`openmirlab/all-in-one-infer`**, repackages this for current PyTorch (no NATTEN build — pure-PyTorch neighborhood attention instead) and depends on sibling packages `demucs-infer` and `madmom-infer` (the numpy-2-ready madmom reimplementation noted above) rather than the original broken chain. It installs only from GitHub (not published to PyPI), Python 3.9+, PyTorch ≥2.0 with no upper bound, MIT code license / CC-BY-NC-SA-4.0 weights. This looks like the more viable path to allin1-style structure output on Apple Silicon today, but it is a young, unofficial fork and I could not verify its real-world reliability or accuracy parity with the original beyond its own README claims.

## Code snippet (PRIMARY recommendation: librosa)

```python
import librosa
import numpy as np

# 1. Load audio (mono, 22050 Hz is librosa's default and plenty for beat/energy work)
y, sr = librosa.load("song.wav", sr=22050, mono=True)

# 2. Beat tracking: tempo estimate + beat positions (Ellis 2007 dynamic-programming
#    beat tracker). Verify against `help(librosa.beat.beat_track)` on your installed
#    version -- the return shape/types have shifted across librosa releases.
tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, units="frames")
beat_times = librosa.frames_to_time(beat_frames, sr=sr)

# 3. Downbeats: librosa has NO native downbeat detector. For straight 4/4 pop/dance
#    tracks, treat every 4th beat as a downbeat, anchored at the first detected beat.
#    shortcut: wrong for pickup beats, waltz (3/4), or tempo-changing songs --
#    upgrade to `beat_this` (FALLBACK, below) if a track's bars look visibly off.
BEATS_PER_BAR = 4
downbeat_times = beat_times[0::BEATS_PER_BAR]

# 4. Energy curve: per-frame RMS, then synced down onto the beat grid (one energy
#    value per beat) using librosa.util.sync, as suggested in the task brief.
hop_length = 512
rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
beat_frames_rms_grid = librosa.time_to_frames(beat_times, sr=sr, hop_length=hop_length)
energy_per_beat = librosa.util.sync(
    rms[np.newaxis, :], beat_frames_rms_grid, aggregate=np.median
)[0]

print(f"tempo ~ {float(np.asarray(tempo).squeeze()):.1f} BPM, "
      f"{len(beat_times)} beats, {len(downbeat_times)} bars")
for t, e in zip(beat_times, energy_per_beat):
    print(f"beat @ {t:7.3f}s  energy={e:.4f}")

# quick self-check: energy array must line up 1:1 with beats
assert len(energy_per_beat) == len(beat_times)
```

Fallback upgrade path (when the every-4th-beat heuristic isn't good enough):

```python
# pip install beat-this
from beat_this.inference import File2Beats
file2beats = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)
beats, downbeats = file2beats("song.wav")   # downbeats are native here, not heuristic
```

## Uncertainty / things to verify before relying on this

- **librosa's exact `beat_track` signature/return types for the current release** could not be confirmed against the live docs page (404 at fetch time); verify with `help(librosa.beat.beat_track)` on the actually-installed version before shipping.
- **librosa 1.0.1's `numpy>=2.1` / `python>=3.12` pin** is very recent (the release itself is dated Nov 12, 2026). If your actual dev machine is on an older Python/numpy, `pip install librosa` will resolve to an older librosa series whose numpy-2/arm64 behavior I did not separately verify in this pass — check what version actually gets installed.
- **No CPU-specific, per-3-minute-song runtime benchmark was found, for any of the six libraries**, from a primary source (docs/README/paper). Where a runtime number exists at all (allin1), it's a GPU number. Do not plan a "today" timeline around an assumed runtime without timing it yourself on the target machine first.
- **Pop/EDM-specific accuracy claims are thin across the board.** `beat_this` is the only one with a plausible proxy (RWC-Pop, Ballroom) backed by a real table in its own paper; everything else either has no dataset close to pop/EDM in its published results, or (BeatNet) the numbers I found came from a secondary comparison paper rather than the tool's own paper.
- **madmom's numpy-2 compatibility fixes** (GitHub issues #542/#549/#551) were found as open/recent issues or PRs; I could not confirm whether they are merged into a released or even `main`-branch-installable state that actually works end-to-end — treat `pip install git+https://github.com/CPJKU/madmom` as unverified, not confirmed-working.
- **`openmirlab/madmom-infer` and `openmirlab/all-in-one-infer`** (the community forks that route around madmom's build/security problems) look promising on paper but are young projects; I verified only their own README claims (license, supported versions, dependency structure), not independent accuracy validation or production track record.
- **essentia's exact arm64-wheel-to-Python-version mapping is a moving target** across its dev-build version numbers; the specific pin (`essentia==2.1b6.dev1389` for cp311/cp312) was correct against PyPI's JSON metadata at research time but is not a stable, forward-guaranteed version — recheck before using in a build script.
- **allin1's original checkpoint weight license** was not independently verified (only the fork's weight license, CC-BY-NC-SA-4.0, was confirmed).
- I did not run or install any of these libraries myself in this pass — all findings are from documentation, PyPI metadata, and GitHub issue text, not from a live install-and-test on the target Apple Silicon machine. Before committing to a pipeline, actually `pip install` the primary + fallback choice in a clean venv on the target Mac and run them against one real song.
