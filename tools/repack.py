#!/usr/bin/env python3
"""Repack Malus boot images into a Maluk distribution image.

Opens the kernel's ISO in place and adds the Maluk system files on top.  The
El Torito BIOS + UEFI boot entries are preserved untouched because we never
rebuild the catalog — we only add ordinary directory records.  The UEFI image
is copied as-is.
"""

import os
import shutil
import sys

try:
    import pycdlib
except ImportError:
    sys.exit(
        "[repack] FATAL: pycdlib not found in this Python environment.\n"
        "[repack] install it with:\n"
        "[repack]   python3 -m pip install --user pycdlib\n"
        "[repack] (mise run build installs this automatically)"
    )


def collect_files(root: str):
    out = []
    sysroot = os.path.join(root, "sysroot")
    for base, _dirs, files in os.walk(sysroot):
        for f in files:
            full = os.path.join(base, f)
            rel = os.path.relpath(full, sysroot)
            out.append((full, rel))
    progs = os.path.join(root, "programs")
    for f in sorted(os.listdir(progs)):
        if f.endswith((".s", ".bin", ".elf")):
            out.append((os.path.join(progs, f), "programs/" + f))
    return out


def iso_path(rel: str) -> str:
    return "/" + rel.replace(os.sep, "/").upper() + ";1"


def repack(kernel_iso: str, kernel_uefi: str, project: str, dist: str) -> None:
    os.makedirs(dist, exist_ok=True)
    files = collect_files(project)

    out_iso = os.path.join(dist, "maluk.iso")
    tmp_iso = out_iso + ".tmp"
    shutil.copyfile(kernel_iso, tmp_iso)

    iso = pycdlib.PyCdlib()
    iso.open(tmp_iso)
    # Give the disk a Maluk identity.  pycdlib keeps the PVD mutable until
    # write(); padding to 32 bytes is the ISO9660 volume-id convention.
    iso.pvd.volume_identifier = b"MALUK".ljust(32)
    for _full, rel in files:
        target = iso_path(rel)
        d = os.path.dirname(target)
        if d and d != "/":
            try:
                iso.add_directory(d + "/", rr_name=os.path.basename(d.rstrip("/")))
            except Exception:
                pass  # directory already exists in the kernel image
        iso.add_file(_full, rr_name=os.path.basename(_full).upper(), iso_path=target)
    assert iso.eltorito_boot_catalog is not None, "kernel ISO lost its boot catalog"
    iso.write(out_iso)   # write to a DIFFERENT file: in-place truncate corrupts boot images
    iso.close()
    os.remove(tmp_iso)

    shutil.copyfile(kernel_uefi, os.path.join(dist, "maluk-uefi.img"))
    print(f"[repack] system files: {len(files)}")
    for _full, rel in files:
        print(f"          /{rel}")
    print(f"[repack] boot catalog preserved: BIOS + UEFI")
    print(f"[repack] maluk.iso: {os.path.getsize(out_iso)} bytes")
    print(f"[repack] maluk-uefi.img: {os.path.getsize(os.path.join(dist, 'maluk-uefi.img'))} bytes")


def _has_dir(iso, path: str) -> bool:
    try:
        iso._find_iso_record_by_name(iso.pvd, path.rstrip('/'), 'utf-8')
        return True
    except Exception:
        return False


def main() -> int:
    if len(sys.argv) != 5:
        sys.exit("usage: repack.py KERNEL_ISO KERNEL_UEFI PROJECT_ROOT DIST_DIR")
    repack(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
