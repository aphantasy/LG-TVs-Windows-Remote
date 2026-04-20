# LG Control

A Windows remote for LG webOS TVs. Pairs over the local network, wakes the TV from standby via Wake-on-LAN, launches apps, controls volume and playback, and mirrors the currently-playing track with progress and timestamps.

Written in Python with CustomTkinter. Distributed as a single-click Windows installer.

## Install (for users)

Grab the latest `LG-Control-Setup-<version>.exe` from the [Releases](../../releases) page and double-click. It installs per-user (no admin prompt), creates Start Menu + Desktop shortcuts, and opens Windows Firewall for SSDP and Wake-on-LAN.

SmartScreen will warn on first launch because the binary is unsigned — click **More info → Run anyway**.

### First run

1. Launch **LG Control**.
2. It scans your network and finds the TV automatically. If not, click **Scan** or **Set IP**.
3. Accept the pairing prompt that appears on the TV screen.
4. Give the TV a nickname (Living Room, Bedroom, etc.).
5. You're paired — favorites, apps, volume, and the remote all work.

### Wake-on-LAN

For "Power On" to work from standby, enable this on the TV:

> **Settings → General → Mobile TV On → Turn On via Wi-Fi** (or **Turn On via Ethernet** if wired)

The first successful pairing captures the TV's MAC address automatically. After that, Power On wakes the TV even when the app is cold-started.

## Features

- **App launcher** — discovers everything installed on the TV, plus a curated catalog of 40+ streaming services (Netflix, Prime, Disney+, Max, Hulu, Peacock, FuboTV, and many more). Pin up to 10 favorites to the top row.
- **Now Playing** — polls the TV every 3.5s for the foreground app's media metadata; shows title, subtitle, thumbnail, elapsed/remaining time. Works for apps that report metadata (most music apps); falls back to "Nothing playing" for DRM-locked video.
- **Real brand icons** — fetched from Google's favicon service and cached locally.
- **Wake-on-LAN** — wakes the TV from standby, optionally auto-waking when you click an app while disconnected.
- **Playback / volume / D-pad** — standard remote controls.
- **Keyboard overlay** — send typed text to the TV's focused field.
- **Input switcher** — HDMI/optical/tuner.
- **Multi-TV support** — name and switch between multiple TVs on the same network.
- **Secure credential storage** — client keys encrypted with Windows DPAPI; TLS cert pinning per TV.
- **Auto-reconnect** — exponential backoff on dropped connections.

## Build from source

Requires Python 3.10+ and Inno Setup 6 (for the installer).

```powershell
# Dependencies
python -m pip install -r requirements-dev.txt

# Install Inno Setup 6 if you want to produce an installer
winget install JRSoftware.InnoSetup

# Run from source
python -m lg_control

# Run tests
python -m pytest

# Full build (icon -> PyInstaller -> Inno Setup installer)
python build.py

# Exe only, skip installer
python build.py --no-inno
```

Artifacts:
- `dist/LG-Control/LG-Control.exe` — portable exe
- `installer/Output/LG-Control-Setup-<version>.exe` — installer

## Project layout

```
lg_control/             # Python package (source of truth)
  __main__.py           # entry point
  remote.py             # webOS WebSocket client
  discovery.py          # SSDP + subnet-scan TV discovery
  wol.py                # Wake-on-LAN
  config.py             # DPAPI-encrypted per-TV config
  apps.py               # curated app catalog
  icon_cache.py         # async favicon download + cache
  now_playing.py        # media metadata poller
  icons.py              # pixel-art bear icon generator
  ui/
    main_window.py      # main app
    widgets.py          # canvas-drawn round buttons, app cards, slider
    dialogs.py          # favorites manager, rename, all-apps browser
    now_playing_card.py # now playing widget
    theme.py            # colors + Win11 chrome
    toast.py            # slide-in notifications

assets/                 # bear icon (ico + png)
installer/              # Inno Setup script
tools/                  # icon regenerator
tests/                  # pytest suite
build.py                # end-to-end build driver
```

## Privacy

Per-user config lives at `~/.lg-control.json`. Client keys and the TOFU cert fingerprint for each TV are stored per-IP. Icons and logs cache to `%LOCALAPPDATA%\LGControl\`.

No telemetry. The app talks only to your TV, Google's favicon service (for brand logos), and whatever URL the TV reports for media thumbnails.

## License

MIT. See [LICENSE](LICENSE).
