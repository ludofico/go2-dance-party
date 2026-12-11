# Offline beat and energy analysis on macOS

Type: research
Status: resolved
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

Which Python library (librosa, madmom, essentia, BeatNet, allin1…) best produces, offline on macOS CPU, a Beat Map with beats + downbeats (bar/phrase boundaries) and an Energy Curve for a pop/dance song? Install friction on Apple Silicon, accuracy, output format.

## Answer

Findings: branch `research/beat-energy-analysis`, file `research/beat-energy-analysis.md` (commit bbb70de).

- **Primary: librosa** — pure-Python wheel, NumPy 2 OK, zero friction on Apple Silicon. `beat_track` for beats, `feature.rms` + `util.sync` for per-beat energy. No native downbeats → "every 4th beat" heuristic (fine for straight 4/4 pop/dance).
- **Fallback: beat_this** (CPJKU, MIT, PyTorch CPU) when real downbeat detection is needed.
- **Avoid**: madmom (unmaintained, build pain, pickle RCE issue), essentia (AGPL, unstable arm64 wheels), BeatNet/allin1 (depend on madmom).
- Unverified: snippet not executed; no published CPU runtime per song.
