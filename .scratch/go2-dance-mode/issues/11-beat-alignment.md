# Beat alignment calibration

Type: grilling
Status: open
Blocked by: 07, 08
Map: [Go2 Dance Mode](../map.md)

## Question

How far ahead of each beat must commands be sent so Moves visibly land on the beat? Euler reacts in ~0.13–0.18 s over WebRTC; native Moves have fixed lengths (Hello 4.7 s … Dance2 37.1 s) but their accents inside the Move are unknown. Decide the lead-time model (one global offset vs per-Move offsets), how native Moves of non-beat-multiple length fit the bar grid (time-stretch impossible → pad with Euler/hold?), and how the Operator calibrates it by eye at rehearsal.
