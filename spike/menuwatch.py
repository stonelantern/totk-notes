"""What the running game shows while a menu is open, so that fast travel from the app can refuse there.

Why it matters: the game's own map closes itself before a travel because `Sequence/Map.module.ainb` reads
`MapData.IsWarpRequested`, and that is the only file in the game that reads it (all 21,745 AINB, ASB and event-flow
files were scanned, docs/RESEARCH.md "Audit"). The app's path does not set that flag, so a travel asked for while a
menu is up would queue the scene change with the menu still open -- and no other menu has a close step of its own at
all. The app should refuse there instead, and this finds the reading to refuse on.

Reads only. Start it, then in the game: open the inventory, close it, open the map, close it. It prints every change.

  menuwatch.py [seconds]      watches for 60 seconds by default
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel as ft      # noqa: E402
import livegame              # noqa: E402

PAUSE = 1615522785           # Sequence_IsPause, a Bool of the game's own data
MAP_SCREEN = 0x26


def main(seconds=60.0):
    live = livegame.Live()
    live.position()
    if live.proc is None:
        raise SystemExit('the game is not running')
    g = ft._open()
    try:
        g.screen()        # (refuses early if the travel screen is not there)
        lists = g.u64(g.u64(g.g(g.l.lists)))
        m = g.u64(g.u64(g.u64(g.u64(g.g(g.l.uimgr))) + 0x1E8) + 0x58)
        mapscr = g.u64(m + MAP_SCREEN * 8)
        print('watching for %g s. In the game: open the inventory, close it, open the map, close it.' % seconds)
        print('%8s  %-5s %-6s %-10s %s' % ('t', 'pause', 'frames', 'map +0x18', 'the per-frame lists'))
        t0, last, states = time.time(), None, []
        while time.time() - t0 < seconds:
            d = g.p.read(lists, 0x68)
            # The lists are rebuilt every frame and a read can land mid-rebuild (app/fasttravel.py on_list), which
            # would fill this with noise: a sample is only looked at once it looks whole.
            if not d[0x24] or not d[g.l.listed]:
                continue
            now = (live.field('Bool', PAUSE),
                   g.p.read(mapscr + 0x1C, 4).hex(),   # the flags 1fa8654 and c8e32c set, not the animation float
                   bytes(sorted(d[0x1C:0x1C + d[0x24]])).hex(),
                   bytes(sorted(d[0x25:0x25 + d[0x2D]])).hex(),
                   len(d[0x2E:0x2E + d[g.l.listed]]))
            if now != last:
                drawing = 'yes' if g.drawing() else 'no'
                print('%8.2f  %-5s %-6s %-10s A=%s B=%s C=%d'
                      % (time.time() - t0, now[0], drawing, now[1], now[2], now[3], now[4]))
                states.append('pause=%s frames=%s map=%s A=%s B=%s C=%d'
                              % (now[0], drawing, now[1], now[2], now[3], now[4]))
                last = now
            time.sleep(0.03)
    finally:
        g.close()
    print('done. What tells a menu apart is what fast travel will refuse on.')
    print()
    print('the states it saw, each once:')
    for line in sorted(set(states)):
        print(' ', line)


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 60.0)
