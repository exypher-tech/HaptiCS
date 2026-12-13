# HaptiCS

Use an Android 8+ phone as a wireless rumble motor for CS2 on Windows.

- [Setup and troubleshooting](USER_GUIDE.md)
- [Client (Phone) — Android build guide](Client%20%28Phone%29/BUILD_GUIDE.md)
- [Server (PC) — Python source and launcher](Server%20%28PC%29/)

Install Python 3.11+ and run **Server (PC) / Launch.cmd**. The launcher handles setup automatically on first use. Start the desktop server and tap your PC's name in the Android app.

## Feedback profiles

Open **Weapon & jump settings** on the desktop to search, preview, adjust and reset individual effects. Damage and sustained fire request 100% amplitude regardless of saved profiles. Single shots and jump intensity remain adjustable. Jump uses a local height estimate only when GSI supplies sufficient position data. See the [user guide](USER_GUIDE.md) for limitations.

## How it works

While the phone connection screen is open, it broadcasts a discovery request on UDP port 38765 every few seconds. The desktop replies to requests from the selected subnet with its computer name and WebSocket port. Discovery stops when connected. If discovery is blocked, use **Enter address manually** on the phone.

The Tkinter desktop app runs an aiohttp event loop on a worker thread. CS2 posts Valve GSI snapshots to `http://127.0.0.1:8765/gsi`. Android connects to `ws://<PC IPv4>:8765/haptics`. The port is configurable. Only the WebSocket route listens on the selected LAN interface. Use a trusted private network. The socket has no encryption or pairing, so other devices on that network can subscribe. Never forward the port to the internet.

The detector checks the provider and player IDs, activity, round phase when supplied, health and active weapon. Consecutive snapshots with the same slot, weapon and reserve and a falling clip generate a fire event. Reloads, changes of weapon, lost GSI heartbeats, death and observed respawns reset or replace the comparison baseline. Health loss produces a damage event. Fatal damage also clears the baseline. Only kind, count, duration and amplitude are sent. The app uses no game memory, injection, hooks, input automation or opponent telemetry. No VAC or FACEIT endorsement is claimed.

GSI reports snapshots. Events entirely between snapshots, such as switching away and back to an identical weapon, may be indistinguishable. The detector favors skipping ambiguous changes. The server treats batched shots and rapid follow-up shots as sustained fire. The first separately reported shot uses its single-shot setting. Pulse durations vary by weapon and only observed changes trigger pulses. A batch carries the full difference, with playback capped at five short pulses. New vibrations replace ongoing ones, so damage takes priority over simultaneous firing. The patterns are cosmetic.

## Developer tests

The [server tests](tests/test_server.py) simulate CS2 and two phones. You can run them without a game or phone connected. After the first launch, run this from the repository root in PowerShell

```powershell
& "$env:LOCALAPPDATA\HaptiCS\venv\Scripts\python.exe" -B -m unittest discover -s tests -v
```

The tests cover simulated snapshots, config creation/removal, port conflicts and HTTP delivery to two WebSocket clients. The debug build and signature were checked, as was WebSocket delivery to a Java client. Live CS2 and Android hardware behavior remain unverified. Follow the user guide to check your connection in a practice match.


