#!/usr/bin/env bash
# Build Maluk images on top of the pinned Malus kernel release.
#
# Maluk owns the system layer; Malus owns the kernel and the low-level boot
# images.  This script fetches the pinned kernel, asks it to build its dual-
# boot images, then repacks them under the Maluk identity with the system
# files and programs included.  No kernel source is copied into this repo.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TAG="$(grep -E '^tag = ' config/system.toml | head -1 | cut -d'"' -f2)"
REPO="$(grep -E '^repository = ' config/system.toml | head -1 | cut -d'"' -f2)"
[ -n "$TAG" ] && [ -n "$REPO" ] || { echo "[maluk] bad config"; exit 1; }

echo "[maluk] system: $(grep -E '^version = ' config/system.toml | head -1 | cut -d'"' -f2)"
echo "[maluk] kernel: $REPO @ $TAG"

# --- host dependency: pycdlib lives in the project venv (PEP 668 safe) ---
"$ROOT/tools/setup.sh"
PY="$ROOT/.venv/bin/python"
# The kernel's own build_iso.sh invokes bare `python3` for make_iso.py and
# make_uefi_img.py (both need pycdlib).  Put our venv first on PATH so those
# calls resolve to the venv interpreter too — otherwise a PEP 668 host fails
# inside the kernel build with "pycdlib missing" before repack ever runs.
export PATH="$ROOT/.venv/bin:$PATH"

# --- fetch pinned kernel (local cache first, then clone) ---
KDIR="$ROOT/build/malus"
mkdir -p "$ROOT/build" "$ROOT/dist"
if [ ! -d "$KDIR/.git" ]; then
    echo "[maluk] fetching kernel source"
    git clone --quiet --depth 1 --branch "$TAG" "$REPO" "$KDIR"
else
    echo "[maluk] kernel cache present, verifying tag"
    (cd "$KDIR" && git fetch --quiet --depth 1 origin "refs/tags/$TAG:refs/tags/$TAG" 2>/dev/null || true)
    (cd "$KDIR" && git checkout --quiet "$TAG")
fi

# --- ask the kernel to build its images ---
export PATH="$HOME/.cargo/bin:$PATH"
echo "[maluk] building kernel images (shell system variant)"
# Maluk is a system: its default image includes the interactive shell.
(cd "$KDIR" && "$PY" - <<'PY'
p = 'Cargo.toml'
s = open(p).read().replace('default = []', 'default = ["shell_demo"]', 1)
open(p, 'w').write(s)
PY
)
(cd "$KDIR" && ./tools/boot/build_iso.sh >/dev/null)

# --- assemble the Maluk distribution image ---
echo "[maluk] assembling distribution images"
"$PY" "$ROOT/tools/repack.py" \
    "$KDIR/malus.iso" "$KDIR/malus-uefi.img" "$ROOT" "$ROOT/dist"

echo "[maluk] ready:"
ls -lh "$ROOT/dist"/*.iso "$ROOT/dist"/*.img 2>/dev/null | sed 's/^/         /'
