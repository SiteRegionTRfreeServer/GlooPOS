# TRfree Desktop

A TRfree desktop shell for macOS, with TRfree Pulse integrated.

## Current implementation

- Dark TRfree workspace with top panel, navigation sidebar, home screen and dock.
- Searchable application launcher with discovery of installed apps in /Applications, /System/Applications and ~/Applications.
- Optional macOS login startup installer and clean uninstall command.
- TRfree Pulse embedded in the shell: live CPU, RAM, system-disk and network metrics.
- Rolling metric sparklines, read-only process viewer with name/PID filtering, and CSV telemetry export.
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

To install or remove automatic login startup:

    python install_autostart.py
    python install_autostart.py --uninstall

The existing main.py remains the standalone TRfree Pulse application.

## Build a macOS application bundle

Run the build script from the repository directory:

    chmod +x build_macos.sh
    ./build_macos.sh

The unsigned application bundle is created at dist/TRfree Desktop.app. It is not signed or notarized, so Gatekeeper may require the user to approve opening it.

## Keyboard shortcuts

- Control + Space: open TRfree Launcher.
- Escape: minimize the shell.

## Privacy

Metrics and process information are read locally. Settings are stored in ~/.trfree-desktop/settings.json. No telemetry is transmitted. Process inspection is read-only.

## License

MIT. Copyright (c) 2026 TRfree.
