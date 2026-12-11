# Safety envelope

Type: grilling
Status: open
Blocked by: 07
Map: [Go2 Dance Mode](../map.md)

## Question

Given the chosen topology: how does the phone E-stop reach the robot, what heartbeat/timeout triggers StopMove or Damp on comms loss, what footprint and speed limits are enforced in software, and what is the pre-show checklist? The Operator's hardware remote is the Go2 Companion remote, whose only stop is P double-press cycling Down → Damped → Stand up: is that an acceptable hardware stop near a crowd, or is a full handheld remote / other kill path required?

## Comments

- 2026-12-11: Companion remote P double-press works while WebRTC is connected (robot went Down from standing).
- 2026-12-11: Custom Move speed limit needed: Euler peak angular rate ~4.7 rad/s (circle2 high @126) caused a rear-right leg balance loss; ~2 rad/s stable. Prototype now clamps every axis to ≤2.5 rad/s — the show player must enforce an equivalent limit.
