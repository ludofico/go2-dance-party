# Go2 WebRTC control from macOS — research report

**Date of research:** 2026-12-11
**Question:** Can a Unitree Go2 EDU be driven, untethered, from a macOS (Apple Silicon) laptop via WebRTC, using `go2_webrtc_connect` or its current successor, on the robot's latest firmware?

## Summary / recommendation

**GO**, with caveats. The project the ticket names, [`legion1581/go2_webrtc_connect`](https://github.com/legion1581/go2_webrtc_connect), was **renamed in place** to [`legion1581/unitree_webrtc_connect`](https://github.com/legion1581/unitree_webrtc_connect) (same repo ID, old URL 301-redirects) and broadened to cover Go2/As2/R1/G1/H2. It is **not archived and is currently under active development**: last push 2026-12-09, latest release `v2.4.1` published 2026-12-09, 0 open issues, 86+ commits, 437 stars/137 forks ([repo](https://github.com/legion1581/unitree_webrtc_connect), [releases](https://github.com/legion1581/unitree_webrtc_connect/releases)). No other fork or successor project is close to this level of activity — the clearest alternative, `phospho-app/go2_webrtc_connect`, was last pushed 2025-08-22 and has 12 stars, and the stale `go2_webrtc_connect` PyPI package (v0.2.1, last uploaded 2025-08-22) traces to that same abandoned fork ([PyPI](https://pypi.org/project/go2-webrtc-connect/)). **Install from `unitree_webrtc_connect` (PyPI package `unitree_webrtc_connect`), not from the old package name.**

The library's own README documents Go2 firmware **1.0.19–1.1.14** (static GCM key) and **1.1.15+** (marked "*(latest)*", per-device AES-128 key) as supported ([README firmware table](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md)). A closed issue from 2026-05-29 independently confirms a user running "固件为最新版1.1.15" (firmware, latest version, 1.1.15) against this library ([issue #59](https://github.com/legion1581/unitree_webrtc_connect/issues/59)) — so 1.1.15 still appears to be the most current Go2 firmware line as of this research, and the library supports it. **UNCERTAIN:** no primary source gives a Go2 firmware number later than 1.1.15; some secondary blog/SEO content claims a "V1.1.13" firmware from "Feb 2026" and a CVE, but those sites (robozaps.com, antonrobots.com, robopulse.net) show signs of being AI-generated SEO content and are **not used as sources here** — see Confidence section.

For a live event: **LocalSTA (robot and laptop on the same Wi‑Fi network) is the recommended mode** — no cloud dependency, lowest latency, and it is what most of the library's own examples default to. LocalAP (robot's own hotspot) is the safest fallback with zero dependency on venue Wi-Fi, but sacrifices other connectivity. Remote/cloud mode should be avoided for a live show — it depends on Unitree's account/cloud/TURN infrastructure, which this repo's own changelog shows is a source of outages (see §2, §6).

Open risk to flag loudly: Go2 **accepts only one WebRTC peer at a time** — the mobile app and this library cannot both drive the robot over WebRTC simultaneously, and the maintainer explicitly tells users experiencing connection failures to make sure "the Unitree app isn't connected to the robot at the same time" ([issue #59 comment](https://github.com/legion1581/unitree_webrtc_connect/issues/59)). Plan the show's control chain (laptop-only) accordingly.

---

## 1. Firmware compatibility

- The original repo `legion1581/go2_webrtc_connect` now 301-redirects (same GitHub repo ID `840533680`) to `legion1581/unitree_webrtc_connect` — i.e. it was renamed/expanded in place, not abandoned ([GitHub API confirms same `id`](https://api.github.com/repos/legion1581/unitree_webrtc_connect)).
- Repository status: **not archived, not disabled**, `pushed_at: 2026-12-09`, `open_issues_count: 0` ([repo metadata](https://github.com/legion1581/unitree_webrtc_connect)).
- Latest release **v2.4.1** (2026-12-09) release notes state: *"Tested on G1 1.5.6, As2, H2, R1 and Go2."* ([v2.4.1 release notes](https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.4.1)) — confirms current-master Go2 testing, though it does not give the exact Go2 firmware build number tested.
- README's firmware table (current master):

  | Robot | Firmware | Auth |
  |---|---|---|
  | Go2 | 1.0.19–1.0.25 | static GCM key (`data2=2`) |
  | Go2 | 1.1.1–1.1.14 | static GCM key (`data2=2`) |
  | Go2 | **1.1.15+ (latest)** | per-device AES-128 key (`data2=3`) |

  ([README](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md))

- **History of the encryption/handshake break, confirmed from closed issues (most-recent evidence first):**
  - [Issue #59](https://github.com/legion1581/unitree_webrtc_connect/issues/59) (opened 2026-05-29, closed 2026-11-26): user on Go2 Air, "固件为最新版1.1.15" (latest firmware, 1.1.15), connection stalls at ICE `checking`. Maintainer determined this was a **network** problem (Android-hotspot client isolation), not an auth/firmware regression — i.e. 1.1.15 auth itself worked once on a normal network.
  - [Issue #60](https://github.com/legion1581/unitree_webrtc_connect/issues/60) (opened/closed 2026-06-01): Go2 Air FW 1.1.15, AES key accepted, ICE completed, but DTLS/data channel never opened (`DataChannelTimeoutError`) on `unitree_webrtc_connect` v2.1.2. Resolved by the reporter doing a **fresh install** ("had an outdated/corrupt version... fresh install → connected"). Confirms 1.1.15 works with a clean v2.1.2+ install.
  - [Issue #42](https://github.com/legion1581/unitree_webrtc_connect/issues/42) "latest GO2 cannot connect" (opened 2025-11-13, closed 2025-12-02): Go2 updated to **firmware 1.1.11** stopped connecting on the then-current driver. Maintainer pushed a master-branch fix: *"I've updated the master branch to support firmware version 1.1.11."* This is a direct repeat of the "Unitree changes the handshake, driver needs a patch" pattern the ticket asked about, dated **one year before today**.
  - [v2.1.2 release](https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.1.2) (2026-05-17): *"Document Go2 firmware 1.1.15+ support for the data2=3 per-device AES-128 key handshake (previously called out only for G1 ≥ 1.5.1)"* — i.e. the AES-128/`data2=3` break that is well-documented for G1 1.5.1 was **back-ported/clarified for Go2 1.1.15** in this release.
  - The G1 1.5.1 break (not Go2, but the same mechanism, and useful as the "recurrence" precedent the ticket asks about) is documented in [issue #53](https://github.com/legion1581/unitree_webrtc_connect/issues/53) ("New g1 firmware v1.5.1 returns data2=3 from /con_notify — unknown encryption, connection fails", opened 2026-04-11) and a third-party write-up at [robotomy.ai](https://robotomy.ai/docs/log/webrtc-gestures/webrtc-1.5.1-break-1.5.2-fix) describing "any client that doesn't derive and present this key gets rejected at the handshake stage."
- **Net assessment:** the driver has a track record of being patched within days-to-weeks of Unitree firmware changes (1.1.11 break fixed within ~3 weeks; the 1.1.15/`data2=3` AES mechanism is fully implemented and documented). As of the most recent evidence (closed issues from Nov 2026, releases through Dec 2026), **Go2 1.1.15 is supported** by current master. **UNCERTAIN:** whether Unitree has shipped a Go2 firmware beyond 1.1.15 as of today (2026-12-11) — no primary source in this research names one, and the only sources claiming otherwise are low-trust SEO content (see Confidence section).

## 2. Connection modes

All three modes are implemented in `UnitreeWebRTCConnection` (class `WebRTCConnectionMethod`) ([README "Connection Methods"](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md)):

- **LocalAP** — robot acts as its own Wi-Fi access point; laptop joins that network directly.
  ```python
  UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalAP)
  # firmware ≥1.1.15 additionally needs:
  UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalAP, aes_128_key="<32-hex-chars>")
  ```
  No credentials beyond the AES key (firmware-dependent) are needed; no serial number or IP required since there's only one robot on that network.

- **LocalSTA** (called `STA-L` in the README) — robot and laptop share a normal Wi-Fi network (e.g. venue router). Configure by **IP** or by **serial number** (serial-number lookup uses UDP multicast discovery):
  ```python
  UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, ip="192.168.8.181")
  UnitreeWebRTCConnection(WebRTCConnectionMethod.LocalSTA, serialNumber="B42D2000XXXXXXXX")
  # firmware ≥1.1.15 additionally needs aes_128_key=
  ```

- **Remote** (called `STA-T` in the README) — cross-network control via Unitree's cloud/TURN relay. Requires a **Unitree account username+password** (or pre-fetched access token) plus the robot's **serial number**, and a `region` ("global" or "cn"):
  ```python
  UnitreeWebRTCConnection(WebRTCConnectionMethod.Remote, serialNumber="B42D2000XXXXXXXX",
                          username="email@gmail.com", password="pass")
  ```

**AES-128 key acquisition** (needed for AP/LocalSTA on Go2 ≥1.1.15): fetch once via the bundled CLI, `unitree-fetch-aes-key --email ... --password ... --device-type Go2`, or programmatically via `fetch_aes_key()` / the `UnitreeCloud` class. The key is per-device, stable across re-pairings, and is fetched **through Unitree's cloud** even when the live connection itself will be local — i.e. you need internet + Unitree account access **once**, in advance, to obtain the key, even if you intend to run LocalSTA/LocalAP at the event itself ([README "AES-128 Key"](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md)).

**Assessment for a live event:**
- **LocalSTA is best** if the venue has a reliable, isolated Wi-Fi network you control (e.g. a dedicated router/AP you bring) — lowest latency, no cloud dependency at show time, and it's the mode every example in the repo defaults to.
- **LocalAP is the safest fallback** when you can't guarantee venue network quality — zero dependency on anything except the robot's own radio — but it means the laptop's Wi-Fi is consumed entirely by the robot link (no simultaneous internet on that interface unless the laptop has a second NIC, e.g. USB-Ethernet or a phone hotspot on a different adapter).
- **Remote/cloud mode is explicitly the wrong choice for a live show.** It depends on Unitree's cloud, which this repo's changelog shows breaking independently of the robot: a WAF change blocked logins/AES-key fetches entirely for a period in Sept–Nov 2026 ([issue #65](https://github.com/legion1581/unitree_webrtc_connect/issues/65), [issue #69](https://github.com/legion1581/unitree_webrtc_connect/issues/69), [v2.3.0 release notes](https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.3.0): *"The Unitree global cloud now sits behind a Tencent EdgeOne WAF that rejected the old TLS fingerprint"*). That outage affected the AES-key-fetch path too, but the pattern — Unitree-side cloud infrastructure changes breaking this library with no warning — is exactly the single point of failure a live event should not depend on at show time. Fetch the AES key and test connectivity well before the event; run LocalSTA/LocalAP on the day.

## 3. Sport/motion command API

Source: [`unitree_webrtc_connect/constants.py`](https://github.com/legion1581/unitree_webrtc_connect/blob/master/unitree_webrtc_connect/constants.py), dict `SPORT_CMD` (normal/"motion_switcher" mode, topic `rt/api/sport/request`):

```python
SPORT_CMD = {
    "Damp": 1001, "BalanceStand": 1002, "StopMove": 1003, "StandUp": 1004,
    "StandDown": 1005, "RecoveryStand": 1006, "Euler": 1007, "Move": 1008,
    "Sit": 1009, "RiseSit": 1010, "SwitchGait": 1011, "Trigger": 1012,
    "BodyHeight": 1013, "FootRaiseHeight": 1014, "SpeedLevel": 1015,
    "Hello": 1016, "Stretch": 1017, "TrajectoryFollow": 1018,
    "ContinuousGait": 1019, "Content": 1020, "Wallow": 1021,
    "Dance1": 1022, "Dance2": 1023, "GetBodyHeight": 1024,
    "GetFootRaiseHeight": 1025, "GetSpeedLevel": 1026, "SwitchJoystick": 1027,
    "Pose": 1028, "Scrape": 1029, "FrontFlip": 1030, "FrontJump": 1031,
    "FrontPounce": 1032, "WiggleHips": 1033, "GetState": 1034,
    "EconomicGait": 1035, "FingerHeart": 1036, "StandOut": 1039,
    "LeftFlip": 1042, "RightFlip": 1043, "BackFlip": 1044, "LeadFollow": 1045,
    "FreeWalk": 1045, "Standup": 1050, "CrossWalk": 1051,
    "Handstand": 1301, "CrossStep": 1302, "OnesidedStep": 1303,
    "Bound": 1304, "MoonWalk": 1305,
}
```

Note: the ticket asked specifically about "Heart" — the normal-mode dict names this command **`FingerHeart` = 1036** (there is no separate key literally named `Heart` in `SPORT_CMD`). The alternate **MCF** command set (`SPORT_CMD_MCF`, introduced in firmware ≥1.1.7, same topic, different api_id numbering for some commands — "robot must already be in MCF mode, no `motion_switcher` handshake required") does use the literal key `"Heart": 1036`, alongside `Dance1: 1022`, `Dance2: 1023`, `Pose: 1028`, `Scrape: 1029`, `Hello: 1016`, `Stretch: 1017`, `Move: 1008`, `StopMove: 1003`, `Damp: 1001`, `BalanceStand: 1002`, `StandUp: 1004`. `Euler` (1007) is **not** present in `SPORT_CMD_MCF` — it appears only in the normal-mode `SPORT_CMD`.

All requested commands' IDs, confirmed:

| Command | Normal (`SPORT_CMD`) | MCF (`SPORT_CMD_MCF`) |
|---|---|---|
| Dance1 | 1022 | 1022 |
| Dance2 | 1023 | 1023 |
| Hello | 1016 | 1016 |
| Stretch | 1017 | 1017 |
| Heart (`FingerHeart`) | 1036 | 1036 (named `Heart`) |
| Scrape | 1029 | 1029 |
| Pose | 1028 | 1028 |
| Euler | 1007 | — (not in MCF set) |
| Move | 1008 | 1008 |
| StopMove | 1003 | 1003 |
| Damp | 1001 | 1001 |
| BalanceStand | 1002 | 1002 |
| StandUp | 1004 | 1004 |

Usage example (normal mode), from [`examples/go2/data_channel/sportmode/sportmode.py`](https://github.com/legion1581/unitree_webrtc_connect/blob/master/examples/go2/data_channel/sportmode/sportmode.py):
```python
await conn.datachannel.pub_sub.publish_request_new(
    RTC_TOPIC["SPORT_MOD"],
    {"api_id": SPORT_CMD["Move"], "parameter": {"x": 0.5, "y": 0, "z": 0}}
)
```

**Continuous streaming / command rate — what is and isn't documented:**
- There is **no example in the repo that calls `SPORT_CMD["Move"]` or `SPORT_CMD["Euler"]` repeatedly in a loop**, and no documented safe/maximum Hz for streaming either command on Go2.
- The closest documented continuous-control pattern is in [`examples/go2/data_channel/obstacles_avoid/obstacles_avoid.py`](https://github.com/legion1581/unitree_webrtc_connect/blob/master/examples/go2/data_channel/obstacles_avoid/obstacles_avoid.py), which drives the robot via the **simulated joystick topic** `rt/wirelesscontroller` (not the `SPORT_CMD` API), publishing continuously at a hardcoded `MOVE_INTERVAL = 0.02` seconds, i.e. **50 Hz**, in bursts of `MOVE_DURATION = 0.5` s per keypress. This is a WASD teleop pattern, not Dance/Euler API streaming, but it is the only concrete "safe continuous rate" number this driver's own code commits to for any live motion stream.
- A rate guideline exists for the unrelated **As2** platform in a `constants.py` comment: *"`Move` lasts about one second per call, so resend it at ~10 Hz to keep walking"* — this is **As2-specific, not Go2**, and should not be assumed to transfer. **UNCERTAIN / flag:** no Go2-specific max-safe-rate number exists anywhere in this repo's issues, README, or code comments. Do not assume a number — test empirically with margin (e.g. start well under 50 Hz and watch for dropped/ignored commands or a safety stop) before relying on continuous Move/Euler streaming in the live show.

## 4. Latency / jitter

**No numeric latency or jitter figures for the WebRTC data channel were found anywhere** in the repo's README, releases, or issues/PRs (searched issues for "latency" → 1 unrelated hit, "jitter" → 0 hits). The only timing-related, quasi-latency numbers documented are operational, not performance figures:
- The heartbeat/connection-loss watchdog: robot answers a heartbeat every **2 s**; the library declares the connection dead after **~7 s** without an answer ([README "Connection Loss Detection"](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md), [v2.4.1 release notes](https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.4.1)). This bounds *failure-detection* time, not command-to-motion latency.
- The obstacle-avoidance WASD example streams joystick state at 50 Hz (20 ms interval) — this is a chosen send rate, not a measured round-trip latency.

**Per the task's instruction, no number is estimated or fabricated here.** Anyone needing a latency/jitter figure for the live show must measure it directly (e.g. timestamp a `Move`/`Euler` publish and the corresponding `rt/lf/sportmodestate` echo) well before the event.

## 5. macOS install (Apple Silicon)

The repository's README **only documents a Debian/Ubuntu install path** (`apt install python3-pip portaudio19-dev`) — there is **no macOS- or Apple-Silicon-specific installation section in the README**, and a targeted issue search for "macos", "Darwin", "Apple Silicon", "arm64", "pyaudio", "portaudio" (beyond one unrelated hit) returned nothing — i.e. **no macOS-specific bug reports exist in the tracker**, which is itself a data point (either nobody has tried it, or it has not been a pain point worth filing).

Derived from the package's own dependency metadata (`pyproject.toml`, `requires-python = ">=3.8"`) ([pyproject.toml](https://github.com/legion1581/unitree_webrtc_connect/blob/master/pyproject.toml)):
```
dependencies = [
  "aiortc>=1.9.0", "pycryptodome", "requests", "curl_cffi", "wasmtime",
  "flask-socketio", "lz4", "numpy", "packaging", "sounddevice", "pyaudio",
  "pydub", "opencv-python",
]
```
Checked against PyPI for Apple Silicon wheel availability (2026-12-11):
- `aiortc` 1.17.2 now ships as a pure-Python (`py3-none-any`) wheel; its native-code dependencies are `av` (PyAV, bundles the ffmpeg/libavcodec libraries statically) and `pylibsrtp`. Both publish prebuilt **`macosx_*_arm64`** wheels (`av-19.0.2-cp312-abi3-macosx_14_0_arm64.whl`, `pylibsrtp-1.1.0-cp311-abi3-macosx_11_0_arm64.whl`) ([av on PyPI](https://pypi.org/project/av/), [pylibsrtp on PyPI](https://pypi.org/project/pylibsrtp/)). In practice this means **`pip install aiortc` should not require a Homebrew ffmpeg/libvpx/libopus build on current Apple Silicon Python (3.9–3.14 per the published wheel tags)** — the old guidance (common for aiortc a few years ago) to `brew install ffmpeg opus libvpx` before building aiortc from source should no longer be necessary with current wheels, though it remains a reasonable fallback if a wheel install fails for a given Python version.
- `pyaudio` is the one dependency that reliably needs a native library on macOS: it links against **PortAudio**, which is not on macOS by default. Standard fix: `brew install portaudio` before `pip install unitree_webrtc_connect` (or `pip install pyaudio` separately after that). This is a well-known, general PyAudio-on-macOS issue, not one specific to this repo, and this project's own tracker records the analogous pain on Linux — a contributor had to build a **Nix dev environment** specifically because "ffmpeg and portaudio package version mismatch and a very specific version of aiortc==1.9.0" caused install failures on Debian ([issue #23](https://github.com/legion1581/unitree_webrtc_connect/issues/23)). That exact pin (`aiortc==1.9.0`) is historical; current `pyproject.toml` only requires `aiortc>=1.9.0`, and the package's own `__init__.py` monkeypatch (needed to make the Go2's SCTP/DTLS fingerprint format work with aiortc — see below) explicitly branches on `aiortc.__version__` to support `1.10.0` and separately `>=1.11.0`, so current aiortc releases (1.17.x) should be handled.
- The package applies two **monkeypatches at import time** ([`unitree_webrtc_connect/__init__.py`](https://github.com/legion1581/unitree_webrtc_connect/blob/master/unitree_webrtc_connect/__init__.py)): one fixes `aioice.Connection`'s ICE username/password generation, the other strips extra SHA fingerprint algorithms from `aiortc.rtcdtlstransport.X509_DIGEST_ALGORITHMS` because "extra SHA algorithms introduced in aiortc 1.10.0 causes [the] Go2 to use [a] new SCTP format... not supported by aiortc." This is platform-agnostic Python patching (no macOS-specific risk), but it does mean the library is sensitive to exactly which aiortc version is installed — worth pinning/testing the aiortc version actually used, rather than trusting `>=1.9.0` blindly.
- **Install command:** use the current package name — `pip install unitree_webrtc_connect` (PyPI, v2.4.1 as of 2026-12-09) — **not** `pip install go2_webrtc_connect` (PyPI `go2-webrtc-connect`, stuck at v0.2.1 since 2025-08-22, traceable to the now-inactive `phospho-app` fork). Using the old package name would install a year-stale, pre-AES-128-key version that will not work against current Go2 firmware.

**UNCERTAIN:** because no one has filed a macOS-specific issue, there is no confirmed first-hand report of a successful (or failed) install on Apple Silicon macOS in this repo's tracker. The assessment above is derived from the dependency chain's published wheel availability, not a repo-confirmed macOS install log.

## 6. Coexistence with the mobile app / handheld remote

- The README states plainly: *"Go2, R1 and G1 accept **one WebRTC client at a time** and answer a second offer with `reject` (`RobotBusyError`)."* ([README "Features"](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md)) — Go2 is explicitly in the single-peer group (As2 and H2 are the exception and accept multiple WebRTC clients, "and nothing coordinates their commands").
- This is corroborated by direct maintainer guidance in a closed issue: when a user's Go2 WebRTC connection stalled, the maintainer's troubleshooting checklist included *"making sure the Unitree app isn't connected to the robot at the same time"* ([issue #59](https://github.com/legion1581/unitree_webrtc_connect/issues/59)) — i.e. the mobile app holding a WebRTC session is a known, named cause of connection problems for this driver on Go2.
- The library exposes a typed `RobotBusyError` exception specifically for "robot rejected — another WebRTC client is connected" ([README error list](https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md)), so a program using this library can detect (not avoid) the conflict.
- **Not addressed anywhere in the repo:** interaction with the **physical handheld remote controller** specifically. The remote controller on Go2 operates over its own radio/joystick protocol rather than a second WebRTC session, and the repo's own `rt/wirelesscontroller` topic (used by the obstacle-avoidance example) is the same channel the physical remote's joystick input rides on — suggesting the handheld remote and a WebRTC client both ultimately feed the same low-level joystick/motion arbitration on the robot, but **this is inference, not something the README or issues state directly.** **UNCERTAIN — flag:** no primary source confirms or denies whether the physical remote can be *simultaneously* active with a WebRTC session the way it can with the app question answered. For the live event, the safe assumption is: **only one control source (the laptop's WebRTC session) should be active at a time** — have the mobile app fully disconnected and the physical remote not transmitting during the show.

---

## Sources

- https://github.com/legion1581/unitree_webrtc_connect (README, main driver repo — formerly `go2_webrtc_connect`)
- https://github.com/legion1581/go2_webrtc_connect (redirects to the above; confirmed via GitHub API, same repo id `840533680`)
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/README.md
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/pyproject.toml
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/unitree_webrtc_connect/constants.py
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/unitree_webrtc_connect/__init__.py
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/examples/go2/data_channel/sportmode/sportmode.py
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/examples/go2/data_channel/sportmode_mcf/sportmode_mcf.py
- https://github.com/legion1581/unitree_webrtc_connect/blob/master/examples/go2/data_channel/obstacles_avoid/obstacles_avoid.py
- https://github.com/legion1581/unitree_webrtc_connect/releases (all releases, v2.0.3 through v2.4.1)
- https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.4.1
- https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.3.0
- https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.2.0
- https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.1.2
- https://github.com/legion1581/unitree_webrtc_connect/releases/tag/v2.1.1
- https://github.com/legion1581/unitree_webrtc_connect/issues/42 ("latest GO2 cannot connect" — Go2 1.1.11 break and fix)
- https://github.com/legion1581/unitree_webrtc_connect/issues/59 (Go2 Air FW 1.1.15 LAN connect issue; app-coexistence guidance)
- https://github.com/legion1581/unitree_webrtc_connect/issues/60 (Go2 Air FW 1.1.15 DataChannelTimeoutError, resolved by fresh install)
- https://github.com/legion1581/unitree_webrtc_connect/issues/53 (G1 firmware 1.5.1 `data2=3` break — precedent for recurring handshake changes)
- https://github.com/legion1581/unitree_webrtc_connect/issues/65 and /issues/69 (Unitree cloud WAF blocking logins/AES-key fetch, 2026)
- https://github.com/legion1581/unitree_webrtc_connect/issues/23 (Nix env workaround for ffmpeg/portaudio/aiortc version conflicts on Linux)
- https://api.github.com/repos/legion1581/unitree_webrtc_connect (repo metadata: archived/disabled/pushed_at/open_issues_count)
- https://pypi.org/project/unitree_webrtc_connect/ (current, active package)
- https://pypi.org/pypi/go2_webrtc_connect/json (stale package, v0.2.1 since 2025-08-22)
- https://pypi.org/project/aiortc/ and https://pypi.org/pypi/aiortc/1.17.2/json (current aiortc version/deps)
- https://pypi.org/project/av/ (PyAV wheel availability for macOS arm64)
- https://pypi.org/project/pylibsrtp/ (pylibsrtp wheel availability for macOS arm64)
- https://github.com/phospho-app/go2_webrtc_connect (inactive fork, last pushed 2025-08-22, 12 stars)
- https://github.com/JackWPP/unitree_webrtc_connect (minor personal fork, 0 stars)
- https://github.com/legion1581/unitree_firmware_tools (lists supported Go2 firmware versions up to 1.1.15)
- https://robotomy.ai/docs/log/webrtc-gestures/webrtc-1.5.1-break-1.5.2-fix (third-party write-up of the G1 1.5.1 WebRTC break, used only as corroborating context for the "recurring handshake break" pattern, not as a Go2-specific source)
- https://support.unitree.com/home/en/developer (official Unitree developer portal — checked, but returned no usable firmware-version or WebRTC-specific detail via automated fetch)

## Confidence / open questions

- **High confidence:** which repo is the current, maintained project; that it is not archived; the exact Go2 `SPORT_CMD` and `SPORT_CMD_MCF` numeric IDs (read directly from source); the three connection modes and their configuration; the single-WebRTC-peer limitation on Go2; the absence of any published latency/jitter numbers; the absence of a macOS-specific install section or issue reports.
- **Medium confidence:** that Go2 firmware 1.1.15 is still the actual latest shipped firmware as of 2026-12-11. All primary sources checked (this repo's README, firmware-tools repo, and a May-2026 user issue) stop at 1.1.15 and call it "latest," but none of them is Unitree's own official changelog, and Unitree could have shipped something newer without this third-party library's maintainer documenting it yet (the library's track record shows a multi-week lag between a Unitree firmware change and the matching driver fix/doc update — see the 1.1.11 and 1.1.15 episodes). **Recommend verifying the exact firmware version on the specific physical robot via the Unitree mobile app before the event**, and testing the WebRTC connection against that exact build ahead of time.
- **Low confidence / explicitly discarded:** search results surfaced several blog-style pages (robozaps.com, antonrobots.com, robopulse.net) claiming a specific "Go2 firmware V1.1.13, released Feb 24, 2026" tied to a "CVE-2026-27510." These sites show hallmarks of AI-generated SEO content (generic "2026 review" framing, no verifiable sourcing, and the claimed version number is *lower* than 1.1.15, which other sources already called "latest" months earlier) — they are not cited above and should not be treated as fact.
- **Unresolved / genuinely undocumented:**
  - No source anywhere states a maximum safe command rate (Hz) for streaming `SPORT_CMD["Move"]` or `SPORT_CMD["Euler"]` on Go2 specifically. The only concrete number (50 Hz) is for the unrelated joystick topic in the obstacle-avoidance example.
  - No source gives a command-to-motion latency or jitter figure in any connection mode.
  - Whether the Go2's physical handheld remote controller can run concurrently with a WebRTC session is not documented anywhere; only the mobile-app conflict is confirmed.
  - No first-hand confirmation of a successful install on macOS/Apple Silicon exists in the repo's own issue tracker; the macOS assessment here is inferred from the dependency chain's PyPI wheel metadata, not a verified install log.
