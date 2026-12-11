# Beat alignment calibration

Type: grilling
Status: resolved
Blocked by: 07, 08
Map: [Go2 Dance Mode](../map.md)

## Question

How far ahead of each beat must commands be sent so Moves visibly land on the beat? Euler reacts in ~0.13–0.18 s over WebRTC; native Moves have fixed lengths (Hello 4.7 s … Dance2 37.1 s) but their accents inside the Move are unknown. Decide the lead-time model (one global offset vs per-Move offsets), how native Moves of non-beat-multiple length fit the bar grid (time-stretch impossible → pad with Euler/hold?), and how the Operator calibrates it by eye at rehearsal.

## Answer

- **Two leads**: Custom Moves computed for `now + lead_euler` with **lead_euler = 0.15 s** (validated with the metronome); Native Moves sent exactly on beat 1 of their bar, **lead_native = 0 s** (internal accents unknown, not chased). Both configurable.
- **One global sync offset** (ms) on top, absorbing speaker latency, the ~27 ms late beat detection and room acoustics. Tuned **live from the phone during rehearsal** (−20 / +20 ms buttons) by watching bounce land on the kick; saved and reused for the show.
- **Native Moves must fit inside their Phrase** (4 bars); leftover time = neutral hold to the next bar. At 150 BPM a Phrase is 6.4 s ⇒ no Scrape (6.8 s) in All I Want.
- **75 % songs**: Custom Moves run on the dance tempo (0.75 × BPM) but Phrase starts and Native Moves stay locked to the song's real bar starts.
