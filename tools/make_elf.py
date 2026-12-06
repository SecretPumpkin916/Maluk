#!/usr/bin/env python3
"""Turn a Maluk user program (.s) into a flat ELF64 executable.

The kernel's ELF loader parses ET_EXEC with one PT_LOAD at 0x4000_0000.
A stock clang-produced object is ET_REL with sections and relocations —
too complex for a tiny kernel loader.  This script:

  1. clang --target=x86_64-unknown-linux-gnu -c  → ELF object
  2. extract .text bytes + _start offset from the object's section/symbol tables
  3. re-emit a minimal ET_EXEC via elf_core::build_image's exact layout

No GNU binutils needed.  clang suffices on macOS, Linux and CI.
Output: programs/<name>.elf (alongside the .s source).
"""

import os
import struct
import subprocess
import sys

BASE = 0x4000_0000
EHDR = 64
PHDR = 56
OFF_CODE = EHDR + PHDR   # 120


def parse_object(data: bytes):
    """Minimal ELF64 relocatable parser: section headers + .text + _start."""
    if data[:4] != b'\x7fELF' or data[4] != 2 or data[5] != 1:
        raise ValueError('not a little-endian ELF64 object')
    e_shoff = struct.unpack_from('<Q', data, 0x28)[0]
    e_shentsize = struct.unpack_from('<H', data, 0x3A)[0]
    e_shnum = struct.unpack_from('<H', data, 0x3C)[0]
    e_shstrndx = struct.unpack_from('<H', data, 0x3E)[0]

    def sh(i):
        o = e_shoff + i * e_shentsize
        name, typ = struct.unpack_from('<II', data, o)
        off, size = struct.unpack_from('<QQ', data, o + 0x18)
        link = struct.unpack_from('<I', data, o + 0x28)[0]
        entsz = struct.unpack_from('<Q', data, o + 0x38)[0]
        return dict(name=name, typ=typ, off=off, size=size, link=link, entsz=entsz)

    sections = [sh(i) for i in range(e_shnum)]
    strtab = sections[e_shstrndx]
    names = data[strtab['off']:strtab['off'] + strtab['size']]

    def sname(n):
        end = names.find(b'\0', n)
        return names[n:end].decode()

    text = next((s for s in sections if sname(s['name']) == '.text'), None)
    if text is None:
        raise ValueError('object has no .text section')

    # Symbol tables: find _start's st_value (offset within .text).
    symtab = next((s for s in sections if s['typ'] == 2), None)  # SHT_SYMTAB
    start_off = 0
    if symtab:
        strs = sections[symtab['link']]
        strdata = data[strs['off']:strs['off'] + strs['size']]
        n = symtab['size'] // symtab['entsz']
        for i in range(n):
            o = symtab['off'] + i * symtab['entsz']
            nm = struct.unpack_from('<I', data, o)[0]
            val = struct.unpack_from('<Q', data, o + 8)[0]
            end = strdata.find(b'\0', nm)
            if strdata[nm:end] == b'_start':
                start_off = val
                break

    return data[text['off']:text['off'] + text['size']], start_off


def build_elf(code: bytes, entry_off: int) -> bytes:
    """Layout identical to elf_core::build_image (512-byte flat ET_EXEC)."""
    b = bytearray(512)
    b[0:4] = b'\x7fELF'
    b[4], b[5], b[6] = 2, 1, 1
    struct.pack_into('<H', b, 16, 2)   # ET_EXEC
    struct.pack_into('<H', b, 18, 62)  # EM_X86_64
    struct.pack_into('<I', b, 20, 1)
    struct.pack_into('<Q', b, 24, BASE + entry_off)
    struct.pack_into('<Q', b, 32, EHDR)
    struct.pack_into('<H', b, 52, EHDR)
    struct.pack_into('<H', b, 54, PHDR)
    struct.pack_into('<H', b, 56, 1)
    p = EHDR
    struct.pack_into('<I', b, p, 1)    # PT_LOAD
    struct.pack_into('<I', b, p + 4, 5)  # PF_R | PF_X
    struct.pack_into('<Q', b, p + 8, OFF_CODE)
    struct.pack_into('<Q', b, p + 16, BASE)
    struct.pack_into('<Q', b, p + 24, BASE)
    n = min(len(code), 512 - OFF_CODE)
    struct.pack_into('<Q', b, p + 32, n)
    struct.pack_into('<Q', b, p + 40, n)
    struct.pack_into('<Q', b, p + 48, 1)
    b[OFF_CODE:OFF_CODE + n] = code[:n]
    if len(code) > n:
        raise ValueError(f'program too large: {len(code)} > {n} bytes')
    return bytes(b)


def main():
    if len(sys.argv) != 2:
        sys.exit('usage: make_elf.py programs/<name>.s')
    src = sys.argv[1]
    name = os.path.splitext(os.path.basename(src))[0]
    obj = '/tmp/maluk-' + name + '.o'
    subprocess.run(['clang', '--target=x86_64-unknown-linux-gnu',
                    '-nostdlib', '-c', '-o', obj, src], check=True)
    code, entry = parse_object(open(obj, 'rb').read())
    elf = build_elf(code, entry)
    out = os.path.join(os.path.dirname(src), name + '.elf')
    open(out, 'wb').write(elf)
    print(f'[elf] {name}: {len(code)} bytes code, entry +0x{entry:x} -> {out}')


if __name__ == '__main__':
    main()
