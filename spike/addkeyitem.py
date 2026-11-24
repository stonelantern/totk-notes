"""Adds a key item to a save slot, as the game's own load fix-up (main+0xD61C08) adds the Zelda Notes items (the Daily
Bonus, Obj_DailyChallenge_00, and the Item Box, Obj_ItemBox_00) where they are missing: in the first empty place of
the key items (String64Array 0x22C6530A, 200 places), with its count (IntArray 0x60FAC288; 1, as the game passes) and
its "new" mark (BoolArray 0xBD192F09). On this build the fix-up never adds them (its check says no), which is why they
are not in the pouch.

  addkeyitem.py SLOT_DIR [NAME]     NAME defaults to Obj_DailyChallenge_00

The slot's progress.sav is copied to progress.sav.bak-<time> first; the file keeps its size (the arrays are edited in
place). Load the slot in the game afterwards (from the title screen or Load), with the game not saving over it first."""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import os
import shutil
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import save as S  # noqa: E402

NAMES, COUNTS, NEW = 0x22C6530A, 0x60FAC288, 0xBD192F09


def add(path, name):
    data = bytearray(open(path, 'rb').read())
    sv = S.Save(bytes(data))
    v = sv.raw['String64Array'][NAMES]
    n = sv.u32(v)
    names = [bytes(data[v + 4 + 64 * i:v + 4 + 64 * i + 64]).split(b'\0')[0].decode() for i in range(n)]
    if name in names:
        return f'{name} is already a key item (place {names.index(name)})'
    i = names.index('')
    data[v + 4 + 64 * i:v + 4 + 64 * i + 64] = name.encode().ljust(64, b'\0')
    c = sv.raw['IntArray'][COUNTS]
    struct.pack_into('<i', data, c + 4 + 4 * i, 1)
    b = sv.raw['BoolArray'][NEW]
    data[b + 4 + i // 8] |= 1 << (i % 8)
    shutil.copy2(path, f'{path}.bak-{time.strftime("%Y%m%d-%H%M%S")}')
    with open(path, 'wb') as f:
        f.write(data)
    return f'{name} added as key item place {i}'


if __name__ == '__main__':
    print(add(os.path.join(sys.argv[1], 'progress.sav'), sys.argv[2] if len(sys.argv) > 2 else 'Obj_DailyChallenge_00'))
