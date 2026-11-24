"""Where the running game keeps the map's stamps and pins and the Autobuild history, found by their fields' names
(gamedata.field_places), beside the places measured on game 1.4.3 where the running game is that one, and against
every save slot. Reads only; nothing is written.

The names are how the app reads and writes them on every build but 1.4.3 (livestamps.NamedMarks, autobuild.NamedLive,
2026-11-12); 1.4.3 keeps its measured places. Run with the main recomp open, this tells whether the two are the same
there, which would let 1.4.3 go by the names too.

  markscheck.py          prints the comparison for the running game
"""
import os
import pickle
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import autobuild            # noqa: E402
import builds               # noqa: E402
import gamecode             # noqa: E402
import gamedata             # noqa: E402
import livestamps as ls     # noqa: E402
import memprobe as mp       # noqa: E402
import save as S            # noqa: E402
import totkfmt as t         # noqa: E402

STAMP_POS, STAMP_LAYER, STAMP_SYMBOL, PIN_ENUM, PIN_POS = 4065313511, 3523368596, 349697220, 459450946, 1603528463
FIELDS = {'layer': ('EnumArray', STAMP_LAYER, 300), 'symbol': ('EnumArray', STAMP_SYMBOL, 300), 'pos': ('Vector2Array', STAMP_POS, 300),
          'pin': ('EnumArray', PIN_ENUM, 6), 'pin_pos': ('Vector3Array', PIN_POS, 6)}


def main():
    names, folders = t.game_pids()
    if not names + folders:
        sys.exit('no game is running')
    pid = (names + folders)[0]
    exe = mp.exe_path(pid)
    proc, base = gamecode.attach(mp.Proc(pid))
    if base is None:
        sys.exit("the game's main program was not found in its memory")
    row = builds.identify(proc, base)
    is143 = builds.is_base(proc, base)
    mgr_at = row['where'][0x3AD66B0] if row else 0x3AD66B0 if is143 else None
    print(f"{exe}: {'TotK 1.4.3' if is143 else row['name'] if row else 'a build with no row (run the app for its layout)'}")
    if mgr_at is None:
        sys.exit('the game data manager of this build is not known to this tool')
    saves = sorted(t.save_files(os.path.dirname(exe)), key=os.path.getmtime)
    if not saves:
        sys.exit('no save found beside the game')
    gd = gamedata.GameData(proc, proc.u64(base + mgr_at), S.Save.load(saves[-1]))
    with open(os.path.join(t.WORK, 'gdl.pkl'), 'rb') as f:
        ea = {e['Hash']: e for e in pickle.load(f)['EnumArray']}
    values = [ea[h]['Values'] for h in (STAMP_LAYER, STAMP_SYMBOL, PIN_ENUM)]
    at = {what: tuple(gd.field_places(typ, h, n)) for what, (typ, h, n) in FIELDS.items()}
    print('by name:', {k: [hex(a) for a in v] for k, v in at.items()})
    if any(len(v) != 2 for v in at.values()):
        sys.exit('not every array was found by its name')
    named = ls.NamedMarks(*values, lambda: (proc, pid, at))
    raw = named.raw()
    got = named.read()
    print('stamps', len(got['stamps']) if got else None, 'pins', len(got['pins']) if got else None)
    live = autobuild.NamedLive(proc, gd)
    hist = live.read()
    print('Autobuild history by name:', 'read' if hist else 'NOT read', '| builds', sum(r[:8] == autobuild.MAGIC for r in hist[0]) if hist else None)
    fields = {k: v[1] for k, v in FIELDS.items()}
    for f in saves:
        sv = S.Save.load(f)
        print(' ', os.path.basename(os.path.dirname(f)), 'stamps and pins equal:', bool(raw) and ls.equals_save(raw, sv, fields),
              '| history equal:', bool(hist) and autobuild.equals_save(hist, sv))
    if is143:
        # The places measured on this build: the shape search for the marks, three offsets for the history.
        measured = ls.LiveMarks(*values)
        measured.proc = proc
        measured.addr = measured._find()
        if measured.addr is None:
            print('measured places: the stamps were not found by their shape')
        else:
            same = {w: (measured._where(w, 0), measured._where(w, 1)) == at[w] for w in FIELDS}
            print('stamps and pins: by name == measured:', same)
        old = autobuild.Live(proc, base, autobuild.MGR)._places()
        new = live._places()
        if old and new:
            print('history: by name == measured:', {k: (list(old[k]) == list(new[k]) if k != 'sizes' else 'n/a') for k in ('records', 'order', 'favourite')})
        else:
            print('history: measured', bool(old), 'by name', bool(new))


if __name__ == '__main__':
    main()
