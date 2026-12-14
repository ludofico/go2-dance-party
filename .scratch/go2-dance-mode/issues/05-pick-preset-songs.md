# Pick the 3 Preset Songs

Type: grilling
Status: resolved
Blocked by: —
Map: [Go2 Dance Mode](../map.md)

## Question

Which 3 songs? Criteria: BPM range the robot can follow (probe ~90–130), strong steady beat, length ≤ 3–4 min, energy contrast, licensing for public performance at the event. Where do the audio files live?

## Answer

Corporate party; event covers public-performance rights → commercial hits.

| Order | Tier | Song | Expected BPM (verify with analysis) | File |
|---|---|---|---|---|
| 1 | Groove | Stayin' Alive — Bee Gees | ~104 | `assets/songs/stayin-alive.*` |
| 2 | Pop | Get Lucky — Daft Punk ft. Pharrell | ~116 | `assets/songs/get-lucky.*` |
| 3 | EDM | Levels — Avicii | ~126 | `assets/songs/levels.*` |

- Each is performed as a **Song Edit**: original start and end kept, middle sections cut by hand in Audacity by the Operator (target ~2:00–2:30; cut on bar/phrase starts so the 4/4 grid stays continuous). Beat Map is computed on the Song Edit.
- Operator exports the audio (≥192 kbps mp3 or wav) into `assets/songs/` (gitignored: copyrighted).
- Show = 3 separate Performances, each started by the Operator, in order groove → pop → EDM, with a pause between for robot/battery checks.

## Comments

- 2026-12-11: **4th Preset Song added**: *All I Want for Christmas Is You* — Mariah Carey (`assets/songs/all-i-want.mp3`, 150 BPM, rubato intro ~61 s). Show order no longer matters (separate Performances). Current file is a 128 kbps YouTube rip; Operator will try to get a better one.
- 2026-12-14: **Show reduced to one song: All I Want for Christmas Is You** (Operator). Other beat maps kept, out of the player's list.
