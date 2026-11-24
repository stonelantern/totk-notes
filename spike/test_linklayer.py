"""Checks how Link's map layer is read (livedata.link_layer) on a made-up game: the layer the game gives the newest point
of Hero's Path, which it keeps at Link as he moves, decides while that point is at him (on a low sky island, below the
height the page's rule takes for the sky, it says sky); else, with no path, a point elsewhere or a layer the game has
no name for, the layer whose ground is nearest (mapmarks.ground_layer).

  test_linklayer.py         runs every check; exit code 1 if one fails
"""
import types

from testkit import check, done, patched
import server  # noqa: F401  (puts app/ on the path)
import livedata  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402


def point(x, z, layer):
    """A point packed as the game packs it (savestate.SaveState.hero_path): |z| bits 20-31 with its sign at 19, |x| bits
    6-18 with its sign at 5, the layer bits 3-4 (0 sky, 1 surface, 2 depths)."""
    return (abs(z) << 20) | ((z < 0) << 19) | (abs(x) << 6) | ((x < 0) << 5) | (layer << 3) | 1


class Game:
    def __init__(self, arr, last):
        self.arr, self.last = arr, last

    def array_range(self, typ, h, start, count):
        return len(self.arr), self.arr[start:start + count]


def layer_with(arr, last, pos):
    g = Game(arr, last)
    live = types.SimpleNamespace(pid=1, field=lambda typ, h: g.last, _gamedata=lambda typ: g)
    with patched(livegame, LIVE=live), patched(mapmarks, ground_layer=lambda p: 'by ground'):
        return livedata.link_layer(pos)


def main():
    island = [-1397.98, 907.2, 1524.65]           # (where it was found: a sky island at 907, 2026-11-24)
    path = [point(-1257, 1487, 0), point(-1397, 1525, 0)]
    got = layer_with(path, 1, island)
    check("on a low sky island: the game's layer (sky), not the height's", got == 'sky', got)
    got = layer_with([point(5, 7, 1), point(-1397, 1525, 2)], 1, island)
    check('the newest point decides, whatever its layer', got == 'depths', got)
    got = layer_with([point(-1397, 1525, 0), point(-1257, 1487, 1)], 1, island)
    check('the newest point away from Link (140 m): the ground decides', got == 'by ground', got)
    got = layer_with([point(-1420, 1500, 0)], 0, island)
    check('a point within 30 m across: still his', got == 'sky', got)
    got = layer_with([], -1, island)
    check('no path (a new game): the ground decides', got == 'by ground', got)
    got = layer_with([point(-1397, 1525, 3)], 0, island)
    check('a layer the game has no name for: the ground decides', got == 'by ground', got)
    got = layer_with([0], 0, island)
    check('a point not written yet: the ground decides', got == 'by ground', got)
    with patched(livegame, LIVE=types.SimpleNamespace(pid=1, field=lambda typ, h: None, _gamedata=lambda typ: None)), \
            patched(mapmarks, ground_layer=lambda p: 'by ground'):
        check('a game whose path is not read: the ground decides', livedata.link_layer(island) == 'by ground')
    done()


if __name__ == '__main__':
    main()
