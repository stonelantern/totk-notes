"""Checks app/areagrid.py on a made-up grid: the layer by height, the lookup, what is not ready, the ways loading fails, and
that one grid serves all who ask for a game folder's (of). No game has to run, and nothing is read from disk but the real
app/areas.py module's import.

  test_areagrid.py     runs every check; exit code 1 if one fails
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

from testkit import patched  # noqa: E402
import areagrid  # noqa: E402
import areas  # noqa: E402

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


class FakeAreas:
    """A grid that names by layer and by the side of x = 0."""

    def at(self, layer, x, z):
        if not (-5000 <= x < 5000 and -4000 <= z < 4000):
            return None
        return f"{layer} {'east' if x >= 0 else 'west'}"


def ready(areas=None):
    g = areagrid.AreaGrid.__new__(areagrid.AreaGrid)
    g.status, g.why, g.areas, g.named = 'ready', '', areas or FakeAreas(), None
    return g


check('layer: ground', areagrid.layer_of([0, 126, 0]) == 'surface')
check('layer: just under the sky', areagrid.layer_of([0, 949.9, 0]) == 'surface')
check('layer: sky from 950', areagrid.layer_of([0, 950, 0]) == 'sky')
check('layer: just above the Depths', areagrid.layer_of([0, -149.9, 0]) == 'surface')
check('layer: Depths under -150', areagrid.layer_of([0, -150.1, 0]) == 'depths')

g = ready()
check('surface, east', g.at([10, 100, 20]) == 'surface east', g.at([10, 100, 20]))
check('sky, west', g.at([-10, 1500, 20]) == 'sky west')
check('depths', g.at([5, -400, 5]) == 'depths east')
check('outside the map is no name', g.at([7000, 100, 0]) is None)
check('the last name is kept for the report', g.named == 'depths east' or g.named == 'sky west', g.named)
check('no position, no name', g.at(None) is None)
g.status = 'preparing'
check('not ready, no name', g.at([10, 100, 20]) is None)
check('the report says the state', 'preparing' in g.report()[0], g.report())

# The grid itself (areas.Areas), made up as the game's file is: 8,000 rows of 10,000 cells, coded in runs. It is the field, one
# unit a cell, its middle at (0, 0): the game's own live area changes there (docs/RESEARCH.md "The area on an icon's card").
rows, runs, starts = 8000, b'', []
for r in range(rows):
    starts.append(len(runs) // 2)
    runs += struct.pack('<4H', 1, 7200, 2, 2800) if r < 6500 else struct.pack('<2H', 3, 10000)
real = areas.Areas.__new__(areas.Areas)
real.grids = {'surface': areas.Areas._grid(struct.pack('<4I', 0x00112233, rows, 1, 0) + struct.pack(f'<{rows}I', *starts) + runs)}
real.names = {'surface': {1: 'left', 2: 'right', 3: 'bottom'}}
got = [real.at('surface', x, z) for x, z in ((2199, -3000), (2201, -3000), (2199, 2499), (-4999, 2501), (4999, -3999))]
check('one cell is one unit, from (-5000, -4000)', got == ['left', 'right', 'left', 'bottom', 'right'], got)
check('...to (5000, 4000), and nothing beyond', real.at('surface', 4999.5, 3999.5) == 'bottom' and not any(
    real.at('surface', x, z) for x, z in ((5001, 0), (-5002, 0), (0, 4001), (0, -4002))) and real.at('sky', 0, 0) is None)

# Loading: no folder is unsupported with a reason; a folder that fails says what failed.
g = areagrid.AreaGrid(None)
time.sleep(0.3)
check('no folder: unsupported with a reason', g.status == 'unsupported' and 'folder' in g.why, (g.status, g.why))
check('and says so in the report', 'unsupported' in g.report()[0])
g = areagrid.AreaGrid(os.path.join(HERE, 'no such folder'))
for _ in range(50):
    if g.status != 'preparing':
        break
    time.sleep(0.1)
check('a folder with no game files: unsupported with the error named', g.status == 'unsupported' and g.why, (g.status, g.why))
check('and gives no name', g.at([0, 100, 0]) is None)

# One grid for each game folder (of): kept, however the folder is written, and tried again only for a game that starts.
made = []


class Counted(areagrid.AreaGrid):
    def __init__(self, folder):
        made.append(folder)
        self.status, self.why, self.areas, self.named = 'ready', '', FakeAreas(), None


with patched(areagrid, AreaGrid=Counted, _GRIDS={}):
    a = areagrid.of(r'D:\games\totk')
    check('one grid for a folder, however it is written', areagrid.of('d:/Games/TOTK/') is a and areagrid.of(r'D:\games\totk', again=True) is a and len(made) == 1, made)
    check('another folder has its own', areagrid.of(r'D:\games\other') is not a and len(made) == 2, made)
    a.status = 'unsupported'
    check('one that could not be read: not read again for every question', areagrid.of(r'D:\games\totk') is a and len(made) == 2, made)
    b = areagrid.of(r'D:\games\totk', again=True)
    check('...but once more for a game that starts', b is not a and areagrid.of(r'D:\games\totk') is b and len(made) == 3, made)
    check('no folder known: one all the same', areagrid.of(None) is areagrid.of(None) and made[-1] is None)

print(f'\n{len(FAILED)} check(s) failed' if FAILED else '\nno problems')
sys.exit(1 if FAILED else 0)
