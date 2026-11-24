"""Reads the game's own code offline (cache/work/main.bin: exefs/main decompressed, relocations applied, written by
the recomp's nso.py) to find how it does something: strings, the code that loads their address, and functions.

  xref.py str TEXT                 strings containing TEXT (rodata), with their addresses
  xref.py refs ADDR                code that loads ADDR (ADRP + ADD/LDR pairs), with its function's start
  xref.py func ADDR                the function around ADDR, disassembled (strings it loads shown)
  xref.py near TEXT                refs of every string containing TEXT, each with its function
"""
import json
import os
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, '..', 'cache', 'work')
IMG = open(os.path.join(WORK, 'main.bin'), 'rb').read()
META = json.load(open(os.path.join(WORK, 'main.json')))
TEXT_END = META['text'][1]
INS = np.frombuffer(IMG[:TEXT_END], '<u4')
_targets = None


def cstr(a, limit=200):
    e = IMG.find(b'\0', a, a + limit)
    return IMG[a:e if e >= 0 else a + limit].decode('utf-8', 'replace')


def strings(text):
    lo, n = META['rodata']
    out, t = [], text.encode()
    i = IMG.find(t, lo, lo + n)
    while i >= 0:
        s = IMG.rfind(b'\0', lo, i) + 1
        out.append((s, cstr(s)))
        i = IMG.find(t, i + 1, lo + n)
    return sorted(set(out))


def adrp_targets():
    """{address: [code offsets]} for every ADRP followed (within 8 instructions) by an ADD or LDR/STR off the same
    register: the addresses the code loads."""
    global _targets
    if _targets is not None:
        return _targets
    w = INS.astype(np.uint64)
    is_adrp = (w & 0x9F000000) == 0x90000000
    idx = np.nonzero(is_adrp)[0]
    rd = (w[idx] & 0x1F)
    immlo = (w[idx] >> 29) & 3
    immhi = (w[idx] >> 5) & 0x7FFFF
    imm = ((immhi << 2) | immlo).astype(np.int64)
    imm = np.where(imm >= (1 << 20), imm - (1 << 21), imm)
    page = ((idx.astype(np.int64) * 4) & ~0xFFF) + (imm << 12)
    out = {}
    for k in range(1, 9):
        j = idx + k
        ok = j < len(INS)
        nxt = INS[np.minimum(j, len(INS) - 1)].astype(np.uint64)
        rn = (nxt >> 5) & 0x1F
        # ADD (immediate, 64-bit)
        add = ((nxt & 0xFF800000) == 0x91000000) & (rn == rd) & ok
        sh = (nxt >> 22) & 1
        aimm = ((nxt >> 10) & 0xFFF) << (sh * 12)
        # LDR/STR (unsigned offset): size in bits 30-31
        ldr = ((nxt & 0x3B000000) == 0x39000000) & (rn == rd) & ok
        size = (nxt >> 30) & 3
        vbit = (nxt >> 26) & 1
        scale = np.where((vbit == 1) & ((nxt >> 23) & 1 == 1), 4, size)
        limm = ((nxt >> 10) & 0xFFF) << scale
        for mask, off in ((add, aimm), (ldr, limm)):
            for a, at in zip((page[mask] + off[mask].astype(np.int64)).tolist(), (idx[mask] * 4).tolist()):
                out.setdefault(a, []).append(at)
    _targets = out
    return out


def refs(addr):
    return sorted(set(adrp_targets().get(addr, [])))


def func_start(at):
    i = at // 4
    while i > 0:
        x = int(INS[i])
        if (x & 0xFFC07FFF) == 0xA9807BFD or (x & 0xFF0003FF) == 0xD10003FF:     # stp x29,x30,[sp,#-n]! / sub sp
            # the earliest of a run of prologue instructions
            while i > 0 and ((int(INS[i - 1]) & 0xFFC003E0) in (0xA98003E0, 0xA90003E0) or
                             (int(INS[i - 1]) & 0xFF0003FF) == 0xD10003FF):
                i -= 1
            return i * 4
        if x == 0xD65F03C0 and i * 4 < at:            # ret: the previous function ended
            return (i + 1) * 4
        i -= 1
    return 0


def func_end(start):
    i = start // 4
    depth = 0
    while i < len(INS):
        if int(INS[i]) == 0xD65F03C0:
            return (i + 1) * 4
        i += 1
    return len(INS) * 4


def disasm(start, end):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    loads = {}
    for a, ats in adrp_targets().items():
        for at in ats:
            if start <= at < end:
                loads.setdefault(at, a)
    out = []
    for x in md.disasm(bytes(IMG[start:end]), start):
        note = ''
        if x.address in loads:
            a = loads[x.address]
            lo, n = META['rodata']
            note = f'   ; -> {a:#x}' + (f' "{cstr(a, 80)}"' if lo <= a < lo + n and IMG[a] >= 32 else '')
        out.append(f'{x.address:#9x}  {x.mnemonic:8s} {x.op_str}{note}')
    return out


if __name__ == '__main__':
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == 'str':
        for a, s in strings(arg):
            print(f'{a:#x}  {s!r}  refs {[hex(r) for r in refs(a)][:8]}')
    elif cmd == 'refs':
        for r in refs(int(arg, 16)):
            print(f'{r:#x} in func {func_start(r):#x}')
    elif cmd == 'near':
        for a, s in strings(arg):
            for r in refs(a):
                print(f'{s!r} {a:#x} <- {r:#x} func {func_start(r):#x}')
    elif cmd == 'func':
        s = func_start(int(arg, 16))
        e = int(sys.argv[3], 16) if len(sys.argv) > 3 else func_end(s)
        print('\n'.join(disasm(s, e)))


def callers(target):
    """Offsets of BL instructions to target."""
    w = INS.astype(np.int64)
    idx = np.nonzero((w & 0xFC000000) == 0x94000000)[0]
    imm = w[idx] & 0x3FFFFFF
    imm = np.where(imm >= (1 << 25), imm - (1 << 26), imm)
    return [int(i) * 4 for i in idx[(idx * 4 + imm * 4) == target]]
