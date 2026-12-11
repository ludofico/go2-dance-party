# Unitree Go2 API overview (charting research, 2026-12-11)

Sources were mostly search snippets and community repos; support.unitree.com is JS-rendered. Verify on the robot.

- **SportClient** (unitree_sdk2 `sport_client.hpp`): Damp, BalanceStand, StopMove, StandUp, StandDown, RecoveryStand, Euler, Move, Sit, RiseSit, SpeedLevel, Hello, Stretch, Content, Heart, Pose, Scrape, FrontFlip, FrontJump, FrontPounce, Dance1, Dance2, LeftFlip, BackFlip, HandStand, FreeWalk, FreeBound, FreeJump, FreeAvoid, ClassicWalk, WalkUpright, CrossStep, StaticWalk, TrotRun, EconomicGait. Calls are non-blocking.
- **Ranges** (unverified): Euler roll/pitch ±0.75 rad, yaw ±0.6 rad; BodyHeight offset [-0.18, 0.03] m; Move vx [-2.5, 3.8], vy ±1.0 m/s, vyaw ±4 rad/s. Move decays if not refreshed (~250 ms–1 s); commonly streamed ~20 Hz.
- **Firmware ≥1.1.7** (community table, zerobot PR #51): removed SwitchGait, BodyHeight, FootRaiseHeight, TrajectoryFollow, Wallow, WiggleHips, StandOut, RightFlip, CrossWalk, OnesidedStep, Bound, MoonWalk (error 3203); added Scrape.
- **State**: `rt/sportmodestate` 500 Hz, `rt/lf/sportmodestate` 20 Hz.
- **Low-level**: requires `MotionSwitcherClient.ReleaseMode()`; 500 Hz `rt/lowcmd`. Out of scope.
- **Audio**: no Go2 SDK audio client; robot speaker only via WebRTC (go2_webrtc_connect), latency unknown.
- **Network**: Jetson at 192.168.123.18 (user `unitree`), laptop static 192.168.123.100. WebRTC route: github.com/legion1581/go2_webrtc_connect.
- **Safety**: Damp/StopMove soft stops; handheld remote L2(long)+B → damping. Stop on comms loss not guaranteed.
