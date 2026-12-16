#!/usr/bin/env bash
# Erfenis-Radar — begin op Mac of Linux:  dubbelkliek of hardloop ./begin_radar.sh
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is nodig. Installeer dit van https://www.python.org/downloads/ en probeer weer."
  exit 1
fi

if [ -d .git ] && command -v git >/dev/null 2>&1; then
  git pull --ff-only >/dev/null 2>&1 && echo "Program opgedateer na die nuutste weergawe." || true
fi

if [ ! -x .venv/bin/python ]; then
  echo "Eerste keer: berei voor (een minuut)..."
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
exec .venv/bin/python -m radar "$@"
