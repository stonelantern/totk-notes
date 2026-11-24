"""Finds which game-data fields an action in the running game changes: snapshot every scalar field, do the thing, snapshot
again, diff (the recipe in CLAUDE.md, "Finding a field"). The fields are read as the app reads them (app/gamedata.py: by
matching the player's save), so this needs the game running and a save loaded.

  snapdiff.py snap OUT.pkl             every Int, UInt, Int64, UInt64, Float, Bool and Enum field of the game's data
  snapdiff.py diff A.pkl B.pkl         what changed, with the names cache/work/names.tsv knows (? where it does not)

Noise (play time counters, positions, the camera, pauses) is left out of the diff unless --all."""
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

TYPES = ('Int', 'UInt', 'Int64', 'UInt64', 'Float', 'Bool', 'Enum')
NOISE = ('Pause', 'Position', 'Camera', 'PlayTime', 'Time', 'Frame', 'Timer', 'Sequence_')


def names():
    out = {}
    with open(os.path.join(HERE, '..', 'cache', 'work', 'names.tsv'), encoding='utf8') as f:
        for line in f:
            a = line.rstrip('\n').split('\t')
            if len(a) >= 3:
                out[int(a[0])] = a[2]
    return out


def snap(path):
    import livedata
    import livegame
    livedata.live_sample()
    res = {}
    for typ in TYPES:
        gd = livegame.LIVE._gamedata(typ)
        d = gd and (gd.types.get(typ) or gd._find(typ))
        gd.types[typ] = d
        vals = gd.read_many(typ, list(d['names'])) if d else None
        res[typ] = vals or {}
        print(typ, len(res[typ]), 'fields' if vals else 'NOT FOUND')
    with open(path, 'wb') as f:
        pickle.dump(res, f)


def diff(a_path, b_path, everything=False):
    nm = names()
    a, b = (pickle.load(open(p, 'rb')) for p in (a_path, b_path))
    n = 0
    for typ in TYPES:
        for h in sorted(set(a.get(typ, {})) | set(b.get(typ, {}))):
            va, vb = a.get(typ, {}).get(h), b.get(typ, {}).get(h)
            if va == vb:
                continue
            name = nm.get(h, '?')
            if not everything and any(x in name for x in NOISE):
                continue
            print(f'{typ:7} {h:11} {name:60} {va!r} -> {vb!r}')
            n += 1
    print(n, 'changed')


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'snap':
        snap(sys.argv[2])
    elif len(sys.argv) >= 4 and sys.argv[1] == 'diff':
        diff(sys.argv[2], sys.argv[3], '--all' in sys.argv)
    else:
        print(__doc__)
