# Beat Maps for the 3 Song Edits

Type: task
Status: resolved
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

Produce the Beat Map (beats, downbeats/bars, BPM) and Energy Curve for each Song Edit in `assets/songs/` (stayin-alive, get-lucky, levels) with librosa (beat_this fallback if downbeat phase is wrong), and check them by ear against a click overlay. Needs: the Operator's exported Song Edits in `assets/songs/`. AFK once the files exist.

## Answer

Generated with [`tools/beatmap.py`](../../../tools/beatmap.py) (librosa; numba<0.62 for Intel Mac) on the **full songs** — Song Edits will be cut later; re-run the script on the edits (deterministic, ~1 min).

| Song | BPM | Beats | Grid | lock_s | Ear check |
|---|---|---|---|---|---|
| stayin-alive | 103.44 | 423 | fitted (±20 ms) | 1.5 | beats OK |
| get-lucky | 116.04 | 459 | fitted (±25 ms) | 0.8 | beats OK |
| levels | 125.55 | 394 | tracked (fit resid 185 ms) | 4.9 | beats OK |
| all-i-want | 150.14 | 589 | tracked (rubato intro) | 61.1 | beats OK |

- Outputs: `choreo/<song>.beatmap.json` (`bpm`, `beats_s`, `downbeat_index`, `lock_s`, `energy_per_beat` 0–1), click overlays `assets/songs/<song>.click.wav`.
- BPM from the beat grid slope (librosa's global tempo estimate was biased: 117 for a 120 test).
- **Downbeat phase not confirmed by ear** (Operator couldn't judge the accent click) → verify bar alignment visually at the first robot rehearsal; fallback beat_this or manual `downbeat_index`.
- Synthetic test: detected beats ~27 ms late → absorbed by lead calibration.
