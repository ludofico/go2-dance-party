# Go2 Dance Party

Make a Unitree Go2 EDU dance in time to a fixed set of songs, performed in front of a crowd.

## Language

**Preset Song**:
A song chosen and analysed ahead of time; only Preset Songs can be performed.
_Avoid_: track, live music

**Song Edit**:
The version of a Preset Song actually performed: the original start and end kept, some middle sections cut out.
_Avoid_: remix, trimmed song

**Beat Map**:
The beats (and their timing) of a Preset Song's Song Edit, computed offline before any performance.
_Avoid_: tempo track, live beat tracking

**Energy Curve**:
How intense a Preset Song is over time, computed offline alongside its Beat Map.

**Choreography**:
The timed sequence of Moves and Transitions for one Preset Song, generated automatically from its Beat Map and Energy Curve.

**Override**:
A manual edit to a generated Choreography that replaces what the generator chose at a given point.

**Move**:
A single dance gesture the robot performs, landing on the beat.

**Native Move**:
A Move built into the robot's firmware, with a fixed duration the Choreography must fit around.

**Custom Move**:
A Move we define ourselves as smooth body-orientation curves, with a length measured in bars.

**Free Section**:
The opening part of a Song Edit with no steady beat (e.g. a rubato intro); Moves there are not locked to the beat.

**Phrase**:
A block of 4 bars of a Song Edit; the generator picks one Custom Move and one energy level per Phrase.

**Transition**:
The smooth, beat-timed motion that links one Move to the next.
_Avoid_: blend, gap

**Operator**:
The technical person who starts, supervises, and stops a Performance.

**Operator Remote**:
The web page on the Operator's phone used to pick a Preset Song, start, stop, and emergency-stop a Performance.
_Avoid_: app, controller

**Dance Policy**:
The deterministic rule that turns a Choreography and the current song time into robot commands; nothing is learned.
_Avoid_: RL policy, trained policy

**Performance**:
One run of a Choreography on the robot with its Preset Song playing.

## Relationships

- A **Preset Song** has exactly one **Beat Map** and one **Energy Curve**
- A **Choreography** belongs to one **Preset Song** and may carry zero or more **Overrides**
- A **Choreography** is a sequence of **Moves** joined by **Transitions**
- A **Move** is either a **Native Move** or a **Custom Move**
- An **Operator** runs a **Performance** of one **Choreography**
