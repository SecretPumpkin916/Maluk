#!/usr/bin/env bash
# Interactive QEMU boot with a live serial console.
#
# This is a dedicated script (not inline in mise.toml) on purpose: it uses
# `exec` to replace the shell with QEMU so the terminal's stdin goes straight
# to the guest COM1 port.  Inlining the same command in a mise task leaves a
# shell layer that swallows keystrokes — the shell prints but typing does
# nothing.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ISO="$ROOT/dist/maluk.iso"
[ -f "$ISO" ] || { echo "[run] run tools/build.sh first"; exit 1; }

exec qemu-system-x86_64 \
    -m 512M -smp 2 -M q35 -display none -no-reboot \
    -cdrom "$ISO" -serial stdio
