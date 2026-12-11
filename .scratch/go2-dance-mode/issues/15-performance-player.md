# Build the Performance player

Type: task
Status: claimed
Blocked by: 09, 10, 11, 14
Map: [Go2 Dance Mode](../map.md)

## Question

Build the single-process player on the Mac per Host topology: load a Choreography, play its Song Edit on the wired speaker with the audio clock as master (dynamic DAC↔Mac anchoring), stream Custom Moves (Pose mode, 20 Hz, lead, caps, rate limit) and trigger Native Moves on time, expose the Operator Remote, and enforce the Safety envelope. Done when all 3 Performances run end to end on the robot without intervention.

## Comments

- 2026-12-11: Built: [`tools/choreo.py`](../../../tools/choreo.py) (generator, deterministic, invariant check), [`tools/player.py`](../../../tools/player.py) (single process: WebRTC + audio master clock + Flask remote + safety), [`tools/player_remote.html`](../../../tools/player_remote.html) (variants A/B/C from the Operator Remote prototype, wired; added RIPRENDI, Rialza, sync ±20 ms, EMERGENZA = StandDown), [`tools/test_player.py`](../../../tools/test_player.py) (full dry Performances: all 4 songs pass safety invariants), [`PLAYER.md`](../../../PLAYER.md) (checklist + run). Dry-run via HTTP API OK. **Next: run on the robot.**
