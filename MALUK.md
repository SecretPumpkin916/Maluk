# Maluk — system design

## The layer model

```
  Maluk (this repo)    system identity · user programs · sysroot · recipes · releases
        ↓ pins a kernel release
  Malus (kernel repo)  scheduler · paging · VFS · syscall ABI · boot images
```

Maluk does not fork the kernel. It consumes a tagged Malus release and adds
the things that make a kernel into a system: a filesystem layout, programs
that run in ring 3, a volume identity, and a repeatable build.

## What the build does

1. Read `config/system.toml` — the system version and the pinned kernel tag.
2. Fetch that exact kernel release into `build/malus` (cached locally).
3. Ask the kernel to build its dual-boot images with its own toolchain.
4. Open the kernel's ISO and **append** the Maluk sysroot and programs as
   ordinary ISO files — the El Torito BIOS and UEFI catalogs are preserved.
5. Copy the UEFI image unchanged into `dist/`.

The result is a Malus-bootable image that carries the Maluk system layer.
Nothing in the kernel source is modified; the boundary stays honest.

## The shipped filesystem

| Path | Content |
| :--- | :--- |
| `/README` | One-line system identity |
| `/ETC/MOTD` | Welcome banner |
| `/ETC/VERSION` | `0.1.0-sela` |
| `/PROGRAMS/HELLO.S` | Minimal ring-3 syscall demo source |
| `/PROGRAMS/SYSINFO.S` | Version + uptime demo source |

The kernel's own shell remains the interactive surface. Maluk programs are
assembled against the same syscall ABI and can be loaded when the kernel's
ELF execution path is wired up; until then they ship as source in the image.

## Program ABI

All Maluk programs use the native Malus syscall ABI:

```
RAX = opcode     RDI/RSI/RDX = arguments     RAX = return
```

| Opcode | Name |
| :---: | :--- |
| 0 | exit |
| 1 | write |
| 2 | identity |
| 3 | open |
| 4 | read |
| 5 | close |
| 6 | getc |
| 7 | readdir |
| 8 | uptime |
| 9 | fork |
| 10 | exec |
| 11 | wait |
| 12 | yield |

Programs are position-independent enough to run at `0x4000_0000` with
RIP-relative data. No libc, no relocations.

## Boundaries

- Maluk does not own the kernel's boot stub, scheduler, or syscall table.
- The ISO repack preserves boot entries but does not change the kernel's
  built-in shell; custom programs are data in the image, not auto-executed.
- UEFI end-to-end boot remains unverified in the QEMU/OVMF harness (same
  limitation as Malus); the image structure is valid.

## Versioning

Maluk versions are independent of Malus versions. `config/system.toml`
records both. A new Maluk release can ship new programs against the same
kernel, or pin a newer kernel with no system-layer change.
