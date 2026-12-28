from __future__ import annotations

import os
import plistlib
import subprocess
import sys
from pathlib import Path

LABEL = "org.trfree.desktop"
PROJECT = Path(__file__).resolve().parent
ENTRY = PROJECT / "trfree_desktop.py"
AGENT_DIR = Path.home() / "Library" / "LaunchAgents"
PLIST = AGENT_DIR / f"{LABEL}.plist"
DATA_DIR = Path.home() / ".trfree-desktop"
LOG_DIR = DATA_DIR / "logs"


def bootout():
    target = f"gui/{os.getuid()}/{LABEL}"
    subprocess.run(["launchctl", "bootout", target], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def install():
    if sys.platform != "darwin":
        raise SystemExit("L'avvio automatico è disponibile solo su macOS.")
    if not ENTRY.is_file():
        raise SystemExit(f"File di avvio non trovato: {ENTRY}")
    AGENT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    document = {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(ENTRY)],
        "WorkingDirectory": str(PROJECT),
        "RunAtLoad": True,
        "KeepAlive": False,
        "ProcessType": "Interactive",
        "StandardOutPath": str(LOG_DIR / "desktop.log"),
        "StandardErrorPath": str(LOG_DIR / "desktop-error.log"),
    }
    PLIST.write_bytes(plistlib.dumps(document))
    bootout()
    result = subprocess.run(
        ["launchctl", "bootstrap", f"gui/{os.getuid()}", str(PLIST)],
        text=True, capture_output=True
    )
    if result.returncode:
        raise SystemExit(result.stderr.strip() or "launchctl bootstrap non riuscito")
    print(f"TRfree Desktop aggiunto all'avvio: {PLIST}")


def uninstall():
    bootout()
    try:
        PLIST.unlink()
    except FileNotFoundError:
        pass
    print("Avvio automatico TRfree Desktop rimosso.")


if __name__ == "__main__":
    if "--uninstall" in sys.argv:
        uninstall()
    else:
        install()
