# Map: Go2 Dance Mode

Label: wayfinder:map

## Destination

Today (2026-12-11) the Go2 EDU performs 3 full Preset Songs without intervention: Choreographies auto-generated from beat + energy with offline Overrides, sinuous parametric Transitions on the high-level sport API, untethered (WebRTC from the Mac and/or onboard Jetson), audio from an external speaker driven by the host, phone web Operator Remote, safe with a crowd nearby.

## Notes

- **Execution is in scope**: the destination is a working demo, so tickets may build, not only decide. Deadline today → smallest thing that works.
- Glossary: `CONTEXT.md` (Preset Song, Beat Map, Energy Curve, Choreography, Override, Move, Transition, Operator, Operator Remote, Dance Policy, Performance).
- Grilling/prototype sessions: call Skill `grilling` + `domain-modeling`.
- Primary source: https://support.unitree.com/home/en/developer (JS-rendered; cross-check with unitree_sdk2 / community repos).
- Prior API overview: [00 Unitree API overview](research/00-unitree-api-overview.md).
- Hardware: Go2 EDU + Jetson available; Unitree app on latest version, **firmware 1.1.15** → many legacy moves probably removed (error 3203). Speaker has BT/USB/jack; prefer wired to host (BT adds variable latency).
- Host: this Mac (no GPU needed). Phone = Operator Remote only (web page served by host).
- Charting decisions:
  - Dance Policy is parametric on the high-level sport API (balance stays with firmware); RL deferred.
  - Beat Map + Energy Curve computed offline; Overrides offline only.
  - Audio from external speaker on the same host as the sequencer (one clock).
  - MVP host: Mac + phone web remote; untethered link (WebRTC and/or Jetson), not Ethernet.
- Safety baseline (decided): no jumps/flips, ~1 m footprint, Operator's physical remote as hardware stop — **note: Operator has the Go2 *Companion* remote (P / M / ON + joystick, L1/L2), not the full handheld; no L2+B. Its P double-press cycles Down → Damped → Stand up (not a one-action E-stop)**, software stop on phone, safe stop on comms loss.

## Decisions so far

<!-- one line per closed ticket -->

- [Go2 WebRTC control from macOS](issues/01-webrtc-control-macos.md): GO via `unitree_webrtc_connect` (fw 1.1.15+, LocalSTA); one peer only; rates/latency and handheld-remote coexistence unmeasured.
- [Pick the 3 Preset Songs](issues/05-pick-preset-songs.md): Stayin' Alive → Get Lucky → Levels, hand-cut Song Edits in `assets/songs/`, 3 separate Performances.
- [Firmware version and available Moves](issues/03-firmware-move-check.md): fw 1.1.15, mode `mcf`; Hello/Stretch/Content/Sit/RiseSit/Pose/Euler/Heart/Scrape/Dance1/Dance2 work; WiggleHips/BodyHeight → 3203; long Moves don't reply in 5 s.
- [Mac hello-world and latency measurement](issues/04-mac-hello-world.md): WebRTC from Mac works; native Move durations measured (Hello 4.7 s … Dance1 17.2 s, Dance2 37.1 s); Euler ~0.15 s motion latency, 20 Hz streaming smooth; remote coexists.
- [Move Library](issues/08-move-library.md): Native = Hello, Stretch, Content, Heart, Scrape, Sit+RiseSit (Dance1/2 removed); Custom = Circle only for now; caps roll ±0.4 / pitch ±0.3 / yaw ±0.4 rad; neutral entry/exit.
- [Custom Move set](issues/12-custom-move-set.md): circle, circle4 (preferred), circle2 (≤1.8 rad/s), bounce, circlebounce; Pose mode required, 20 Hz, lead 0.15 s, ≤2.5 rad/s combined.
- [Host topology and audio clock sync](issues/07-host-topology.md): Mac + WebRTC LocalSTA on today's Wi-Fi; wired speaker; audio playback position is master clock with dynamic DAC↔Mac-clock anchoring; one Python process (WebRTC + audio + Flask remote).
- [Choreography generator rules and Override format](issues/09-choreography-generator.md): 4-bar Phrases, song-relative energy terciles → Custom Move per level, Native Moves as opener/closer/fillers (Scrape, Content once per song), Sit on breaks; deterministic; `choreo/<song>.json` + `.overrides.toml`.
- [Beat Maps for the 3 Song Edits](issues/14-beat-maps.md): 4 full songs mapped (103.4 / 116.0 / 125.6 / 150.1 BPM), lock points, energy per beat; downbeat phase to confirm at rehearsal; Song Edits later.
- [Safety envelope](issues/10-safety-envelope.md): P remote = hardware stop; phone STOP / EMERGENCY (StandDown); link loss detected in 0.5 s → pause, auto-reconnect, resume only on Operator confirm; 1.5 m zone; whitelist + rate/amplitude limits, show gain 0.8; pre-show checklist.
- [Beat alignment calibration](issues/11-beat-alignment.md): lead_euler 0.15 s, lead_native 0; one global sync offset tuned live from the phone (±20 ms); Native Moves must fit their Phrase; 75 % songs keep Phrase/Native on real bars.
- [Operator Remote phone web page](issues/06-operator-remote-ui.md): all 3 layouts kept (A/B/C), wired into the player with RIPRENDI, Rialza, sync ±20 ms, EMERGENZA = StandDown.
- [Offline beat and energy analysis on macOS](issues/02-beat-energy-analysis.md): librosa primary (4th-beat downbeat heuristic), beat_this fallback for real downbeats.

## Not yet specified

- Rehearsal protocol (run order, what to watch, how to tune gain/lead between runs).

## Out of scope

- RL-trained dance policy (needs sim training; incompatible with today's deadline) — future separate effort.
- Live beat tracking from microphone.
- Live Overrides triggered during a Performance.
- Robot's internal speaker (Go2 has no SDK audio API; WebRTC-only, unknown latency).
- Jetson onboard execution — Mac + WebRTC chosen for today ([Host topology](issues/07-host-topology.md)).
- Low-level joint control (requires disabling sport mode; fall risk near crowd).
