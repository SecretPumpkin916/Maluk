# Maluk

<p align="center">
  <img src="assets/maluk.png" alt="Maluk mascot" width="320">
</p>

**The system layer built on Malus.**

License: GPL-3.0-only. See [LICENSE](LICENSE).

Malus is the kernel. Maluk is the distribution: the filesystem layout, the
user programs, the boot recipes and the release machinery that turn that
kernel into something you can actually hold — a bootable image with a shell,
a filesystem and a point of view.

```
    ┌──────────────────────────────────────┐
    │  Maluk  —  system / distribution     │  ← this repository
    │  programs · sysroot · recipes · ISO  │
    ├──────────────────────────────────────┤
    │  Malus  —  kernel                    │  ← github.com/SecretPumpkin916/Malus
    │  scheduler · paging · VFS · syscalls │
    └──────────────────────────────────────┘
```

## Why a separate repository

A kernel and a system have different rhythms. Malus changes when scheduling,
paging or driver machinery changes. Maluk changes when a program, a config
file or a release recipe changes. Coupling them means every shell tweak
rebuilds the kernel and every kernel fix re-tags the distribution.

Maluk pins a specific Malus release and builds on top of it. Upgrade the
kernel deliberately, not accidentally.

## What Maluk owns

| Path | Purpose |
| :--- | :--- |
| `sysroot/` | The boot filesystem: `/README`, `/etc/motd`, `/etc/version` |
| `programs/` | Ring-3 user programs written against the Malus syscall ABI |
| `config/` | System identity and the kernel release this build pins |
| `recipes/` | Image recipes: what goes into the BIOS and UEFI images |
| `tools/` | Build scripts: fetch kernel, assemble images, verify boot |
| `releases/` | Release notes for each Maluk version |

## Quick start (mise)

```sh
mise trust                    # once: trust this repo's mise.toml
mise run setup                # create .venv + install pycdlib, idempotent
mise run build                # fetch pinned Malus + assemble images
mise run run                  # boot in QEMU, interactive serial console
mise run verify               # headless boot + transcript assertions
mise run demo                 # auto-run shell commands, no typing needed
mise run utm                  # regenerate the MalukVM UTM bundle
mise run all                  # build + verify + show next steps
```

`mise run setup` creates a project-local `.venv` and installs pycdlib there.
This is PEP 668 safe — no `--break-system-packages`, no touching the system
Python. It is idempotent and called automatically by `build` / `verify` / `utm`.  `mise run run` rebuilds first (via
`depends`), so the image is never stale.
Ctrl-C exits the console.  The console runs through `tools/console.exp`
(expect): it puts the TTY in raw mode so keystrokes reach the guest's
byte-at-a-time shell.  A plain `qemu -serial stdio` from a canonical-mode
terminal will show the prompt but ignore your typing.  If your terminal
does not provide persistent stdin at all, use `mise run demo` — it feeds
every command automatically and prints the results. Output: `dist/maluk.iso` (BIOS + UEFI El Torito)
and `dist/maluk-uefi.img`.

The raw scripts (`tools/build.sh`, `tools/verify.sh`) still work directly if
you do not use mise.

## Naming

Malus → the kernel. Maluk → the system that speaks it. Same family, different
job. If Malus is the engine, Maluk is the car.

## UTM virtual machine

`tools/make_utm_vm.py` builds a UTM 4.7.5 virtual machine bundle from the
distribution image:

```sh
python3 tools/make_utm_vm.py dist/maluk.iso ~/Documents --name MalukVM
# then quit and relaunch UTM: it scans its Documents library at startup
```

The bundle is a standard QEMU x86_64 VM with 512 MiB RAM, 2 cores, BIOS boot
from an IDE CD-ROM, and a serial console.  The config is generated from UTM's
own Swift Codable schema (`ConfigurationVersion=4`), so no GUI clicking is
needed.  Restart UTM once after creating the bundle to add it to the library.

See [MALUK.md](MALUK.md) for the full system design.
