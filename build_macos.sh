#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"

if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "TRfree Desktop" \
  --osx-bundle-identifier "org.trfree.desktop" \
  --collect-all PySide6 \
  trfree_desktop.py

echo
echo "Build completata: dist/TRfree Desktop.app"
echo "Nota: il bundle non è firmato né notarizzato."
