# Host topology and audio clock sync

Type: grilling
Status: resolved
Blocked by: 04
Map: [Go2 Dance Mode](../map.md)

## Question

WebRTC from the Mac, or sequencer on the onboard Jetson? Given ticket 04's latency numbers: where does the sequencer run, where does audio play, and how are audio start and command timeline kept on one clock?

## Answer

- **Sequencer host: the Mac** (Intel, `.venv`), WebRTC **LocalSTA** to the robot. Jetson ruled out of scope for today's demo.
- **Network**: the show runs on the **same Wi-Fi as today** (192.168.11.x; robot at 192.168.11.113). Mac, robot and Operator's phone all on it.
- **Audio**: Song Edit played by the player process through the **wired** speaker (jack, else USB), **never Bluetooth**.
- **Clock**: the **audio playback position is master**; the command timeline follows it. Compensation is **dynamic**: the audio callback continuously maps "sample at the DAC" ↔ Mac monotonic time (PortAudio `outputBufferDacTime` + output latency), so song position at any Mac instant = last DAC-anchored sample position + elapsed Mac time. Drift or audio hiccups are re-anchored every callback, not corrected by a fixed offset. A rehearsal-tunable constant (speaker/room) stays on top, plus the Euler `lead` (0.15 s).
- **One process**: WebRTC session + audio + Operator Remote web page (Flask, already installed) in a single Python process; user input / HTTP never blocks the asyncio loop that talks to the robot (morning heartbeat-late incident).
