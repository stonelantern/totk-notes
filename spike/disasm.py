"""Disassembles the running game's ARM64 code (read from its memory), for reading how it decodes a format.

  disasm.py ADDR [count]          instructions from main+ADDR
  disasm.py func ADDR             the whole function around main+ADDR (back to its prologue, on to its return)
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import sys

import numpy as np
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

import gamecode
import memprobe as mp

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)


def text():
    return gamecode.text_of(mp.Proc(mp.find_pid()), mp.MAIN_BASE)


def dis(ins, start, n):
    code = ins[start // 4:start // 4 + n].tobytes()
    for x in md.disasm(code, start):
        print(f'{x.address:#9x}  {x.mnemonic:8s} {x.op_str}')


def func_bounds(ins, addr):
    """Back to the nearest `stp x29, x30, [sp, ...]!` or `sub sp` prologue, forward to the matching `ret`."""
    i = addr // 4
    while i > 0 and not ((int(ins[i]) & 0xFFC07FFF) == 0xA9807BFD or (int(ins[i]) & 0xFF0003FF) == 0xD10003FF):
        i -= 1
    j = addr // 4
    while j < len(ins) and int(ins[j]) != 0xD65F03C0:
        j += 1
    return i * 4, (j + 1) * 4


if __name__ == '__main__':
    ins = text()
    if sys.argv[1] == 'func':
        a = int(sys.argv[2], 16)
        lo, hi = func_bounds(ins, a)
        dis(ins, lo, (hi - lo) // 4)
    else:
        dis(ins, int(sys.argv[1], 16), int(sys.argv[2]) if len(sys.argv) > 2 else 64)
