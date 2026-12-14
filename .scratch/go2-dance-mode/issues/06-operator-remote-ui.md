# Operator Remote phone web page

Type: prototype
Status: resolved
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

How should the phone web page served by the host look and behave: Preset Song picker, start, stop, big E-stop, status (connected / playing / time)? Rough prototype to react to.

## Comments

- 2026-12-11: Prototype ready: [`tools/remote_prototype/index.html`](../../../tools/remote_prototype/index.html), 3 variants via `?variant=A|B|C` (A Setlist, B Split screen, C Safety console). Robot/audio stubbed in memory; tap the link pill to simulate comms loss. Run `python3 -m http.server 8000 --bind 0.0.0.0 -d tools/remote_prototype` → phone `http://<mac-ip>:8000/?variant=A`. Waiting for Operator verdict.

## Answer

Operator verdict (2026-12-11): **all three variants are fine** — kept switchable via `?variant=A|B|C`. Wired to the real player as [`tools/player_remote.html`](../../../tools/player_remote.html) with the missing commands added: RIPRENDI (resume after link loss), Rialza (StandUp), sync offset −20/+20 ms, EMERGENZA (StopMove + StandDown; no Damp from the phone). The throwaway prototype stays at `tools/remote_prototype/`.
