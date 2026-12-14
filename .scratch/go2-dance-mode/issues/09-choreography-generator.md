# Choreography generator rules and Override format

Type: grilling
Status: resolved
Blocked by: 02, 08
Map: [Go2 Dance Mode](../map.md)

## Question

How does the generator turn Beat Map + Energy Curve into a Choreography: energy → Move selection, phrase (8/16 beat) boundaries, Transition shaping (sinuous, landing on beat), variety rules? What file format holds a Choreography and its Overrides?

## Answer

**Unit**: the generator works in **Phrases of 4 bars (16 beats)**. One Custom Move + energy level per Phrase; changes only at Phrase starts. Accents (Native Moves, Sit) always start on a bar's beat 1.

**Energy → level**: mean Energy Curve per Phrase, split into low / med / high by the **song's own terciles** (every song uses all three levels).

**Custom Move per level** (never the same Custom Move in two consecutive Phrases):
- low: circle (1 turn / 2 bars)
- med: circle4 ⇄ bounce (alternate)
- high: circlebounce ⇄ circle2 (alternate)
- med/high combinations still to be verified on the robot in the player rehearsal.

**Native Moves**
- Hello: bar 1 (opener). Heart: starts the last Phrase (closer).
- Native Moves may also be used as **fillers / bridges** at the start of a low or med Phrase; the Custom Move resumes on the bar after the Native Move ends. At most **one filler every 3 Phrases**, rotating.
- Drifting Native Moves (**Scrape**, and a bit **Content**, as observed) at most **once per song each**; Scrape only on med. Stretch (no drift observed) is the free filler.
- Sit + RiseSit on **breaks** (Phrase energy high → low): Sit on beat 1 of the calm Phrase, RiseSit one beat before the next Phrase.
- A Native Move's leftover time up to the next bar line is a neutral hold. Pose mode off during Native Moves, back on for Custom Moves.

**Determinism**: same Song Edit + same Overrides ⇒ same Choreography.

**Files**
- Generated: `choreo/<song>.json`, timeline like `[{"bar": 1, "move": "Hello"}, {"bar": 5, "move": "circle4", "energy": "med"}, …]`.
- Overrides (hand-written, applied on top): `choreo/<song>.overrides.toml` (`[[override]] bar = 33  move = "Scrape"`), plus a per-song `gain`. Read with stdlib `tomllib`.

## Comments

- 2026-12-11 (4th song, 150 BPM): **Fast songs (>130 BPM) dance at 75 % tempo**, not half: dance tempo = 0.75 × song BPM (150 → 112.5), so 3 dance beats = 4 song beats; bar starts stay aligned, Phrase = 16 song beats = 12 dance beats. Consequence to verify on the robot: beat-accent Moves (bounce) land on the song beat only once per bar (triplet feel).
- **Free Section** before the Beat Map's `lock_s` (rubato intro): no beat-locked Moves. For All I Want: start seated → RiseSit → Hello → circle *low* free-running (own slow tempo) → lock to the beat grid at `lock_s` (61.1 s), entering at the next bar start.
- 2026-12-14: Operator changed fast songs (>130 BPM) from 75 % to **50 % dance tempo** (All I Want: dance beat 0.8 s = 2 song beats). Bounce now lands on every other song beat.
