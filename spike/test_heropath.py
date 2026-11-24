"""Checks how the running game's Hero's Path is followed (livedata.live_heropath) and sent to the page
(livedata.heropath_reply) on a made-up game: the path's array and last index, read through a fake GameData. A full ring
(153,600 points) is reached by no save on this PC, so that case is checked only here: new points take the places of
the oldest, and the page is sent only what it lacks.

  test_heropath.py          runs every check; exit code 1 if one fails
"""
import types

from testkit import check, done, patched
import server
import livedata  # noqa: E402
import livegame  # noqa: E402
import savestate  # noqa: E402

CAP = 50


def point(x, z, layer=1):
    """A point packed as the game packs it (savestate.SaveState.hero_path): |z| bits 20-31, |x| bits 6-18, layer bits 3-4."""
    return (z << 20) | (x << 6) | (layer << 3) | 1      # (bit 0 set: a point is never 0)


class Game:
    def __init__(self):
        self.arr, self.last, self.reads = [0] * CAP, -1, []

    def add(self, k=1):
        for _ in range(k):
            self.last = (self.last + 1) % CAP
            self.arr[self.last] = point(self.last % 4000 + 1, len(self.reads) + 1)

    def array_range(self, typ, h, start, count):
        self.reads.append((start, count))
        count = max(0, min(count, CAP - start))
        return CAP, self.arr[start:start + count]


def xs(out):
    return out[0::3]


def main():
    g = Game()
    live = types.SimpleNamespace(pid=1, field=lambda typ, h: g.last, _gamedata=lambda typ: g)
    with patched(livegame, LIVE=live), patched(livedata, _HP=dict(livedata._HP)):
        g.add(10)
        check('the first reading: the whole path', livedata.live_heropath() and len(livedata._HP['out']) == 30 and g.reads[-1] == (0, 1 << 20))
        r = livedata.heropath_reply()
        check('a page with nothing gets it all', r['from'] == r['first'] == 0 and len(r['points']) == 30, r)
        epoch, end = r['epoch'], r['first'] + len(r['points']) // 3

        check('nothing new: only the newest point read again, nothing changed', not livedata.live_heropath()
              and g.reads[1:] == [(g.last, 1)], g.reads)
        g.add(3)
        check('new points: only they are read (and the two before them again)', livedata.live_heropath() and g.reads[-1] == (8, 5), g.reads[-1])
        r = livedata.heropath_reply(epoch, end)
        check('the page is sent its newest point again and the new ones', r['from'] == 9 and len(r['points']) == 3 * 4, r)
        check('in order', xs(livedata._HP['out']) == [i + 1 for i in range(13)], xs(livedata._HP['out']))
        check('a page of another reading gets it all', livedata.heropath_reply(epoch - 1, end)['from'] == 0)
        check('a page that claims more than there is gets it all', livedata.heropath_reply(epoch, 99)['from'] == 0)

        # The game rewrote its last point (it moves the newest point as Link goes, until the next is added).
        g.arr[g.last] = point(3333, 7)
        g.add(1)
        livedata.live_heropath()
        check('a rewritten last point is read again', xs(livedata._HP['out'])[12] == 3333, xs(livedata._HP['out'])[10:])

        # Filling the ring: the index comes round to its start, which is read whole (once), as a new reading.
        g.add(CAP - g.last - 1)
        livedata.live_heropath()
        g.add(1)
        ep0 = livedata._HP['epoch']
        livedata.live_heropath()
        check('the ring coming round: read whole, a new reading for the page', livedata._HP['epoch'] == ep0 + 1
              and livedata._HP['wrapped'] and g.reads[-1] == (0, 1 << 20) and len(livedata._HP['out']) == 3 * CAP)

        # A full ring: each new point takes the place of the oldest. (Right after the index came round to 0 the point
        # before it is at the array's other end: that one point is read whole too, once a ring.)
        g.add(1)
        livedata.live_heropath()
        r = livedata.heropath_reply()
        epoch, first, have = r['epoch'], r['first'], r['points']
        before = xs(livedata._HP['out'])
        g.add(2)
        livedata.live_heropath()
        check('a full ring: only the new points read (and the two before them)', g.reads[-1] == (0, 4), g.reads[-2:])
        out = xs(livedata._HP['out'])
        check('a full ring: the oldest two gone, the two new last', len(out) == CAP and out[:-3] == before[2:-1]
              and out[-2:] == [3, 4] and livedata._HP['first'] == 2, (out[:3], out[-3:], livedata._HP['first']))
        r = livedata.heropath_reply(epoch, first + len(have) // 3)
        check('the page is told the oldest it may drop', r['first'] == 2 and r['from'] == CAP - 1 and len(r['points']) == 9, r)
        merged = have[3 * (r['first'] - first):3 * (r['from'] - first)] + r['points']
        check('... and what it then holds is the path', merged == livedata._HP['out'])

        # The newest point moving while no new one is added (the index stays): read again, one word, and sent.
        g.arr[g.last] = point(1234, 5)
        n = len(g.reads)
        check('the newest point moved at the same index: read again alone', livedata.live_heropath()
              and g.reads[n:] == [(g.last, 1)] and xs(livedata._HP['out'])[-1] == 1234, g.reads[n:])
        check('... and not again while it stays', not livedata.live_heropath())

        # Loading another save: its path is other points, its index back or a little further on. Another run of the
        # game: read whole even at the same index.
        ep = livedata._HP['epoch']
        g.arr = [point(i + 100, 9) for i in range(CAP)]
        g.last += 3
        livedata.live_heropath()
        check('another save loaded, its index a little further on: read whole, a new reading', livedata._HP['epoch'] == ep + 1
              and g.reads[-1] == (0, 1 << 20) and xs(livedata._HP['out'])[-1] == g.last + 100, g.reads[-3:])
        g.last = 5
        livedata.live_heropath()
        check('a load whose index went back: read whole', livedata._HP['epoch'] == ep + 2 and g.reads[-1] == (0, 1 << 20))
        ep += 1
        live.pid = 2
        livedata.live_heropath()
        check('another run of the game: read whole, at the same index too', livedata._HP['epoch'] == ep + 2)
        # A gap in the array (a slot the game had not written): the points do not match the slots, so it is read whole.
        g.arr[3] = 0
        live.pid = 3
        livedata.live_heropath()
        g.add(1)
        n = len(g.reads)
        livedata.live_heropath()
        check('a path with an empty slot: read whole each time', g.reads[n:] == [(0, 1 << 20)], g.reads[n:])
        # A save with no path at all (a new game): an empty path, not the last one kept.
        ep = livedata._HP['epoch']
        g.last = -1
        check('no path: an empty one, a new reading', livedata.live_heropath() and livedata._HP['out'] == []
              and livedata._HP['epoch'] == ep + 1 and livedata.heropath_reply()['points'] == [])
        check('... once', not livedata.live_heropath())
    check('the server is put back', livegame.LIVE is not live)


main()
done()
