# TRfree Desktop

A TRfree desktop shell for macOS, with TRfree Pulse integrated.

## Current implementation

- Dark TRfree workspace with top panel, navigation sidebar, home screen and dock.
- Application launcher for Finder, Safari, Terminal, System Preferences and Activity Monitor.
- TRfree Pulse embedded in the shell: live CPU, RAM, system-disk and network metrics.
- Rolling metric sparklines and a read-only process viewer with name/PID filtering.
- Configurable sampling interval and CPU/RAM alert thresholds.
- Local JSON settings in the user's home directory.
- No cloud connection, account, analytics or privileged process control.

## macOS architecture note

TRfree Desktop is a user-space shell, not a replacement for Aqua, Quartz, WindowServer, Finder or the macOS window manager. macOS does not provide third-party apps with a supported way to replace those system components. The shell launches installed applications through Launch Services. It does not own other applications' windows or replace the system menu bar. The frameless bottom-level workspace is experimental and may behave differently across macOS releases and display configurations.

Primary target: Intel MacBook Pro and macOS Monterey 12.7.x. PySide6 wheel availability depends on the selected Python and Qt versions; if the newest release no longer supports the host macOS version, use a compatible pinned release.

## Requirements

- macOS 12 or later (primary target Monterey)
- Python 3.10+
- PySide6
- psutil

## Install and run

    git clone https://github.com/SiteRegionTRfreeServer/GlooPOS.git
    cd GlooPOS
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    python trfree_desktop.py

The existing main.py remains the standalone TRfree Pulse application.

## Keyboard shortcuts

- Control + Space: open TRfree Launcher.
- Escape: minimize the shell.

## Privacy

Metrics and process information are read locally. Settings are stored in ~/.trfree-desktop/settings.json. No telemetry is transmitted. Process inspection is read-only.

## License

MIT. Copyright (c) 2026 TRfree.
