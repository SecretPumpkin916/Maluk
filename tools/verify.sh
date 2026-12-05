#!/usr/bin/env bash
# Boot the built Maluk image in QEMU and verify the system transcript.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

"$ROOT/tools/setup.sh"
PY="$ROOT/.venv/bin/python"

ISO="$ROOT/dist/maluk.iso"
[ -f "$ISO" ] || { echo "[verify] run tools/build.sh first"; exit 1; }

LOG="/tmp/maluk-verify.txt"
rm -f "$LOG"
timeout 12 qemu-system-x86_64 -m 128M -display none -no-reboot \
    -cdrom "$ISO" -serial file:"$LOG" >/dev/null 2>&1 || true

"$PY" - "$LOG" <<'PY'
import re, sys
d = open(sys.argv[1], 'rb').read()
checks = {
    'kernel banner':   b'Malus 0.1.0' in d,
    'contract asserts': b'all contract assertions passed' in d,
    'tier-2 self-check': b'[tier2]' in d,
    'shell':           b'Malus shell' in d,
    'prompt':          b'malus> ' in d,
    'no fault':        b'[fault' not in d,
    'no panic':        b'panic' not in d,
}
ticks = len(re.findall(rb'\[tick\]', d))
for k, v in checks.items():
    print(f'[verify] {"PASS" if v else "FAIL"} {k}')
print(f'[verify] ticks observed: {ticks}')
# Shell systems halt in an interactive poll, so tick logs stop; require the
# prompt as liveness instead of a tick count.
ok = all(checks.values()) and (ticks > 0 or checks['prompt'])
raise SystemExit(0 if ok else 1)
PY
