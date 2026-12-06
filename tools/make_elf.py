#!/usr/bin/env python3
"""Turn a Maluk user program (.s) into a flat ELF64 executable.

The kernel's ELF loader parses ET_EXEC with one PT_LOAD at 0x4000_0000.
A clang-produced object is ET_REL with sections and relocations — too
complex for a tiny kernel loader.  This script:

  1. clang --target=x86_64-unknown-linux-gnu -c  → ELF REL object
  2. parse its sections, symbols and RELA relocations
  3. concatenate .text / .rodata / .bss into one flat image at 0x4000_0000
  4. apply R_X86_64_PC32 relocations (S + A - P) for RIP-relative operands
  5. re-emit the minimal ET_EXEC via elf_core::build_image's exact layout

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
MAX_CODE = 512 - OFF_CODE
SECTION_ORDER = ['.text', '.rodata', '.bss']  # flat layout order


def parse_object(data: bytes):
    """Parse ELF64 REL: sections, symbols, RELA relocations."""
    if data[:4] != b'\x7fELF' or data[4] != 2 or data[5] != 1:
        raise ValueError('not a little-endian ELF64 object')
    shoff = struct.unpack_from('<Q', data, 0x28)[0]
    shentsz = struct.unpack_from('<H', data, 0x3A)[0]
    shnum = struct.unpack_from('<H', data, 0x3C)[0]
    shstrndx = struct.unpack_from('<H', data, 0x3E)[0]

    def sh(i):
        o = shoff + i * shentsz
        name, typ = struct.unpack_from('<II', data, o)
        off, size = struct.unpack_from('<QQ', data, o + 0x18)
        link = struct.unpack_from('<I', data, o + 0x28)[0]
        entsz = struct.unpack_from('<Q', data, o + 0x38)[0]
        return dict(name=name, typ=typ, off=off, size=size,
                    link=link, entsz=entsz)

    secs = [sh(i) for i in range(shnum)]
    strtab = secs[shstrndx]
    names = data[strtab['off']:strtab['off'] + strtab['size']]

    def sname(n):
        end = names.find(b'\0', n)
        return names[n:end].decode()

    by_name = {}
    for i, s in enumerate(secs):
        s['index'] = i
        s['sname'] = sname(s['name'])
        by_name[s['sname']] = s

    # symbols (SHT_SYMTAB = 2)
    symbols = []
    symtab = next((s for s in secs if s['typ'] == 2), None)
    if symtab:
        strs = secs[symtab['link']]
        strdata = data[strs['off']:strs['off'] + strs['size']]
        for i in range(symtab['size'] // symtab['entsz']):
            o = symtab['off'] + i * symtab['entsz']
            no, info, other, shndx, val, size = struct.unpack_from('<IBBHQQ', data, o)
            end = strdata.find(b'\0', no)
            symname = strdata[no:end].decode() if no < len(strdata) else ''
            symbols.append(dict(name=symname, shndx=shndx, value=val))

    # relocations (SHT_RELA = 4)
    relocs = []
    for s in secs:
        if s['typ'] != 4:
            continue
        target = s['sname'].removeprefix('.rela')
        for o in range(s['off'], s['off'] + s['size'], s['entsz']):
            off, info, add = struct.unpack_from('<QQq', data, o)
            relocs.append(dict(target=target, off=off,
                               type=info & 0xffffffff, sym=info >> 32, add=add))
    return data, by_name, symbols, relocs


def flatten(data, by_name, symbols, relocs):
    """Concatenate program sections, apply relocations, return (code, entry)."""
    picked = [by_name[n] for n in SECTION_ORDER if n in by_name]
    if '.text' not in by_name:
        raise ValueError('object has no .text section')

    bases = {}
    image = bytearray()
    cursor = 0
    for s in picked:
        bases[s['index']] = cursor
        if s['sname'] == '.bss':
            image.extend(b'\0' * s['size'])
        else:
            image.extend(data[s['off']:s['off'] + s['size']])
        cursor += s['size']

    def sym_addr(idx):
        if idx >= len(symbols):
            return 0
        sym = symbols[idx]
        if sym['shndx'] == 0 or sym['shndx'] >= 0xff00:
            return 0
        return bases.get(sym['shndx'], 0) + sym['value']

    for r in relocs:
        if r['target'] not in by_name:
            continue
        base = bases[by_name[r['target']]['index']]
        p = base + r['off']
        s = sym_addr(r['sym'])
        a = r['add']
        if r['type'] == 2:           # R_X86_64_PC32: S + A - P
            struct.pack_into('<I', image, p, (s + a - p) & 0xffffffff)
        elif r['type'] == 1:         # R_X86_64_64: S + A
            struct.pack_into('<Q', image, p, (s + a) & 0xffffffffffffffff)
        else:
            raise ValueError(f'unsupported relocation type {r["type"]}')

    entry = bases[by_name['.text']['index']]
    for sym in symbols:
        if sym['name'] == '_start' and sym['shndx'] in bases:
            entry = bases[sym['shndx']] + sym['value']
            break
    return bytes(image), entry


def build_elf(code: bytes, entry_off: int) -> bytes:
    """Layout identical to elf_core::build_image (flat ET_EXEC)."""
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
    n = min(len(code), MAX_CODE)
    struct.pack_into('<Q', b, p + 32, n)
    struct.pack_into('<Q', b, p + 40, n)
    struct.pack_into('<Q', b, p + 48, 1)
    b[OFF_CODE:OFF_CODE + n] = code[:n]
    if len(code) > n:
        raise ValueError(f'program too large: {len(code)} > {MAX_CODE} bytes')
    return bytes(b)


def main():
    if len(sys.argv) != 2:
        sys.exit('usage: make_elf.py programs/<name>.s')
    src = sys.argv[1]
    name = os.path.splitext(os.path.basename(src))[0]
    obj = '/tmp/maluk-' + name + '.o'
    subprocess.run(['clang', '--target=x86_64-unknown-linux-gnu',
                    '-nostdlib', '-c', '-o', obj, src], check=True)
    data, by_name, symbols, relocs = parse_object(open(obj, 'rb').read())
    code, entry = flatten(data, by_name, symbols, relocs)
    elf = build_elf(code, entry)
    out = os.path.join(os.path.dirname(src), name + '.elf')
    open(out, 'wb').write(elf)
    print(f'[elf] {name}: {len(code)} bytes image, entry +0x{entry:x}, '
          f'{len(relocs)} relocations applied -> {out}')


if __name__ == '__main__':
    main()
