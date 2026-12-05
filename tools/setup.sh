#!/usr/bin/env bash
# Prepare Maluk's local Python environment.
#
# Homebrew / system Python is PEP 668 "externally managed" — pip refuses to
# install into it.  The correct fix is a project-local virtualenv, not
# --break-system-packages.  This script creates .venv once and installs the
# only host dependency (pycdlib) into it.  Idempotent and safe to call from
# every task.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"

if [ ! -x "$PY" ]; then
    echo "[setup] creating project venv at .venv"
    python3 -m venv "$ROOT/.venv" || {
        echo "[setup] FATAL: python3 -m venv failed"
        echo "[setup] install a Python with venv support (brew install python@3.12)"
        exit 1
    }
fi

if ! "$PY" -c 'import pycdlib' 2>/dev/null; then
    echo "[setup] installing pycdlib into .venv"
    "$PY" -m pip install --quiet pycdlib || {
        echo "[setup] FATAL: cannot install pycdlib into .venv"
        exit 1
    }
fi

"$PY" -c 'import pycdlib' || { echo "[setup] FATAL: pycdlib still not importable"; exit 1; }
VER="$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "[setup] ready: $(cd "$ROOT" && pwd)/.venv/bin/python (pycdlib OK)"
echo "[setup] Maluk revision: $VER  (if this looks old, run: git pull)"
