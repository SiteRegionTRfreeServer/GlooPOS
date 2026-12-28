# TRfree Pulse

**A lightweight, local-first desktop system monitor.**

TRfree Pulse provides a live overview of CPU, memory, disk and network activity, a searchable process table, configurable sampling intervals, usage thresholds and CSV telemetry export.

## Features

- Live CPU, RAM, system-volume and network telemetry.
- Compact rolling sparklines for the last 90 samples.
- Process inventory with name/PID filtering and CPU/memory sorting.
- Configurable sampling interval (1, 2, 5 or 10 seconds).
- High-usage threshold monitoring with a 60-second alert cooldown.
- Export collected samples to CSV.
- Settings stored locally in `~/.trfree-pulse/settings.json`.
- Read-only process inspection: no process termination or privileged operations.
- No account, telemetry upload, or cloud dependency.

## Requirements

- Python 3.10+
- PySide6
- psutil
- Windows 10/11, macOS or Linux (platform support depends on Qt availability).

## Install and run

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

macOS / Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

## Build a standalone executable

Install PyInstaller:

```bash
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name TRfreePulse --collect-all PySide6 main.py
```

The build output is placed in `dist/TRfreePulse/`.

## Data and privacy

All sampling and process inspection happen locally. History is kept in memory and is cleared when the application exits. Settings are written to the user's home directory. CSV export happens only when explicitly requested.

## Project structure

```text
GlooPOS/
├── main.py
├── requirements.txt
├── README.md
├── LICENSE
└── .gitignore
```

## Roadmap

- [ ] Optional tray icon and minimize-to-tray.
- [ ] Per-process historical graphs.
- [ ] JSON export and importable diagnostic bundles.
- [ ] Unit tests for formatting and configuration.
- [ ] Signed release builds.

## License

MIT. See [LICENSE](LICENSE).

---
Made with care by **TRfree** · Technology without limits.
