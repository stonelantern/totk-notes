"""Makes the signatures app/frametime.py finds the game's frame-time object with (its SIGS), offline from the game's own
code (cache/work/main.bin, the 1.4.3 build the global's address is known in), and checks that they find it:

  frametime_sigs.py          prints SIGS: eight loads of the global spread over the code, each the shortest masked
                             stretch around its ADRP + ADD that occurs once (gamecode_cli.make_sig)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import xref                                                     # noqa: E402
from gamecode import sites, locate                              # noqa: E402
from gamecode_cli import make_sig                               # noqa: E402
import frametime                                                # noqa: E402

PICK = 8

if __name__ == '__main__':
    ins = xref.INS
    loads = sorted(sites(ins, frametime.GLOBAL))
    step = max(1, len(loads) // PICK)
    picked = []
    for j in range(PICK):
        for i, k in loads[j * step:(j + 1) * step]:
            s = make_sig(ins, i, k)
            if s:
                picked.append((i, s))
                break
    print(f'{len(loads)} loads of {frametime.GLOBAL:#x}; picked at', ', '.join(hex(i * 4) for i, _ in picked))
    found = locate(ins, {f'{frametime.GLOBAL:#x}': [s for _, s in picked]})
    print('they find', {hex(k): hex(v) for k, v in found.items()})
    print('the shipped SIGS find', {hex(k): hex(v) for k, v in locate(ins, {f'{frametime.GLOBAL:#x}': frametime.SIGS}).items()})
    print('SIGS = [')
    for _, s in picked:
        print('    ' + json.dumps(s) + ',')
    print(']')
