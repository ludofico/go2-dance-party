# Go2 WebRTC control from macOS

Type: research
Status: resolved
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

Can we drive the Go2 EDU untethered from this Mac via WebRTC (legion1581/go2_webrtc_connect or successor) on the **latest firmware**? Which sport commands are exposed (Dance1/2, Hello, Stretch, Heart, Scrape, Pose, Euler, Move, StopMove, Damp…), at what max rate can Euler be streamed, and what latency/jitter is reported? Install steps on macOS, and does it still work after Unitree's WebRTC encryption changes?

## Answer

**GO, with caveats.** Findings: branch `research/webrtc-control-macos`, file `research/webrtc-control-macos.md` (commit a3a1e2d).

- Library renamed in place: `legion1581/unitree_webrtc_connect` (PyPI `unitree_webrtc_connect`, v2.4.1, pushed 2026-12-09). Old `go2_webrtc_connect` PyPI package is stale.
- Supports firmware **1.1.15+** (per-device AES-128 handshake). History: firmware 1.1.11 broke it, patched in ~3 weeks.
- Modes: LocalAP, LocalSTA, Remote. **Use LocalSTA** (same Wi-Fi) at the event; avoid Remote (cloud outages).
- Sport API ids confirmed: Damp 1001, BalanceStand 1002, StopMove 1003, StandUp 1004, Euler 1007, Move 1008, Hello 1016, Stretch 1017, Pose 1028, Scrape 1029, Heart 1036, Dance1 1022, Dance2 1023.
- No documented max Euler/Move streaming rate, no latency/jitter numbers → must be measured (Mac hello-world ticket).
- macOS: no known blockers; `brew install portaudio` if pyaudio is used.
- **Only one WebRTC peer**: Unitree phone app and our host cannot be connected together.
- **Unknown**: whether the handheld remote still works while WebRTC is connected → safety-critical, test in Mac hello-world.
