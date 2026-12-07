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
        print('%9s %7s  %s' % ('ms', 'frame', 'what changed'))
        last, t0, f0 = {}, time.perf_counter(), g.frames()
        end = t0 + seconds
        while time.perf_counter() < end:
            now = {'IsWarpRequested': live.field('Bool', WARP_REQ),
                   'IsOpenMessageDialog': live.field('Bool', DIALOG),
                   'helper +0x18 (the queue fills it)': g.u64(s20 + ft.HELPER_POS),
                   'Link warping': live.warping()}
            try:
                for ident, (obj, st) in screens(live).items():
                    now['screen %#010x (%s)' % (ident, livedata.MENU_SCREENS[ident])] = st
                    if found is None and obj and g.u64(obj) - base == HANDLER_VT:
                        found = obj
                if found:
                    now['handler +0xcae'] = g.p.read(found + PENDING, 1)[0]
            except (OSError, struct.error, TypeError):
                now['screens'] = 'unreadable'
            changed = {k: v for k, v in now.items() if last.get(k, '-') != v}
            if changed:
                t = (time.perf_counter() - t0) * 1e3
                print('%9.1f %7d  %s' % (t, (g.frames() - f0) & 0xFFFFFFFF,
                                         '; '.join('%s = %s' % (k, hex(v) if isinstance(v, int) and v > 9 else v)
                                                   for k, v in changed.items())))
                last.update(changed)
            time.sleep(0.001)
    finally:
        g.close()


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60.0)
