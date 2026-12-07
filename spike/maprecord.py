"""Records what the game itself does when the player travels from its own map, so that the app's map-close can repeat
it in the game's order instead of guessing (fast travel route A, docs/RESEARCH.md "Closing the map the way the game
does"). Reads only: nothing is written into the game.

What was known before it was written (2026-12-07): the map's Travel handler (main+0x215b0c8) queues the travel, then
sets `MapData.IsWarpRequested` through the game's own setter, then clears a byte at +0xcae of its own object.
`Sequence/Map.module.ainb` (spike/ainb_read.py) checks that flag on the branch it takes while
`MapData.IsOpenMessageDialog` is false, and closes the map down that branch. Setting the flag alone, with the map open
and no dialog, did not close it in three seconds (2026-12-02, a healthy game), which suggests that the branch is only
chosen again when the dialog goes away -- the "Travel here?" dialog. This shows the game's real sequence, frame by
frame: when the dialog flag rises and falls, when the warp flag is set and cleared, when each menu screen changes
state, when the travel helper is filled (the queue) and when Link starts to warp.

Start it, then in the game: open the map, pick a shrine, choose Travel and confirm. It prints every change.

  maprecord.py [seconds]      records for 60 seconds by default
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel as ft      # noqa: E402
import livedata              # noqa: E402
import livegame              # noqa: E402
import loadingfade as lf     # noqa: E402

WARP_REQ = 1140507180        # MapData.IsWarpRequested (the struct's member hash 203206985, through gdl.pkl)
DIALOG = 3417405769          # MapData.IsOpenMessageDialog
HANDLER_VT = 0x372B158       # the vtable of the object the map's Travel handler clears +0xcae of
PENDING = 0xCAE


def screens(live):
    """Every menu screen the app knows, by id: (object, its state byte), read from the UI manager's own table."""
    r, scr = live.proc, live.loading
    mgr = r.u64(scr.var)
    table, look = r.u64(mgr + lf.MGR_TABLE), r.u64(mgr + lf.MGR_LOOKUP)
    entries = r.u64(look + lf.LOOK_ENTRIES)
    cap = struct.unpack('<I', r.read(look + lf.LOOK_CAPACITY, 4))[0]
    out = {}
    for ident in livedata.MENU_SCREENS:
        i = lf.lookup(r.read, entries, cap, ident)
        s = r.u64(table + 8 * i) if i is not None else 0
        out[ident] = (s, r.read(s + lf.SCREEN_STATE, 1)[0] if s else None)
    return out


def places(live):
    """The addresses of the two MapData flags' values in the game's GameData (gamedata.get's own arithmetic), so that
    they can be read at 1 ms without a lookup each time."""
    out = {}
    for name, h in (('IsWarpRequested', WARP_REQ), ('IsOpenMessageDialog', DIALOG)):
        live.field('Bool', h)                       # finds the Bool table
        gd = live._gamedata('Bool')
        d = gd.types.get('Bool') if gd else None
        out[name] = d['entries'] + d['names'][h] * d['stride'] + d['value'] if d and h in d['names'] else None
        print('  %s at %s' % (name, hex(out[name]) if out[name] else 'not found'))
    return out


def main(seconds=60.0):
    live = livegame.Live()
    live.position()
    if live.proc is None:
        raise SystemExit('the game is not running')
    for _ in range(40):                      # the UI manager is found by the loading screen's reading
        live.loading_screen()
        if live.loading is not None and live.loading.var is not None:
            break
        time.sleep(0.1)
    g = ft._open(live.pid)
    try:
        s20 = g.screen()
        base = g.base
        print('the menu screens (id: object, its vtable from main):')
        found = None
        for ident, (obj, st) in screens(live).items():
            vt = g.u64(obj) - base if obj else None
            mark = ''
            if vt == HANDLER_VT:
                found, mark = obj, '   <- the Travel handler\'s own class: its +0xcae is watched'
            print('  %#010x %-14s %s state %s%s' % (ident, livedata.MENU_SCREENS[ident],
                                                   ('%#x vt main+%#x' % (obj, vt)) if obj else '(none)', st, mark))
        print('recording for %g s. In the game: open the map, pick a shrine, choose Travel, confirm.' % seconds)
        flags = places(live)
        objs, t_objs = screens(live), time.perf_counter()
        print('%9s  %s' % ('ms', 'what changed'))
        last, t0 = {}, time.perf_counter()
        end = t0 + seconds
        while time.perf_counter() < end:
            # The flags are read at their own addresses, both copies (the game writes the value, then its copy): a
            # field() lookup per read was too slow to see IsWarpRequested at 1 (the first recording, 2026-12-07).
            now = {}
            for name, a in flags.items():
                b = g.p.read(a, 2) if a else None
                now[name] = (b[0] if b[0] == b[1] else '%d/%d' % (b[0], b[1])) if b else None
            now['helper +0x18 (the queue fills it)'] = g.u64(s20 + ft.HELPER_POS)
            now['Link warping'] = live.warping()
            try:
                if time.perf_counter() - t_objs > 0.05:          # the screens' objects, found again 20 times a second
                    objs, t_objs = screens(live), time.perf_counter()
                for ident, (obj, _) in objs.items():
                    now['screen %#010x (%s)' % (ident, livedata.MENU_SCREENS[ident])] = (
                        g.p.read(obj + lf.SCREEN_STATE, 1)[0] if obj else None)
                    if found is None and obj and g.u64(obj) - base == HANDLER_VT:
                        found = obj
                if found:
                    now['handler +0xcae'] = g.p.read(found + PENDING, 1)[0]
            except (OSError, struct.error, TypeError):
                now['screens'] = 'unreadable'
            changed = {k: v for k, v in now.items() if last.get(k, '-') != v}
            if changed:
                t = (time.perf_counter() - t0) * 1e3
                print('%9.1f  %s' % (t, '; '.join('%s = %s' % (k, hex(v) if isinstance(v, int) and v > 9 else v)
                                                  for k, v in changed.items())), flush=True)
                last.update(changed)
    finally:
        g.close()


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60.0)
